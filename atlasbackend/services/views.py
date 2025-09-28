from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.db import transaction
from decimal import Decimal
from .models import ITService, MediaService, ServiceBooking
from .serializers import (
    ITServiceSerializer, MediaServiceSerializer, 
    ServiceBookingCreateSerializer, ServiceBookingSerializer,
    AdminServiceBookingSerializer, ServicePaymentSerializer
)


class ITServiceListView(generics.ListAPIView):
    """List all active IT services"""
    queryset = ITService.objects.filter(is_active=True)
    serializer_class = ITServiceSerializer
    permission_classes = [AllowAny]  # Allow guests to view services


class ITServiceDetailView(generics.RetrieveAPIView):
    """Get details of a specific IT service"""
    queryset = ITService.objects.filter(is_active=True)
    serializer_class = ITServiceSerializer
    permission_classes = [AllowAny]  # Allow guests to view service details


class MediaServiceListView(generics.ListAPIView):
    """List all active Media services"""
    queryset = MediaService.objects.filter(is_active=True)
    serializer_class = MediaServiceSerializer
    permission_classes = [AllowAny]  # Allow guests to view services


class MediaServiceDetailView(generics.RetrieveAPIView):
    """Get details of a specific Media service"""
    queryset = MediaService.objects.filter(is_active=True)
    serializer_class = MediaServiceSerializer
    permission_classes = [AllowAny]  # Allow guests to view service details


@api_view(['POST'])
@permission_classes([AllowAny])  # Allow both authenticated and guest users
def book_service(request):
    """
    Book a service or contact admin about a service
    """
    serializer = ServiceBookingCreateSerializer(data=request.data, context={'request': request})
    
    if serializer.is_valid():
        booking = serializer.save()
        
        # Send notification email to admins
        try:
            service_type_display = dict(ServiceBooking.SERVICE_TYPES)[booking.service_type]
            subject = f"New {service_type_display} Booking Request"
            message = f"""
            New service booking request received:
            
            Service: {booking.service_title} ({service_type_display})
            Customer: {booking.full_name}
            Contact: {booking.contact_info}
            
            Message:
            {booking.message}
            
            Please log in to the admin panel to respond to this request.
            """
            
            # Get admin emails (users with is_staff=True)
            from django.contrib.auth import get_user_model
            User = get_user_model()
            admin_emails = User.objects.filter(is_staff=True).values_list('email', flat=True)
            
            if admin_emails:
                send_mail(
                    subject=subject,
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=list(admin_emails),
                    fail_silently=True
                )
        except Exception as e:
            # Log the error but don't fail the booking
            print(f"Failed to send admin notification email: {e}")
        
        return Response({
            'success': True,
            'message': 'Your booking request has been submitted successfully. An admin will contact you soon.',
            'booking_id': booking.id
        }, status=status.HTTP_201_CREATED)
    
    return Response({
        'success': False,
        'errors': serializer.errors
    }, status=status.HTTP_400_BAD_REQUEST)


class UserBookingsListView(generics.ListAPIView):
    """List active bookings for authenticated user (excludes completed)"""
    serializer_class = ServiceBookingSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        # Include bookings for this user and also legacy bookings by email
        from django.db.models import Q
        queryset_filter = Q(user=self.request.user)
        
        # Also include bookings where user is None but email matches
        if self.request.user.email:
            queryset_filter |= Q(user__isnull=True, email=self.request.user.email)
        
        # Exclude completed bookings from active list
        return ServiceBooking.objects.filter(queryset_filter).exclude(status='completed').distinct().order_by('-created_at')


class UserBookingDetailView(generics.RetrieveAPIView):
    """Get details of a specific booking for authenticated user"""
    serializer_class = ServiceBookingSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        # Include bookings for this user and also legacy bookings by email
        from django.db.models import Q
        queryset_filter = Q(user=self.request.user)
        
        # Also include bookings where user is None but email matches
        if self.request.user.email:
            queryset_filter |= Q(user__isnull=True, email=self.request.user.email)
        
        return ServiceBooking.objects.filter(queryset_filter).distinct()


