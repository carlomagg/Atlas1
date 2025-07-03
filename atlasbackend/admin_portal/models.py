from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

class Permission(models.Model):
    """
    Permission model defines what actions can be performed in the system.
    """
    CATEGORY_CHOICES = [
        ('USER', 'User Management'),
        ('CONTENT', 'Content Management'),
        ('SETTINGS', 'Settings Management'),
        ('REPORTS', 'Reports Management'),
        ('OTHER', 'Other')
    ]
    
    name = models.CharField(max_length=100, unique=True)
    codename = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='OTHER')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
        
    class Meta:
        ordering = ['category', 'name']


class Role(models.Model):
    """
    Role model assigns a collection of permissions to users.
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    permissions = models.ManyToManyField(Permission, related_name='roles')
    is_system_role = models.BooleanField(default=False, help_text='Indicates if this is a system-defined role that cannot be modified')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
        
    class Meta:
        ordering = ['name']


class UserRole(models.Model):
    """
    UserRole model maps roles to users with an effective date range.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_roles')
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='user_roles')
    assigned_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='assigned_roles')
    effective_from = models.DateTimeField(auto_now_add=True)
    effective_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.email} - {self.role.name}"
        
    class Meta:
        unique_together = ('user', 'role')
        ordering = ['user', 'role']
