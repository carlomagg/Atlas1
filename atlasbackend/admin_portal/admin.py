from django.contrib import admin
from .models import Permission, Role, UserRole, ContactAdmin, QuickGuide, RichTextImage
from django.utils.html import format_html
from django.urls import reverse, path
from django.utils import timezone
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import get_user_model
from django import forms
from django.core.mail import send_mail
from django.conf import settings
import random
import string

User = get_user_model()

class PermissionAdmin(admin.ModelAdmin):
    """
    Read-only admin interface for permissions.
    Permissions should only be created by developers via code/migrations.
    """
    list_display = ('name', 'codename', 'category', 'description_short', 'created_at')
    list_filter = ('category', 'created_at')
    search_fields = ('name', 'codename', 'description')
    readonly_fields = ('name', 'codename', 'description', 'category', 'created_at', 'updated_at')
    fieldsets = (
        ('Permission Details', {
            'fields': ('name', 'codename', 'description', 'category'),
            'description': 'Permissions are read-only. They can only be created by developers via code/migrations.'
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    ordering = ('category', 'name')
    
    def description_short(self, obj):
        """Show shortened description"""
        if obj.description:
            return obj.description[:50] + '...' if len(obj.description) > 50 else obj.description
        return '-'
    description_short.short_description = "Description"
    
    def has_add_permission(self, request):
        """Disable add permission - permissions should be created via code"""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Disable delete permission - permissions should be managed via code"""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Disable change permission - permissions should be managed via code"""
        return False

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


# Admin Registration Form
class AdminRegistrationForm(forms.Form):
    """Form for registering new admin users from Django admin"""
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'vTextField', 'size': '40'})
    )
    full_name = forms.CharField(
        max_length=255,
        required=True,
        widget=forms.TextInput(attrs={'class': 'vTextField', 'size': '40'})
    )
    roles = forms.ModelMultipleChoiceField(
        queryset=Role.objects.all(),
        required=True,
        widget=forms.CheckboxSelectMultiple,
        help_text="Select at least one role for the new admin"
    )
    title = forms.ChoiceField(
        choices=User.TITLE_CHOICES,
        initial='MR',
        required=False,
        widget=forms.Select(attrs={'class': 'vTextField'})
    )
    company_name = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'class': 'vTextField', 'size': '40'})
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'vTextField', 'size': '40'})
    )
    country = forms.CharField(
        max_length=2,
        initial='NG',
        required=False,
        widget=forms.TextInput(attrs={'class': 'vTextField', 'size': '5'})
    )
    business_type = forms.ChoiceField(
        choices=User.BUSINESS_TYPES,
        initial='SERVICE_PROVIDER',
        required=False,
        widget=forms.Select(attrs={'class': 'vTextField'})
    )
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("A user with this email already exists.")
        return email.lower()


