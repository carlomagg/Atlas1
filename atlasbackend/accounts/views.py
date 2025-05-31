from django.shortcuts import render
from rest_framework import status, generics, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
import random
import string
from .permissions import IsUserOrReadOnly
from .serializers import (
    InitialRegistrationSerializer,
    CompleteRegistrationSerializer,
    LoginSerializer,
    OTPVerificationSerializer,
    ResendOTPSerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
    UserSerializer,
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
    ForgotPasswordOTPVerificationSerializer
)
from .models import PreRegistration, AgentApplication, BusinessVerification
from django.db import models
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
from rest_framework_simplejwt.exceptions import TokenError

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
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated, IsUserOrReadOnly]
    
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
        from django.core.mail import mail_admins
        
        # Get admin email addresses from settings or use default
        admin_emails = getattr(settings, 'ADMIN_EMAILS', [])
        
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
        
        # Send email to admins
        try:
            mail_admins(subject, message, fail_silently=True)
        except Exception as e:
            # Log the error, but don't block the application submission
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to send admin notification for agent application: {e}")

class AdminAgentApplicationSubmitView(generics.CreateAPIView):
    """
    API endpoint for admins to submit an agent application on behalf of a user.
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
        
        # If submitted by admin, automatically approve the application
        if self.request.user.is_admin:
            from django.utils import timezone
            
            # Update application status
            application.status = 'APPROVED'
            application.processed_at = timezone.now()
            application.processed_by = self.request.user
            application.save()
            
            # Update user agent status
            user = application.user
            user.is_agent = True
            user.is_agent_active = True
            user.agent_approved_at = timezone.now()
            user.agent_approved_by = self.request.user
            if application.created_by and application.created_by.is_agent and application.created_by != user:
                user.agent_referred_by = application.created_by
            user.save()
            
            # Send notification to the user
            self.send_user_notification(application)
    
    def send_user_notification(self, application):
        from django.conf import settings
        from django.core.mail import send_mail
        
        # Prepare email content
        subject = "Your Agent Application has been Approved"
        message = f"""
        Congratulations {application.first_name} {application.last_name}!
        
        Your application to become an Atlas agent has been approved.
        You can now log in to your account and start using agent features.
        
        Thank you for joining our agent network.
        
        Regards,
        The Atlas Team
        """
        
        # Send email to the user
        try:
            from_email = settings.DEFAULT_FROM_EMAIL
            send_mail(subject, message, from_email, [application.email], fail_silently=True)
        except Exception as e:
            # Log the error
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to send user notification for agent application: {e}")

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
