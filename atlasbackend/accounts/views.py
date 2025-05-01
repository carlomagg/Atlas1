from django.shortcuts import render
from rest_framework import status, generics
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
from .serializers import (
    InitialRegistrationSerializer,
    CompleteRegistrationSerializer,
    LoginSerializer,
    OTPVerificationSerializer,
    ResendOTPSerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
    UserSerializer
)
from .models import PreRegistration
from django.db import models

User = get_user_model()

def generate_otp():
    return ''.join(random.choices(string.digits, k=4))

def send_otp_email(email, otp):
    subject = 'Email Verification OTP'
    message = f'Your OTP for email verification is: {otp}'
    from_email = settings.DEFAULT_FROM_EMAIL
    recipient_list = [email]
    send_mail(subject, message, from_email, recipient_list)

def send_reset_otp_email(email, otp):
    subject = 'Password Reset OTP'
    message = f'Your OTP for password reset is: {otp}'
    from_email = settings.DEFAULT_FROM_EMAIL
    recipient_list = [email]
    send_mail(subject, message, from_email, recipient_list)

class InitialRegistrationView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = InitialRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            
            # Check if email already registered as a full user
            if User.objects.filter(email=email).exists():
                return Response({
                    'message': 'Email already registered'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Generate and save OTP
            otp = generate_otp()
            
            # Make sure to clean up any existing pre-registration records first
            # This ensures we don't get issues with duplicate pre-registrations
            PreRegistration.objects.filter(email=email).delete()
            
            pre_reg = PreRegistration.objects.create(
                email=email,
                otp=otp,
                otp_created_at=timezone.now(),
                is_verified=False
            )
            
            # Send OTP email
            send_otp_email(email, otp)
            
            return Response({
                'message': 'OTP sent successfully'
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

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
            
            # Check if email already registered as a full user
            if User.objects.filter(email=email).exists():
                return Response({
                    'message': 'Email already registered'
                }, status=status.HTTP_400_BAD_REQUEST)
                
            # Clean up existing pre-reg and create a new one
            PreRegistration.objects.filter(email=email).delete()
            
            # Generate new OTP and create pre-registration record
            otp = generate_otp()
            pre_reg = PreRegistration.objects.create(
                email=email,
                otp=otp,
                otp_created_at=timezone.now(),
                is_verified=False
            )
            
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
                
                return Response({
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                    'user': {
                        'id': user.id,
                        'email': user.email,
                        'atlas_id': user.atlas_id,
                        'full_name': user.full_name,
                        'company_name': user.company_name,
                        'business_type': user.business_type
                    }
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

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            otp = serializer.validated_data['otp']
            new_password = serializer.validated_data['new_password']
            
            try:
                # Verify the OTP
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
                
                # Find the user and reset password
                try:
                    user = User.objects.get(email=email)
                    user.set_password(new_password)
                    user.save()
                    
                    # Mark OTP as used
                    pre_reg.is_verified = True
                    pre_reg.save()
                    
                    return Response({
                        'message': 'Password reset successful'
                    }, status=status.HTTP_200_OK)
                
                except User.DoesNotExist:
                    return Response({
                        'message': 'User not found'
                    }, status=status.HTTP_404_NOT_FOUND)
                
            except PreRegistration.DoesNotExist:
                return Response({
                    'message': 'Invalid request'
                }, status=status.HTTP_400_BAD_REQUEST)
        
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

class UserDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    API endpoint for retrieving, updating and deleting a specific user.
    Only accessible by admin users.
    """
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser]
    
    def perform_destroy(self, instance):
        """
        Hard delete a user (completely remove from database)
        This allows email addresses to be reused for new registrations
        Also cleans up any existing PreRegistration records for this email
        """
        # First, remove any PreRegistration records with the same email
        PreRegistration.objects.filter(email=instance.email).delete()
        
        # Then delete the user
        instance.delete()  # Actually delete from database
        return Response(status=status.HTTP_204_NO_CONTENT)

class UserByAtlasIDView(generics.RetrieveAPIView):
    """
    API endpoint for retrieving a user by their Atlas ID.
    Only accessible by admin users.
    """
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser]
    lookup_field = 'atlas_id'
    lookup_url_kwarg = 'atlas_id'
    
    def get_queryset(self):
        return User.objects.all()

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