class UserBookingHistoryView(generics.ListAPIView):
    """List all bookings for authenticated user (including completed)"""
    serializer_class = ServiceBookingSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        # Return all bookings including completed ones
        queryset = ServiceBooking.objects.filter(user=self.request.user)
        
        # Also include bookings where user is None but email matches (for legacy bookings)
        if self.request.user.email:
            email_bookings = ServiceBooking.objects.filter(
                user__isnull=True,
                email=self.request.user.email
            )
            # Combine both querysets
            from django.db.models import Q
            queryset = ServiceBooking.objects.filter(
                Q(user=self.request.user) | 
                Q(user__isnull=True, email=self.request.user.email)
            ).distinct()
        
        return queryset.order_by('-created_at')


# Admin Views
class AdminBookingsListView(generics.ListAPIView):
    """List all bookings for admin users"""
    queryset = ServiceBooking.objects.all()
    serializer_class = AdminServiceBookingSerializer
    permission_classes = [IsAdminUser]


class AdminBookingDetailView(generics.RetrieveUpdateAPIView):
    """Admin can view and update booking details"""
    queryset = ServiceBooking.objects.all()
    serializer_class = AdminServiceBookingSerializer
    permission_classes = [IsAdminUser]
    
    def perform_update(self, serializer):
        # If admin is responding, set responder and timestamp
        if 'admin_response' in serializer.validated_data:
            serializer.save(
                admin_responder=self.request.user,
                responded_at=timezone.now()
            )
        else:
            serializer.save()


