from django.shortcuts import render
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from django.db.models import Q, Sum
from django.utils import timezone
import uuid
from datetime import datetime
from .models import Invoice, InvoiceItem, InvoiceDocument, Statement, SubscriptionPackage, Subscription
from .serializers import InvoiceSerializer, InvoiceItemSerializer, InvoiceDocumentSerializer, StatementSerializer, SubscriptionPackageSerializer, SubscriptionSerializer
from accounts.models import User
from accounts.serializers import UserSerializer
from rest_framework.views import APIView
from django.views.generic import TemplateView
from .utils import send_subscription_confirmation_email


class BusinessSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        search_query = request.query_params.get('q', '')
        business_type = request.query_params.get('business_type', '')
        
        # Query verified businesses
        queryset = User.objects.filter(
            business_verification_status='VERIFIED'
        )
        
        # Apply search if provided
        if search_query:
            queryset = queryset.filter(
                Q(company_name__icontains=search_query) |
                Q(full_name__icontains=search_query) |
                Q(email__icontains=search_query) |
                Q(atlas_id__icontains=search_query)
            )
        
        # Filter by business type if provided
        if business_type:
            queryset = queryset.filter(business_type=business_type)
        
        # Serialize and return the results
        serializer = UserSerializer(queryset, many=True)
        return Response(serializer.data)


