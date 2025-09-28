import phonenumbers
from django.shortcuts import render
from rest_framework import status, generics, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.parsers import JSONParser, FormParser, MultiPartParser
from rest_framework.exceptions import PermissionDenied, ValidationError
from atlasbackend.exceptions import AgentPermissionRequired
from rest_framework_simplejwt.tokens import RefreshToken
import json
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
import random
import string
from .permissions import IsUserOrReadOnly
from django.db import transaction
from transactions.models import UserWallet, WalletTransaction, PaystackTransaction
from transactions.paystack_utils import PaystackAPI
import uuid
from decimal import Decimal
from .serializers import (
    InitialRegistrationSerializer,
    CompleteRegistrationSerializer,
    LoginSerializer,
    OTPVerificationSerializer,
    ResendOTPSerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
    UserSerializer,
    UpdateUserSerializer,
    ChangePasswordSerializer,
    PreRegistrationSerializer,
    AgentApplicationSerializer,
    AdminAgentApplicationSerializer,
    AgentApplicationResponseSerializer,
    AgentApplicationListSerializer,
    AdminUserSerializer,
    DetailedAgentSerializer,
    BusinessVerificationSerializer,
    BusinessVerificationDetailSerializer,
    BusinessVerificationListSerializer,
    BusinessVerificationResponseSerializer,
    PublicUserSerializer,
    ForgotPasswordOTPVerificationSerializer,
    ReferralEarningSerializer,
    AgentReferralStatsSerializer,
    AgentUserRegistrationSerializer
)
from .models import PreRegistration, AgentApplication, BusinessVerification, ReferralEarning, ReferralSettings
from django.db import models
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
from rest_framework_simplejwt.exceptions import TokenError
from .utils import generate_unique_atlas_id, generate_referral_code, create_subscription_referral_earning

User = get_user_model()

def generate_otp():
    return ''.join(random.choices(string.digits, k=4))

def send_otp_email(email, otp):
    try:
        subject = 'Email Verification OTP'
        message = f'Your OTP for email verification is: {otp}'
        from_email = settings.DEFAULT_FROM_EMAIL
        recipient_list = [email]
        send_mail(subject, message, from_email, recipient_list)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to send OTP email: {str(e)}")
        raise  # Re-raise the exception after logging

def send_reset_otp_email(email, otp):
    subject = 'Password Reset OTP'
    message = f'Your OTP for password reset is: {otp}'
    from_email = settings.DEFAULT_FROM_EMAIL
    recipient_list = [email]
    send_mail(subject, message, from_email, recipient_list)