@api_view(['POST'])
@permission_classes([IsAdminUser])
def admin_respond_to_booking(request, booking_id):
    """
    Admin endpoint to respond to a booking request
    """
    try:
        booking = ServiceBooking.objects.get(id=booking_id)
    except ServiceBooking.DoesNotExist:
        return Response({
            'success': False,
            'message': 'Booking not found.'
        }, status=status.HTTP_404_NOT_FOUND)
    
    admin_response = request.data.get('admin_response', '').strip()
    new_status = request.data.get('status', booking.status)
    
    if not admin_response:
        return Response({
            'success': False,
            'message': 'Admin response is required.'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Update booking
    booking.admin_response = admin_response
    booking.status = new_status
    booking.admin_responder = request.user
    booking.responded_at = timezone.now()
    booking.save()
    
    # Send response email to customer
    try:
        if booking.email:
            subject = f"Response to your {booking.service_title} booking request"
            message = f"""
            Dear {booking.full_name},
            
            Thank you for your interest in our {booking.service_title} service.
            
            Admin Response:
            {admin_response}
            
            Status: {booking.get_status_display()}
            
            If you have any questions, please feel free to contact us.
            
            Best regards,
            Atlas Team
            """
            
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[booking.email],
                fail_silently=True
            )
    except Exception as e:
        # Log the error but don't fail the response
        print(f"Failed to send customer response email: {e}")
    
    return Response({
        'success': True,
        'message': 'Response sent successfully.',
        'booking': AdminServiceBookingSerializer(booking).data
    }, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def pay_for_service(request):
    """
    Pay for a service using wallet balance
    """
    serializer = ServicePaymentSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    
    service = serializer.validated_data['service']
    service_type = serializer.validated_data['service_type']
    
    # Get or create user wallet
    from transactions.models import UserWallet, WalletTransaction
    wallet, created = UserWallet.objects.get_or_create(user=request.user)
    
    # Check if user has sufficient balance
    if not wallet.has_sufficient_balance(service.price):
        return Response({
            'success': False,
            'message': f'Insufficient wallet balance. Required: ₦{service.price}, Available: ₦{wallet.available_balance}'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        with transaction.atomic():
            # Debit wallet
            transaction_type = f'{service_type}_service_payment'
            description = f'Payment for {service.title}'
            
            success = wallet.debit(
                amount=service.price,
                transaction_type=transaction_type,
                description=description
            )
            
            if not success:
                return Response({
                    'success': False,
                    'message': 'Payment failed. Please try again.'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Create service booking with paid status
            booking = ServiceBooking.objects.create(
                service_type=service_type,
                service_id=service.id,
                service_title=service.title,
                service_price=service.price,
                user=request.user,
                full_name=request.user.get_full_name() or request.user.email,
                email=request.user.email,
                message=f'Paid service booking for {service.title}',
                status='paid',
                is_paid=True,
                paid_at=timezone.now(),
                payment_reference=f'WALLET_{timezone.now().strftime("%Y%m%d%H%M%S")}_{request.user.id}'
            )
            
            # Send notification to admins
            try:
                service_type_display = dict(ServiceBooking.SERVICE_TYPES)[service_type]
                subject = f"New Paid {service_type_display} Service"
                message = f"""
                New paid service booking received:
                
                Service: {service.title} ({service_type_display})
                Customer: {request.user.get_full_name() or request.user.email}
                Email: {request.user.email}
                Amount Paid: ₦{service.price}
                Payment Reference: {booking.payment_reference}
                
                Please log in to the admin panel to process this service.
                """
                
                # Get admin emails
                from django.contrib.auth import get_user_model
                User = get_user_model()
                admin_emails = User.objects.filter(is_staff=True).values_list('email', flat=True)
                
                if admin_emails:
                    send_mail(
                        subject=subject,
                        message=message,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=list(admin_emails),
                        fail_silently=True
                    )
            except Exception as e:
                print(f"Failed to send admin notification email: {e}")
            
            return Response({
                'success': True,
                'message': f'Payment successful! ₦{service.price} has been deducted from your wallet.',
                'booking_id': booking.id,
                'payment_reference': booking.payment_reference,
                'remaining_balance': str(wallet.available_balance)
            }, status=status.HTTP_201_CREATED)
            
    except Exception as e:
        return Response({
            'success': False,
            'message': 'Payment processing failed. Please try again.'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([AllowAny])
def services_overview(request):
    """
    Get overview of all services (both IT and Media)
    """
    it_services = ITService.objects.filter(is_active=True)
    media_services = MediaService.objects.filter(is_active=True)
    
    return Response({
        'it_services': ITServiceSerializer(it_services, many=True).data,
        'media_services': MediaServiceSerializer(media_services, many=True).data,
        'total_services': it_services.count() + media_services.count()
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def check_wallet_balance(request):
    """
    Check user's wallet balance for service payment
    """
    from transactions.models import UserWallet
    
    try:
        wallet = UserWallet.objects.get(user=request.user)
        return Response({
            'success': True,
            'balance': str(wallet.available_balance),
            'formatted_balance': f'₦{wallet.available_balance:,.2f}'
        })
    except UserWallet.DoesNotExist:
        return Response({
            'success': True,
            'balance': '0.00',
            'formatted_balance': '₦0.00',
            'message': 'Wallet not found. Please deposit funds to create your wallet.'
        })


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_dashboard_stats(request):
    """
    Get dashboard statistics for admin
    """
    total_bookings = ServiceBooking.objects.count()
    pending_bookings = ServiceBooking.objects.filter(status='pending').count()
    paid_bookings = ServiceBooking.objects.filter(status='paid').count()
    in_progress_bookings = ServiceBooking.objects.filter(status='in_progress').count()
    completed_bookings = ServiceBooking.objects.filter(status='completed').count()
    
    # Revenue statistics
    from django.db.models import Sum
    total_revenue = ServiceBooking.objects.filter(is_paid=True).aggregate(
        total=Sum('service_price')
    )['total'] or 0
    
    recent_bookings = ServiceBooking.objects.order_by('-created_at')[:5]
    
    return Response({
        'total_bookings': total_bookings,
        'pending_bookings': pending_bookings,
        'paid_bookings': paid_bookings,
        'in_progress_bookings': in_progress_bookings,
        'completed_bookings': completed_bookings,
        'total_revenue': str(total_revenue),
        'formatted_revenue': f'₦{total_revenue:,.2f}',
        'recent_bookings': AdminServiceBookingSerializer(recent_bookings, many=True).data
    })