class InvoiceViewSet(viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['reference_number', 'company__company_name', 'recipient__company_name']

    def get_queryset(self):
        user = self.request.user
        # Users can see invoices they created or received
        return Invoice.objects.filter(
            Q(created_by=user) | Q(recipient=user)
        ).distinct()

    def perform_create(self, serializer):
        # Set the creator of the invoice automatically
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        invoice = self.get_object()
        
        # Only recipient can accept the invoice
        if invoice.recipient != request.user:
            return Response(
                {"error": "Only the recipient can accept this invoice"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if invoice.status != 'PENDING':
            return Response(
                {"error": "Only pending invoices can be accepted"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        invoice.status = 'ACCEPTED'
        invoice.save()
        
        serializer = self.get_serializer(invoice)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        invoice = self.get_object()
        
        # Only recipient can reject the invoice
        if invoice.recipient != request.user:
            return Response(
                {"error": "Only the recipient can reject this invoice"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if invoice.status != 'PENDING':
            return Response(
                {"error": "Only pending invoices can be rejected"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Require rejection reason
        rejection_reason = request.data.get('rejection_reason')
        if not rejection_reason:
            return Response(
                {"error": "Rejection reason is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        invoice.status = 'REJECTED'
        invoice.rejection_reason = rejection_reason
        invoice.save()
        
        serializer = self.get_serializer(invoice)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def received(self, request):
        # Filter invoices received by the current user
        queryset = self.get_queryset().filter(recipient=request.user)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def sent(self, request):
        # Filter invoices created by the current user
        queryset = self.get_queryset().filter(created_by=request.user)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class InvoiceDocumentViewSet(viewsets.ModelViewSet):
    serializer_class = InvoiceDocumentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['notes', 'created_by__company_name', 'recipient__company_name']

    def get_queryset(self):
        user = self.request.user
        # Users can see documents they created or received
        return InvoiceDocument.objects.filter(
            Q(created_by=user) | Q(recipient=user)
        ).distinct()

    def perform_create(self, serializer):
        # Set the creator of the document automatically
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=['post'])
    def batch_upload(self, request):
        files = request.FILES.getlist('invoice_files')
        recipient = request.data.get('recipient')
        status = request.data.get('status', 'DRAFT')
        notes = request.data.get('notes', '')
        
        if not files:
            return Response(
                {"error": "No files provided"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not recipient:
            return Response(
                {"error": "Recipient is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        documents = []
        for file in files:
            document = InvoiceDocument.objects.create(
                created_by=request.user,
                recipient_id=recipient,
                invoice_file=file,
                status=status,
                notes=notes
            )
            documents.append(document)
        
        serializer = self.get_serializer(documents, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'])
    def received(self, request):
        # Filter documents received by the current user
        queryset = self.get_queryset().filter(recipient=request.user)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['patch'])
    def update_status(self, request, pk=None):
        document = self.get_object()
        new_status = request.data.get('status')
        
        if not new_status or new_status not in ['DRAFT', 'SENT']:
            return Response(
                {"error": "Invalid status. Must be either DRAFT or SENT"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        document.status = new_status
        document.save()
        
        serializer = self.get_serializer(document)
        return Response(serializer.data)


class StatementViewSet(viewsets.ModelViewSet):
    serializer_class = StatementSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['reference_number', 'company__company_name']

    def get_queryset(self):
        user = self.request.user
        # Users can see statements they created or received
        return Statement.objects.filter(
            Q(created_by=user) | Q(recipient=user) | Q(company=user)
        ).distinct()

    @action(detail=False, methods=['post'])
    def generate(self, request):
        # Get parameters from request
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        company_id = request.data.get('company')
        recipient_id = request.data.get('recipient')
        
        # Validate required parameters
        if not start_date or not end_date:
            return Response(
                {"error": "Start date and end date are required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Set default company to the current user if not provided
        if not company_id:
            company_id = request.user.id
        else:
            # Verify the company exists
            try:
                User.objects.get(id=company_id)
            except User.DoesNotExist:
                return Response(
                    {"error": "Company not found"},
                    status=status.HTTP_404_NOT_FOUND
                )
                
        # Verify recipient exists if provided
        if recipient_id:
            try:
                User.objects.get(id=recipient_id)
            except User.DoesNotExist:
                return Response(
                    {"error": "Recipient not found"},
                    status=status.HTTP_404_NOT_FOUND
                )
            
        try:
            # Parse dates
            try:
                start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
                end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
            except ValueError:
                return Response(
                    {"error": "Invalid date format. Use YYYY-MM-DD format."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Validate date range
            if start_date > end_date:
                return Response(
                    {"error": "Start date cannot be after end date"},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
            # Find all invoices for the logged-in user within the date range
            user = request.user
            invoices = Invoice.objects.filter(
                Q(created_by=user) | Q(recipient=user),
                transaction_date__gte=start_date,
                transaction_date__lte=end_date
            )
            
            # Check if any invoices were found
            if not invoices.exists():
                return Response(
                    {"error": "No transactions found in the specified date range", "start_date": start_date, "end_date": end_date},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Calculate total amount
            total_amount = invoices.aggregate(Sum('final_total'))['final_total__sum'] or 0
            
            # Generate a unique reference number
            reference_number = f"ST-{uuid.uuid4().hex[:8].upper()}-{timezone.now().strftime('%Y%m%d')}"
            
            # Generate atlas_wd_id
            atlas_wd_id = f"ATWDST{timezone.now().strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"
            
            # Create the statement
            statement = Statement.objects.create(
                company_id=company_id,
                atlas_wd_id=atlas_wd_id,
                reference_number=reference_number,
                start_date=start_date,
                end_date=end_date,
                created_by=request.user,
                recipient_id=recipient_id,
                total_amount=total_amount,
                transaction_count=invoices.count()
            )
            
            serializer = self.get_serializer(statement)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def view_history(self, request):
        # Filter statements created by or for the current user
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class SubscriptionPackageViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SubscriptionPackage.objects.filter(is_active=True)
    serializer_class = SubscriptionPackageSerializer
    permission_classes = [IsAuthenticated]


class SubscriptionViewSet(viewsets.ModelViewSet):
    serializer_class = SubscriptionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Subscription.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # Save the subscription
        subscription = serializer.save(user=self.request.user)
        
        # Activate the subscription (this sets start and end dates)
        subscription.activate_subscription()
        
        # Send welcome email
        send_subscription_confirmation_email(subscription)

    @action(detail=False, methods=['get'])
    def active(self, request):
        """Get user's active subscription"""
        subscription = Subscription.objects.filter(
            user=request.user,
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).first()
        
        if subscription:
            serializer = self.get_serializer(subscription)
            return Response(serializer.data)
        return Response(
            {'detail': 'No active subscription found.'},
            status=status.HTTP_404_NOT_FOUND
        )

    @action(detail=True, methods=['post'])
    def renew(self, request, pk=None):
        """Renew an existing subscription"""
        subscription = self.get_object()
        subscription.renew()
        serializer = self.get_serializer(subscription)
        return Response(serializer.data)


class SubscriptionPricingView(TemplateView):
    template_name = 'subscription/pricing.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Add any additional context if needed
        return context
