from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    InitialRegistrationView,
    CompleteRegistrationView,
    VerifyOTPView,
    ResendOTPView,
    LoginView,
    LogoutView,
    ChangePasswordView,
    ForgotPasswordView,
    VerifyForgotPasswordOTPView,
    ResetPasswordView,
    UserListView,
    UserDetailView,
    UserUpdateView,
    UserDeleteView,
    UserByAtlasIDView,
    PublicUserSearchView,
    CleanupPreRegistrationsView,
    PreRegistrationDeleteView,
    AgentApplicationSubmitView,
    AgentApplicationListView,
    AgentApplicationDetailView,
    AgentApplicationResponseView,
    AgentListView,
    AgentDetailView,
    AdminAgentApplicationSubmitView,
    AdminUserDetailView,
    PendingAgentUsersView,
    PrivacySettingView,
    # Business verification views
    BusinessVerificationSubmitView,
    BusinessVerificationListView,
    BusinessVerificationDetailView,
    BusinessVerificationResponseView,
    UserBusinessVerificationDetailView,
    PendingBusinessVerificationUsersView,
    AgentReferralStatsView,
    ReferralEarningsListView,
    ReferralInfoView,
    ReferredUsersListView,
    AgentUserRegistrationView,
    UserLoginView,
    AdminReferralEarningsView,
    AdminReferralEarningUpdateView,
    AdminAgentReferralStatsView,
    AdminReferralLinkManagementView,
    AdminReferralSystemStatsView,
    AdminAgentUserRegistrationView,
    AdminBulkAgentUserRegistrationView,
    SuperAgentManagementView,
    ReferralCodeValidationView,
    MultiLevelEarningsView,
    NewsletterSubscribeView,
    NewsletterUnsubscribeView,
)

urlpatterns = [
    # Authentication endpoints
    path('register/initial/', InitialRegistrationView.as_view(), name='register-initial'),
    path('register/complete/', CompleteRegistrationView.as_view(), name='register-complete'),
    path('register/verify-otp/', VerifyOTPView.as_view(), name='verify-otp'),
    path('register/resend-otp/', ResendOTPView.as_view(), name='resend-otp'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # User password management
    path('change-password/', ChangePasswordView.as_view(), name='password-change'),
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('verify-forgot-password-otp/', VerifyForgotPasswordOTPView.as_view(), name='verify-forgot-password-otp'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset-password'),
    
    # User profile management
    path('profile/', UserDetailView.as_view(), name='user-profile'),
    path('privacy/', PrivacySettingView.as_view(), name='user-privacy'),
    
    # Public user search by Atlas ID
    path('users/search/', PublicUserSearchView.as_view(), name='public-user-search'),
    
    # Admin user management
    path('users/', UserListView.as_view(), name='user-list'),
    path('users/<int:pk>/', AdminUserDetailView.as_view(), name='user-detail'),
    path('users/<int:pk>/update/', UserUpdateView.as_view(), name='user-update'),
    path('users/<int:pk>/delete/', UserDeleteView.as_view(), name='user-delete'),
    path('users/atlas-id/<str:atlas_id>/', UserByAtlasIDView.as_view(), name='user-by-atlas-id'),
    
    # Pre-registration management
    path('pre-registrations/cleanup/', CleanupPreRegistrationsView.as_view(), name='cleanup-pre-registrations'),
    path('pre-registrations/delete/', PreRegistrationDeleteView.as_view(), name='pre-registration-delete'),
    
    # Agent application endpoints
    path('agents/apply/', AgentApplicationSubmitView.as_view(), name='agent-apply'),
    path('agents/applications/', AgentApplicationListView.as_view(), name='agent-applications-list'),
    path('agents/applications/<int:pk>/', AgentApplicationDetailView.as_view(), name='agent-application-detail'),
    path('agents/applications/<int:pk>/respond/', AgentApplicationResponseView.as_view(), name='agent-application-respond'),
    path('agents/list/', AgentListView.as_view(), name='agent-list'),
    path('agents/<int:id>/', AgentDetailView.as_view(), name='agent-detail'),
    
    # Admin/Agent creating applications for users
    path('agents/admin-apply/', AdminAgentApplicationSubmitView.as_view(), name='admin-agent-apply'),
    
    # List users with pending agent applications
    path('admin/pending-agent-users/', PendingAgentUsersView.as_view(), name='pending-agent-users'),
    
    # Business verification endpoints
    path('business-verification/apply/', BusinessVerificationSubmitView.as_view(), name='business-verification-apply'),
    path('business-verification/status/', UserBusinessVerificationDetailView.as_view(), name='business-verification-status'),
    path('business-verification/applications/', BusinessVerificationListView.as_view(), name='business-verification-list'),
    path('business-verification/applications/<int:pk>/', BusinessVerificationDetailView.as_view(), name='business-verification-detail'),
    path('business-verification/applications/<int:pk>/respond/', BusinessVerificationResponseView.as_view(), name='business-verification-respond'),
    
    # List users with pending business verifications
    path('admin/pending-business-verification-users/', PendingBusinessVerificationUsersView.as_view(), name='pending-business-verification-users'),
    
    # Agent referral and earnings endpoints
    path('agents/referral-stats/', AgentReferralStatsView.as_view(), name='agent-referral-stats'),
    path('agents/referral-earnings/', ReferralEarningsListView.as_view(), name='agent-referral-earnings'),
    path('agents/referral-info/', ReferralInfoView.as_view(), name='agent-referral-info'),
    path('agents/referred-users/', ReferredUsersListView.as_view(), name='agent-referred-users'),
    
    # New endpoints for user registration and login
    path('agents/register-user/', AgentUserRegistrationView.as_view(), name='agent-register-user'),
    path('login/', UserLoginView.as_view(), name='user-login'),
    
    # Admin referral management endpoints
    path('admin/referral-earnings/', AdminReferralEarningsView.as_view(), name='admin-referral-earnings'),
    path('admin/referral-earnings/<int:pk>/', AdminReferralEarningUpdateView.as_view(), name='admin-referral-earning-update'),
    path('admin/agent-referrals/', AdminAgentReferralStatsView.as_view(), name='admin-agent-referrals'),
    path('admin/referral-link/<int:agent_id>/', AdminReferralLinkManagementView.as_view(), name='admin-referral-link-manage'),
    path('admin/referral-stats/', AdminReferralSystemStatsView.as_view(), name='admin-referral-stats'),
    
    # Admin agent-user registration endpoints
    path('admin/agent-user-registration/', AdminAgentUserRegistrationView.as_view(), name='admin-agent-user-registration'),
    path('admin/agent-user-registration/bulk/', AdminBulkAgentUserRegistrationView.as_view(), name='admin-agent-user-registration-bulk'),
    
    # Multi-level agent referral endpoints
    path('agents/super-agent-management/', SuperAgentManagementView.as_view(), name='super-agent-management'),
    path('agents/validate-referral-code/', ReferralCodeValidationView.as_view(), name='validate-referral-code'),
    path('agents/multi-level-earnings/', MultiLevelEarningsView.as_view(), name='multi-level-earnings'),
    
    # Newsletter subscription endpoints
    path('subscribe/', NewsletterSubscribeView.as_view(), name='newsletter-subscribe'),
    path('unsubscribe/', NewsletterUnsubscribeView.as_view(), name='newsletter-unsubscribe'),
] 