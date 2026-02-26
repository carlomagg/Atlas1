from django.shortcuts import render
from rest_framework import viewsets, status, generics, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import action, authentication_classes, permission_classes, api_view
from django.contrib.auth import get_user_model
from django.db import transaction
from django.conf import settings
from django.core.mail import send_mail
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework import serializers
from django.utils import timezone
from django.db import models
import random
import uuid
import os
from datetime import datetime, timedelta
import cloudinary.uploader

from .models import Permission, Role, UserRole, ContactAdmin, QuickGuide, RichTextImage
from .serializers import (
    PermissionSerializer, PermissionListSerializer,
    RoleSerializer, RoleListSerializer, 
    UserRoleSerializer, AdminUserCreateSerializer, 
    UserToAdminSerializer, UserCreatedByAdminSerializer,
    UserPermissionsSerializer, ContactAdminSerializer,
    ContactAdminResponseSerializer, QuickGuideSerializer,
    QuickGuideListSerializer, QuickGuidePublicSerializer,
    QuickGuideCreateSerializer, QuickGuideStatsSerializer,
    AdminRegistrationSerializer, AdminSubscriptionPurchaseSerializer,
    AdminDailyBoosterPurchaseSerializer
)
from .permissions import IsAdmin, HasAdminPermission, HasSpecificPermission
from accounts.models import PreRegistration, AgentApplication, BusinessVerification
from accounts.views import generate_otp, send_otp_email
from accounts.serializers import UserSerializer, AdminUserSerializer, DetailedAgentSerializer, BusinessVerificationDetailSerializer, BusinessVerificationListSerializer
from products.models import ProductRequest, Product, Category, CategoryGroup
from transactions.models import (
    SubscriptionPackage, Subscription, DailyBoosterPackage, DailyBooster,
    UserWallet, WalletTransaction, PaystackTransaction
)
from transactions.serializers import (
    SubscriptionPackageSerializer, DailyBoosterPackageSerializer,
    SubscriptionSerializer, DailyBoosterSerializer
)
from transactions.paystack_utils import PaystackAPI
from decimal import Decimal
import uuid
import csv
import io
from django.http import HttpResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from django.utils.text import slugify

User = get_user_model()

