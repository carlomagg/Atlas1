from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    InitialRegistrationView,
    CompleteRegistrationView,
    LoginView,
    VerifyOTPView,
    ResendOTPView,
    ForgotPasswordView,
    ResetPasswordView,
    UserListCreateView,
    UserDetailView,
    UserByAtlasIDView,
    CleanupPreRegistrationsView,
)

urlpatterns = [
    path('register/initial/', InitialRegistrationView.as_view(), name='register-initial'),
    path('register/complete/', CompleteRegistrationView.as_view(), name='register-complete'),
    path('register/verify-otp/', VerifyOTPView.as_view(), name='verify-otp'),
    path('register/resend-otp/', ResendOTPView.as_view(), name='resend-otp'),
    path('login/', LoginView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset-password'),
    
    # User management endpoints
    path('users/', UserListCreateView.as_view(), name='user-list'),
    path('users/<int:pk>/', UserDetailView.as_view(), name='user-detail'),
    path('users/atlas/<str:atlas_id>/', UserByAtlasIDView.as_view(), name='user-by-atlas-id'),
    
    # Utility endpoint - temporary
    path('cleanup-pre-registrations/', CleanupPreRegistrationsView.as_view(), name='cleanup-pre-registrations'),
] 