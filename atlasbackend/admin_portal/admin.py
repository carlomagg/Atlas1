from django.contrib import admin
from .models import Permission, Role, UserRole, ContactAdmin, QuickGuide, RichTextImage
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone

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

class ContactAdminAdmin(admin.ModelAdmin):
    list_display = (
        'full_name', 'email_address', 'company_name', 'country_region', 
        'status', 'business_purposes_summary', 'created_at', 'responded_at'
    )
    list_filter = ('status', 'country_region', 'created_at', 'responded_at')
    search_fields = ('full_name', 'email_address', 'company_name', 'comments')
    readonly_fields = ('created_at', 'updated_at', 'business_purposes_display')
    raw_id_fields = ('admin_responder',)
    
    fieldsets = (
        ('Contact Information', {
            'fields': ('full_name', 'company_name', 'email_address', 'country_region')
        }),
        ('Business Purpose', {
            'fields': ('business_purposes', 'business_purposes_display')
        }),
        ('Message', {
            'fields': ('comments',)
        }),
        ('Admin Response', {
            'fields': ('status', 'admin_response', 'admin_responder', 'responded_at')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    ordering = ('-created_at',)
    
    def business_purposes_summary(self, obj):
        """Display a summary of business purposes"""
        if not obj.business_purposes:
            return "-"
        
        purposes = obj.business_purposes_display
        if len(purposes) <= 2:
            return ", ".join(purposes)
        else:
            return f"{', '.join(purposes[:2])} +{len(purposes)-2} more"
    
    business_purposes_summary.short_description = "Business Purposes"
    
    def save_model(self, request, obj, form, change):
        """Set admin responder when admin response is added"""
        if change and 'admin_response' in form.changed_data and obj.admin_response:
            if not obj.admin_responder:
                obj.admin_responder = request.user
            if not obj.responded_at:
                from django.utils import timezone
                obj.responded_at = timezone.now()
        super().save_model(request, obj, form, change)
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        return super().get_queryset(request).select_related('admin_responder')


class QuickGuideAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'guide_type', 'file_type', 'status', 'order', 'is_featured', 
        'is_beginner_friendly', 'view_count', 'download_count', 
        'created_by', 'created_at'
    )
    list_filter = (
        'guide_type', 'file_type', 'status', 'is_featured', 
        'is_beginner_friendly', 'created_at'
    )
    search_fields = ('title', 'description', 'tags', 'original_filename')
    readonly_fields = (
        'view_count', 'download_count', 'created_by', 'updated_by', 
        'created_at', 'updated_at', 'file_size', 'original_filename',
        'file_url', 'file_extension', 'formatted_file_size'
    )
    filter_horizontal = ()
    list_editable = ('status', 'is_featured', 'is_beginner_friendly', 'order')
    list_per_page = 25
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'description', 'guide_type', 'order')
        }),
        ('File Information', {
            'fields': (
                'file', 'file_type', 'file_url', 'file_size', 
                'formatted_file_size', 'original_filename', 'file_extension'
            )
        }),
        ('Organization & Visibility', {
            'fields': ('tags', 'status', 'is_featured', 'is_beginner_friendly')
        }),
        ('Analytics', {
            'fields': ('view_count', 'download_count'),
            'classes': ('collapse',)
        }),
        ('Admin Information', {
            'fields': ('created_by', 'updated_by', 'published_at'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        """Set created_by and updated_by fields"""
        if not change:  # Creating new object
            obj.created_by = request.user
        else:  # Updating existing object
            obj.updated_by = request.user
            
        # Set published_at if status is being changed to published
        if obj.status == 'published' and not obj.published_at:
            obj.published_at = timezone.now()
            
        super().save_model(request, obj, form, change)
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        return super().get_queryset(request).select_related('created_by', 'updated_by')
    
    def file_url(self, obj):
        """Display file URL as a clickable link"""
        if obj.file_url:
            return format_html(
                '<a href="{}" target="_blank">View File</a>',
                obj.file_url
            )
        return "No file"
    file_url.short_description = "File URL"
    
    def formatted_file_size(self, obj):
        """Display formatted file size"""
        return obj.formatted_file_size
    formatted_file_size.short_description = "File Size"


@admin.register(RichTextImage)
class RichTextImageAdmin(admin.ModelAdmin):
    """
    Admin interface for Rich Text Images
    """
    list_display = (
        'id', 'original_filename', 'uploader_info', 'dimensions', 
        'formatted_file_size', 'usage_count', 'uploaded_at', 'is_active'
    )
    list_filter = (
        'is_active', 'format', 'uploaded_at', 'uploaded_by'
    )
    search_fields = (
        'original_filename', 'public_id', 'uploaded_by__company_name', 
        'uploaded_by__email', 'ip_address'
    )
    readonly_fields = (
        'image_preview', 'image_url', 'public_id', 'file_size', 
        'width', 'height', 'format', 'uploaded_at', 'ip_address',
        'formatted_file_size', 'dimensions'
    )
    ordering = ['-uploaded_at']
    date_hierarchy = 'uploaded_at'
    
    fieldsets = (
        ('Image Information', {
            'fields': (
                'image_preview', 'original_filename', 'image_url', 
                'public_id', 'format'
            )
        }),
        ('Dimensions & Size', {
            'fields': (
                'width', 'height', 'dimensions', 'file_size', 'formatted_file_size'
            )
        }),
        ('Upload Details', {
            'fields': (
                'uploaded_by', 'uploaded_at', 'ip_address'
            )
        }),
        ('Usage Tracking', {
            'fields': (
                'usage_count', 'last_used', 'is_active'
            )
        }),
    )
    
    actions = ['mark_active', 'mark_inactive', 'reset_usage_count']
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        return super().get_queryset(request).select_related('uploaded_by')
    
    def uploader_info(self, obj):
        """Display uploader information"""
        if obj.uploaded_by:
            return f"{obj.uploaded_by.company_name} ({obj.uploaded_by.email})"
        return "Anonymous"
    uploader_info.short_description = "Uploaded By"
    uploader_info.admin_order_field = 'uploaded_by__company_name'
    
    def image_preview(self, obj):
        """Display image preview"""
        if obj.image_url:
            return format_html(
                '<img src="{}" style="max-width: 200px; max-height: 200px; border: 1px solid #ddd; border-radius: 4px;" /><br>'
                '<a href="{}" target="_blank">View Full Size</a>',
                obj.image_url, obj.image_url
            )
        return "No image"
    image_preview.short_description = "Preview"
    
    def formatted_file_size(self, obj):
        """Display formatted file size"""
        return obj.formatted_file_size
    formatted_file_size.short_description = "File Size"
    formatted_file_size.admin_order_field = 'file_size'
    
    def dimensions(self, obj):
        """Display image dimensions"""
        return obj.dimensions
    dimensions.short_description = "Dimensions"
    
    # Admin actions
    def mark_active(self, request, queryset):
        """Mark selected images as active"""
        updated = queryset.update(is_active=True)
        self.message_user(request, f'{updated} images marked as active.')
    mark_active.short_description = "Mark selected images as active"
    
    def mark_inactive(self, request, queryset):
        """Mark selected images as inactive"""
        updated = queryset.update(is_active=False)
        self.message_user(request, f'{updated} images marked as inactive.')
    mark_inactive.short_description = "Mark selected images as inactive"
    
    def reset_usage_count(self, request, queryset):
        """Reset usage count for selected images"""
        updated = queryset.update(usage_count=0, last_used=None)
        self.message_user(request, f'Usage count reset for {updated} images.')
    reset_usage_count.short_description = "Reset usage count"


admin.site.register(Permission, PermissionAdmin)
admin.site.register(Role, RoleAdmin)
admin.site.register(UserRole, UserRoleAdmin)
admin.site.register(ContactAdmin, ContactAdminAdmin)
admin.site.register(QuickGuide, QuickGuideAdmin)