# Permission management views
class PermissionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for viewing permissions (read-only).
    Permissions can only be created by developers via code/migrations.
    """
    queryset = Permission.objects.all()
    serializer_class = PermissionListSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'codename', 'description']
    ordering_fields = ['name', 'category', 'created_at']
    ordering = ['category', 'name']


# Role management views
class RoleViewSet(viewsets.ModelViewSet):
    """
    API endpoint for managing roles
    """
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']
    
    def get_permissions(self):
        """
        Override permissions:
        - System roles can only be viewed, not modified
        """
        if self.action in ['update', 'partial_update', 'destroy']:
            role_id = self.kwargs.get('pk')
            try:
                role = Role.objects.get(pk=role_id)
                if role.is_system_role:
                    return [permissions.IsAdminUser()]
            except Role.DoesNotExist:
                pass
        return super().get_permissions()
    
    def perform_destroy(self, instance):
        if instance.is_system_role:
            raise serializers.ValidationError("System roles cannot be deleted.")
        instance.delete()


# User role management views
class UserRoleViewSet(viewsets.ModelViewSet):
    """
    API endpoint for managing user roles
    """
    queryset = UserRole.objects.all()
    serializer_class = UserRoleSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['user__email', 'user__full_name', 'role__name']
    ordering_fields = ['user__email', 'role__name', 'effective_from']
    ordering = ['-effective_from']
    
    def perform_create(self, serializer):
        # Set the assigned_by field to the current user if not provided
        if 'assigned_by' not in serializer.validated_data:
            serializer.save(assigned_by=self.request.user)
        else:
            serializer.save()


# Admin user management views
class AdminUserCreateView(generics.CreateAPIView):
    """
    API endpoint for creating admin users.
    """
    serializer_class = AdminUserCreateSerializer
    permission_classes = [IsAdmin, HasAdminPermission(['admin_portal.create_admin'])]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context


class AdminUserListView(generics.ListAPIView):
    """
    API endpoint for listing all admin users.
    """
    queryset = User.objects.all()
    serializer_class = AdminUserSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get_queryset(self):
        return User.objects.filter(is_admin=True).order_by('-date_joined')


class UserToAdminView(APIView):
    """
    API endpoint for converting a regular user to an admin.
    """
    permission_classes = [IsAdmin, HasAdminPermission(['admin_portal.promote_to_admin'])]
    
    def post(self, request):
        serializer = UserToAdminSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            user = serializer.save()
            return Response({
                'message': f'User {user.email} has been successfully promoted to admin'
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserCreateByAdminView(generics.CreateAPIView):
    """
    API endpoint for admins to create regular users.
    """
    serializer_class = UserCreatedByAdminSerializer
    permission_classes = [IsAdmin, HasAdminPermission(['admin_portal.create_user'])]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context
        
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            
            # Send welcome email with temporary password and OTP
            self.send_welcome_email(user, user.temp_password, user.otp)
            
            return Response({
                'message': f'User {user.email} created successfully. Welcome email sent.'
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def send_welcome_email(self, user, temp_password, otp):
        subject = 'Welcome to Atlas - Account Created'
        message = f'''Welcome to Atlas!

An administrator has created an account for you. Please use the following details to log in:

Email: {user.email}
Temporary Password: {temp_password}
Atlas ID: {user.atlas_id}

After logging in for the first time, you'll need to verify your email with this OTP: {otp}

You will also be prompted to change your password.

Thank you,
Atlas Team
'''
        from_email = settings.DEFAULT_FROM_EMAIL
        recipient_list = [user.email]
        send_mail(subject, message, from_email, recipient_list)


class AdminDeleteUserView(generics.DestroyAPIView):
    """
    API endpoint for admins to delete users.
    """
    queryset = User.objects.all()
    permission_classes = [IsAdmin, HasAdminPermission(['admin_portal.delete_user'])]
    
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        
        # Prevent deleting superusers
        if instance.is_superuser:
            return Response(
                {"message": "Cannot delete superuser accounts"},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        # Prevent admins from deleting other admins unless they have the specific permission
        if instance.is_admin and not request.user.is_superuser:
            if not HasAdminPermission(['admin_portal.delete_admin']).has_permission(request, self):
                return Response(
                    {"message": "You don't have permission to delete admin accounts"},
                    status=status.HTTP_403_FORBIDDEN
                )
                
        self.perform_destroy(instance)
        return Response(
            {"message": f"User {instance.email} deleted successfully"},
            status=status.HTTP_200_OK
        )


class AdminRegistrationView(generics.CreateAPIView):
    """
    API endpoint for registering new admin users.
    Super admins or admins with 'admin_portal.create_admin' permission can create new admins.
    The new admin will receive an email with login details, temporary password, and login link.
    """
    serializer_class = AdminRegistrationSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context
    
    def create(self, request, *args, **kwargs):
        # Check if user has permission to create admins
        if not request.user.is_superuser:
            # Check for specific permission
            from .permissions import user_has_permission
            if not user_has_permission(request.user, 'admin_portal.create_admin'):
                return Response(
                    {'error': 'You do not have permission to create admin users.'},
                    status=status.HTTP_403_FORBIDDEN
                )
        
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            admin_user = serializer.save()
            
            # Send welcome email with login details
            self.send_admin_welcome_email(admin_user, request.user)
            
            # Prepare response data
            role_names = [role.name for role in admin_user.assigned_roles]
            
            return Response({
                'message': f'Admin user {admin_user.email} created successfully. Welcome email sent with login details.',
                'admin': {
                    'id': admin_user.id,
                    'email': admin_user.email,
                    'full_name': admin_user.full_name,
                    'atlas_id': admin_user.atlas_id,
                    'roles': role_names,
                    'is_admin': admin_user.is_admin,
                    'is_staff': admin_user.is_staff,
                    'created_at': admin_user.date_joined
                }
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def send_admin_welcome_email(self, admin_user, created_by):
        """
        Send welcome email to the newly created admin with login details and link.
        Similar to how agent user creation sends emails.
        """
        try:
            # Get role names for the email
            role_names = ', '.join([role.name for role in admin_user.assigned_roles])
            
            # Construct login URL automatically from FRONTEND_URL (same as referral links)
            frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173')
            login_url = f"{frontend_url}/admin/login"
            
            subject = 'Welcome to Atlas Admin Dashboard - Your Account Details'
            message = f'''Hello {admin_user.full_name},

Your admin account has been created by {created_by.full_name or created_by.email}.

Login Details:
--------------
Email: {admin_user.email}
Temporary Password: {admin_user.temp_password}
Atlas ID: {admin_user.atlas_id}

Assigned Role(s): {role_names}

Login Link: {login_url}

Please use this alternative admin login link for now: http://34.239.228.72:8000/admin/login/?next=/admin/

IMPORTANT: 
- Please login and change your password immediately.
- Your temporary password is only shown once in this email.
- Keep your login credentials secure.

You can now access the admin dashboard with the permissions assigned to your role(s).

If you have any questions or need assistance, please contact the super admin.

Thank you,
Atlas Admin Team
'''
            
            from_email = settings.DEFAULT_FROM_EMAIL
            recipient_list = [admin_user.email]
            
            send_mail(
                subject=subject,
                message=message,
                from_email=from_email,
                recipient_list=recipient_list,
                fail_silently=False
            )
            
        except Exception as e:
            # Log the error but don't fail the registration
            print(f"Error sending admin welcome email to {admin_user.email}: {str(e)}")
            # You might want to log this to a proper logging system


class UserPermissionsView(APIView):
    """
    API endpoint to get a user's permissions and roles
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, user_id=None):
        # If user_id is not specified, use the current user's ID
        if user_id is None:
            user_id = request.user.id
        
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response(
                {"error": "User not found"}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check permission: users can view their own permissions,
        # but only admins can view others' permissions
        if user.id != request.user.id and not request.user.is_admin:
            return Response(
                {"error": "You do not have permission to view this user's permissions"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get user's roles
        user_roles = UserRole.objects.filter(user=user, is_active=True)
        roles = [user_role.role.name for user_role in user_roles]
        
        # Get user's permissions from roles
        if user.is_superuser:
            # Superusers have all permissions
            permissions = [perm.codename for perm in Permission.objects.all()]
        else:
            role_ids = user_roles.values_list('role_id', flat=True)
            permissions = Permission.objects.filter(roles__in=role_ids).distinct().values_list('codename', flat=True)
            permissions = list(permissions)
        
        return Response({
            "user_id": user.id,
            "roles": roles,
            "permissions": permissions
        })


# Non-Admin Role Views
# These views can be accessed by users with specific permissions
# without requiring admin status (is_admin=True)

class ReportListView(APIView):
    """
    API endpoint for listing available reports for non-admin users with appropriate permissions.
    """
    permission_classes = [IsAuthenticated, HasSpecificPermission(['non_admin.view_reports'])]
    
    def get(self, request):
        # This is just an example response
        reports = [
            {"id": 1, "name": "Monthly Sales Summary", "description": "Sales summary for the current month"},
            {"id": 2, "name": "User Activity Report", "description": "User login and activity statistics"},
            {"id": 3, "name": "Product Performance", "description": "Performance metrics for products"}
        ]
        
        return Response(reports)


class GenerateReportView(APIView):
    """
    API endpoint for generating reports for non-admin users with appropriate permissions.
    """
    permission_classes = [IsAuthenticated, HasSpecificPermission(['non_admin.generate_reports'])]
    
    def post(self, request):
        report_id = request.data.get('report_id')
        parameters = request.data.get('parameters', {})
        
        # This is just an example implementation
        # In a real system, you would generate the actual report here
        
        if not report_id:
            return Response({"error": "Report ID is required"}, 
                           status=status.HTTP_400_BAD_REQUEST)
        
        # Example response
        return Response({
            "success": True,
            "message": f"Report {report_id} has been generated",
            "download_url": f"/api/reports/{report_id}/download/",
            "parameters": parameters
        })


class DashboardView(APIView):
    """
    API endpoint for viewing dashboard information for non-admin users with appropriate permissions.
    """
    permission_classes = [IsAuthenticated, HasSpecificPermission(['non_admin.view_dashboard'])]
    
    def get(self, request):
        # This is just an example response
        dashboard_data = {
            "summary": {
                "total_users": 1250,
                "active_users": 875,
                "new_users_this_month": 42
            },
            "charts": [
                {"title": "User Growth", "type": "line", "data_url": "/api/dashboard/charts/user-growth/"},
                {"title": "Activity by Type", "type": "pie", "data_url": "/api/dashboard/charts/activity-by-type/"},
                {"title": "Geographic Distribution", "type": "map", "data_url": "/api/dashboard/charts/geo-distribution/"}
            ],
            "recent_activity": [
                {"type": "user_login", "user": "user@example.com", "timestamp": "2023-05-15T10:30:00Z"},
                {"type": "report_generated", "user": "manager@example.com", "timestamp": "2023-05-15T09:45:00Z"},
                {"type": "user_created", "user": "admin@example.com", "timestamp": "2023-05-14T14:22:00Z"}
            ]
        }
        
        return Response(dashboard_data)


class LimitedUserManagementView(APIView):
    """
    API endpoint for limited user management without admin status.
    This allows users with the appropriate permission to view and update
    limited user information without having admin privileges.
    """
    permission_classes = [IsAuthenticated, HasSpecificPermission(['non_admin.limited_user_management'])]
    
    def get(self, request):
        # In a real implementation, you might limit the fields or filter the users
        # returned based on specific business rules
        users = User.objects.filter(is_admin=False).values('id', 'email', 'full_name', 'atlas_id')
        return Response(list(users))
    
    def post(self, request):
        user_id = request.data.get('user_id')
        action = request.data.get('action')
        
        if not user_id or not action:
            return Response({"error": "User ID and action are required"}, 
                           status=status.HTTP_400_BAD_REQUEST)
        
        try:
            user = User.objects.get(id=user_id)
            
            # Only allow actions on non-admin users
            if user.is_admin:
                return Response(
                    {"error": "Cannot perform actions on admin users with limited permissions"},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Example of limited actions that could be performed
            if action == "reset_password":
                # In a real implementation, you would generate a password reset link
                return Response({"success": True, "message": "Password reset link sent"})
            
            elif action == "update_info":
                # Very limited info updates could be allowed
                user.full_name = request.data.get('full_name', user.full_name)
                user.save(update_fields=['full_name'])
                return Response({"success": True, "message": "User info updated"})
            
            else:
                return Response(
                    {"error": f"Action '{action}' not allowed with limited permissions"},
                    status=status.HTTP_403_FORBIDDEN
                )
                
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)


class AgentDashboardView(APIView):
    """
    API endpoint for viewing agent details in the admin dashboard.
    """
    permission_classes = [IsAdmin]
    
    def get(self, request, user_id=None):
        if user_id:
            # Get details for a specific agent
            try:
                user = User.objects.get(pk=user_id, is_agent=True, is_agent_active=True)
                serializer = DetailedAgentSerializer(user)
                
                # Also fetch all applications for this agent to show history
                applications = AgentApplication.objects.filter(user=user).order_by('-submitted_at')
                application_data = []
                
                for app in applications:
                    app_data = {
                        'id': app.id,
                        'status': app.status,
                        'submitted_at': app.submitted_at,
                        'processed_at': app.processed_at,
                        'processed_by': app.processed_by.email if app.processed_by else None,
                        'rejection_reason': app.rejection_reason,
                    }
                    application_data.append(app_data)
                
                response_data = serializer.data
                response_data['application_history'] = application_data
                
                return Response(response_data)
                
            except User.DoesNotExist:
                return Response(
                    {"error": "Agent not found"},
                    status=status.HTTP_404_NOT_FOUND
                )
        else:
            # Get a summary of all agents
            agents = User.objects.filter(is_agent=True, is_agent_active=True)
            serializer = DetailedAgentSerializer(agents, many=True)
            
            # Add some aggregate statistics
            total_agents = agents.count()
            agents_this_month = agents.filter(
                agent_approved_at__gte=timezone.now().replace(day=1, hour=0, minute=0, second=0)
            ).count()
            
            return Response({
                'total_agents': total_agents,
                'new_agents_this_month': agents_this_month,
                'agents': serializer.data
            })


class AgentApplicationDashboardView(APIView):
    """
    API endpoint for viewing agent applications in the admin dashboard.
    """
    permission_classes = [IsAdmin]
    
    def get(self, request):
        # Get counts for different application statuses
        total_applications = AgentApplication.objects.count()
        pending_applications = AgentApplication.objects.filter(status='PENDING').count()
        approved_applications = AgentApplication.objects.filter(status='APPROVED').count()
        rejected_applications = AgentApplication.objects.filter(status='REJECTED').count()
        
        # Get recent applications
        recent_applications = AgentApplication.objects.order_by('-submitted_at')[:10]
        
        from accounts.serializers import AgentApplicationListSerializer
        serializer = AgentApplicationListSerializer(recent_applications, many=True)
        
        return Response({
            'total_applications': total_applications,
            'pending_applications': pending_applications,
            'approved_applications': approved_applications,
            'rejected_applications': rejected_applications,
            'recent_applications': serializer.data
        })


class BusinessVerificationDashboardView(APIView):
    """
    API endpoint for viewing business verification details in the admin dashboard.
    """
    permission_classes = [IsAdmin]
    
    def get(self, request, user_id=None):
        from accounts.models import BusinessVerification
        from accounts.serializers import BusinessVerificationDetailSerializer, DetailedAgentSerializer
        
        if user_id:
            # Get details for a specific user's business verification
            try:
                user = User.objects.get(pk=user_id)
                serializer = DetailedAgentSerializer(user)  # Reuse the agent serializer which includes business verification status
                
                # Also fetch all business verifications for this user to show history
                verifications = BusinessVerification.objects.filter(user=user).order_by('-submitted_at')
                
                if not verifications.exists():
                    return Response(
                        {"error": "No business verification found for this user"},
                        status=status.HTTP_404_NOT_FOUND
                    )
                
                verification_data = []
                for verification in verifications:
                    verification_serializer = BusinessVerificationDetailSerializer(verification)
                    verification_data.append(verification_serializer.data)
                
                response_data = serializer.data
                response_data['verification_history'] = verification_data
                
                return Response(response_data)
                
            except User.DoesNotExist:
                return Response(
                    {"error": "User not found"},
                    status=status.HTTP_404_NOT_FOUND
                )
        else:
            # Get a summary of all verified businesses
            verified_users = User.objects.filter(business_verification_status='VERIFIED')
            pending_users = User.objects.filter(business_verification_status='PENDING')
            
            # Add some aggregate statistics
            total_verified = verified_users.count()
            total_pending = pending_users.count()
            
            # Get verifications this month
            verifications_this_month = User.objects.filter(
                business_verified_at__gte=timezone.now().replace(day=1, hour=0, minute=0, second=0),
                business_verification_status='VERIFIED'
            ).count()
            
            # Get recent verified businesses
            recently_verified = verified_users.order_by('-business_verified_at')[:5]
            serializer = DetailedAgentSerializer(recently_verified, many=True)
            
            return Response({
                'total_verified_businesses': total_verified,
                'total_pending_verifications': total_pending,
                'verifications_this_month': verifications_this_month,
                'recently_verified': serializer.data
            })


class BusinessVerificationApplicationsDashboardView(APIView):
    """
    API endpoint for viewing business verification applications in the admin dashboard.
    """
    permission_classes = [IsAdmin]
    
    def get(self, request):
        from accounts.models import BusinessVerification
        from accounts.serializers import BusinessVerificationListSerializer
        
        # Get counts for different verification statuses
        total_verifications = BusinessVerification.objects.count()
        pending_verifications = BusinessVerification.objects.filter(status='PENDING').count()
        approved_verifications = BusinessVerification.objects.filter(status='APPROVED').count()
        rejected_verifications = BusinessVerification.objects.filter(status='REJECTED').count()
        
        # Get recent verification applications
        recent_verifications = BusinessVerification.objects.order_by('-submitted_at')[:10]
        serializer = BusinessVerificationListSerializer(recent_verifications, many=True)
        
        return Response({
            'total_verifications': total_verifications,
            'pending_verifications': pending_verifications,
            'approved_verifications': approved_verifications,
            'rejected_verifications': rejected_verifications,
            'recent_verifications': serializer.data
        })


class ProductRequestNotificationCountView(APIView):
    """
    API endpoint to return counts for Product Requests to power admin notification badges.
    Returns total active and per-status counts.
    """
    permission_classes = [IsAdmin]

    def get(self, request):
        # Active = not CLOSED or EXPIRED
        active_qs = ProductRequest.objects.exclude(status__in=['CLOSED', 'EXPIRED'])

        counts = {
            'total_active': active_qs.count(),
            'active': ProductRequest.objects.filter(status='ACTIVE').count(),
            'in_progress': ProductRequest.objects.filter(status='IN_PROGRESS').count(),
            'closed': ProductRequest.objects.filter(status='CLOSED').count(),
            'expired': ProductRequest.objects.filter(status='EXPIRED').count(),
        }

        return Response(counts)


class AdminChartDataView(APIView):
    """
    API endpoint for providing chart data for the admin dashboard.
    This endpoint provides various types of chart data to be displayed in the admin portal.
    """
    permission_classes = [IsAuthenticated]  # Changed from IsAdmin to just require authentication
    
    def get(self, request):
        try:
            # Log the user and authentication info for debugging
            print(f"AdminChartDataView: User: {request.user}, Is Authenticated: {request.user.is_authenticated}")
            if hasattr(request.user, 'is_staff'):
                print(f"AdminChartDataView: Is Staff: {request.user.is_staff}")
            if hasattr(request.user, 'is_admin'):
                print(f"AdminChartDataView: Is Admin: {request.user.is_admin}")
            
            chart_type = request.query_params.get('chart_type')
            print(f"AdminChartDataView: Requested chart type: {chart_type}")
            
            if not chart_type:
                return Response(
                    {"error": "chart_type parameter is required"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
            if chart_type == 'user_registrations':
                # Get real user registration data for the last 30 days
                dates = []
                data = []
                
                today = datetime.now()
                
                # Generate the date range
                for i in range(30, -1, -1):
                    date = today - timedelta(days=i)
                    date_str = date.strftime('%Y-%m-%d')
                    dates.append(date_str)
                    
                    # Count users registered on this date
                    start_date = datetime.strptime(date_str, '%Y-%m-%d')
                    end_date = start_date + timedelta(days=1)
                    count = User.objects.filter(
                        date_joined__gte=start_date,
                        date_joined__lt=end_date
                    ).count()
                    
                    data.append(count)
                
                return Response({
                    'labels': dates,
                    'datasets': [{
                        'label': 'User Registrations',
                        'data': data,
                        'backgroundColor': 'rgba(54, 162, 235, 0.2)',
                        'borderColor': 'rgba(54, 162, 235, 1)',
                        'borderWidth': 1
                    }]
                })
                
            elif chart_type == 'user_by_country':
                # Get real data for top 10 countries by user count
                from django.db.models import Count
                
                # Assuming users have a 'country' field or related profile model
                try:
                    # Get top 10 countries by count
                    country_data = User.objects.values('profile__country').annotate(
                        count=Count('id')
                    ).order_by('-count')[:10]
                    
                    countries = [item['profile__country'] or 'Unknown' for item in country_data]
                    counts = [item['count'] for item in country_data]
                    
                    # If no data, provide a message
                    if not countries:
                        countries = ['No country data available']
                        counts = [0]
                except Exception as e:
                    print(f"Error querying country data: {str(e)}")
                    # Fallback if profile or country field doesn't exist
                    countries = ['Data unavailable']
                    counts = [0]
                
                return Response({
                    'labels': countries,
                    'datasets': [{
                        'label': 'Users by Country',
                        'data': counts,
                        'backgroundColor': [
                            'rgba(255, 99, 132, 0.2)',
                            'rgba(54, 162, 235, 0.2)',
                            'rgba(255, 206, 86, 0.2)',
                            'rgba(75, 192, 192, 0.2)',
                            'rgba(153, 102, 255, 0.2)',
                            'rgba(255, 159, 64, 0.2)',
                            'rgba(199, 199, 199, 0.2)',
                            'rgba(83, 102, 255, 0.2)',
                            'rgba(40, 159, 64, 0.2)',
                            'rgba(210, 199, 199, 0.2)',
                        ],
                        'borderColor': [
                            'rgba(255, 99, 132, 1)',
                            'rgba(54, 162, 235, 1)',
                            'rgba(255, 206, 86, 1)',
                            'rgba(75, 192, 192, 1)',
                            'rgba(153, 102, 255, 1)',
                            'rgba(255, 159, 64, 1)',
                            'rgba(199, 199, 199, 1)',
                            'rgba(83, 102, 255, 1)',
                            'rgba(40, 159, 64, 1)',
                            'rgba(210, 199, 199, 1)',
                        ],
                        'borderWidth': 1
                    }]
                })
            
            elif chart_type == 'agent_application_status':
                # Get real data for agent applications by status
                from django.db.models import Count
                
                try:
                    # Assuming there's a AgentApplication model or similar
                    from accounts.models import AgentApplication
                    
                    statuses = AgentApplication.objects.values('status').annotate(
                        count=Count('id')
                    ).order_by('status')
                    
                    labels = [status['status'] for status in statuses]
                    data = [status['count'] for status in statuses]
                    
                    # If no data available
                    if not labels:
                        labels = ['No data available']
                        data = [0]
                except Exception as e:
                    print(f"Error querying agent application data: {str(e)}")
                    # Fallback
                    labels = ['PENDING', 'APPROVED', 'REJECTED']
                    data = [0, 0, 0]
                
                return Response({
                    'labels': labels,
                    'datasets': [{
                        'label': 'Agent Applications by Status',
                        'data': data,
                        'backgroundColor': [
                            'rgba(255, 206, 86, 0.2)',  # Yellow for pending
                            'rgba(75, 192, 192, 0.2)',  # Green for approved
                            'rgba(255, 99, 132, 0.2)',  # Red for rejected
                        ],
                        'borderColor': [
                            'rgba(255, 206, 86, 1)',
                            'rgba(75, 192, 192, 1)',
                            'rgba(255, 99, 132, 1)',
                        ],
                        'borderWidth': 1
                    }]
                })
            
            elif chart_type == 'business_verification_status':
                # Get real data for business verification statuses
                from django.db.models import Count
                
                try:
                    # Assuming there's a BusinessVerification model
                    from accounts.models import BusinessVerification
                    
                    statuses = BusinessVerification.objects.values('status').annotate(
                        count=Count('id')
                    ).order_by('status')
                    
                    labels = [status['status'] for status in statuses]
                    data = [status['count'] for status in statuses]
                    
                    # If no data available
                    if not labels:
                        labels = ['No data available']
                        data = [0]
                except Exception as e:
                    print(f"Error querying business verification data: {str(e)}")
                    # Fallback
                    labels = ['PENDING', 'APPROVED', 'REJECTED']
                    data = [0, 0, 0]
                
                return Response({
                    'labels': labels,
                    'datasets': [{
                        'label': 'Business Verifications by Status',
                        'data': data,
                        'backgroundColor': [
                            'rgba(255, 206, 86, 0.2)',  # Yellow for pending
                            'rgba(75, 192, 192, 0.2)',  # Green for approved
                            'rgba(255, 99, 132, 0.2)',  # Red for rejected
                        ],
                        'borderColor': [
                            'rgba(255, 206, 86, 1)',
                            'rgba(75, 192, 192, 1)',
                            'rgba(255, 99, 132, 1)',
                        ],
                        'borderWidth': 1
                    }]
                })
            
            elif chart_type == 'business_type_distribution':
                # Get real data for business type distribution
                from django.db.models import Count
                
                try:
                    # Get business type distribution from User model
                    business_types = User.objects.values('business_type').annotate(
                        count=Count('id')
                    ).exclude(business_type__isnull=True).exclude(business_type='').order_by('-count')
                    
                    labels = [bt['business_type'] for bt in business_types]
                    data = [bt['count'] for bt in business_types]
                    
                    # If no data available
                    if not labels:
                        labels = ['No data available']
                        data = [0]
                except Exception as e:
                    print(f"Error querying business type data: {str(e)}")
                    # Fallback
                    labels = ['No business type data']
                    data = [0]
                
                return Response({
                    'labels': labels,
                    'datasets': [{
                        'label': 'Users by Business Type',
                        'data': data,
                        'backgroundColor': [
                            'rgba(255, 99, 132, 0.2)',
                            'rgba(54, 162, 235, 0.2)',
                            'rgba(255, 206, 86, 0.2)',
                            'rgba(75, 192, 192, 0.2)',
                            'rgba(153, 102, 255, 0.2)',
                            'rgba(255, 159, 64, 0.2)',
                        ],
                        'borderColor': [
                            'rgba(255, 99, 132, 1)',
                            'rgba(54, 162, 235, 1)',
                            'rgba(255, 206, 86, 1)',
                            'rgba(75, 192, 192, 1)',
                            'rgba(153, 102, 255, 1)',
                            'rgba(255, 159, 64, 1)',
                        ],
                        'borderWidth': 1
                    }]
                })
            
            else:
                # Default response with available chart types
                return Response({
                    'available_chart_types': [
                        'user_registrations',
                        'user_by_country',
                        'agent_application_status',
                        'business_verification_status',
                        'business_type_distribution'
                    ]
                })
        except Exception as e:
            # Log the error
            print(f"Error in AdminChartDataView: {str(e)}")
            return Response(
                {"error": f"An error occurred while processing the chart data: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# Contact Admin Views
class ContactAdminCreateView(generics.CreateAPIView):
    """
    Public endpoint for users to submit contact admin forms
    No authentication required - allows both guests and authenticated users
    """
    queryset = ContactAdmin.objects.all()
    serializer_class = ContactAdminSerializer
    permission_classes = []  # No authentication required
    
    def perform_create(self, serializer):
        """Save the contact submission and send notification email"""
        contact_submission = serializer.save()
        
        # Send notification email to admin
        try:
            admin_emails = User.objects.filter(is_admin=True, is_active=True).values_list('email', flat=True)
            if admin_emails:
                subject = f"New Contact Admin Submission - {contact_submission.full_name}"
                message = f"""
New contact admin submission received:

Name: {contact_submission.full_name}
Company: {contact_submission.company_name or 'Not provided'}
Email: {contact_submission.email_address}
Country/Region: {contact_submission.country_region}

Business Purposes:
{', '.join(contact_submission.business_purposes_display)}

Message:
{contact_submission.comments}

Submitted at: {contact_submission.created_at.strftime('%Y-%m-%d %H:%M:%S')}

Please log in to the admin panel to respond to this inquiry.
                """
                
                send_mail(
                    subject=subject,
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=list(admin_emails),
                    fail_silently=True
                )
        except Exception as e:
            print(f"Error sending contact admin notification email: {str(e)}")


class ContactAdminListView(generics.ListAPIView):
    """
    Admin endpoint to list all contact submissions
    Requires admin authentication
    """
    queryset = ContactAdmin.objects.all()
    serializer_class = ContactAdminSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['full_name', 'email_address', 'company_name', 'country_region']
    ordering_fields = ['created_at', 'status', 'full_name']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Filter by status if provided"""
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset


class ContactAdminDetailView(generics.RetrieveUpdateAPIView):
    """
    Admin endpoint to view and respond to specific contact submissions
    Requires admin authentication
    """
    queryset = ContactAdmin.objects.all()
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get_serializer_class(self):
        """Use different serializers for GET and PUT/PATCH"""
        if self.request.method in ['PUT', 'PATCH']:
            return ContactAdminResponseSerializer
        return ContactAdminSerializer
    
    def update(self, request, *args, **kwargs):
        """Update contact submission with admin response and send notification"""
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        
        # Save the response
        updated_instance = serializer.save()
        
        # Send notification email to the user if admin responded
        if 'admin_response' in request.data and updated_instance.admin_response:
            try:
                subject = f"Response to Your Atlas-WD Inquiry - {updated_instance.full_name}"
                message = f"""
Dear {updated_instance.full_name},

Thank you for contacting Atlas-WD. We have reviewed your inquiry and here is our response:

{updated_instance.admin_response}

If you have any further questions, please don't hesitate to contact us.

Best regards,
Atlas-WD Team
                """
                
                send_mail(
                    subject=subject,
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[updated_instance.email_address],
                    fail_silently=True
                )
            except Exception as e:
                print(f"Error sending response email to user: {str(e)}")
        
        return Response(ContactAdminSerializer(updated_instance).data)


class ContactAdminStatsView(APIView):
    """
    Admin endpoint to get contact submission statistics
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        """Return contact submission statistics"""
        from django.db.models import Count
        
        # Total submissions
        total_submissions = ContactAdmin.objects.count()
        
        # Submissions by status
        status_stats = ContactAdmin.objects.values('status').annotate(
            count=Count('id')
        ).order_by('status')
        
        # Recent submissions (last 30 days)
        thirty_days_ago = timezone.now() - timedelta(days=30)
        recent_submissions = ContactAdmin.objects.filter(
            created_at__gte=thirty_days_ago
        ).count()
        
        # Business purpose distribution
        all_purposes = []
        for submission in ContactAdmin.objects.all():
            all_purposes.extend(submission.business_purposes)
        
        purpose_stats = {}
        for purpose in all_purposes:
            purpose_stats[purpose] = purpose_stats.get(purpose, 0) + 1
        
        return Response({
            'total_submissions': total_submissions,
            'status_distribution': {item['status']: item['count'] for item in status_stats},
            'recent_submissions_30_days': recent_submissions,
            'business_purpose_distribution': purpose_stats,
            'pending_responses': ContactAdmin.objects.filter(status='pending').count()
        })


# Quick Guide Management Views
class QuickGuideViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing Quick Guides (Admin only)
    """
    queryset = QuickGuide.objects.all()
    permission_classes = [IsAuthenticated, IsAdminUser]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'description', 'tags']
    ordering_fields = ['title', 'guide_type', 'order', 'created_at', 'view_count']
    ordering = ['guide_type', 'order', 'title']
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'create':
            return QuickGuideCreateSerializer
        elif self.action == 'list':
            return QuickGuideListSerializer
        return QuickGuideSerializer
    
    def get_queryset(self):
        """Filter queryset based on query parameters"""
        queryset = QuickGuide.objects.select_related('created_by', 'updated_by')
        
        # Filter by guide type
        guide_type = self.request.query_params.get('guide_type')
        if guide_type:
            queryset = queryset.filter(guide_type=guide_type)
        
        # Filter by status
        status = self.request.query_params.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filter by featured
        is_featured = self.request.query_params.get('is_featured')
        if is_featured is not None:
            queryset = queryset.filter(is_featured=is_featured.lower() == 'true')
        
        # Filter by beginner friendly
        is_beginner_friendly = self.request.query_params.get('is_beginner_friendly')
        if is_beginner_friendly is not None:
            queryset = queryset.filter(is_beginner_friendly=is_beginner_friendly.lower() == 'true')
        
        return queryset
    
    @action(detail=True, methods=['post'])
    def increment_view(self, request, pk=None):
        """Increment view count for a guide"""
        guide = self.get_object()
        guide.increment_view_count()
        return Response({'message': 'View count incremented', 'view_count': guide.view_count})
    
    @action(detail=True, methods=['post'])
    def increment_download(self, request, pk=None):
        """Increment download count for a guide"""
        guide = self.get_object()
        guide.increment_download_count()
        return Response({'message': 'Download count incremented', 'download_count': guide.download_count})
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get Quick Guide statistics"""
        from django.db.models import Count, Sum
        
        # Basic counts
        total_guides = QuickGuide.objects.count()
        published_guides = QuickGuide.objects.filter(status='published').count()
        draft_guides = QuickGuide.objects.filter(status='draft').count()
        archived_guides = QuickGuide.objects.filter(status='archived').count()
        featured_guides = QuickGuide.objects.filter(is_featured=True).count()
        
        # Analytics
        total_views = QuickGuide.objects.aggregate(Sum('view_count'))['view_count__sum'] or 0
        total_downloads = QuickGuide.objects.aggregate(Sum('download_count'))['download_count__sum'] or 0
        
        # Guides by type
        guides_by_type = dict(QuickGuide.objects.values('guide_type').annotate(
            count=Count('id')
        ).values_list('guide_type', 'count'))
        
        # Recent guides (last 10)
        recent_guides = QuickGuide.objects.select_related('created_by').order_by('-created_at')[:10]
        
        stats_data = {
            'total_guides': total_guides,
            'published_guides': published_guides,
            'draft_guides': draft_guides,
            'archived_guides': archived_guides,
            'featured_guides': featured_guides,
            'total_views': total_views,
            'total_downloads': total_downloads,
            'guides_by_type': guides_by_type,
            'recent_guides': recent_guides
        }
        
        serializer = QuickGuideStatsSerializer(stats_data)
        return Response(serializer.data)


class QuickGuidePublicListView(generics.ListAPIView):
    """
    Public view for listing published Quick Guides (accessible to all users)
    """
    serializer_class = QuickGuidePublicSerializer
    permission_classes = [AllowAny]
    authentication_classes = []  # Disable authentication completely for public endpoints
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'description', 'tags']
    ordering_fields = ['title', 'guide_type', 'order', 'created_at', 'view_count']
    ordering = ['guide_type', 'order', 'title']
    
    def get_queryset(self):
        """Return only published guides for public access"""
        queryset = QuickGuide.objects.filter(status='published')
        
        # Filter by guide type
        guide_type = self.request.query_params.get('guide_type')
        if guide_type:
            queryset = queryset.filter(guide_type=guide_type)
        
        # Filter by featured
        is_featured = self.request.query_params.get('is_featured')
        if is_featured is not None:
            queryset = queryset.filter(is_featured=is_featured.lower() == 'true')
        
        # Filter by beginner friendly
        is_beginner_friendly = self.request.query_params.get('is_beginner_friendly')
        if is_beginner_friendly is not None:
            queryset = queryset.filter(is_beginner_friendly=is_beginner_friendly.lower() == 'true')
        
        return queryset


class QuickGuidePublicDetailView(generics.RetrieveAPIView):
    """
    Public view for retrieving a specific published Quick Guide
    """
    serializer_class = QuickGuidePublicSerializer
    permission_classes = [AllowAny]
    authentication_classes = []  # Disable authentication completely for public endpoints
    lookup_field = 'pk'
    
    def get_queryset(self):
        """Return only published guides for public access"""
        return QuickGuide.objects.filter(status='published')
    
    def retrieve(self, request, *args, **kwargs):
        """Retrieve guide and increment view count"""
        instance = self.get_object()
        instance.increment_view_count()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)


class QuickGuideTypesView(APIView):
    """
    View to get available guide types and their counts
    """
    permission_classes = [AllowAny]
    authentication_classes = []  # Disable authentication completely for public endpoints
    
    def get(self, request):
        """Return guide types with counts"""
        from django.db.models import Count
        
        # Get all guide types with their counts
        guide_types = QuickGuide.objects.values('guide_type').annotate(
            count=Count('id'),
            published_count=Count('id', filter=models.Q(status='published'))
        ).order_by('guide_type')
        
        # Format the response
        types_data = []
        for item in guide_types:
            guide_type_display = dict(QuickGuide.GUIDE_TYPE_CHOICES).get(
                item['guide_type'], item['guide_type']
            )
            types_data.append({
                'value': item['guide_type'],
                'label': guide_type_display,
                'total_count': item['count'],
                'published_count': item['published_count']
            })
        
        return Response({
            'guide_types': types_data,
            'choices': [{'value': choice[0], 'label': choice[1]} for choice in QuickGuide.GUIDE_TYPE_CHOICES]
        })


# Alternative function-based views for public access (if class-based views don't work)
@authentication_classes([])
@permission_classes([AllowAny])
def quick_guides_public_list(request):
    """Function-based view for public quick guides list"""
    if request.method == 'GET':
        queryset = QuickGuide.objects.filter(status='published')
        
        # Apply filters
        guide_type = request.GET.get('guide_type')
        if guide_type:
            queryset = queryset.filter(guide_type=guide_type)
        
        is_featured = request.GET.get('is_featured')
        if is_featured is not None:
            queryset = queryset.filter(is_featured=is_featured.lower() == 'true')
        
        is_beginner_friendly = request.GET.get('is_beginner_friendly')
        if is_beginner_friendly is not None:
            queryset = queryset.filter(is_beginner_friendly=is_beginner_friendly.lower() == 'true')
        
        # Apply ordering
        ordering = request.GET.get('ordering', 'guide_type,order,title')
        if ordering:
            order_fields = [field.strip() for field in ordering.split(',')]
            queryset = queryset.order_by(*order_fields)
        
        serializer = QuickGuidePublicSerializer(queryset, many=True)
        return Response(serializer.data)
    
    return Response({'error': 'Method not allowed'}, status=405)


@api_view(['POST'])
@permission_classes([AllowAny])  # Allow both authenticated and anonymous users
def upload_rich_text_image(request):
    """
    Upload image for rich text editor content using Cloudinary
    """
    if 'image' not in request.FILES:
        return Response({'error': 'No image file provided'}, status=status.HTTP_400_BAD_REQUEST)
    
    image_file = request.FILES['image']
    
    # Validate file size (5MB limit)
    if image_file.size > 5 * 1024 * 1024:
        return Response({'error': 'File too large. Maximum size is 5MB.'}, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate file type
    allowed_types = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp']
    if image_file.content_type not in allowed_types:
        return Response({'error': 'Invalid file type. Only JPG, PNG, GIF, and WebP are allowed.'}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # Generate unique filename
        file_extension = os.path.splitext(image_file.name)[1].lower()
        unique_filename = f"rich_text_{uuid.uuid4()}{file_extension}"
        
        # Upload to Cloudinary with specific folder for rich text images
        upload_result = cloudinary.uploader.upload(
            image_file,
            public_id=f"rich-text-images/{unique_filename}",
            resource_type="image",
            folder="rich-text-images",
            transformation=[
                {'quality': 'auto:good'},  # Optimize quality
                {'fetch_format': 'auto'},  # Auto format selection
                {'width': 1200, 'height': 1200, 'crop': 'limit'}  # Limit max dimensions
            ]
        )
        
        # Get client IP address
        def get_client_ip(request):
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
            if x_forwarded_for:
                ip = x_forwarded_for.split(',')[0]
            else:
                ip = request.META.get('REMOTE_ADDR')
            return ip
        
        # Save image record to database
        rich_text_image = RichTextImage.objects.create(
            image_url=upload_result['secure_url'],
            public_id=upload_result['public_id'],
            original_filename=image_file.name,
            file_size=image_file.size,
            width=upload_result.get('width'),
            height=upload_result.get('height'),
            format=upload_result.get('format', '').lower(),
            uploaded_by=request.user if request.user.is_authenticated else None,
            ip_address=get_client_ip(request)
        )
        
        return Response({
            'success': True,
            'image_url': upload_result['secure_url'],
            'public_id': upload_result['public_id'],
            'file_name': image_file.name,
            'file_size': image_file.size,
            'width': upload_result.get('width'),
            'height': upload_result.get('height'),
            'format': upload_result.get('format'),
            'database_id': rich_text_image.id,  # Include database ID for reference
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        return Response({
            'error': f'Upload failed: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AdminSubscriptionManagementView(APIView):
    """Admin interface for managing user subscriptions"""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        """Get subscription packages and user subscription data"""
        # Get all active subscription packages
        packages = SubscriptionPackage.objects.filter(is_active=True)
        package_serializer = SubscriptionPackageSerializer(packages, many=True)
        
        # Get user subscriptions if user_id is provided
        user_id = request.query_params.get('user_id')
        user_subscriptions = []
        user_products = []
        
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                subscriptions = Subscription.objects.filter(user=user).order_by('-created_at')
                user_subscriptions = SubscriptionSerializer(subscriptions, many=True).data
                
                # Get user's products for booster management
                products = Product.objects.filter(created_by=user)
                user_products = [{'id': p.id, 'title': p.title} for p in products]
                
            except User.DoesNotExist:
                pass
        
        return Response({
            'status': 'success',
            'data': {
                'packages': package_serializer.data,
                'user_subscriptions': user_subscriptions,
                'user_products': user_products
            }
        })

    def post(self, request):
        """Purchase subscription for a user"""
        serializer = AdminSubscriptionPurchaseSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user_id = serializer.validated_data['user_id']
                package_id = serializer.validated_data['package_id']
                payment_method = serializer.validated_data['payment_method']
                callback_url = serializer.validated_data.get('callback_url')
                
                user = User.objects.get(id=user_id)
                package = SubscriptionPackage.objects.get(id=package_id, is_active=True)
                
                # Check business type compatibility
                if hasattr(user, 'business_type') and user.business_type:
                    if user.business_type != package.business_type:
                        return Response({
                            'status': 'error',
                            'message': f'Package is for {package.get_business_type_display()} but user is {user.get_business_type_display() if hasattr(user, "get_business_type_display") else user.business_type}'
                        }, status=status.HTTP_400_BAD_REQUEST)
                
                # Check for existing active subscription
                existing_subscription = Subscription.objects.filter(
                    user=user,
                    status='ACTIVE',
                    end_date__gt=timezone.now()
                ).first()
                
                upgrade_info = None
                if existing_subscription:
                    upgrade_info = {
                        'from_package': existing_subscription.package.name,
                        'to_package': package.name,
                        'previous_end_date': existing_subscription.end_date
                    }
                    # Mark existing subscription as cancelled for upgrade
                    existing_subscription.status = 'CANCELLED'
                    existing_subscription.save()
                
                if payment_method == 'wallet':
                    # Process wallet payment
                    wallet, created = UserWallet.objects.get_or_create(
                        user=user,
                        defaults={'available_balance': Decimal('0.00')}
                    )
                    
                    if wallet.has_sufficient_balance(package.price):
                        # Debit wallet first
                        success = wallet.debit(
                            amount=package.price,
                            transaction_type='subscription',
                            description=f'Admin subscription purchase - {package.name} for {user.email}'
                        )
                        
                        if success:
                            # Create and activate subscription (payment reference auto-generated)
                            subscription = Subscription.objects.create(
                                user=user,
                                package=package,
                                amount_paid=package.price,
                                payment_reference=f"ADMIN_WALLET_{uuid.uuid4().hex[:12].upper()}"
                            )
                            subscription.activate_subscription()
                            
                            message = f'Subscription {"upgraded" if upgrade_info else "purchased"} successfully for {user.email}'
                            
                            return Response({
                                'status': 'success',
                                'message': message,
                                'data': {
                                    'subscription_id': subscription.id,
                                    'payment_method': 'wallet',
                                    'amount_paid': str(package.price),
                                    'upgrade_info': upgrade_info,
                                    'subscription': SubscriptionSerializer(subscription).data
                                }
                            }, status=status.HTTP_201_CREATED)
                        else:
                            subscription.delete()
                            return Response({
                                'status': 'error',
                                'message': 'Wallet debit failed'
                            }, status=status.HTTP_400_BAD_REQUEST)
                    else:
                        return Response({
                            'status': 'error',
                            'message': f'Insufficient wallet balance. Available: ₦{wallet.available_balance}, Required: ₦{package.price}'
                        }, status=status.HTTP_400_BAD_REQUEST)
                
                else:  # paystack payment
                    # Create pending subscription (payment reference auto-generated)
                    subscription = Subscription.objects.create(
                        user=user,
                        package=package,
                        amount_paid=package.price,
                        payment_reference=f"ADMIN_PAYSTACK_{uuid.uuid4().hex[:12].upper()}",
                        status='PENDING'
                    )
                    
                    # Initialize Paystack transaction
                    paystack_api = PaystackAPI()
                    paystack_transaction, response = paystack_api.initialize_transaction(
                        user=user,
                        amount=package.price,
                        transaction_type='subscription',
                        callback_url=callback_url,
                        metadata={
                            'transaction_type': 'admin_subscription_purchase',
                            'subscription_id': subscription.id,
                            'package_id': package.id,
                            'user_id': user.id,
                            'admin_id': request.user.id,
                            'upgrade_info': upgrade_info
                        }
                    )
                    
                    return Response({
                        'status': 'success',
                        'message': 'Paystack transaction initialized',
                        'data': {
                            'subscription_id': subscription.id,
                            'payment_method': 'paystack',
                            'reference': paystack_transaction.reference,
                            'authorization_url': paystack_transaction.authorization_url,
                            'access_code': paystack_transaction.access_code,
                            'amount': str(package.price),
                            'upgrade_info': upgrade_info
                        }
                    }, status=status.HTTP_201_CREATED)
                    
            except Exception as e:
                return Response({
                    'status': 'error',
                    'message': f'Subscription purchase failed: {str(e)}'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            'status': 'error',
            'message': 'Invalid data',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class AdminDailyBoosterManagementView(APIView):
    """Admin interface for managing user daily boosters"""
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        """Get daily booster packages and user booster data"""
        # Get all active daily booster packages
        packages = DailyBoosterPackage.objects.filter(is_active=True)
        package_serializer = DailyBoosterPackageSerializer(packages, many=True)
        
        # Get user boosters if user_id is provided
        user_id = request.query_params.get('user_id')
        user_boosters = []
        user_products = []
        
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                boosters = DailyBooster.objects.filter(user=user).order_by('-created_at')
                user_boosters = DailyBoosterSerializer(boosters, many=True).data
                
                # Get user's products
                products = Product.objects.filter(created_by=user)
                user_products = [{'id': p.id, 'title': p.title} for p in products]
                
            except User.DoesNotExist:
                pass
        
        return Response({
            'status': 'success',
            'data': {
                'packages': package_serializer.data,
                'user_boosters': user_boosters,
                'user_products': user_products
            }
        })

    def post(self, request):
        """Purchase daily booster for a user's product"""
        serializer = AdminDailyBoosterPurchaseSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user_id = serializer.validated_data['user_id']
                product_id = serializer.validated_data['product_id']
                package_id = serializer.validated_data['package_id']
                payment_method = serializer.validated_data['payment_method']
                callback_url = serializer.validated_data.get('callback_url')
                
                user = User.objects.get(id=user_id)
                product = Product.objects.get(id=product_id)
                package = DailyBoosterPackage.objects.get(id=package_id, is_active=True)
                
                # Validate product belongs to user
                if product.created_by != user:
                    return Response({
                        'status': 'error',
                        'message': 'Product does not belong to the specified user'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Check for existing active booster for this product
                existing_booster = DailyBooster.objects.filter(
                    product=product,
                    status='ACTIVE',
                    end_date__gt=timezone.now()
                ).first()
                
                if existing_booster:
                    return Response({
                        'status': 'error',
                        'message': f'Product "{product.title}" already has an active booster until {existing_booster.end_date}'
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                if payment_method == 'wallet':
                    # Process wallet payment
                    wallet, created = UserWallet.objects.get_or_create(
                        user=user,
                        defaults={'available_balance': Decimal('0.00')}
                    )
                    
                    if wallet.has_sufficient_balance(package.price):
                        # Debit wallet first
                        success = wallet.debit(
                            amount=package.price,
                            transaction_type='boost',
                            description=f'Admin daily booster purchase - {package.name} for product "{product.title}" by {user.email}'
                        )
                        
                        if success:
                            # Create and activate booster (payment reference auto-generated)
                            daily_booster = DailyBooster.objects.create(
                                user=user,
                                product=product,
                                package=package,
                                amount_paid=package.price,
                                payment_reference=f"ADMIN_BOOST_WALLET_{uuid.uuid4().hex[:12].upper()}",
                                payment_method='wallet',
                                status='PENDING'
                            )
                            # Get the wallet transaction for reference
                            wallet_transaction = WalletTransaction.objects.filter(
                                wallet=wallet,
                                description__contains=f'Admin daily booster purchase - {package.name}'
                            ).order_by('-created_at').first()
                            
                            daily_booster.wallet_transaction = wallet_transaction
                            daily_booster.activate_booster()
                            
                            return Response({
                                'status': 'success',
                                'message': f'Daily booster purchased successfully for product "{product.title}"',
                                'data': {
                                    'booster_id': daily_booster.id,
                                    'payment_method': 'wallet',
                                    'amount_paid': str(package.price),
                                    'booster': DailyBoosterSerializer(daily_booster).data
                                }
                            }, status=status.HTTP_201_CREATED)
                        else:
                            daily_booster.delete()
                            return Response({
                                'status': 'error',
                                'message': 'Wallet debit failed'
                            }, status=status.HTTP_400_BAD_REQUEST)
                    else:
                        return Response({
                            'status': 'error',
                            'message': f'Insufficient wallet balance. Available: ₦{wallet.available_balance}, Required: ₦{package.price}'
                        }, status=status.HTTP_400_BAD_REQUEST)
                
                else:  # paystack payment
                    # Create pending booster (payment reference auto-generated)
                    daily_booster = DailyBooster.objects.create(
                        user=user,
                        product=product,
                        package=package,
                        amount_paid=package.price,
                        payment_reference=f"ADMIN_BOOST_PAYSTACK_{uuid.uuid4().hex[:12].upper()}",
                        payment_method='paystack',
                        status='PENDING'
                    )
                    
                    # Initialize Paystack transaction
                    paystack_api = PaystackAPI()
                    paystack_transaction, response = paystack_api.initialize_transaction(
                        user=user,
                        amount=package.price,
                        transaction_type='boost',
                        callback_url=callback_url,
                        metadata={
                            'transaction_type': 'admin_daily_booster_purchase',
                            'booster_id': daily_booster.id,
                            'product_id': product.id,
                            'package_id': package.id,
                            'user_id': user.id,
                            'admin_id': request.user.id
                        }
                    )
                    
                    return Response({
                        'status': 'success',
                        'message': 'Paystack transaction initialized',
                        'data': {
                            'booster_id': daily_booster.id,
                            'payment_method': 'paystack',
                            'reference': paystack_transaction.reference,
                            'authorization_url': paystack_transaction.authorization_url,
                            'access_code': paystack_transaction.access_code,
                            'amount': str(package.price)
                        }
                    }, status=status.HTTP_201_CREATED)
                    
            except Exception as e:
                return Response({
                    'status': 'error',
                    'message': f'Daily booster purchase failed: {str(e)}'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            'status': 'error',
            'message': 'Invalid data',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class BulkCategoryUploadView(APIView):
    """
    API endpoint for bulk uploading product categories via CSV or Excel file.
    
    Accepts a file with columns:
    - category_group: (optional) Name of the CategoryGroup
    - parent_category: Name of the root/top-level category
    - subcategory: (optional) Name of the subcategory under the parent
    - child_category: (optional) Name of the child under the subcategory  
    - description: (optional) Description for the deepest-level category
    
    One parent can have many subcategories, and each subcategory can have many children.
    Duplicates are skipped (matched by name).
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return Response({
                'status': 'error',
                'message': 'No file provided. Please upload a CSV or Excel file.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Determine file type
        filename = file.name.lower()
        if filename.endswith('.csv'):
            rows = self._parse_csv(file)
        elif filename.endswith(('.xlsx', '.xls')):
            rows = self._parse_excel(file)
        else:
            return Response({
                'status': 'error',
                'message': 'Unsupported file format. Please upload a .csv, .xlsx, or .xls file.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if isinstance(rows, Response):
            return rows  # Error response from parsing
        
        if not rows:
            return Response({
                'status': 'error',
                'message': 'The uploaded file is empty or has no data rows.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Process rows
        created_count = 0
        skipped_count = 0
        errors = []
        
        for row_num, row in enumerate(rows, start=2):  # start=2 because row 1 is header
            try:
                result = self._process_row(row, request.user)
                created_count += result['created']
                skipped_count += result['skipped']
            except Exception as e:
                errors.append({
                    'row': row_num,
                    'error': str(e),
                    'data': row
                })
        
        return Response({
            'status': 'success',
            'message': f'Bulk upload completed. {created_count} categories created, {skipped_count} skipped.',
            'data': {
                'created': created_count,
                'skipped': skipped_count,
                'errors': errors,
                'total_rows_processed': len(rows)
            }
        }, status=status.HTTP_201_CREATED if created_count > 0 else status.HTTP_200_OK)
    
    def _parse_csv(self, file):
        """Parse CSV file and return list of row dicts."""
        try:
            decoded = file.read().decode('utf-8-sig')  # utf-8-sig handles BOM
            reader = csv.DictReader(io.StringIO(decoded))
            rows = []
            for row in reader:
                # Normalize keys to lowercase and strip whitespace
                normalized = {k.strip().lower().replace(' ', '_'): (v.strip() if v else '') for k, v in row.items()}
                rows.append(normalized)
            return rows
        except Exception as e:
            return Response({
                'status': 'error',
                'message': f'Failed to parse CSV file: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def _parse_excel(self, file):
        """Parse Excel file and return list of row dicts."""
        try:
            wb = load_workbook(filename=io.BytesIO(file.read()), read_only=True)
            ws = wb.active
            
            rows_iter = ws.iter_rows(values_only=True)
            # Get headers from first row
            header_row = next(rows_iter, None)
            if not header_row:
                return Response({
                    'status': 'error',
                    'message': 'Excel file has no header row.'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            headers = [str(h).strip().lower().replace(' ', '_') if h else '' for h in header_row]
            
            rows = []
            for row_values in rows_iter:
                # Skip completely empty rows
                if all(v is None or str(v).strip() == '' for v in row_values):
                    continue
                row_dict = {}
                for i, header in enumerate(headers):
                    if header and i < len(row_values):
                        val = row_values[i]
                        row_dict[header] = str(val).strip() if val is not None else ''
                rows.append(row_dict)
            
            wb.close()
            return rows
        except Exception as e:
            return Response({
                'status': 'error',
                'message': f'Failed to parse Excel file: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def _process_row(self, row, user):
        """Process a single row and create categories as needed."""
        created = 0
        skipped = 0
        
        group_name = row.get('category_group', '').strip()
        parent_name = row.get('parent_category', '').strip()
        subcategory_name = row.get('subcategory', '').strip()
        child_name = row.get('child_category', '').strip()
        description = row.get('description', '').strip()
        
        # At minimum, we need a parent_category
        if not parent_name:
            raise ValueError('parent_category is required for each row.')
        
        # Handle CategoryGroup (optional)
        group = None
        if group_name:
            group, group_created = CategoryGroup.objects.get_or_create(
                name=group_name,
                defaults={
                    'slug': slugify(group_name),
                    'created_by': user
                }
            )
            # Ensure slug uniqueness for group
            if group_created and not group.slug:
                group.slug = slugify(group_name)
                group.save()
        
        # Create/get parent category (root level - no parent)
        parent_desc = description if not subcategory_name and not child_name else ''
        parent_cat, parent_created = Category.objects.get_or_create(
            name=parent_name,
            defaults={
                'slug': self._unique_slug(parent_name),
                'parent': None,
                'group': group,
                'description': parent_desc,
                'created_by': user
            }
        )
        if parent_created:
            created += 1
        else:
            skipped += 1
            # Update group if provided and parent didn't have one
            if group and not parent_cat.group:
                parent_cat.group = group
                parent_cat.save()
        
        # Create/get subcategory if provided
        if subcategory_name:
            sub_desc = description if not child_name else ''
            sub_cat, sub_created = Category.objects.get_or_create(
                name=subcategory_name,
                defaults={
                    'slug': self._unique_slug(subcategory_name),
                    'parent': parent_cat,
                    'group': group,
                    'description': sub_desc,
                    'created_by': user
                }
            )
            if sub_created:
                created += 1
            else:
                skipped += 1
            
            # Create/get child if provided
            if child_name:
                child_cat, child_created = Category.objects.get_or_create(
                    name=child_name,
                    defaults={
                        'slug': self._unique_slug(child_name),
                        'parent': sub_cat,
                        'group': group,
                        'description': description,
                        'created_by': user
                    }
                )
                if child_created:
                    created += 1
                else:
                    skipped += 1
        
        return {'created': created, 'skipped': skipped}
    
    def _unique_slug(self, name):
        """Generate a unique slug for a category name."""
        base_slug = slugify(name)
        slug = base_slug
        counter = 1
        while Category.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
        return slug


class BulkCategoryTemplateView(APIView):
    """
    API endpoint to download a bulk category upload template.
    
    Query params:
    - format: 'csv' or 'xlsx' (default: 'xlsx')
    
    Returns a downloadable file with headers and example rows.
    """
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    HEADERS = ['category_group', 'parent_category', 'subcategory', 'child_category', 'description']
    EXAMPLE_ROWS = [
        ['Industries', 'Electronics', 'Mobile Phones', 'Smartphones', 'All types of smartphones'],
        ['Industries', 'Electronics', 'Mobile Phones', 'Feature Phones', 'Basic feature phones'],
        ['Industries', 'Electronics', 'Laptops', '', 'All laptops and notebooks'],
        ['Industries', 'Electronics', 'Laptops', 'Gaming Laptops', 'High performance gaming laptops'],
        ['Home Use', 'Kitchen', 'Appliances', 'Blenders', 'Kitchen blenders and mixers'],
        ['Home Use', 'Kitchen', 'Appliances', 'Microwaves', 'Microwave ovens'],
        ['Home Use', 'Kitchen', 'Cookware', '', 'Pots, pans, and cooking utensils'],
        ['', 'Fashion', 'Men Clothing', 'Shirts', 'Men dress and casual shirts'],
        ['', 'Fashion', 'Men Clothing', 'Trousers', 'Men trousers and pants'],
        ['', 'Fashion', 'Women Clothing', 'Dresses', 'Women dresses of all styles'],
    ]
    
    def get(self, request):
        file_format = request.query_params.get('format', 'xlsx').lower()
        
        if file_format == 'csv':
            return self._generate_csv()
        elif file_format in ('xlsx', 'xls', 'excel'):
            return self._generate_xlsx()
        else:
            return Response({
                'status': 'error',
                'message': 'Invalid format. Use ?format=csv or ?format=xlsx'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def _generate_csv(self):
        """Generate and return a CSV template file."""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="categories_upload_template.csv"'
        
        writer = csv.writer(response)
        writer.writerow(self.HEADERS)
        for row in self.EXAMPLE_ROWS:
            writer.writerow(row)
        
        return response
    
    def _generate_xlsx(self):
        """Generate and return an Excel template file with styling."""
        wb = Workbook()
        ws = wb.active
        ws.title = 'Categories Template'
        
        # Header styling
        header_font = Font(name='Calibri', bold=True, color='FFFFFF', size=12)
        header_fill = PatternFill(start_color='2E86AB', end_color='2E86AB', fill_type='solid')
        header_alignment = Alignment(horizontal='center', vertical='center')
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Write headers
        for col_idx, header in enumerate(self.HEADERS, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border
        
        # Example data styling
        example_font = Font(name='Calibri', italic=True, color='888888', size=11)
        example_fill = PatternFill(start_color='F5F5F5', end_color='F5F5F5', fill_type='solid')
        
        # Write example rows
        for row_idx, row_data in enumerate(self.EXAMPLE_ROWS, start=2):
            for col_idx, value in enumerate(row_data, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = example_font
                cell.fill = example_fill
                cell.border = thin_border
        
        # Set column widths
        column_widths = [20, 25, 25, 25, 40]
        for col_idx, width in enumerate(column_widths, start=1):
            ws.column_dimensions[chr(64 + col_idx)].width = width
        
        # Add instructions sheet
        instructions_ws = wb.create_sheet('Instructions')
        instructions = [
            ['BULK CATEGORY UPLOAD INSTRUCTIONS'],
            [''],
            ['Column Descriptions:'],
            ['category_group', 'Optional. Name of the category group (e.g., "Industries", "Home Use"). Groups help organize your mega menu.'],
            ['parent_category', 'Required. The top-level/root category name (e.g., "Electronics", "Fashion").'],
            ['subcategory', 'Optional. The subcategory under the parent (e.g., "Mobile Phones", "Laptops").'],
            ['child_category', 'Optional. The child category under the subcategory (e.g., "Smartphones", "Gaming Laptops").'],
            ['description', 'Optional. Description for the deepest category in the row.'],
            [''],
            ['Rules:'],
            ['1. Each row defines a path in the category hierarchy: Group > Parent > Subcategory > Child'],
            ['2. One parent can have MANY subcategories with MANY children each - just use multiple rows.'],
            ['3. parent_category is required in every row.'],
            ['4. Duplicate categories (matched by name) are automatically skipped.'],
            ['5. Delete the example rows before uploading your own data.'],
            ['6. Supported file formats: .csv, .xlsx, .xls'],
            [''],
            ['Example Hierarchy:'],
            ['Electronics (Parent)'],
            ['  ├── Mobile Phones (Subcategory)'],
            ['  │   ├── Smartphones (Child)'],
            ['  │   └── Feature Phones (Child)'],
            ['  └── Laptops (Subcategory)'],
            ['      └── Gaming Laptops (Child)'],
        ]
        
        title_font = Font(name='Calibri', bold=True, size=14, color='2E86AB')
        section_font = Font(name='Calibri', bold=True, size=12)
        normal_font = Font(name='Calibri', size=11)
        
        for row_idx, row_data in enumerate(instructions, start=1):
            for col_idx, value in enumerate(row_data, start=1):
                cell = instructions_ws.cell(row=row_idx, column=col_idx, value=value)
                if row_idx == 1:
                    cell.font = title_font
                elif value and value.endswith(':'):
                    cell.font = section_font
                else:
                    cell.font = normal_font
        
        instructions_ws.column_dimensions['A'].width = 25
        instructions_ws.column_dimensions['B'].width = 80
        
        # Save to response
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="categories_upload_template.xlsx"'
        wb.save(response)
        
        return response
