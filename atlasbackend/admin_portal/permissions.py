from rest_framework import permissions
from .models import UserRole, Permission

class IsAdmin(permissions.BasePermission):
    """
    Permission check for admin users.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_admin


class HasAdminPermission:
    """
    Permission check for users with specific admin permission(s).
    Factory class that creates a custom permission class for checking
    specific admin permissions.
    """
    def __new__(cls, required_permission_codenames):
        if isinstance(required_permission_codenames, str):
            required_permission_codenames = [required_permission_codenames]
            
        class HasSpecificAdminPermission(permissions.BasePermission):
            def has_permission(self, request, view):
                if not request.user.is_authenticated:
                    return False
                
                if request.user.is_superuser:
                    return True
                    
                if not request.user.is_admin:
                    return False
                    
                # Get all permissions for this user through their active roles
                user_roles = UserRole.objects.filter(user=request.user, is_active=True)
                if not user_roles.exists():
                    return False
                    
                # Get all permission codenames from the user's roles
                user_permissions = Permission.objects.filter(
                    roles__in=[role.role for role in user_roles]
                ).values_list('codename', flat=True).distinct()
                
                # Check if any of the required permissions are in the user's permissions
                for required_permission in required_permission_codenames:
                    if required_permission in user_permissions:
                        return True
                        
                return False
                
        return HasSpecificAdminPermission


class HasSpecificPermission:
    """
    Permission check for users with specific permission(s).
    Factory class that creates a custom permission class for checking
    specific permissions without requiring admin status.
    
    This allows users with specific roles to access certain features
    without needing to have the is_admin flag set to True.
    """
    def __new__(cls, required_permission_codenames):
        if isinstance(required_permission_codenames, str):
            required_permission_codenames = [required_permission_codenames]
            
        class HasSpecificRolePermission(permissions.BasePermission):
            def has_permission(self, request, view):
                if not request.user.is_authenticated:
                    return False
                
                if request.user.is_superuser:
                    return True
                
                # Get all permissions for this user through their active roles
                user_roles = UserRole.objects.filter(user=request.user, is_active=True)
                if not user_roles.exists():
                    return False
                    
                # Get all permission codenames from the user's roles
                user_permissions = Permission.objects.filter(
                    roles__in=[role.role for role in user_roles]
                ).values_list('codename', flat=True).distinct()
                
                # Check if any of the required permissions are in the user's permissions
                for required_permission in required_permission_codenames:
                    if required_permission in user_permissions:
                        return True
                        
                return False
                
        return HasSpecificRolePermission


def user_has_permission(user, permission_codename):
    """
    Utility function to check if a user has a specific permission.
    """
    if not user.is_authenticated:
        return False
        
    if user.is_superuser:
        return True
        
    if not user.is_admin:
        return False
        
    user_roles = UserRole.objects.filter(user=user, is_active=True)
    if not user_roles.exists():
        return False
        
    # Check if the permission exists in any of the user's roles
    has_permission = Permission.objects.filter(
        roles__in=[role.role for role in user_roles],
        codename=permission_codename
    ).exists()
    
    return has_permission


def user_has_specific_permission(user, permission_codename):
    """
    Utility function to check if a user has a specific permission,
    without requiring admin status.
    """
    if not user.is_authenticated:
        return False
        
    if user.is_superuser:
        return True
        
    user_roles = UserRole.objects.filter(user=user, is_active=True)
    if not user_roles.exists():
        return False
        
    # Check if the permission exists in any of the user's roles
    has_permission = Permission.objects.filter(
        roles__in=[role.role for role in user_roles],
        codename=permission_codename
    ).exists()
    
    return has_permission 