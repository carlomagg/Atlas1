from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

class CustomUserAdmin(UserAdmin):
    list_display = ('email', 'atlas_id', 'full_name', 'company_name', 'business_type', 'is_email_verified')
    search_fields = ('email', 'full_name', 'company_name', 'atlas_id')
    ordering = ('email',)
    
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Atlas Information', {'fields': ('atlas_id',)}),
        ('Personal info', {'fields': ('title', 'full_name', 'company_name', 'country', 'phone_number', 'business_type')}),
        ('Verification', {'fields': ('is_email_verified', 'otp', 'otp_created_at')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password1', 'password2', 'title', 'full_name', 'company_name', 
                      'country', 'phone_number', 'business_type'),
        }),
    )

admin.site.register(User, CustomUserAdmin)