class InitialRegistrationView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        try:
            serializer = InitialRegistrationSerializer(data=request.data)
            if serializer.is_valid():
                email = serializer.validated_data['email']
                
                # Check if email already registered as a full user
                if User.objects.filter(email=email).exists():
                    return Response({
                        'message': 'Email already registered'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Generate new OTP
                otp = generate_otp()
                
                try:
                    # Get existing pre-registration if it exists
                    pre_reg = PreRegistration.objects.get(email=email)
                    # Update with new OTP
                    pre_reg.otp = otp
                    pre_reg.otp_created_at = timezone.now()
                    pre_reg.is_verified = False
                    pre_reg.save()
                except PreRegistration.DoesNotExist:
                    # Create new pre-registration if it doesn't exist
                    pre_reg = PreRegistration.objects.create(
                        email=email,
                        otp=otp,
                        otp_created_at=timezone.now(),
                        is_verified=False
                    )
                
                try:
                    # Send OTP email
                    send_otp_email(email, otp)
                except Exception as e:
                    # If email sending fails, delete the pre-registration record
                    pre_reg.delete()
                    return Response({
                        'message': f'Failed to send OTP email: {str(e)}'
                    }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
                return Response({
                    'message': 'OTP sent successfully'
                }, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Registration error: {str(e)}")
            return Response({
                'message': f'Registration failed: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class VerifyOTPView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = OTPVerificationSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            otp = serializer.validated_data['otp']
            
            try:
                pre_reg = PreRegistration.objects.get(email=email)
                
                if pre_reg.is_verified:
                    return Response({
                        'message': 'Email already verified'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                if pre_reg.otp != otp:
                    return Response({
                        'message': 'Invalid OTP'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Check if OTP is expired (10 minutes validity)
                if timezone.now() > pre_reg.otp_created_at + timedelta(minutes=10):
                    return Response({
                        'message': 'OTP expired'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                pre_reg.is_verified = True
                pre_reg.save()
                
                return Response({
                    'message': 'Email verified successfully',
                    'email': email
                }, status=status.HTTP_200_OK)
                
            except PreRegistration.DoesNotExist:
                return Response({
                    'message': 'Email not found or not registered'
                }, status=status.HTTP_404_NOT_FOUND)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class CompleteRegistrationView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        try:
            pre_reg = PreRegistration.objects.get(email=request.data.get('email', ''))
            
            if not pre_reg.is_verified:
                return Response({
                    'message': 'Email not verified'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            serializer = CompleteRegistrationSerializer(
                data=request.data,
                context={'email': pre_reg.email}
            )
            
            if serializer.is_valid():
                user = serializer.save()
                pre_reg.delete()  # Clean up pre-registration record
                
                return Response({
                    'message': 'Registration completed successfully'
                }, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
        except PreRegistration.DoesNotExist:
            return Response({
                'message': 'Email not found or not verified'
            }, status=status.HTTP_404_NOT_FOUND)

class ResendOTPView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    
    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            
            try:
                # Get existing pre-registration if it exists
                pre_reg = PreRegistration.objects.get(email=email)
                
                # Check if email is already registered as a full user
                if User.objects.filter(email=email).exists():
                    return Response({
                        'message': 'Email already registered'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Generate new OTP
                otp = generate_otp()
                
                # Update existing pre-registration with new OTP
                pre_reg.otp = otp
                pre_reg.otp_created_at = timezone.now()
                pre_reg.is_verified = False
                pre_reg.save()
                
            except PreRegistration.DoesNotExist:
                # If no pre-registration exists, create a new one
                otp = generate_otp()
                pre_reg = PreRegistration.objects.create(
                    email=email,
                    otp=otp,
                    otp_created_at=timezone.now(),
                    is_verified=False
                )
            
            # Send new OTP email
            send_otp_email(email, otp)
            
            return Response({
                'message': 'New OTP sent successfully'
            }, status=status.HTTP_200_OK)
                
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class LoginView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            password = serializer.validated_data['password']
            
            try:
                user = User.objects.get(email=email)
                
                if not user.check_password(password):
                    return Response({
                        'message': 'Invalid credentials'
                    }, status=status.HTTP_401_UNAUTHORIZED)
                
                refresh = RefreshToken.for_user(user)
                
                # Use UserSerializer to get all user data including agent status
                user_data = UserSerializer(user).data
                
                return Response({
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                    'user': user_data,
                    'message': 'Login successful'
                }, status=status.HTTP_200_OK)
                
            except User.DoesNotExist:
                return Response({
                    'message': 'Invalid credentials'
                }, status=status.HTTP_401_UNAUTHORIZED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            
            # Check if email exists in the system
            if not User.objects.filter(email=email).exists():
                # For security reasons, don't disclose if email exists or not
                return Response({
                    'message': 'If your email is registered, you will receive a password reset OTP'
                }, status=status.HTTP_200_OK)
            
            # Generate and save OTP for password reset
            otp = generate_otp()
            
            # Clean up any existing pre-registration records first
            PreRegistration.objects.filter(email=email).delete()
            
            # Create a new pre-registration record
            pre_reg = PreRegistration.objects.create(
                email=email,
                otp=otp,
                otp_created_at=timezone.now(),
                is_verified=False  # Using is_verified to track if OTP has been used for reset
            )
            
            # Send OTP email for password reset
            send_reset_otp_email(email, otp)
            
            return Response({
                'message': 'If your email is registered, you will receive a password reset OTP'
            }, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class VerifyForgotPasswordOTPView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = ForgotPasswordOTPVerificationSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            otp = serializer.validated_data['otp']
            
            try:
                pre_reg = PreRegistration.objects.get(email=email)
                
                if pre_reg.is_verified:
                    return Response({
                        'message': 'OTP already used'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                if pre_reg.otp != otp:
                    return Response({
                        'message': 'Invalid OTP'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Check if OTP is expired (10 minutes validity)
                if timezone.now() > pre_reg.otp_created_at + timedelta(minutes=10):
                    return Response({
                        'message': 'OTP expired'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Mark OTP as verified
                pre_reg.is_verified = True
                pre_reg.save()
                
                return Response({
                    'message': 'OTP verified successfully'
                }, status=status.HTTP_200_OK)
                
            except PreRegistration.DoesNotExist:
                return Response({
                    'message': 'Invalid email or OTP'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        if serializer.is_valid():
            new_password = serializer.validated_data['new_password']
            
            try:
                # Find the most recent verified PreRegistration record
                pre_reg = PreRegistration.objects.filter(
                    is_verified=True
                ).order_by('-otp_created_at').first()
                
                if not pre_reg:
                    return Response({
                        'message': 'Please verify your OTP first'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                email = pre_reg.email
                
                # Find the user and reset password
                try:
                    user = User.objects.get(email=email)
                    user.set_password(new_password)
                    user.save()
                    
                    # Clean up the pre-registration record
                    pre_reg.delete()
                    
                    return Response({
                        'message': 'Password reset successful'
                    }, status=status.HTTP_200_OK)
                
                except User.DoesNotExist:
                    return Response({
                        'message': 'User not found'
                    }, status=status.HTTP_404_NOT_FOUND)
                    
            except PreRegistration.DoesNotExist:
                return Response({
                    'message': 'Please verify your OTP first'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ChangePasswordView(APIView):
    """
    API endpoint for changing password for authenticated users.
    Requires old password, new password, and confirm password.
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            # Validated old password is correct and new passwords match
            user = request.user
            user.set_password(serializer.validated_data['new_password'])
            user.save()
            
            return Response({
                'message': 'Password changed successfully'
            }, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class PrivacySettingView(APIView):
    """
    GET: Return the current user's privacy setting.
    PATCH/PUT: Update the current user's privacy setting.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .serializers import PrivacySettingSerializer
        serializer = PrivacySettingSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        from .serializers import PrivacySettingSerializer
        serializer = PrivacySettingSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            'message': 'Privacy setting updated successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)

    def put(self, request):
        return self.patch(request)

class UserListCreateView(generics.ListAPIView):
    """
    API endpoint for listing all users.
    Only accessible by admin users.
    """
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser]
    
    def get_queryset(self):
        """
        Optionally filter by query parameters:
        - business_type: Filter users by business type
        - is_active: Filter users by active status (true/false)
        - search: Search users by atlas_id, email, full_name, or company_name
        """
        queryset = User.objects.all().order_by('-date_joined')
        
        # Apply filters if provided in query params
        business_type = self.request.query_params.get('business_type', None)
        is_active = self.request.query_params.get('is_active', None)
        search_query = self.request.query_params.get('search', None)
        
        if business_type:
            queryset = queryset.filter(business_type=business_type)
            
        if is_active is not None:
            is_active_bool = is_active.lower() == 'true'
            queryset = queryset.filter(is_active=is_active_bool)
        
        # Search functionality
        if search_query:
            queryset = queryset.filter(
                models.Q(atlas_id__icontains=search_query) |
                models.Q(email__icontains=search_query) |
                models.Q(full_name__icontains=search_query) |
                models.Q(company_name__icontains=search_query)
            )
        
        return queryset

class UserByAtlasIDView(generics.RetrieveAPIView):
    """
    API endpoint for retrieving a user by their Atlas ID.
    Only accessible by admin users.
    """
    serializer_class = AdminUserSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    lookup_field = 'atlas_id'
    lookup_url_kwarg = 'atlas_id'
    
    def get_queryset(self):
        return User.objects.all()

class PublicUserSearchView(generics.ListAPIView):
    """
    API endpoint for public user search by Atlas ID, email, or phone number.
    Allows any authenticated user to search for other users.
    This provides limited user information appropriate for public view.
    """
    serializer_class = PublicUserSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['atlas_id', 'email', 'phone_number']
    
    def get_queryset(self):
        """
        Return active users only, filtered by search parameters.
        If an exact Atlas ID is provided, prioritize that exact match.
        Also allows searching by phone number or email.
        """
        queryset = User.objects.filter(is_active=True).order_by('-date_joined')
        
        # Check for exact matches on any of our key fields
        atlas_id = self.request.query_params.get('atlas_id', None)
        email = self.request.query_params.get('email', None)
        phone_number = self.request.query_params.get('phone_number', None)
        
        # If we have an exact Atlas ID, just do a direct filter - highest priority
        if atlas_id:
            return queryset.filter(atlas_id=atlas_id)
            
        # If we have an exact email, filter by that - second priority
        if email:
            return queryset.filter(email=email)
            
        # If we have an exact phone number, filter by that - third priority
        if phone_number:
            return queryset.filter(phone_number=phone_number)
            
        # Otherwise let the search filter do its work with partial matches
        return queryset

class UserDetailView(generics.RetrieveUpdateAPIView):
    """
    API endpoint for retrieving and updating a user's profile.

    Users can only view and edit their own profile.
    """
    serializer_class = UpdateUserSerializer
    permission_classes = [IsAuthenticated, IsUserOrReadOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        """
        Use a richer serializer on GET to return full profile info including
        company, verification statuses, and membership without extra calls.
        Keep UpdateUserSerializer for write operations.
        """
        if self.request.method in ["GET"]:
            return UserSerializer
        return super().get_serializer_class()

    def get_object(self):
        """
        Get the user object based on the user making the request.

        For non-admin users, they can only access their own profile.
        """
        user = self.request.user
        
        # Check permissions
        self.check_object_permissions(self.request, user)
        
        return user

class CleanupPreRegistrationsView(APIView):
    """
    API endpoint to clean up all PreRegistration records.
    This is a temporary utility endpoint.
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # Delete all pre-registration records
        count = PreRegistration.objects.all().count()
        PreRegistration.objects.all().delete()
        
        return Response({
            'message': f'Successfully deleted {count} pre-registration records'
        }, status=status.HTTP_200_OK)

class LogoutView(APIView):
    """
    API endpoint for logging out users.
    Blacklists the refresh token to prevent its future use.
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            if not refresh_token:
                return Response({"message": "Refresh token is required"}, status=status.HTTP_400_BAD_REQUEST)
                
            token = RefreshToken(refresh_token)
            # Add this token to blacklist
            token.blacklist()
            
            return Response({"message": "Logout successful"}, status=status.HTTP_200_OK)
        except TokenError:
            return Response({"message": "Invalid token"}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

# User management API views that mirror admin functionality
class UserListView(generics.ListAPIView):
    """
    API endpoint that allows all users to be viewed.
    """
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = AdminUserSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email', 'full_name', 'company_name', 'atlas_id']
    ordering_fields = ['email', 'date_joined', 'full_name', 'company_name']

class UserUpdateView(generics.UpdateAPIView):
    """
    API endpoint that allows users to be updated.
    """
    queryset = User.objects.all()
    serializer_class = AdminUserSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        return Response({
            "message": f"User {instance.email} updated successfully",
            "user": serializer.data
        })

class UserDeleteView(generics.DestroyAPIView):
    """
    API endpoint that allows users to be deleted.
    """
    queryset = User.objects.all()
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        
        # Prevent deleting superusers
        if instance.is_superuser:
            return Response(
                {"error": "Cannot delete superuser accounts"},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        self.perform_destroy(instance)
        return Response(
            {"message": f"User {instance.email} deleted successfully"},
            status=status.HTTP_200_OK
        )

# PreRegistration management API views that mirror admin functionality
class PreRegistrationListView(generics.ListAPIView):
    """
    API endpoint that allows all pre-registrations to be viewed.
    """
    queryset = PreRegistration.objects.all().order_by('-otp_created_at')
    serializer_class = PreRegistrationSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email']
    ordering_fields = ['email', 'otp_created_at', 'is_verified']

class PreRegistrationDetailView(generics.RetrieveAPIView):
    """
    API endpoint that allows a pre-registration to be viewed.
    """
    queryset = PreRegistration.objects.all()
    serializer_class = PreRegistrationSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]

class PreRegistrationUpdateView(generics.UpdateAPIView):
    """
    API endpoint that allows pre-registrations to be updated.
    """
    queryset = PreRegistration.objects.all()
    serializer_class = PreRegistrationSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        return Response({
            "message": f"Pre-registration {instance.email} updated successfully",
            "pre_registration": serializer.data
        })

class PreRegistrationDeleteView(APIView):
    """
    API endpoint that allows pre-registrations to be deleted by email.
    This endpoint does not require authentication to allow individuals to delete their own pre-registrations.
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        email = request.data.get('email')
        
        if not email:
            return Response(
                {"message": "Email is required"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
            
        try:
            pre_reg = PreRegistration.objects.get(email=email)
            pre_reg.delete()
            
            return Response(
                {"message": f"Pre-registration {email} deleted successfully"},
                status=status.HTTP_200_OK
            )
        except PreRegistration.DoesNotExist:
            return Response(
                {"message": "No pre-registration found with this email"},
                status=status.HTTP_404_NOT_FOUND
            )

# Agent Application Management Views

class AgentApplicationSubmitView(generics.CreateAPIView):
    """
    API endpoint for users to submit an agent application.
    
    Only authenticated users can apply to become agents.
    """
    serializer_class = AgentApplicationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context
        
    def perform_create(self, serializer):
        # Save the application
        application = serializer.save()
        
        # Send notification email to admins about the new application
        self.send_admin_notification(application)
        
    def send_admin_notification(self, application):
        from django.conf import settings
        from django.contrib.auth import get_user_model
        # Prepare email content
        subject = f"New Agent Application: {application.first_name} {application.last_name}"
        message = f"""
        A new agent application has been submitted and requires your review:
        
        Applicant: {application.first_name} {application.last_name}
        Email: {application.email}
        Submitted by: {application.created_by.email if application.created_by else 'Unknown'}
        Date: {application.submitted_at.strftime('%Y-%m-%d %H:%M:%S')}
        
        Please log in to the admin portal to review and process this application.
        """
        
        # Resolve recipients: all staff/superusers/custom-admins + optional ADMIN_EMAILS list
        try:
            User = get_user_model()
            queryset = User.objects.filter(
                models.Q(is_staff=True) | models.Q(is_superuser=True) | models.Q(is_admin=True)
            ).exclude(email__isnull=True).exclude(email="")
            recipients = list(queryset.values_list('email', flat=True).distinct())
            extra = getattr(settings, 'ADMIN_EMAILS', [])
            if isinstance(extra, (list, tuple)):
                recipients.extend([e for e in extra if e])
            # de-duplicate
            recipients = list(dict.fromkeys(recipients))
            if recipients:
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=True)
        except Exception as e:
            # Log the error, but don't block the application submission
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to send admin notification for agent application: {e}")

class AdminAgentApplicationSubmitView(generics.CreateAPIView):
    """
    API endpoint for admins and agents to submit an agent application on behalf of a user.
    Admins can:
    - Create new users and make them agents
    - Convert existing users to agents
    - Applications are auto-approved
    
    Agents can:
    - Create new users (not agents) and earn referral bonus
    - Applications need admin approval
    """
    serializer_class = AdminAgentApplicationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        """
        Check if the user is an admin or an active agent who can create applications.
        """
        permission_classes = [IsAuthenticated]
        user = self.request.user
        
        if not (user.is_admin or (user.is_agent and user.is_agent_active)):
            permission_classes = [IsAdminUser]
            
        return [permission() for permission in permission_classes]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context
    
    def perform_create(self, serializer):
        application = serializer.save()
        
        # Send notifications
        if self.request.user.is_admin:
            # If created by admin, notify the user
            self.send_approval_notification(application)
        else:
            # If created by agent, notify admins about new application
            self.send_admin_notification(application)
    
    def send_approval_notification(self, application):
        # Implementation of approval notification
        pass
    
    def send_admin_notification(self, application):
        # Implementation of admin notification
        pass

class AgentApplicationListView(generics.ListAPIView):
    """
    API endpoint for listing agent applications.
    
    Admins can see all applications.
    Agents can see applications they created.
    Regular users can see their own applications.
    """
    serializer_class = AgentApplicationListSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['first_name', 'last_name', 'email', 'status']
    ordering_fields = ['submitted_at', 'updated_at', 'processed_at', 'status']
    ordering = ['-submitted_at']
    
    def get_queryset(self):
        user = self.request.user
        
        # Admins can see all applications
        if user.is_admin:
            return AgentApplication.objects.all()
        
        # Active agents can see applications they created
        if user.is_agent and user.is_agent_active:
            return AgentApplication.objects.filter(
                models.Q(user=user) | models.Q(created_by=user)
            )
        
        # Regular users can only see their own applications
        return AgentApplication.objects.filter(user=user)

class AgentApplicationDetailView(generics.RetrieveAPIView):
    """
    API endpoint for retrieving the details of a specific agent application.
    """
    serializer_class = AgentApplicationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        
        # Admins can see all applications
        if user.is_admin:
            return AgentApplication.objects.all()
        
        # Active agents can see applications they created
        if user.is_agent and user.is_agent_active:
            return AgentApplication.objects.filter(
                models.Q(user=user) | models.Q(created_by=user)
            )
        
        # Regular users can only see their own applications
        return AgentApplication.objects.filter(user=user)

class AgentApplicationResponseView(generics.UpdateAPIView):
    """
    API endpoint for admins to respond to agent applications (approve/reject).
    """
    queryset = AgentApplication.objects.filter(status='PENDING')
    serializer_class = AgentApplicationResponseSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context
    
    def perform_update(self, serializer):
        application = serializer.save()
        
        # Send notification email to the applicant
        status = application.status
        if status in ['APPROVED', 'REJECTED']:
            self.send_status_notification(application, status)
    
    def send_status_notification(self, application, status):
        from django.conf import settings
        from django.core.mail import send_mail
        
        # Prepare email content
        if status == 'APPROVED':
            subject = "Your Agent Application has been Approved"
            message = f"""
            Congratulations {application.first_name} {application.last_name}!
            
            Your application to become an Atlas agent has been approved.
            You can now log in to your account and start using agent features.
            
            Thank you for joining our agent network.
            
            Regards,
            The Atlas Team
            """
        else:
            subject = "Your Agent Application Status Update"
            message = f"""
            Dear {application.first_name} {application.last_name},
            
            We regret to inform you that your application to become an Atlas agent has been declined.
            
            Reason: {application.rejection_reason}
            
            If you believe this is an error or would like to discuss this further,
            please contact our support team.
            
            Regards,
            The Atlas Team
            """
        
        # Send email to the applicant
        try:
            from_email = settings.DEFAULT_FROM_EMAIL
            send_mail(subject, message, from_email, [application.email], fail_silently=True)
        except Exception as e:
            # Log the error
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to send status notification for agent application: {e}")

class AgentListView(generics.ListAPIView):
    """
    API endpoint for listing agent users.
    """
    serializer_class = DetailedAgentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email', 'full_name', 'phone_number']
    ordering_fields = ['date_joined', 'agent_approved_at']
    ordering = ['-agent_approved_at']
    
    def get_queryset(self):
        # Return only active agents
        return User.objects.filter(is_agent=True, is_agent_active=True)

class AdminUserDetailView(generics.RetrieveAPIView):
    """
    API endpoint for retrieving detailed user information including agent application status.
    Only accessible by admin users.
    """
    serializer_class = AdminUserSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    lookup_field = 'id'
    
    def get_queryset(self):
        return User.objects.all()

class PendingAgentUsersView(generics.ListAPIView):
    """
    API endpoint for listing users with pending agent applications.
    Only accessible by admin users.
    """
    serializer_class = AdminUserSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email', 'full_name', 'company_name', 'atlas_id']
    ordering_fields = ['email', 'date_joined', 'full_name']
    
    def get_queryset(self):
        # Get users who have a pending agent application
        return User.objects.filter(
            agent_applications__status='PENDING'
        ).distinct()

class AgentDetailView(generics.RetrieveAPIView):
    """
    API endpoint for retrieving detailed information about a specific agent.
    """
    serializer_class = DetailedAgentSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'
    
    def get_queryset(self):
        # Only return active agents
        return User.objects.filter(is_agent=True, is_agent_active=True)

# Business Verification Views
class BusinessVerificationSubmitView(generics.CreateAPIView):
    """
    API endpoint for users to submit a business verification application.
    """
    serializer_class = BusinessVerificationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context
    
    def perform_create(self, serializer):
        # Save the verification
        verification = serializer.save()
        # Send notification email to admins about the new verification
        self.send_admin_notification(verification)

    def create(self, request, *args, **kwargs):
        # Provide a graceful, consistent error structure on failure
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            
            response_data = {
                'status': 'success',
                'message': 'Business verification application submitted successfully. You will be notified once it is processed.',
                'data': serializer.data
            }
            return Response(response_data, status=status.HTTP_201_CREATED, headers=headers)
        except Exception as exc:
            from rest_framework.exceptions import ValidationError as DRFValidationError
            if isinstance(exc, DRFValidationError):
                return Response({
                    'status': 'error',
                    'message': 'Please correct the highlighted fields.',
                    'errors': exc.detail
                }, status=status.HTTP_400_BAD_REQUEST)
            import logging
            logger = logging.getLogger(__name__)
            logger.exception('Unexpected error during business verification submission')
            return Response({
                'status': 'error',
                'message': 'An unexpected error occurred while submitting your business verification. Please try again.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def send_admin_notification(self, verification):
        from django.conf import settings
        from django.contrib.auth import get_user_model
        subject = f"New Business Verification: {verification.company_legal_name}"
        message = f"""
        A new business verification application has been submitted and requires your review:
        
        Company: {verification.company_legal_name}
        Industry: {verification.industry}
        Submitted by: {verification.user.email} ({verification.user.full_name})
        Date: {verification.submitted_at.strftime('%Y-%m-%d %H:%M:%S')}
        
        Please log in to the admin portal to review and process this verification.
        """
        try:
            User = get_user_model()
            queryset = User.objects.filter(
                models.Q(is_staff=True) | models.Q(is_superuser=True) | models.Q(is_admin=True)
            ).exclude(email__isnull=True).exclude(email="")
            recipients = list(queryset.values_list('email', flat=True).distinct())
            extra = getattr(settings, 'ADMIN_EMAILS', [])
            if isinstance(extra, (list, tuple)):
                recipients.extend([e for e in extra if e])
            recipients = list(dict.fromkeys(recipients))
            if recipients:
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=True)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to send admin notification for business verification: {e}")

class BusinessVerificationListView(generics.ListAPIView):
    """
    API endpoint for admins to list all business verification applications.
    """
    serializer_class = BusinessVerificationListSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['company_legal_name', 'user__email', 'user__full_name']
    ordering_fields = ['submitted_at', 'processed_at', 'status']
    
    def get_queryset(self):
        return BusinessVerification.objects.all().order_by('-submitted_at')

class BusinessVerificationDetailView(generics.RetrieveAPIView):
    """
    API endpoint for admins to view details of a specific business verification application.
    """
    serializer_class = BusinessVerificationDetailSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    queryset = BusinessVerification.objects.all()

class BusinessVerificationResponseView(generics.UpdateAPIView):
    """
    API endpoint for admins to approve or reject a business verification application.
    """
    serializer_class = BusinessVerificationResponseSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    queryset = BusinessVerification.objects.all()
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context
    
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        if getattr(instance, '_prefetched_objects_cache', None):
            instance._prefetched_objects_cache = {}

        # Add appropriate success message based on status
        if instance.status == 'APPROVED':
            message = 'Business verification application has been approved successfully.'
        else:
            message = 'Business verification application has been rejected.'
            
        response_data = {
            'status': 'success',
            'message': message,
            'data': serializer.data
        }
        return Response(response_data)

class UserBusinessVerificationDetailView(generics.RetrieveAPIView):
    """
    API endpoint for a user to view their own business verification status and details.
    """
    serializer_class = BusinessVerificationDetailSerializer
    permission_classes = [IsAuthenticated]
    
    def get_object(self):
        # Get the most recent business verification for the current user
        return BusinessVerification.objects.filter(user=self.request.user).order_by('-submitted_at').first()
    
    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance:
            return Response(
                {"detail": "No business verification application found."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

class PendingBusinessVerificationUsersView(generics.ListAPIView):
    """
    API endpoint for admins to list users who have pending business verification applications.
    """
    serializer_class = AdminUserSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email', 'full_name', 'company_name', 'atlas_id']
    ordering_fields = ['email', 'date_joined', 'full_name']
    
    def get_queryset(self):
        # Get users who have business verifications with status PENDING
        user_ids = BusinessVerification.objects.filter(status='PENDING').values_list('user_id', flat=True)
        return User.objects.filter(id__in=user_ids).distinct().order_by('-date_joined')

class AgentReferralStatsView(generics.RetrieveAPIView):
    """
    API endpoint for retrieving agent's referral statistics
    """
    serializer_class = AgentReferralStatsSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        if not self.request.user.is_agent:
            raise AgentPermissionRequired()
        return self.request.user

class ReferralEarningsListView(generics.ListAPIView):
    """
    API endpoint for listing agent's referral earnings
    """
    serializer_class = ReferralEarningSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ['created_at', 'amount', 'payment_status']
    ordering = ['-created_at']

    def get_queryset(self):
        if not self.request.user.is_agent:
            raise AgentPermissionRequired()
        return ReferralEarning.objects.filter(agent=self.request.user)

class ReferralInfoView(APIView):
    """
    API endpoint for getting referral code information (now free for all users)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Get referral code and earnings information"""
        try:
            settings_obj = ReferralSettings.get_solo()
            user = request.user
            
            # Determine user's earning percentage based on their type
            if hasattr(user, 'is_super_agent') and user.is_super_agent:
                earning_percentage = settings_obj.super_agent_percentage
                user_type = 'Super Agent'
            elif hasattr(user, 'super_agent') and user.super_agent:
                earning_percentage = settings_obj.sub_agent_percentage
                user_type = 'Sub Agent'
            else:
                earning_percentage = settings_obj.regular_referral_percentage
                user_type = 'Regular User'

            return Response({
                'referral_code': user.referral_code,
                'total_earnings': float(user.total_referral_earnings or 0),
                'referral_system_active': settings_obj.referral_system_active,
                'earning_percentage': float(earning_percentage),
                'minimum_subscription_amount': float(settings_obj.minimum_subscription_amount),
                'user_type': user_type,
                'earnings_info': {
                    'description': 'Earn when referred users purchase monthly subscriptions',
                    'percentage': f'{earning_percentage}%',
                    'minimum_amount': f'₦{settings_obj.minimum_subscription_amount}',
                    'user_type': user_type
                }
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f'Error in ReferralInfoView: {str(e)}')
            
            # Return basic info even if settings fail
            return Response({
                'referral_code': request.user.referral_code,
                'total_earnings': float(getattr(request.user, 'total_referral_earnings', 0) or 0),
                'referral_system_active': True,
                'earning_percentage': 8.0,  # Default fallback
                'minimum_subscription_amount': 1000.0,
                'user_type': 'Regular User',
                'earnings_info': {
                    'description': 'Earn when referred users purchase monthly subscriptions',
                    'percentage': '8.0%',
                    'minimum_amount': '₦1000',
                    'user_type': 'Regular User'
                },
                'error': 'Settings not configured yet - showing defaults'
            }, status=status.HTTP_200_OK)

class ReferredUsersListView(generics.ListAPIView):
    """
    API endpoint for listing users referred by an agent
    """
    serializer_class = UserSerializer  # Use your existing UserSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email', 'full_name']
    ordering_fields = ['date_joined']
    ordering = ['-date_joined']

    def get_queryset(self):
        if not self.request.user.is_agent:
            raise AgentPermissionRequired()
        return User.objects.filter(agent_referred_by=self.request.user)

class AgentUserRegistrationView(generics.CreateAPIView):
    """
    API endpoint for agents to register new users.
    This is a simplified version of user registration specifically for agents.
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    
    def get_permissions(self):
        # Return DRF permission instances; do NOT return exceptions here
        return [IsAuthenticated()]
    
    def generate_atlas_id(self):
        """Generate a unique Atlas ID"""
        import random
        import string
        
        while True:
            # Generate ID: ATL followed by 6 random characters (letters and numbers)
            chars = string.ascii_uppercase + string.digits
            random_part = ''.join(random.choices(chars, k=6))
            atlas_id = f"ATL{random_part}"
            
            # Check if this ID is already in use
            if not User.objects.filter(atlas_id=atlas_id).exists():
                return atlas_id
    
    def create(self, request, *args, **kwargs):
        # Ensure only active agents can use this endpoint
        if not (request.user.is_agent and request.user.is_agent_active):
            raise PermissionDenied("Only active agents can register new users")

        # Validate required fields
        required_fields = ['email', 'password', 'full_name', 'phone_number']
        for field in required_fields:
            if field not in request.data:
                return Response(
                    {field: f"{field} is required"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Early validation: if this registration is for an agent, ensure agent application fields are present
        intends_agent = (
            str(request.data.get('is_agent', '')).lower() in ['1', 'true', 'yes']
            or request.data.get('business_type') == 'AGENT'
            or isinstance(request.data.get('agent_application'), dict)
            or isinstance(request.data.get('agent_application'), str)
        )
        if intends_agent:
            app_payload = request.data.get('agent_application') or {}
            # If sent as JSON string (common with multipart forms), parse it
            if isinstance(app_payload, str):
                try:
                    app_payload = json.loads(app_payload)
                except Exception:
                    app_payload = {}
            missing = []
            for f in ['first_name', 'last_name', 'phone_number', 'address', 'bank_name', 'account_number', 'id_type', 'id_number']:
                if not app_payload.get(f):
                    missing.append(f)
            if missing:
                return Response({
                    "agent_application": {
                        "missing_fields": missing,
                        "message": "Agent application details are required for registering an agent user"
                    }
                }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                # Enforce per-agent uniqueness: an agent cannot register the same email twice
                existing_user = User.objects.filter(email=request.data['email']).first()
                if existing_user:
                    if existing_user.agent_referred_by_id == request.user.id:
                        return Response(
                            {"message": "You have already registered this user with this email"},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                    return Response(
                        {"message": "A user with this email already exists"},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Generate Atlas ID
                atlas_id = self.generate_atlas_id()
                
                # Create the user
                user_data = {
                    'email': request.data['email'],
                    'username': request.data['email'],  # Use email as username
                    'password': request.data['password'],
                    'full_name': request.data['full_name'],
                    'phone_number': request.data['phone_number'],
                    'atlas_id': atlas_id,  # Add Atlas ID
                    # Optional fields with defaults
                    'title': request.data.get('title', 'MR'),
                    'company_name': request.data.get('company_name', ''),
                    'country': request.data.get('country', 'NG'),
                    'business_type': request.data.get('business_type', 'RETAILER')
                }
                
                # Create user account
                user = User.objects.create_user(**user_data)
                
                # Set the referring agent
                user.agent_referred_by = request.user
                user.save()
                
                # No earnings created on signup - only on subscription purchase
                # Store referral relationship for future subscription earnings
                if request.user.referral_code:
                    user.referred_by_code = request.user.referral_code
                    user.save()
                
                # Determine if this is an agent signup
                intends_agent = (
                    str(request.data.get('is_agent', '')).lower() in ['1', 'true', 'yes']
                    or request.data.get('business_type') == 'AGENT'
                    or isinstance(request.data.get('agent_application'), dict)
                    or isinstance(request.data.get('agent_application'), str)
                )
                
                # If the new user is intended to be an agent, collect and submit agent application for admin approval
                if intends_agent:
                    app_payload = request.data.get('agent_application') or {}
                    # Parse JSON string payload if necessary
                    if isinstance(app_payload, str):
                        try:
                            app_payload = json.loads(app_payload)
                        except Exception:
                            app_payload = {}
                    # Minimal required fields for AgentApplication
                    missing = []
                    for f in ['first_name', 'last_name', 'phone_number', 'address', 'bank_name', 'account_number', 'id_type', 'id_number']:
                        if not app_payload.get(f):
                            missing.append(f)
                    if missing:
                        # Trigger rollback by raising an exception
                        raise ValidationError({
                            "agent_application": {
                                "missing_fields": missing,
                                "message": "Agent application details are required for registering an agent user"
                            }
                        })
                    # Create AgentApplication using serializer to support both file and URL uploads
                    from .serializers import AdminAgentApplicationSerializer
                    # Try to pick file uploads from request.FILES supporting nested keys
                    uploaded_id_doc = (
                        request.FILES.get('agent_application.id_document')
                        or request.FILES.get('id_document')
                        or None
                    )

                    app_data = {
                        'user_id': user.id,
                        'first_name': app_payload['first_name'],
                        'last_name': app_payload['last_name'],
                        'phone_number': app_payload['phone_number'],
                        'email': user.email,
                        'address': app_payload['address'],
                        'bank_name': app_payload['bank_name'],
                        'account_number': app_payload['account_number'],
                        'id_type': app_payload['id_type'],
                        'id_number': app_payload['id_number'],
                        # Optional inputs; serializer handles either
                        'id_document': uploaded_id_doc or app_payload.get('id_document'),
                        'id_document_url': app_payload.get('id_document_url'),
                    }
                    app_serializer = AdminAgentApplicationSerializer(data=app_data, context={'request': request})
                    app_serializer.is_valid(raise_exception=True)
                    app_serializer.save()
            

            # Send welcome email with login details
            try:
                subject = 'Welcome to Atlas — Your Account Details'
                message = (
                    f"Hello {user.full_name},\n\n"
                    f"Your account has been created by our agent {request.user.full_name or request.user.email}.\n\n"
                    f"Login details:\n"
                    f"Email: {user.email}\n"
                    f"Password: {request.data['password']}\n\n"
                    f"You can change your password after login.\n"
                )
                from_email = settings.DEFAULT_FROM_EMAIL
                send_mail(subject, message, from_email, [user.email], fail_silently=True)
            except Exception:
                # Don't block registration on email failure
                pass
            
            # Generate login credentials response
            response_data = {
                'message': 'User registered successfully',
                'user': {
                    'email': user.email,
                    'full_name': user.full_name,
                    'atlas_id': user.atlas_id,  # Include Atlas ID in response
                    'login_credentials': {
                        'email': user.email,
                        'password': request.data['password']  # Only shown once
                    }
                }
            }
            
            return Response(response_data, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

class UserLoginView(generics.GenericAPIView):
    """
    API endpoint for user login.
    Users can login using either their email or Atlas ID.
    Returns JWT tokens for authentication.
    """
    permission_classes = []
    
    def post(self, request):
        identifier = request.data.get('identifier')  # Can be email or Atlas ID
        password = request.data.get('password')
        
        if not identifier or not password:
            return Response(
                {'error': 'Both identifier (email or Atlas ID) and password are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Try to find user by email or Atlas ID
            user = User.objects.filter(
                models.Q(email=identifier) | 
                models.Q(atlas_id=identifier)
            ).first()
            
            if not user:
                return Response(
                    {'error': 'No account found with this email or Atlas ID'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            if not user.check_password(password):
                return Response(
                    {'error': 'Invalid password'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Generate tokens
            refresh = RefreshToken.for_user(user)
            
            return Response({
                'message': 'Login successful',
                'tokens': {
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                },
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'atlas_id': user.atlas_id,
                    'full_name': user.full_name,
                    'is_agent': user.is_agent,
                    'is_admin': user.is_admin
                }
            })
            
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

class AdminReferralEarningsView(generics.ListAPIView):
    """
    Admin endpoint for viewing and managing all referral earnings.
    """
    serializer_class = ReferralEarningSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['agent__email', 'referred_user__email', 'earning_type']
    ordering_fields = ['created_at', 'amount', 'payment_status']
    ordering = ['-created_at']

    def get_queryset(self):
        queryset = ReferralEarning.objects.all()
        
        # Filter by agent if provided
        agent_id = self.request.query_params.get('agent_id')
        if agent_id:
            queryset = queryset.filter(agent_id=agent_id)
            
        # Filter by status
        status = self.request.query_params.get('payment_status')
        if status:
            queryset = queryset.filter(payment_status=status)
            
        # Filter by date range
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            queryset = queryset.filter(created_at__range=[start_date, end_date])
            
        return queryset

class AdminReferralEarningUpdateView(generics.UpdateAPIView):
    """
    Admin endpoint for updating referral earning status (e.g., marking as paid).
    """
    queryset = ReferralEarning.objects.all()
    serializer_class = ReferralEarningSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def perform_update(self, serializer):
        if 'payment_status' in self.request.data:
            if self.request.data['payment_status'] == 'PAID':
                serializer.instance.paid_at = timezone.now()
        serializer.save()

class AdminAgentReferralStatsView(generics.ListAPIView):
    """
    Admin endpoint for viewing referral statistics of all agents.
    """
    serializer_class = AgentReferralStatsSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['email', 'full_name', 'atlas_id']
    ordering_fields = ['total_referral_earnings']
    
    def get_queryset(self):
        return User.objects.filter(is_agent=True)

class AdminReferralLinkManagementView(generics.GenericAPIView):
    """
    Admin endpoint for managing agent referral links.
    Can activate/deactivate links and modify expiration dates.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def post(self, request, agent_id):
        try:
            agent = User.objects.get(id=agent_id, is_agent=True)
        except User.DoesNotExist:
            return Response(
                {"error": "Agent not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        action = request.data.get('action')
        if action == 'activate':
            # Activate referral link
            agent.referral_link_active = True
            agent.referral_link_payment_status = 'PAID'
            
            # Set or extend expiration
            duration = request.data.get('duration', 30)  # Default 30 days
            if agent.referral_link_expires_at and agent.referral_link_expires_at > timezone.now():
                # Extend existing expiration
                agent.referral_link_expires_at += timedelta(days=duration)
            else:
                # Set new expiration
                agent.referral_link_expires_at = timezone.now() + timedelta(days=duration)
                
        elif action == 'deactivate':
            # Deactivate referral link
            agent.referral_link_active = False
            agent.referral_link_payment_status = 'EXPIRED'
            
        elif action == 'extend':
            # Extend expiration date
            duration = request.data.get('duration')
            if not duration:
                return Response(
                    {"error": "Duration is required for extension"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if not agent.referral_link_expires_at:
                agent.referral_link_expires_at = timezone.now()
            agent.referral_link_expires_at += timedelta(days=int(duration))
            
        else:
            return Response(
                {"error": "Invalid action. Use 'activate', 'deactivate', or 'extend'"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Generate referral code if doesn't exist
        if not agent.referral_code:
            agent.referral_code = generate_referral_code()
            
        agent.save()
        
        return Response({
            "message": f"Referral link {action}d successfully",
            "agent": {
                "id": agent.id,
                "email": agent.email,
                "referral_code": agent.referral_code,
                "referral_link_active": agent.referral_link_active,
                "referral_link_expires_at": agent.referral_link_expires_at,
                "referral_link_payment_status": agent.referral_link_payment_status
            }
        })

class AdminReferralSystemStatsView(generics.GenericAPIView):
    """
    Admin endpoint for viewing overall referral system statistics.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        # Get date range from query params or default to last 30 days
        end_date = timezone.now()
        start_date = self.request.query_params.get(
            'start_date', 
            (end_date - timedelta(days=30)).strftime('%Y-%m-%d')
        )
        end_date = self.request.query_params.get('end_date', end_date.strftime('%Y-%m-%d'))
        
        # Calculate statistics
        total_agents = User.objects.filter(is_agent=True).count()
        active_agents = User.objects.filter(
            is_agent=True,
            is_agent_active=True,
            referral_link_active=True,
            referral_link_expires_at__gt=timezone.now()
        ).count()
        
        earnings_data = ReferralEarning.objects.filter(
            created_at__range=[start_date, end_date]
        ).aggregate(
            total_earnings=models.Sum('amount'),
            total_count=models.Count('id'),
            pending_amount=models.Sum('amount', filter=models.Q(payment_status='PENDING')),
            paid_amount=models.Sum('amount', filter=models.Q(payment_status='PAID'))
        )
        
        # Get top performing agents
        top_agents = User.objects.filter(
            is_agent=True,
            referral_earnings__created_at__range=[start_date, end_date]
        ).annotate(
            total_earnings=models.Sum('referral_earnings__amount'),
            referral_count=models.Count('referred_agents')
        ).order_by('-total_earnings')[:5]
        
        return Response({
            "date_range": {
                "start_date": start_date,
                "end_date": end_date
            },
            "agent_stats": {
                "total_agents": total_agents,
                "active_agents": active_agents,
                "inactive_agents": total_agents - active_agents
            },
            "earnings_stats": {
                "total_earnings": earnings_data['total_earnings'] or 0,
                "total_referrals": earnings_data['total_count'] or 0,
                "pending_amount": earnings_data['pending_amount'] or 0,
                "paid_amount": earnings_data['paid_amount'] or 0
            },
            "top_performing_agents": [
                {
                    "id": agent.id,
                    "email": agent.email,
                    "full_name": agent.full_name,
                    "total_earnings": agent.total_earnings,
                    "referral_count": agent.referral_count
                } for agent in top_agents
            ]
        })

class AdminAgentUserRegistrationView(generics.CreateAPIView):
    """
    Admin endpoint for registering users through agents.
    Allows admins to create users and associate them with agents.
    """
    serializer_class = AgentUserRegistrationSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]

    def perform_create(self, serializer):
        agent_id = self.request.data.get('agent_id')
        try:
            agent = User.objects.get(id=agent_id, is_agent=True)
        except User.DoesNotExist:
            raise ValidationError({"agent_id": "Invalid agent ID or user is not an agent"})

        user = serializer.save()
        
        # Create referral earning record
        # Use admin-configured earning for direct registration
        direct_earning = ReferralSettings.get_solo().direct_registration_earning
        ReferralEarning.objects.create(
            agent=agent,
            referred_user=user,
            earning_type='DIRECT_REGISTRATION',
            amount=direct_earning,
            payment_status='PENDING'
        )
        
        return user

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == status.HTTP_201_CREATED:
            response.data['message'] = "User successfully registered through admin"
        return response

class AdminBulkAgentUserRegistrationView(generics.GenericAPIView):
    """
    Admin endpoint for bulk registering users through agents.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    serializer_class = AgentUserRegistrationSerializer

    def post(self, request):
        agent_id = request.data.get('agent_id')
        users_data = request.data.get('users', [])

        if not agent_id:
            return Response(
                {"error": "agent_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            agent = User.objects.get(id=agent_id, is_agent=True)
        except User.DoesNotExist:
            return Response(
                {"error": "Invalid agent ID or user is not an agent"},
                status=status.HTTP_404_NOT_FOUND
            )

        if not users_data or not isinstance(users_data, list):
            return Response(
                {"error": "users data must be a non-empty list"},
                status=status.HTTP_400_BAD_REQUEST
            )

        results = {
            "successful": [],
            "failed": []
        }

        for user_data in users_data:
            serializer = self.get_serializer(data=user_data)
            try:
                if serializer.is_valid(raise_exception=True):
                    user = serializer.save()
                    
                    # Create referral earning record
                    ReferralEarning.objects.create(
                        agent=agent,
                        referred_user=user,
                        earning_type='DIRECT_REGISTRATION',
                        amount=settings.DIRECT_REGISTRATION_EARNING,
                        payment_status='PENDING'
                    )
                    
                    results["successful"].append({
                        "email": user.email,
                        "atlas_id": user.atlas_id,
                        "message": "Successfully registered"
                    })
            except Exception as e:
                results["failed"].append({
                    "email": user_data.get('email'),
                    "error": str(e)
                })

        return Response({
            "message": f"Processed {len(users_data)} user registrations",
            "agent": {
                "id": agent.id,
                "email": agent.email
            },
            "results": results
        }, status=status.HTTP_200_OK)


class SuperAgentManagementView(APIView):
    """
    API endpoint for managing super agent and sub-agent relationships
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Get super agent information and sub-agents list"""
        user = request.user
        
        if not user.is_agent:
            raise AgentPermissionRequired()
        
        response_data = {
            'agent_info': {
                'is_super_agent': user.is_super_agent,
                'referral_code': user.referral_code,
                'referral_link_active': user.referral_link_active,
                'can_use_super_agent_code': user.can_use_super_agent_code,
            },
            'super_agent_info': None,
            'sub_agents': []
        }
        
        # If this agent belongs to a super agent
        if user.super_agent:
            response_data['super_agent_info'] = {
                'id': user.super_agent.id,
                'email': user.super_agent.email,
                'full_name': user.super_agent.full_name,
                'referral_code': user.super_agent.referral_code,
                'joined_at': user.super_agent_joined_at
            }
        
        # If this is a super agent, get sub-agents
        if user.is_super_agent:
            sub_agents = User.objects.filter(
                super_agent=user,
                is_agent=True
            ).values(
                'id', 'email', 'full_name', 'is_agent_active', 
                'super_agent_joined_at', 'total_referral_earnings'
            )
            
            response_data['sub_agents'] = list(sub_agents)
        
        return Response(response_data)
    
    def post(self, request):
        """Join a super agent or manage sub-agent relationships"""
        action = request.data.get('action')
        
        if action == 'join_super_agent':
            return self._join_super_agent(request)
        elif action == 'leave_super_agent':
            return self._leave_super_agent(request)
        elif action == 'remove_sub_agent':
            return self._remove_sub_agent(request)
        else:
            return Response(
                {"detail": "Invalid action. Use 'join_super_agent', 'leave_super_agent', or 'remove_sub_agent'"},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def _join_super_agent(self, request):
        """Allow an agent to join under a super agent"""
        from django.utils import timezone
        
        user = request.user
        super_agent_code = request.data.get('super_agent_code')
        
        if not super_agent_code:
            return Response(
                {"detail": "super_agent_code is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Find the super agent
        try:
            super_agent = User.objects.get(
                referral_code=super_agent_code,
                is_super_agent=True,
                referral_link_active=True
            )
        except User.DoesNotExist:
            return Response(
                {"detail": "Invalid or inactive super agent code"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Prevent joining yourself
        if super_agent == user:
            return Response(
                {"detail": "Cannot join yourself as super agent"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Prevent super agents from joining other super agents
        if user.is_super_agent:
            return Response(
                {"detail": "Super agents cannot join other super agents"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Update user to join super agent
        user.super_agent = super_agent
        user.super_agent_joined_at = timezone.now()
        user.can_use_super_agent_code = True
        user.save()
        
        return Response({
            "detail": f"Successfully joined super agent {super_agent.email}",
            "super_agent": {
                "email": super_agent.email,
                "referral_code": super_agent.referral_code
            }
        })
    
    def _leave_super_agent(self, request):
        """Allow a sub-agent to leave their super agent"""
        user = request.user
        
        if not user.super_agent:
            return Response(
                {"detail": "You are not under any super agent"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        super_agent_email = user.super_agent.email
        user.super_agent = None
        user.super_agent_joined_at = None
        user.can_use_super_agent_code = False
        user.save()
        
        return Response({
            "detail": f"Successfully left super agent {super_agent_email}"
        })
    
    def _remove_sub_agent(self, request):
        """Allow a super agent to remove a sub-agent"""
        user = request.user
        sub_agent_id = request.data.get('sub_agent_id')
        
        if not user.is_super_agent:
            return Response(
                {"detail": "Only super agents can remove sub-agents"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if not sub_agent_id:
            return Response(
                {"detail": "sub_agent_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            sub_agent = User.objects.get(
                id=sub_agent_id,
                super_agent=user
            )
        except User.DoesNotExist:
            return Response(
                {"detail": "Sub-agent not found or not under your management"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        sub_agent_email = sub_agent.email
        sub_agent.super_agent = None
        sub_agent.super_agent_joined_at = None
        sub_agent.can_use_super_agent_code = False
        sub_agent.save()
        
        return Response({
            "detail": f"Successfully removed sub-agent {sub_agent_email}"
        })


class ReferralCodeValidationView(APIView):
    """
    API endpoint for validating referral codes
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Validate a referral code"""
        referral_code = request.data.get('referral_code')
        
        if not referral_code:
            return Response(
                {"detail": "referral_code is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            super_agent = User.objects.get(
                referral_code=referral_code,
                is_super_agent=True,
                referral_link_active=True
            )
            
            return Response({
                "valid": True,
                "super_agent": {
                    "email": super_agent.email,
                    "full_name": super_agent.full_name,
                    "company_name": super_agent.company_name
                },
                "message": f"Valid referral code from {super_agent.full_name}"
            })
            
        except User.DoesNotExist:
            return Response({
                "valid": False,
                "message": "Invalid or inactive referral code"
            })


class MultiLevelEarningsView(generics.ListAPIView):
    """
    API endpoint for viewing multi-level referral earnings breakdown
    """
    serializer_class = ReferralEarningSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.OrderingFilter, filters.SearchFilter]
    ordering_fields = ['created_at', 'amount', 'earning_type']
    search_fields = ['earning_type', 'description']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        
        if not user.is_agent:
            raise AgentPermissionRequired()
        
        # Get all earnings where user is either the agent or the super agent
        queryset = ReferralEarning.objects.filter(
            models.Q(agent=user) | models.Q(super_agent=user)
        ).select_related('agent', 'referred_user', 'super_agent', 'actual_referrer')
        
        # Filter by earning type if specified
        earning_type = self.request.query_params.get('earning_type')
        if earning_type:
            queryset = queryset.filter(earning_type=earning_type)
        
        return queryset
    
    def list(self, request, *args, **kwargs):
        """Override to add summary statistics"""
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
        else:
            serializer = self.get_serializer(queryset, many=True)
            response = Response(serializer.data)
        
        # Add summary statistics
        summary = queryset.aggregate(
            total_earnings=models.Sum('amount'),
            super_agent_earnings=models.Sum('amount', filter=models.Q(super_agent=request.user)),
            sub_agent_earnings=models.Sum('amount', filter=models.Q(agent=request.user)),
            total_count=models.Count('id')
        )
        
        response.data['summary'] = {
            'total_earnings': summary['total_earnings'] or 0,
            'super_agent_earnings': summary['super_agent_earnings'] or 0,
            'sub_agent_earnings': summary['sub_agent_earnings'] or 0,
            'total_transactions': summary['total_count'] or 0
        }
        
        return response


class NewsletterSubscribeView(APIView):
    """
    API endpoint for newsletter subscription.
    Allows anyone to subscribe to the newsletter with just an email.
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        try:
            email = request.data.get('email')
            
            if not email:
                return Response({
                    'message': 'Email is required'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Validate email format
            from django.core.validators import validate_email
            from django.core.exceptions import ValidationError as DjangoValidationError
            
            try:
                validate_email(email)
            except DjangoValidationError:
                return Response({
                    'message': 'Please enter a valid email address'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Import the Subscriber model
            from .models import Subscriber
            
            # Use get_or_create to avoid duplicates
            subscriber, created = Subscriber.objects.get_or_create(
                email=email,
                defaults={'is_active': True}
            )
            
            if created:
                return Response({
                    'message': 'Successfully subscribed to newsletter!'
                }, status=status.HTTP_201_CREATED)
            else:
                # Check if the subscription was previously deactivated
                if not subscriber.is_active:
                    subscriber.is_active = True
                    subscriber.save()
                    return Response({
                        'message': 'Successfully resubscribed to newsletter!'
                    }, status=status.HTTP_200_OK)
                else:
                    return Response({
                        'message': 'Email is already subscribed to newsletter'
                    }, status=status.HTTP_200_OK)
                    
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Newsletter subscription error: {str(e)}")
            return Response({
                'message': 'An error occurred while processing your subscription'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class NewsletterUnsubscribeView(APIView):
    """
    API endpoint for newsletter unsubscription.
    Allows anyone to unsubscribe from the newsletter with just an email.
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        try:
            email = request.data.get('email')
            
            if not email:
                return Response({
                    'message': 'Email is required'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Validate email format
            from django.core.validators import validate_email
            from django.core.exceptions import ValidationError as DjangoValidationError
            
            try:
                validate_email(email)
            except DjangoValidationError:
                return Response({
                    'message': 'Please enter a valid email address'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Import the Subscriber model
            from .models import Subscriber
            
            try:
                # Find the subscriber
                subscriber = Subscriber.objects.get(email=email)
                
                if subscriber.is_active:
                    # Deactivate the subscription
                    subscriber.is_active = False
                    subscriber.save()
                    return Response({
                        'message': 'Successfully unsubscribed from newsletter!'
                    }, status=status.HTTP_200_OK)
                else:
                    return Response({
                        'message': 'Email is already unsubscribed from newsletter'
                    }, status=status.HTTP_200_OK)
                    
            except Subscriber.DoesNotExist:
                return Response({
                    'message': 'Email address not found in newsletter subscription list'
                }, status=status.HTTP_404_NOT_FOUND)
                    
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Newsletter unsubscription error: {str(e)}")
            return Response({
                'message': 'An error occurred while processing your unsubscription'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