# Custom Admin Site Configuration
class AdminPortalAdminSite(admin.AdminSite):
    """Custom admin site with admin registration functionality"""
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('register-admin/', self.admin_view(self.register_admin_view), name='register_admin'),
        ]
        return custom_urls + urls
    
    def register_admin_view(self, request):
        """View for registering new admin users"""
        if not request.user.is_authenticated or not (request.user.is_superuser or request.user.is_admin):
            messages.error(request, "You don't have permission to access this page.")
            return redirect('admin:index')
        
        if request.method == 'POST':
            form = AdminRegistrationForm(request.POST)
            if form.is_valid():
                try:
                    # Generate temporary password
                    temp_password = ''.join(random.choices(
                        string.ascii_letters + string.digits + string.punctuation, k=12
                    ))
                    
                    # Generate unique Atlas ID
                    from accounts.utils import generate_unique_atlas_id
                    atlas_id = generate_unique_atlas_id(User)
                    
                    # Create admin user
                    user = User.objects.create_user(
                        email=form.cleaned_data['email'],
                        username=form.cleaned_data['email'],
                        password=temp_password,
                        full_name=form.cleaned_data['full_name'],
                        title=form.cleaned_data.get('title', 'MR'),
                        company_name=form.cleaned_data.get('company_name', ''),
                        phone_number=form.cleaned_data.get('phone_number', ''),
                        country=form.cleaned_data.get('country', 'NG'),
                        business_type=form.cleaned_data.get('business_type', 'SERVICE_PROVIDER'),
                        atlas_id=atlas_id,
                        is_admin=True,
                        is_staff=True,
                        is_email_verified=True
                    )
                    
                    # Assign roles
                    roles = form.cleaned_data['roles']
                    for role in roles:
                        UserRole.objects.create(
                            user=user,
                            role=role,
                            assigned_by=request.user,
                            is_active=True
                        )
                    
                    # Send welcome email
                    try:
                        role_names = ', '.join([role.name for role in roles])
                        # Use FRONTEND_URL automatically (same as referral links)
                        frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173')
                        login_url = f"{frontend_url}/admin/login"
                        
                        subject = 'Welcome to Atlas Admin Dashboard - Your Account Details'
                        message = f'''Hello {user.full_name},

Your admin account has been created by {request.user.full_name or request.user.email}.

Login Details:
--------------
Email: {user.email}
Temporary Password: {temp_password}
Atlas ID: {atlas_id}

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
                        
                        send_mail(
                            subject=subject,
                            message=message,
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            recipient_list=[user.email],
                            fail_silently=False
                        )
                        
                        messages.success(
                            request, 
                            f'Admin user {user.email} created successfully! '
                            f'Welcome email sent with login details.'
                        )
                    except Exception as e:
                        messages.warning(
                            request,
                            f'Admin user {user.email} created successfully, '
                            f'but email failed to send: {str(e)}'
                        )
                    
                    return redirect('admin:index')
                    
                except Exception as e:
                    messages.error(request, f'Error creating admin user: {str(e)}')
        else:
            form = AdminRegistrationForm()
        
        context = {
            'form': form,
            'title': 'Register New Admin User',
            'site_title': admin.site.site_title,
            'site_header': admin.site.site_header,
            'has_permission': True,
        }
        
        return render(request, 'admin/register_admin.html', context)


# Override the default admin site
# Note: This is commented out to avoid conflicts. Uncomment if you want to replace the default admin site
# admin.site = AdminPortalAdminSite(name='admin')

# Add custom URL to existing admin site
from django.contrib.admin import site as admin_site

def get_admin_urls(original_get_urls):
    """Wrapper to add custom URLs to admin site"""
    def get_urls():
        urls = original_get_urls()
        from django.urls import path
        custom_urls = [
            path('register-admin/', admin_site.admin_view(register_admin_view), name='register_admin'),
        ]
        return custom_urls + urls
    return get_urls

def register_admin_view(request):
    """View for registering new admin users"""
    if not request.user.is_authenticated or not (request.user.is_superuser or request.user.is_admin):
        messages.error(request, "You don't have permission to access this page.")
        return redirect('admin:index')
    
    if request.method == 'POST':
        form = AdminRegistrationForm(request.POST)
        if form.is_valid():
            try:
                # Generate temporary password
                temp_password = ''.join(random.choices(
                    string.ascii_letters + string.digits + string.punctuation, k=12
                ))
                
                # Generate unique Atlas ID
                from accounts.utils import generate_unique_atlas_id
                atlas_id = generate_unique_atlas_id(User)
                
                # Create admin user
                user = User.objects.create_user(
                    email=form.cleaned_data['email'],
                    username=form.cleaned_data['email'],
                    password=temp_password,
                    full_name=form.cleaned_data['full_name'],
                    title=form.cleaned_data.get('title', 'MR'),
                    company_name=form.cleaned_data.get('company_name', ''),
                    phone_number=form.cleaned_data.get('phone_number', ''),
                    country=form.cleaned_data.get('country', 'NG'),
                    business_type=form.cleaned_data.get('business_type', 'SERVICE_PROVIDER'),
                    atlas_id=atlas_id,
                    is_admin=True,
                    is_staff=True,
                    is_email_verified=True
                )
                
                # Assign roles
                roles = form.cleaned_data['roles']
                for role in roles:
                    UserRole.objects.create(
                        user=user,
                        role=role,
                        assigned_by=request.user,
                        is_active=True
                    )
                
                # Send welcome email
                try:
                    role_names = ', '.join([role.name for role in roles])
                    # Use FRONTEND_URL automatically (same as referral links)
                    frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173')
                    login_url = f"{frontend_url}/admin/login"
                    
                    subject = 'Welcome to Atlas Admin Dashboard - Your Account Details'
                    message = f'''Hello {user.full_name},

Your admin account has been created by {request.user.full_name or request.user.email}.

Login Details:
--------------
Email: {user.email}
Temporary Password: {temp_password}
Atlas ID: {atlas_id}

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
                    
                    send_mail(
                        subject=subject,
                        message=message,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[user.email],
                        fail_silently=False
                    )
                    
                    messages.success(
                        request, 
                        f'Admin user {user.email} created successfully! '
                        f'Welcome email sent with login details.'
                    )
                except Exception as e:
                    messages.warning(
                        request,
                        f'Admin user {user.email} created successfully, '
                        f'but email failed to send: {str(e)}'
                    )
                
                return redirect('admin:index')
                
            except Exception as e:
                messages.error(request, f'Error creating admin user: {str(e)}')
    else:
        form = AdminRegistrationForm()
    
    context = {
        'form': form,
        'title': 'Register New Admin User',
        'site_title': admin_site.site_title,
        'site_header': admin_site.site_header,
        'has_permission': True,
    }
    
    return render(request, 'admin/register_admin.html', context)

# Add the custom URL to the admin site
admin_site.get_urls = get_admin_urls(admin_site.get_urls)
