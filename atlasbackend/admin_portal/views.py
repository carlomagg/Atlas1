from django.shortcuts import render
from rest_framework import viewsets, status, generics, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import action
from django.contrib.auth import get_user_model
from django.db import transaction
from django.conf import settings
from django.core.mail import send_mail
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework import serializers
from django.utils import timezone
from django.db import models
import random
from datetime import datetime, timedelta

from .models import Permission, Role, UserRole
from .serializers import (
    PermissionSerializer, PermissionListSerializer,
    RoleSerializer, RoleListSerializer, 
    UserRoleSerializer, AdminUserCreateSerializer, 
    UserToAdminSerializer, UserCreatedByAdminSerializer,
    UserPermissionsSerializer
)
from .permissions import IsAdmin, HasAdminPermission, HasSpecificPermission
from accounts.models import PreRegistration, AgentApplication, BusinessVerification
from accounts.views import generate_otp, send_otp_email
from accounts.serializers import UserSerializer, AdminUserSerializer, DetailedAgentSerializer, BusinessVerificationDetailSerializer, BusinessVerificationListSerializer
from products.models import ProductRequest

User = get_user_model()

# Permission management views
class PermissionViewSet(viewsets.ModelViewSet):
    """
    API endpoint for managing permissions
    """
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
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
                    # Assuming there's a business_type field in User or a related model
                    business_types = User.objects.values('profile__business_type').annotate(
                        count=Count('id')
                    ).exclude(profile__business_type__isnull=True).exclude(profile__business_type='').order_by('-count')
                    
                    labels = [bt['profile__business_type'] for bt in business_types]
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
