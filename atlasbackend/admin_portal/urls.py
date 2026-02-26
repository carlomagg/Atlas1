from django.urls import path, include
from rest_framework.routers import DefaultRouter
from django.views.generic import TemplateView
from .views import (
    PermissionViewSet, 
    RoleViewSet, 
    UserRoleViewSet,
    AdminUserCreateView,
    AdminUserListView,
    UserToAdminView,
    UserCreateByAdminView,
    AdminDeleteUserView,
    AdminRegistrationView,
    UserPermissionsView,
    # New non-admin views
    ReportListView,
    GenerateReportView,
    DashboardView,
    LimitedUserManagementView,
    # Agent dashboard views
    AgentDashboardView,
    AgentApplicationDashboardView,
    # Business verification dashboard views
    BusinessVerificationDashboardView,
    BusinessVerificationApplicationsDashboardView,
    # Charts and graphs for admin
    AdminChartDataView,
    ProductRequestNotificationCountView,
    # Contact Admin views
    ContactAdminCreateView,
    ContactAdminListView,
    ContactAdminDetailView,
    ContactAdminStatsView,
    # Quick Guide views
    QuickGuideViewSet,
    QuickGuidePublicListView,
    QuickGuidePublicDetailView,
    QuickGuideTypesView,
    quick_guides_public_list,
    # Admin subscription and booster management
    AdminSubscriptionManagementView,
    AdminDailyBoosterManagementView,
    BulkCategoryUploadView,
    BulkCategoryTemplateView
)

# DRF router for viewsets
router = DefaultRouter()
router.register(r'permissions', PermissionViewSet)
router.register(r'roles', RoleViewSet)
router.register(r'user-roles', UserRoleViewSet)
router.register(r'quick-guides', QuickGuideViewSet)

urlpatterns = [
    # Include the router-generated URLs
    path('', include(router.urls)),
    
    # Admin user management endpoints
    path('admins/', AdminUserListView.as_view(), name='admin-list'),
    path('create-admin/', AdminUserCreateView.as_view(), name='create-admin'),
    path('register-admin/', AdminRegistrationView.as_view(), name='register-admin'),
    path('promote-to-admin/', UserToAdminView.as_view(), name='promote-to-admin'),
    path('create-user/', UserCreateByAdminView.as_view(), name='create-user'),
    path('delete-user/<int:pk>/', AdminDeleteUserView.as_view(), name='delete-user'),
    
    # User permissions endpoints
    path('user-permissions/<str:pk>/', UserPermissionsView.as_view(), name='user-permissions-legacy'),
    path('users/<int:user_id>/permissions/', UserPermissionsView.as_view(), name='user-permissions'),
    path('my-permissions/', UserPermissionsView.as_view(), name='my-permissions'),
    
    # Non-admin role endpoints
    path('reports/', ReportListView.as_view(), name='reports-list'),
    path('reports/generate/', GenerateReportView.as_view(), name='generate-report'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('limited-user-management/', LimitedUserManagementView.as_view(), name='limited-user-management'),
    
    # Agent dashboard endpoints
    path('agents/dashboard/', AgentDashboardView.as_view(), name='agent-dashboard'),
    path('agents/dashboard/<int:user_id>/', AgentDashboardView.as_view(), name='agent-dashboard-detail'),
    path('agents/applications/dashboard/', AgentApplicationDashboardView.as_view(), name='agent-applications-dashboard'),
    
    # Business verification dashboard endpoints
    path('business-verification/dashboard/', BusinessVerificationDashboardView.as_view(), name='business-verification-dashboard'),
    path('business-verification/dashboard/<int:user_id>/', BusinessVerificationDashboardView.as_view(), name='business-verification-dashboard-detail'),
    path('business-verification/applications/dashboard/', BusinessVerificationApplicationsDashboardView.as_view(), name='business-verification-applications-dashboard'),
    
    # Chart data endpoints
    path('charts/', AdminChartDataView.as_view(), name='admin-charts'),
    # Product request notification counts
    path('product-requests/notification-counts/', ProductRequestNotificationCountView.as_view(), name='product-request-notification-counts'),
    
    # Contact Admin endpoints
    path('contact/', ContactAdminCreateView.as_view(), name='contact-admin-create'),
    path('contact/submissions/', ContactAdminListView.as_view(), name='contact-admin-list'),
    path('contact/submissions/<int:pk>/', ContactAdminDetailView.as_view(), name='contact-admin-detail'),
    path('contact/stats/', ContactAdminStatsView.as_view(), name='contact-admin-stats'),
    
    # Quick Guide public endpoints (accessible to all users)
    path('quick-guides/public/', QuickGuidePublicListView.as_view(), name='quick-guides-public-list'),
    path('quick-guides/public/<int:pk>/', QuickGuidePublicDetailView.as_view(), name='quick-guides-public-detail'),
    path('quick-guides/types/', QuickGuideTypesView.as_view(), name='quick-guides-types'),
    
    # Alternative function-based endpoint for testing
    path('quick-guides/public-alt/', quick_guides_public_list, name='quick-guides-public-alt'),
    
    # Admin subscription and booster management endpoints
    path('subscriptions/manage/', AdminSubscriptionManagementView.as_view(), name='admin-subscription-management'),
    path('boosters/manage/', AdminDailyBoosterManagementView.as_view(), name='admin-booster-management'),
    
    # Bulk category upload endpoints
    path('categories/bulk-upload/', BulkCategoryUploadView.as_view(), name='bulk-category-upload'),
    path('categories/bulk-upload/template/', BulkCategoryTemplateView.as_view(), name='bulk-category-template'),
] 