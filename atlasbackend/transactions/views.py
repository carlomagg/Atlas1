from django.shortcuts import render
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from django.db.models import Q, Sum
from django.utils import timezone
import uuid
from datetime import datetime
from .models import (
    Invoice, InvoiceItem, InvoiceDocument, Statement, 
    SubscriptionPackage, Subscription, UserWallet, 
    WalletTransaction, PaystackTransaction, DailyBoosterPackage, DailyBooster
)
from .serializers import (
    InvoiceSerializer, InvoiceItemSerializer, InvoiceDocumentSerializer, 
    StatementSerializer, SubscriptionPackageSerializer, SubscriptionSerializer,
    UserWalletSerializer, WalletTransactionSerializer, PaystackTransactionSerializer,
    WalletDepositSerializer, SubscriptionPurchaseSerializer, DashboardDataSerializer,
    DailyBoosterPackageSerializer, DailyBoosterSerializer, DailyBoosterPurchaseSerializer
)
from accounts.models import User
from accounts.serializers import UserSerializer
from rest_framework.views import APIView
from django.views.generic import TemplateView
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.http import HttpResponse
import json
import hashlib
import hmac
from decimal import Decimal
from .utils import send_subscription_confirmation_email
from .paystack_utils import PaystackAPI, PaystackWebhookHandler, get_or_create_paystack_customer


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
        return Invoice.objects.select_related(
            'company', 'created_by', 'recipient'
        ).filter(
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
        
        # Refresh from database to ensure we have the latest data
        invoice.refresh_from_db()
        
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
        
        # Refresh from database to ensure we have the latest data
        invoice.refresh_from_db()
        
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

    def update(self, request, *args, **kwargs):
        """Update invoice - only sender can update and only if status is PENDING"""
        invoice = self.get_object()
        
        # Only the sender (creator) can update the invoice
        if invoice.created_by != request.user:
            return Response(
                {"error": "Only the invoice sender can update this invoice"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Only pending invoices can be updated
        if invoice.status != 'PENDING':
            return Response(
                {"error": "Only pending invoices can be updated"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Perform the update
        partial = kwargs.pop('partial', False)
        serializer = self.get_serializer(invoice, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        
        # Save the updated invoice
        updated_invoice = serializer.save()
        
        return Response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        """Partial update invoice - only sender can update and only if status is PENDING"""
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """Delete invoice - only sender can delete and only if status is PENDING"""
        invoice = self.get_object()
        
        # Only the sender (creator) can delete the invoice
        if invoice.created_by != request.user:
            return Response(
                {"error": "Only the invoice sender can delete this invoice"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Only pending invoices can be deleted
        if invoice.status != 'PENDING':
            return Response(
                {"error": "Only pending invoices can be deleted"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Delete the invoice
        invoice.delete()
        
        return Response(
            {"message": "Invoice deleted successfully"},
            status=status.HTTP_204_NO_CONTENT
        )

    @action(detail=True, methods=['patch'])
    def update_status(self, request, pk=None):
        """Update invoice status - for internal use or admin operations"""
        invoice = self.get_object()
        new_status = request.data.get('status')
        
        # Validate status
        valid_statuses = ['PENDING', 'ACCEPTED', 'REJECTED']
        if not new_status or new_status not in valid_statuses:
            return Response(
                {"error": f"Invalid status. Must be one of: {', '.join(valid_statuses)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Only sender can change back to PENDING, recipient can ACCEPT/REJECT
        if new_status == 'PENDING':
            if invoice.created_by != request.user:
                return Response(
                    {"error": "Only the invoice sender can set status to PENDING"},
                    status=status.HTTP_403_FORBIDDEN
                )
        elif new_status in ['ACCEPTED', 'REJECTED']:
            if invoice.recipient != request.user:
                return Response(
                    {"error": "Only the invoice recipient can ACCEPT or REJECT"},
                    status=status.HTTP_403_FORBIDDEN
                )
        
        # Update status
        old_status = invoice.status
        invoice.status = new_status
        
        # Handle rejection reason
        if new_status == 'REJECTED':
            rejection_reason = request.data.get('rejection_reason')
            if not rejection_reason:
                return Response(
                    {"error": "Rejection reason is required when rejecting an invoice"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            invoice.rejection_reason = rejection_reason
        else:
            invoice.rejection_reason = ''  # Clear rejection reason for other statuses
        
        invoice.save()
        invoice.refresh_from_db()
        
        serializer = self.get_serializer(invoice)
        return Response({
            "message": f"Invoice status updated from {old_status} to {new_status}",
            "invoice": serializer.data
        })

    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get invoice statistics for the current user"""
        user = request.user
        queryset = self.get_queryset()
        
        # Sent invoices stats
        sent_invoices = queryset.filter(created_by=user)
        sent_stats = {
            'total': sent_invoices.count(),
            'pending': sent_invoices.filter(status='PENDING').count(),
            'accepted': sent_invoices.filter(status='ACCEPTED').count(),
            'rejected': sent_invoices.filter(status='REJECTED').count(),
        }
        
        # Received invoices stats
        received_invoices = queryset.filter(recipient=user)
        received_stats = {
            'total': received_invoices.count(),
            'pending': received_invoices.filter(status='PENDING').count(),
            'accepted': received_invoices.filter(status='ACCEPTED').count(),
            'rejected': received_invoices.filter(status='REJECTED').count(),
        }
        
        # Calculate totals
        from django.db.models import Sum
        sent_total_amount = sent_invoices.aggregate(Sum('final_total'))['final_total__sum'] or 0
        received_total_amount = received_invoices.aggregate(Sum('final_total'))['final_total__sum'] or 0
        
        return Response({
            'sent_invoices': {
                **sent_stats,
                'total_amount': f"₦{sent_total_amount:,.2f}"
            },
            'received_invoices': {
                **received_stats,
                'total_amount': f"₦{received_total_amount:,.2f}"
            },
            'overall': {
                'total_invoices': sent_stats['total'] + received_stats['total'],
                'total_value': f"₦{sent_total_amount + received_total_amount:,.2f}"
            }
        })

    @action(detail=False, methods=['get'])
    def pending_actions(self, request):
        """Get invoices that require action from the current user"""
        user = request.user
        
        # Invoices received that are pending (need user action)
        pending_received = self.get_queryset().filter(
            recipient=user,
            status='PENDING'
        )
        
        # Invoices sent that were rejected (may need user attention)
        rejected_sent = self.get_queryset().filter(
            created_by=user,
            status='REJECTED'
        )
        
        return Response({
            'pending_received': {
                'count': pending_received.count(),
                'invoices': self.get_serializer(pending_received, many=True).data
            },
            'rejected_sent': {
                'count': rejected_sent.count(),
                'invoices': self.get_serializer(rejected_sent, many=True).data
            }
        })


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
        cloudinary_urls = request.data.getlist('cloudinary_urls', [])
        recipient = request.data.get('recipient')
        status = request.data.get('status', 'DRAFT')
        notes = request.data.get('notes', '')
        
        if not files and not cloudinary_urls:
            return Response(
                {"error": "Either files or Cloudinary URLs must be provided"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not recipient:
            return Response(
                {"error": "Recipient is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        documents = []
        
        # Handle file uploads
        for file in files:
            document = InvoiceDocument.objects.create(
                created_by=request.user,
                recipient_id=recipient,
                invoice_file=file,
                upload_type='FILE',
                status=status,
                notes=notes
            )
            documents.append(document)
        
        # Handle Cloudinary URLs
        for url in cloudinary_urls:
            if url.strip():  # Skip empty URLs
                document = InvoiceDocument.objects.create(
                    created_by=request.user,
                    recipient_id=recipient,
                    cloudinary_url=url.strip(),
                    upload_type='URL',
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
        return Statement.objects.select_related(
            'company', 'created_by', 'recipient'
        ).filter(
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
                
            # Find all financial activities for the user within the date range
            user = request.user
            
            # 1. Get invoices
            invoices = Invoice.objects.filter(
                Q(created_by=user) | Q(recipient=user),
                transaction_date__gte=start_date,
                transaction_date__lte=end_date
            )
            
            # 2. Get wallet transactions
            try:
                user_wallet = UserWallet.objects.get(user=user)
                wallet_transactions = WalletTransaction.objects.filter(
                    wallet=user_wallet,
                    created_at__date__gte=start_date,
                    created_at__date__lte=end_date,
                    status='completed'
                )
            except UserWallet.DoesNotExist:
                wallet_transactions = WalletTransaction.objects.none()
            
            # 3. Get Paystack transactions
            paystack_transactions = PaystackTransaction.objects.filter(
                user=user,
                created_at__date__gte=start_date,
                created_at__date__lte=end_date,
                status='success'
            )
            
            # 4. Get subscription payments
            subscription_payments = Subscription.objects.filter(
                user=user,
                created_at__date__gte=start_date,
                created_at__date__lte=end_date,
                status__in=['ACTIVE', 'EXPIRED']
            )
            
            # Get daily booster transactions for the period (we'll need this for total count)
            daily_boosters_query = DailyBooster.objects.filter(
                user=user,
                created_at__date__gte=start_date,
                created_at__date__lte=end_date
            )
            
            # Check if any activities were found
            total_activities = (
                invoices.count() + 
                wallet_transactions.count() + 
                paystack_transactions.count() + 
                subscription_payments.count() +
                daily_boosters_query.count()
            )
            
            if total_activities == 0:
                return Response(
                    {"error": "No financial activities found in the specified date range", 
                     "start_date": start_date, "end_date": end_date},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Calculate summaries
            invoice_total = invoices.aggregate(Sum('final_total'))['final_total__sum'] or 0
            invoice_count = invoices.count()
            
            # Wallet transaction summaries
            wallet_deposits = wallet_transactions.filter(
                transaction_type='deposit'
            ).aggregate(Sum('amount'))['amount__sum'] or 0
            
            wallet_withdrawals = abs(wallet_transactions.filter(
                transaction_type='withdrawal'
            ).aggregate(Sum('amount'))['amount__sum'] or 0)
            
            wallet_payments = abs(wallet_transactions.filter(
                transaction_type__in=['payment', 'subscription', 'boost', 'feature', 'service_payment', 'it_service_payment', 'media_service_payment']
            ).aggregate(Sum('amount'))['amount__sum'] or 0)
            
            # Paystack transaction summaries
            payment_total = paystack_transactions.aggregate(Sum('amount'))['amount__sum'] or 0
            payment_count = paystack_transactions.count()
            
            # Subscription summaries
            subscription_total = subscription_payments.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
            
            # Service payments from wallet transactions
            service_total = abs(wallet_transactions.filter(
                transaction_type__in=['service_payment', 'it_service_payment', 'media_service_payment']
            ).aggregate(Sum('amount'))['amount__sum'] or 0)
            
            # Calculate overall total (net financial impact)
            total_amount = (
                invoice_total +  # Invoices (potential income)
                wallet_deposits +  # Money added to wallet
                payment_total -  # Payments made via Paystack
                wallet_withdrawals -  # Money withdrawn from wallet
                wallet_payments  # Payments made from wallet
            )
            
            # Create detailed transaction lists (like payment history)
            detailed_transactions = {
                'invoices': [],
                'wallet_transactions': [],
                'paystack_transactions': [],
                'subscriptions': [],
                'daily_boosters': []
            }
            
            # Add detailed invoice records
            for invoice in invoices:
                detailed_transactions['invoices'].append({
                    'id': invoice.id,
                    'atlas_wd_id': invoice.atlas_wd_id,
                    'reference_number': invoice.reference_number,
                    'type': 'sent' if invoice.created_by == user else 'received',
                    'company': invoice.company.company_name or invoice.company.email,
                    'recipient': invoice.recipient.company_name or invoice.recipient.email,
                    'amount': float(invoice.final_total),
                    'status': invoice.status,
                    'date': invoice.transaction_date.isoformat(),
                    'created_at': invoice.created_at.isoformat(),
                    'payment_mode': invoice.payment_mode,
                    'description': f"Invoice {invoice.reference_number} - {invoice.company.company_name or invoice.company.email}"
                })
            
            # Add detailed wallet transaction records
            for txn in wallet_transactions:
                detailed_transactions['wallet_transactions'].append({
                    'id': txn.id,
                    'transaction_type': txn.transaction_type,
                    'amount': float(txn.amount),
                    'balance_after': float(txn.balance_after),
                    'description': txn.description,
                    'status': txn.status,
                    'date': txn.created_at.date().isoformat(),
                    'created_at': txn.created_at.isoformat(),
                    'paystack_reference': txn.paystack_reference,
                    'metadata': txn.metadata
                })
            
            # Add detailed Paystack transaction records
            for txn in paystack_transactions:
                detailed_transactions['paystack_transactions'].append({
                    'id': txn.id,
                    'reference': txn.reference,
                    'transaction_type': txn.transaction_type,
                    'amount': float(txn.amount),
                    'currency': txn.currency,
                    'status': txn.status,
                    'paystack_status': txn.paystack_status,
                    'date': txn.created_at.date().isoformat(),
                    'created_at': txn.created_at.isoformat(),
                    'paid_at': txn.paid_at.isoformat() if txn.paid_at else None,
                    'channel': txn.channel,
                    'fees': float(txn.fees),
                    'description': f"Paystack {txn.transaction_type} - {txn.reference}"
                })
            
            # Add detailed subscription records
            for sub in subscription_payments:
                detailed_transactions['subscriptions'].append({
                    'id': sub.id,
                    'package_name': sub.package.name,
                    'amount': float(sub.amount_paid),
                    'status': sub.status,
                    'payment_reference': sub.payment_reference,
                    'date': sub.created_at.date().isoformat(),
                    'created_at': sub.created_at.isoformat(),
                    'start_date': sub.start_date.isoformat() if sub.start_date else None,
                    'end_date': sub.end_date.isoformat() if sub.end_date else None,
                    'description': f"Subscription - {sub.package.name}"
                })
            
            # Add daily booster transactions (use the query we already created)
            daily_boosters = daily_boosters_query.select_related('package', 'product')
            
            for booster in daily_boosters:
                detailed_transactions['daily_boosters'].append({
                    'id': booster.id,
                    'product_title': booster.product.title,
                    'package_name': booster.package.name,
                    'amount': float(booster.amount_paid),
                    'status': booster.status,
                    'payment_method': booster.payment_method,
                    'payment_reference': booster.payment_reference,
                    'date': booster.created_at.date().isoformat(),
                    'created_at': booster.created_at.isoformat(),
                    'start_date': booster.start_date.isoformat() if booster.start_date else None,
                    'end_date': booster.end_date.isoformat() if booster.end_date else None,
                    'description': f"Daily Booster - {booster.product.title} ({booster.package.name})"
                })

            # Create summary breakdown
            activity_breakdown = {
                'invoices': {
                    'total': float(invoice_total),
                    'count': invoice_count,
                    'breakdown': {
                        'sent': invoices.filter(created_by=user).count(),
                        'received': invoices.filter(recipient=user).count(),
                        'pending': invoices.filter(status='PENDING').count(),
                        'accepted': invoices.filter(status='ACCEPTED').count(),
                        'rejected': invoices.filter(status='REJECTED').count()
                    },
                    'details': detailed_transactions['invoices']
                },
                'wallet_activities': {
                    'deposits': float(wallet_deposits),
                    'withdrawals': float(wallet_withdrawals),
                    'payments': float(wallet_payments),
                    'transaction_count': wallet_transactions.count(),
                    'details': detailed_transactions['wallet_transactions']
                },
                'paystack_payments': {
                    'total': float(payment_total),
                    'count': payment_count,
                    'breakdown': {
                        'deposits': paystack_transactions.filter(transaction_type='deposit').count(),
                        'subscriptions': paystack_transactions.filter(transaction_type='subscription').count(),
                        'one_time': paystack_transactions.filter(transaction_type='one_time').count()
                    },
                    'details': detailed_transactions['paystack_transactions']
                },
                'subscriptions': {
                    'total': float(subscription_total),
                    'count': subscription_payments.count(),
                    'details': detailed_transactions['subscriptions']
                },
                'services': {
                    'total': float(service_total),
                    'count': wallet_transactions.filter(
                        transaction_type__in=['service_payment', 'it_service_payment', 'media_service_payment']
                    ).count()
                },
                'daily_boosters': {
                    'total': float(daily_boosters.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0),
                    'count': daily_boosters.count(),
                    'details': detailed_transactions['daily_boosters']
                },
                'transaction_details': detailed_transactions
            }
            
            # Generate a unique reference number
            reference_number = f"ST-{uuid.uuid4().hex[:8].upper()}-{timezone.now().strftime('%Y%m%d')}"
            
            # Generate atlas_wd_id using user's actual atlas_id
            user_atlas_id = request.user.atlas_id or f"ATL{uuid.uuid4().hex[:6].upper()}"
            atlas_wd_id = f"ATWDST{timezone.now().strftime('%Y%m%d')}{user_atlas_id}"
            
            # Create the comprehensive statement
            statement = Statement.objects.create(
                company_id=company_id,
                atlas_wd_id=atlas_wd_id,
                reference_number=reference_number,
                start_date=start_date,
                end_date=end_date,
                created_by=request.user,
                recipient_id=recipient_id,
                total_amount=total_amount,
                transaction_count=total_activities,
                # Invoice summary
                invoice_total=invoice_total,
                invoice_count=invoice_count,
                # Payment summary
                payment_total=payment_total,
                payment_count=payment_count,
                # Wallet activity summary
                wallet_deposits=wallet_deposits,
                wallet_withdrawals=wallet_withdrawals,
                wallet_payments=wallet_payments,
                # Subscription & service summary
                subscription_payments=subscription_total,
                service_payments=service_total,
                # Detailed breakdown
                activity_breakdown=activity_breakdown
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
    
    @action(detail=True, methods=['get'])
    def detailed_view(self, request, pk=None):
        """Get detailed view of a specific statement with all transaction details"""
        statement = self.get_object()
        serializer = self.get_serializer(statement)
        
        # Return enhanced response with summary of what's included
        data = serializer.data
        
        # Add summary of detailed transactions
        summary = {
            'invoice_count': len(data.get('invoice_details', [])),
            'wallet_transaction_count': len(data.get('wallet_transaction_details', [])),
            'paystack_transaction_count': len(data.get('paystack_transaction_details', [])),
            'subscription_count': len(data.get('subscription_details', [])),
            'daily_booster_count': len(data.get('daily_booster_details', [])),
            'total_detailed_transactions': len(data.get('all_transactions', []))
        }
        
        return Response({
            'statement': data,
            'transaction_summary': summary,
            'message': f"Statement includes {summary['total_detailed_transactions']} detailed transactions"
        })


class SubscriptionPackageViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SubscriptionPackageSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Filter packages by business type and/or tier if provided"""
        queryset = SubscriptionPackage.objects.filter(is_active=True)
        business_type = self.request.query_params.get('business_type', None)
        tier = self.request.query_params.get('tier', None)
        
        if business_type:
            # Validate business_type is valid
            valid_business_types = [choice[0] for choice in SubscriptionPackage.BUSINESS_TYPE_CHOICES]
            if business_type.upper() in valid_business_types:
                queryset = queryset.filter(business_type=business_type.upper())
        
        if tier:
            # Validate tier is valid
            valid_tiers = [choice[0] for choice in SubscriptionPackage.TIER_CHOICES]
            if tier.upper() in valid_tiers:
                queryset = queryset.filter(tier=tier.upper())
        
        return queryset.order_by('business_type', 'price')
    
    def list(self, request, *args, **kwargs):
        """Enhanced list view with business type grouping"""
        business_type = request.query_params.get('business_type', None)
        
        if business_type:
            # Return packages for specific business type
            return super().list(request, *args, **kwargs)
        else:
            # Return all packages grouped by business type
            all_packages = {}
            for bt_code, bt_name in SubscriptionPackage.BUSINESS_TYPE_CHOICES:
                packages = SubscriptionPackage.objects.filter(
                    is_active=True, 
                    business_type=bt_code
                ).order_by('price')
                all_packages[bt_code] = {
                    'business_type': bt_code,
                    'business_type_display': bt_name,
                    'packages': SubscriptionPackageSerializer(packages, many=True).data
                }
            
            return Response({
                'status': 'success',
                'message': 'Subscription packages retrieved successfully',
                'data': {
                    'business_types': all_packages,
                    'available_business_types': [
                        {'code': code, 'name': name} 
                        for code, name in SubscriptionPackage.BUSINESS_TYPE_CHOICES
                    ]
                }
            })
    
    @action(detail=False, methods=['get'], url_path='by-business-type')
    def by_business_type(self, request):
        """Get packages grouped by business type - frontend compatible endpoint"""
        all_packages = {}
        for bt_code, bt_name in SubscriptionPackage.BUSINESS_TYPE_CHOICES:
            packages = SubscriptionPackage.objects.filter(
                is_active=True, 
                business_type=bt_code
            ).order_by('price')
            all_packages[bt_code] = {
                'business_type': bt_code,
                'business_type_display': bt_name,
                'packages': SubscriptionPackageSerializer(packages, many=True).data
            }
        
        return Response({
            'status': 'success',
            'message': 'Subscription packages retrieved successfully',
            'data': {
                'business_types': all_packages,
                'available_business_types': [
                    {'code': code, 'name': name} 
                    for code, name in SubscriptionPackage.BUSINESS_TYPE_CHOICES
                ]
            }
        })
    
    @action(detail=False, methods=['get'], url_path='by-tier')
    def by_tier(self, request):
        """Get packages grouped by tier - shows all business types for each tier"""
        all_tiers = {}
        for tier_code, tier_name in SubscriptionPackage.TIER_CHOICES:
            packages = SubscriptionPackage.objects.filter(
                is_active=True, 
                tier=tier_code
            ).order_by('business_type', 'price')
            all_tiers[tier_code] = {
                'tier': tier_code,
                'tier_display': tier_name,
                'packages': SubscriptionPackageSerializer(packages, many=True).data
            }
        
        return Response({
            'status': 'success',
            'message': 'Subscription packages grouped by tier retrieved successfully',
            'data': {
                'tiers': all_tiers,
                'available_tiers': [
                    {'code': code, 'name': name} 
                    for code, name in SubscriptionPackage.TIER_CHOICES
                ]
            }
        })
    
    @action(detail=False, methods=['get'], url_path='tier/(?P<tier_name>[^/.]+)')
    def packages_by_tier(self, request, tier_name=None):
        """Get all packages for a specific tier across all business types"""
        tier_code = tier_name.upper()
        valid_tiers = [choice[0] for choice in SubscriptionPackage.TIER_CHOICES]
        
        if tier_code not in valid_tiers:
            return Response({
                'status': 'error',
                'message': f'Invalid tier. Available tiers: {", ".join(valid_tiers)}'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        packages = SubscriptionPackage.objects.filter(
            is_active=True, 
            tier=tier_code
        ).order_by('business_type', 'price')
        
        # Group by business type within the tier
        packages_by_business = {}
        for package in packages:
            bt = package.business_type
            if bt not in packages_by_business:
                packages_by_business[bt] = {
                    'business_type': bt,
                    'business_type_display': package.get_business_type_display(),
                    'packages': []
                }
            packages_by_business[bt]['packages'].append(
                SubscriptionPackageSerializer(package).data
            )
        
        tier_display = dict(SubscriptionPackage.TIER_CHOICES)[tier_code]
        
        return Response({
            'status': 'success',
            'message': f'{tier_display} tier packages retrieved successfully',
            'data': {
                'tier': tier_code,
                'tier_display': tier_display,
                'business_types': packages_by_business,
                'total_packages': packages.count()
            }
        })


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
    
    @action(detail=False, methods=['get'], url_path='feature-usage')
    def feature_usage(self, request):
        """Get user's current feature usage compared to subscription limits"""
        subscription = Subscription.objects.filter(
            user=request.user,
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).first()
        
        if not subscription:
            return Response(
                {'detail': 'No active subscription found.'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Get user's current usage
        from products.models import Product
        total_products = Product.objects.filter(created_by=request.user).count()
        featured_products = Product.objects.filter(created_by=request.user, is_featured=True).count()
        
        # Get package limits
        package = subscription.package
        max_listings = int(package.get_feature_value('max_listings') or 0)
        max_featured = int(package.get_feature_value('featured_listings') or 0)
        storage_gb = int(package.get_feature_value('storage_gb') or 1)
        
        # Calculate usage percentages
        listings_usage_percent = (total_products / max_listings * 100) if max_listings > 0 else 0
        featured_usage_percent = (featured_products / max_featured * 100) if max_featured > 0 else 0
        
        return Response({
            'status': 'success',
            'data': {
                'subscription': {
                    'package_name': package.name,
                    'tier': package.get_tier_display(),
                    'business_type': package.get_business_type_display(),
                    'expires_at': subscription.end_date,
                    'days_remaining': subscription.days_remaining()
                },
                'usage': {
                    'listings': {
                        'current': total_products,
                        'limit': max_listings,
                        'percentage': round(listings_usage_percent, 1),
                        'remaining': max(0, max_listings - total_products)
                    },
                    'featured_listings': {
                        'current': featured_products,
                        'limit': max_featured,
                        'percentage': round(featured_usage_percent, 1),
                        'remaining': max(0, max_featured - featured_products)
                    },
                    'storage': {
                        'limit_gb': storage_gb,
                        'current_gb': 0,  # TODO: Calculate actual storage usage
                        'percentage': 0
                    }
                },
                'features': {
                    'api_access': package.has_feature('api_access'),
                    'bulk_upload': package.has_feature('bulk_upload'),
                    'custom_branding': package.has_feature('custom_branding'),
                    'analytics_dashboard': package.has_feature('analytics_dashboard'),
                    'white_label': package.has_feature('white_label'),
                    'custom_domain': package.has_feature('custom_domain'),
                    'priority_listing': package.has_feature('priority_listing'),
                    'export_data': package.has_feature('export_data')
                }
            }
        })


class SubscriptionPricingView(TemplateView):
    template_name = 'subscription/pricing.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Add any additional context if needed
        return context


class UserWalletViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for user wallet operations"""
    serializer_class = UserWalletSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return UserWallet.objects.filter(user=self.request.user)

    @action(detail=False, methods=['get'])
    def balance(self, request):
        """Get user's wallet balance"""
        wallet, created = UserWallet.objects.get_or_create(
            user=request.user,
            defaults={'available_balance': Decimal('0.00')}
        )
        serializer = self.get_serializer(wallet)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def deposit(self, request):
        """Initialize a wallet deposit via Paystack"""
        serializer = WalletDepositSerializer(data=request.data)
        if serializer.is_valid():
            try:
                amount = serializer.validated_data['amount']
                callback_url = serializer.validated_data.get('callback_url')
                
                # Initialize Paystack transaction
                paystack_api = PaystackAPI()
                paystack_transaction, response = paystack_api.initialize_transaction(
                    user=request.user,
                    amount=amount,
                    transaction_type='deposit',
                    callback_url=callback_url,
                    metadata={
                        'transaction_type': 'wallet_deposit',
                        'user_id': request.user.id
                    }
                )
                
                return Response({
                    'status': 'success',
                    'message': 'Transaction initialized successfully',
                    'data': {
                        'reference': paystack_transaction.reference,
                        'authorization_url': paystack_transaction.authorization_url,
                        'access_code': paystack_transaction.access_code,
                        'amount': str(amount)
                    }
                }, status=status.HTTP_201_CREATED)
                
            except Exception as e:
                return Response({
                    'status': 'error',
                    'message': str(e)
                }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def withdraw(self, request):
        """Request a wallet withdrawal"""
        amount = request.data.get('amount')
        bank_code = request.data.get('bank_code')
        account_number = request.data.get('account_number')
        account_name = request.data.get('account_name')
        
        if not all([amount, bank_code, account_number, account_name]):
            return Response({
                'status': 'error',
                'message': 'Amount, bank_code, account_number, and account_name are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            amount = Decimal(str(amount))
            if amount <= 0:
                return Response({
                    'status': 'error',
                    'message': 'Amount must be greater than 0'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Get user's wallet
            wallet, created = UserWallet.objects.get_or_create(
                user=request.user,
                defaults={'available_balance': Decimal('0.00')}
            )
            
            # Check if user has sufficient balance
            if wallet.available_balance < amount:
                return Response({
                    'status': 'error',
                    'message': f'Insufficient balance. Available: ₦{wallet.available_balance}'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Debit wallet
            if wallet.debit(
                amount=amount,
                transaction_type='withdrawal',
                description=f'Withdrawal to {account_name} - {account_number}'
            ):
                # Generate withdrawal reference
                import uuid
                withdrawal_ref = f"ATWDWD_{uuid.uuid4().hex[:12].upper()}_{int(timezone.now().timestamp())}"
                
                return Response({
                    'status': 'success',
                    'message': 'Withdrawal request submitted successfully',
                    'data': {
                        'reference': withdrawal_ref,
                        'amount': str(amount),
                        'account_name': account_name,
                        'account_number': account_number,
                        'bank_code': bank_code,
                        'new_balance': str(wallet.available_balance),
                        'status': 'pending'
                    }
                }, status=status.HTTP_201_CREATED)
            else:
                return Response({
                    'status': 'error',
                    'message': 'Failed to process withdrawal'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except (ValueError, TypeError):
            return Response({
                'status': 'error',
                'message': 'Invalid amount format'
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def withdrawal_history(self, request):
        """Get user's withdrawal history"""
        try:
            wallet = UserWallet.objects.get(user=request.user)
            withdrawals = WalletTransaction.objects.filter(
                wallet=wallet,
                transaction_type='withdrawal'
            ).order_by('-created_at')
            
            withdrawal_data = []
            for withdrawal in withdrawals:
                withdrawal_data.append({
                    'id': withdrawal.id,
                    'amount': str(abs(withdrawal.amount)),  # Make positive for display
                    'description': withdrawal.description,
                    'status': withdrawal.status,
                    'created_at': withdrawal.created_at.isoformat(),
                    'balance_after': str(withdrawal.balance_after)
                })
            
            return Response({
                'status': 'success',
                'data': {
                    'withdrawals': withdrawal_data,
                    'total_withdrawals': str(wallet.total_withdrawals),
                    'current_balance': str(wallet.available_balance)
                }
            }, status=status.HTTP_200_OK)
            
        except UserWallet.DoesNotExist:
            return Response({
                'status': 'success',
                'data': {
                    'withdrawals': [],
                    'total_withdrawals': '0.00',
                    'current_balance': '0.00'
                }
            }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'])
    def banks(self, request):
        """Get list of available banks for withdrawal"""
        try:
            paystack_api = PaystackAPI()
            response = paystack_api.list_banks()
            
            if response.get('status'):
                banks = response.get('data', [])
                bank_list = []
                for bank in banks:
                    bank_list.append({
                        'name': bank.get('name'),
                        'code': bank.get('code'),
                        'longcode': bank.get('longcode'),
                        'gateway': bank.get('gateway'),
                        'pay_with_bank': bank.get('pay_with_bank'),
                        'active': bank.get('active'),
                        'country': bank.get('country'),
                        'currency': bank.get('currency'),
                        'type': bank.get('type'),
                        'is_deleted': bank.get('is_deleted')
                    })
                
                return Response({
                    'status': 'success',
                    'data': {
                        'banks': bank_list,
                        'count': len(bank_list)
                    }
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'status': 'error',
                    'message': 'Failed to fetch banks from Paystack'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def verify_account(self, request):
        """Verify bank account details"""
        account_number = request.data.get('account_number')
        bank_code = request.data.get('bank_code')
        
        if not all([account_number, bank_code]):
            return Response({
                'status': 'error',
                'message': 'Account number and bank code are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            paystack_api = PaystackAPI()
            response = paystack_api.resolve_account(account_number, bank_code)
            
            if response.get('status'):
                account_data = response.get('data', {})
                return Response({
                    'status': 'success',
                    'data': {
                        'account_number': account_data.get('account_number'),
                        'account_name': account_data.get('account_name'),
                        'bank_id': account_data.get('bank_id')
                    }
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'status': 'error',
                    'message': response.get('message', 'Account verification failed')
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def verify_deposit(self, request):
        """Verify a deposit transaction"""
        reference = request.data.get('reference')
        if not reference:
            return Response({
                'status': 'error',
                'message': 'Reference is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            paystack_api = PaystackAPI()
            response = paystack_api.verify_transaction(reference)
            
            if response['status'] and response['data']['status'] == 'success':
                # Find the transaction
                try:
                    paystack_transaction = PaystackTransaction.objects.get(
                        reference=reference,
                        user=request.user
                    )
                    
                    if paystack_transaction.status != 'success':
                        # Process the deposit
                        amount = Decimal(str(response['data']['amount'])) / 100
                        
                        # Get or create wallet
                        wallet, created = UserWallet.objects.get_or_create(
                            user=request.user,
                            defaults={'available_balance': Decimal('0.00')}
                        )
                        
                        # Credit wallet
                        wallet.credit(
                            amount=amount,
                            transaction_type='deposit',
                            description=f'Wallet deposit - {reference}'
                        )
                        
                        # Update Paystack transaction
                        paystack_transaction.status = 'success'
                        paystack_transaction.save()
                    
                    return Response({
                        'status': 'success',
                        'message': 'Deposit verified and processed successfully',
                        'data': {
                            'amount': str(paystack_transaction.amount),
                            'status': paystack_transaction.status
                        }
                    })
                    
                except PaystackTransaction.DoesNotExist:
                    return Response({
                        'status': 'error',
                        'message': 'Transaction not found'
                    }, status=status.HTTP_404_NOT_FOUND)
            else:
                return Response({
                    'status': 'error',
                    'message': 'Transaction verification failed'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({
                'status': 'error',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)


class WalletTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for wallet transaction history"""
    serializer_class = WalletTransactionSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['transaction_type', 'description']

    def get_queryset(self):
        try:
            wallet = UserWallet.objects.get(user=self.request.user)
            return wallet.transactions.all()
        except UserWallet.DoesNotExist:
            return WalletTransaction.objects.none()

    @action(detail=False, methods=['get'])
    def deposits(self, request):
        """Get deposit transactions only"""
        queryset = self.get_queryset().filter(transaction_type='deposit')
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def summary(self, request):
        """Get transaction summary"""
        queryset = self.get_queryset()
        
        deposits = queryset.filter(transaction_type='deposit', status='completed')
        withdrawals = queryset.filter(transaction_type='withdrawal', status='completed')
        payments = queryset.filter(transaction_type__in=['payment', 'subscription', 'boost', 'feature'], status='completed')
        
        return Response({
            'total_deposits': deposits.aggregate(Sum('amount'))['amount__sum'] or 0,
            'total_withdrawals': abs(withdrawals.aggregate(Sum('amount'))['amount__sum'] or 0),
            'total_payments': abs(payments.aggregate(Sum('amount'))['amount__sum'] or 0),
            'transaction_count': queryset.count()
        })


class PaymentViewSet(viewsets.GenericViewSet):
    """ViewSet for payment operations"""
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['post'])
    def purchase_subscription(self, request):
        """Purchase a subscription package"""
        serializer = SubscriptionPurchaseSerializer(data=request.data)
        if serializer.is_valid():
            try:
                package_id = serializer.validated_data['package_id']
                payment_method = serializer.validated_data['payment_method']
                callback_url = serializer.validated_data.get('callback_url')
                
                package = SubscriptionPackage.objects.get(id=package_id, is_active=True)
                
                # Validate business type compatibility with graceful error handling
                if hasattr(request.user, 'business_type') and request.user.business_type:
                    if package.business_type != request.user.business_type:
                        user_business_display = request.user.get_business_type_display() if hasattr(request.user, 'get_business_type_display') else request.user.business_type.replace('_', ' ').title()
                        package_business_display = package.get_business_type_display()
                        
                        return Response('Purchase failed. Please, select package for your business type.', status=200)
                
                # Check if user already has an active subscription - auto upgrade instead of restricting
                existing_subscription = Subscription.objects.filter(
                    user=request.user,
                    status='ACTIVE'
                ).first()
                
                upgrade_info = None
                if existing_subscription:
                    # Prepare upgrade information
                    upgrade_info = {
                        'is_upgrade': True,
                        'previous_subscription': {
                            'id': existing_subscription.id,
                            'name': existing_subscription.package.name,
                            'tier': existing_subscription.package.get_tier_display(),
                            'price': f"₦{existing_subscription.package.price:,.2f}/year",
                            'days_remaining': existing_subscription.days_remaining()
                        },
                        'new_subscription': {
                            'name': package.name,
                            'tier': package.get_tier_display(),
                            'price': f"₦{package.price:,.2f}/year"
                        }
                    }
                
                if payment_method == 'wallet':
                    # Pay from wallet
                    try:
                        wallet = UserWallet.objects.get(user=request.user)
                        if wallet.has_sufficient_balance(package.price):
                            # Debit wallet
                            success = wallet.debit(
                                amount=package.price,
                                transaction_type='subscription',
                                description=f'Subscription purchase - {package.name}'
                            )
                            
                            if success:
                                # Handle existing subscription upgrade
                                if existing_subscription:
                                    # Disable the old subscription
                                    existing_subscription.status = 'CANCELLED'
                                    existing_subscription.save()
                                
                                # Create new subscription
                                subscription = Subscription.objects.create(
                                    user=request.user,
                                    package=package,
                                    amount_paid=package.price,
                                    payment_reference=f"WALLET_{uuid.uuid4().hex[:12].upper()}"
                                )
                                subscription.activate_subscription()
                                
                                # Prepare response message
                                message = 'Subscription upgraded successfully' if upgrade_info else 'Subscription purchased successfully'
                                
                                response_data = {
                                    'subscription_id': subscription.id,
                                    'payment_method': 'wallet',
                                    'amount': str(package.price),
                                    'package_name': package.name,
                                    'tier': package.get_tier_display()
                                }
                                
                                # Add upgrade information if applicable
                                if upgrade_info:
                                    response_data['upgrade_info'] = upgrade_info
                                
                                return Response({
                                    'status': 'success',
                                    'message': message,
                                    'data': response_data
                                })
                        else:
                            return Response({
                                'status': 'error',
                                'error_code': 'INSUFFICIENT_WALLET_BALANCE',
                                'message': 'Your wallet balance is insufficient for this subscription.',
                                'suggestion': 'Please add funds to your wallet or choose Paystack payment option.',
                                'data': {
                                    'required_amount': float(package.price),
                                    'current_balance': float(wallet.balance),
                                    'shortfall': float(package.price - wallet.balance),
                                    'package_name': package.name,
                                    'formatted_required': f"₦{package.price:,.2f}",
                                    'formatted_balance': f"₦{wallet.balance:,.2f}",
                                    'formatted_shortfall': f"₦{package.price - wallet.balance:,.2f}",
                                    'deposit_url': '/api/transactions/wallet/deposit/',
                                    'paystack_option': 'You can also pay directly with Paystack'
                                }
                            }, status=status.HTTP_400_BAD_REQUEST)
                            
                    except UserWallet.DoesNotExist:
                        return Response({
                            'status': 'error',
                            'error_code': 'WALLET_NOT_FOUND',
                            'message': 'Your wallet has not been set up yet.',
                            'suggestion': 'Your wallet will be created automatically when you make your first deposit.',
                            'data': {
                                'package_name': package.name,
                                'package_price': float(package.price),
                                'formatted_price': f"₦{package.price:,.2f}",
                                'deposit_url': '/api/transactions/wallet/deposit/',
                                'paystack_option': 'You can pay directly with Paystack without setting up a wallet'
                            }
                        }, status=status.HTTP_400_BAD_REQUEST)
                
                else:
                    # Pay via Paystack
                    paystack_api = PaystackAPI()
                    
                    # Include upgrade info in metadata for webhook processing
                    metadata = {
                        'transaction_type': 'subscription_purchase',
                        'package_id': package.id,
                        'user_id': request.user.id
                    }
                    
                    # Add existing subscription info for upgrade handling
                    if existing_subscription:
                        metadata['existing_subscription_id'] = existing_subscription.id
                        metadata['is_upgrade'] = True
                    
                    paystack_transaction, response = paystack_api.initialize_transaction(
                        user=request.user,
                        amount=package.price,
                        transaction_type='subscription',
                        callback_url=callback_url,
                        metadata=metadata
                    )
                    
                    # Prepare response message
                    message = 'Upgrade payment initialized successfully' if upgrade_info else 'Payment initialized successfully'
                    
                    response_data = {
                        'reference': paystack_transaction.reference,
                        'authorization_url': paystack_transaction.authorization_url,
                        'access_code': paystack_transaction.access_code,
                        'amount': str(package.price),
                        'package_name': package.name,
                        'tier': package.get_tier_display()
                    }
                    
                    # Add upgrade information if applicable
                    if upgrade_info:
                        response_data['upgrade_info'] = upgrade_info
                    
                    return Response({
                        'status': 'success',
                        'message': message,
                        'data': response_data
                    })
                    
            except SubscriptionPackage.DoesNotExist:
                return Response({
                    'status': 'error',
                    'error_code': 'PACKAGE_NOT_FOUND',
                    'message': 'The selected subscription package is no longer available.',
                    'suggestion': 'Please select a different package from our current offerings.',
                    'data': {
                        'available_packages_url': '/api/transactions/packages/',
                        'support_contact': 'support@atlas-wd.com'
                    }
                }, status=status.HTTP_404_NOT_FOUND)
            except Exception as e:
                return Response({
                    'status': 'error',
                    'error_code': 'SUBSCRIPTION_PURCHASE_FAILED',
                    'message': 'An unexpected error occurred while processing your subscription.',
                    'suggestion': 'Please try again or contact support if the problem persists.',
                    'data': {
                        'error_details': str(e),
                        'support_contact': 'support@atlas-wd.com',
                        'retry_suggestion': 'You can try again with the same or different payment method'
                    }
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validation errors
        return Response('Purchase failed. Please, select package for your business type.', status=200)


class DashboardView(APIView):
    """API view for dashboard data"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Get dashboard data for the authenticated user"""
        serializer = DashboardDataSerializer(request.user)
        return Response(serializer.data)


@method_decorator(csrf_exempt, name='dispatch')
class PaystackWebhookView(APIView):
    """Handle Paystack webhook events"""
    permission_classes = []  # No authentication required for webhooks

    def post(self, request):
        """Handle webhook POST requests"""
        try:
            # Get the signature from headers
            signature = request.META.get('HTTP_X_PAYSTACK_SIGNATURE')
            if not signature:
                return HttpResponse('No signature provided', status=400)
            
            # Get raw payload
            payload = request.body
            
            # Verify webhook signature
            webhook_handler = PaystackWebhookHandler()
            if not webhook_handler.verify_webhook_signature(payload, signature):
                return HttpResponse('Invalid signature', status=400)
            
            # Parse the event data
            try:
                event_data = json.loads(payload.decode('utf-8'))
            except json.JSONDecodeError:
                return HttpResponse('Invalid JSON', status=400)
            
            event_type = event_data.get('event')
            data = event_data.get('data', {})
            
            # Handle different event types
            if event_type == 'charge.success':
                success = webhook_handler.handle_charge_success(data)
                if success:
                    return HttpResponse('Webhook processed successfully', status=200)
                else:
                    return HttpResponse('Failed to process webhook', status=400)
            
            elif event_type == 'charge.failed':
                success = webhook_handler.handle_charge_failed(data)
                if success:
                    return HttpResponse('Webhook processed successfully', status=200)
                else:
                    return HttpResponse('Failed to process webhook', status=400)
            
            else:
                # Log unhandled event types
                print(f"Unhandled webhook event: {event_type}")
                return HttpResponse('Event type not handled', status=200)
                
        except Exception as e:
            print(f"Webhook error: {str(e)}")
            return HttpResponse('Internal server error', status=500)


class DailyBoosterPackageViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for Daily Booster packages"""
    serializer_class = DailyBoosterPackageSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return DailyBoosterPackage.objects.filter(is_active=True)


class DailyBoosterViewSet(viewsets.ModelViewSet):
    """ViewSet for managing daily boosters"""
    serializer_class = DailyBoosterSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['product__title', 'package__name', 'status']

    def get_queryset(self):
        """Users can only see their own daily boosters"""
        return DailyBooster.objects.filter(user=self.request.user)

    @action(detail=False, methods=['get'])
    def my_products(self, request):
        """Get user's products that can be boosted"""
        from products.models import Product
        
        products = Product.objects.filter(
            seller=request.user,
            status='APPROVED'
        ).values('id', 'title', 'slug')
        
        return Response({
            'status': 'success',
            'data': list(products)
        })

    @action(detail=False, methods=['get'])
    def active_boosters(self, request):
        """Get user's active daily boosters"""
        active_boosters = DailyBooster.objects.filter(
            user=request.user,
            status='ACTIVE'
        ).select_related('product', 'package')
        
        serializer = DailyBoosterSerializer(active_boosters, many=True)
        return Response({
            'status': 'success',
            'data': serializer.data
        })

    @action(detail=False, methods=['post'])
    def purchase(self, request):
        """Purchase a daily booster for a product"""
        serializer = DailyBoosterPurchaseSerializer(
            data=request.data, 
            context={'request': request}
        )
        
        if serializer.is_valid():
            try:
                # Use resolved product ID from serializer validation
                product_id = serializer.validated_data['resolved_product_id']
                product = serializer.validated_data['resolved_product']
                package_id = serializer.validated_data['package_id']
                payment_method = serializer.validated_data['payment_method']
                callback_url = serializer.validated_data.get('callback_url')
                
                # Get package
                package = DailyBoosterPackage.objects.get(id=package_id, is_active=True)
                
                # Check if product already has an active daily booster
                existing_booster = DailyBooster.objects.filter(
                    product=product,
                    status='ACTIVE'
                ).first()
                
                if existing_booster:
                    return Response({
                        'status': 'error',
                        'message': 'This product already has an active daily booster'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Generate unique payment reference
                payment_reference = f"DAILYBOOST_{uuid.uuid4().hex[:12].upper()}"
                
                if payment_method == 'wallet':
                    # Process wallet payment
                    wallet = UserWallet.objects.get(user=request.user)
                    
                    # Create daily booster record
                    daily_booster = DailyBooster.objects.create(
                        user=request.user,
                        product=product,
                        package=package,
                        amount_paid=package.price,
                        payment_reference=payment_reference,
                        payment_method='wallet',
                        status='PENDING'
                    )
                    
                    # Debit wallet
                    success = wallet.debit(
                        amount=package.price,
                        transaction_type='boost',
                        description=f"Daily booster - {product.title} ({package.name})"
                    )
                    
                    if success:
                        # Link wallet transaction to booster
                        wallet_transaction = wallet.transactions.filter(
                            description__contains=f"Daily booster - {product.title}"
                        ).first()
                        
                        if wallet_transaction:
                            daily_booster.wallet_transaction = wallet_transaction
                            daily_booster.save()
                        
                        # Activate booster immediately for wallet payments
                        daily_booster.activate_booster()
                        
                        return Response({
                            'status': 'success',
                            'message': 'Daily booster purchased successfully',
                            'data': {
                                'booster_id': daily_booster.id,
                                'payment_method': 'wallet',
                                'amount': str(package.price),
                                'package_name': package.name,
                                'start_date': daily_booster.start_date,
                                'end_date': daily_booster.end_date,
                                'hours_remaining': daily_booster.hours_remaining()
                            }
                        })
                    else:
                        daily_booster.delete()
                        return Response({
                            'status': 'error',
                            'message': 'Insufficient wallet balance'
                        }, status=status.HTTP_400_BAD_REQUEST)
                
                elif payment_method == 'paystack':
                    # Initialize Paystack payment
                    paystack_api = PaystackAPI()
                    
                    # Create daily booster record
                    daily_booster = DailyBooster.objects.create(
                        user=request.user,
                        product=product,
                        package=package,
                        amount_paid=package.price,
                        payment_reference=payment_reference,
                        payment_method='paystack',
                        status='PENDING'
                    )
                    
                    # Initialize Paystack transaction
                    paystack_transaction, response = paystack_api.initialize_transaction(
                        user=request.user,
                        amount=package.price,
                        transaction_type='boost',
                        callback_url=callback_url,
                        metadata={
                            'transaction_type': 'daily_booster_purchase',
                            'booster_id': daily_booster.id,
                            'product_id': product.id,
                            'package_id': package.id,
                            'user_id': request.user.id
                        }
                    )
                    
                    return Response({
                        'status': 'success',
                        'message': 'Payment initialized successfully',
                        'data': {
                            'reference': paystack_transaction.reference,
                            'authorization_url': paystack_transaction.authorization_url,
                            'access_code': paystack_transaction.access_code,
                            'amount': str(package.price),
                            'booster_id': daily_booster.id
                        }
                    })
                    
            except Product.DoesNotExist:
                return Response({
                    'status': 'error',
                    'message': 'Product not found'
                }, status=status.HTTP_404_NOT_FOUND)
            except DailyBoosterPackage.DoesNotExist:
                return Response({
                    'status': 'error',
                    'message': 'Daily booster package not found'
                }, status=status.HTTP_404_NOT_FOUND)
            except UserWallet.DoesNotExist:
                return Response({
                    'status': 'error',
                    'message': 'Wallet not found. Please deposit funds first.'
                }, status=status.HTTP_400_BAD_REQUEST)
            except Exception as e:
                return Response({
                    'status': 'error',
                    'message': str(e)
                }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def active_boosters(self, request):
        """Get user's active daily boosters"""
        active_boosters = self.get_queryset().filter(status='ACTIVE')
        serializer = self.get_serializer(active_boosters, many=True)
        return Response(serializer.data)
