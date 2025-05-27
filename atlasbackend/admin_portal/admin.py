from django.contrib import admin
from .models import Permission, Role, UserRole
from django.utils.html import format_html
from django.urls import reverse

class PermissionAdmin(admin.ModelAdmin):
    list_display = ('name', 'codename', 'category', 'created_at', 'updated_at')
    list_filter = ('category', 'created_at')
    search_fields = ('name', 'codename', 'description')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (None, {
            'fields': ('name', 'codename', 'description', 'category')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    ordering = ('category', 'name')

class RoleAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_system_role', 'permission_count', 'permission_list', 'created_at', 'updated_at')
    list_filter = ('is_system_role', 'created_at')
    search_fields = ('name', 'description')
    readonly_fields = ('created_at', 'updated_at')
    filter_horizontal = ('permissions',)
    fieldsets = (
        (None, {
            'fields': ('name', 'description', 'is_system_role')
        }),
        ('Permissions', {
            'fields': ('permissions',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    ordering = ('name',)
    
    def permission_count(self, obj):
        """Display the number of permissions assigned to this role"""
        return obj.permissions.count()
    permission_count.short_description = "Permissions"
    
    def permission_list(self, obj):
        """Display a comma-separated list of the first few permissions"""
        permissions = obj.permissions.all()[:5]  # Get first 5 permissions
        if not permissions:
            return "-"
            
        permission_names = [p.name for p in permissions]
        more = ""
        if obj.permissions.count() > 5:
            more = f"... and {obj.permissions.count() - 5} more"
            
        return format_html("{} {}", ", ".join(permission_names), more)
    permission_list.short_description = "Permission List (sample)"

class UserRoleAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'is_active', 'assigned_by', 'effective_from', 'effective_until')
    list_filter = ('is_active', 'role', 'effective_from')
    search_fields = ('user__email', 'user__full_name', 'role__name')
    readonly_fields = ('created_at', 'updated_at', 'effective_from')
    raw_id_fields = ('user', 'assigned_by')
    autocomplete_fields = ('role',)
    fieldsets = (
        (None, {
            'fields': ('user', 'role', 'is_active')
        }),
        ('Assignment', {
            'fields': ('assigned_by', 'effective_until')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'effective_from'),
            'classes': ('collapse',)
        }),
    )
    ordering = ('-created_at',)
    
    def save_model(self, request, obj, form, change):
        """Set the assigned_by field to the current user if not already set"""
        if not change:  # Only for new objects
            if not obj.assigned_by:
                obj.assigned_by = request.user
        super().save_model(request, obj, form, change)

admin.site.register(Permission, PermissionAdmin)
admin.site.register(Role, RoleAdmin)
admin.site.register(UserRole, UserRoleAdmin)
