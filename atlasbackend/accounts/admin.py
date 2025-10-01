from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.core.exceptions import ValidationError
from django import forms
from django.urls import reverse
from django.utils.html import format_html
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.db import models
from .models import (
    User, PreRegistration, AgentApplication, BusinessVerification, 
    BusinessOwner, ReferralEarning, Subscriber, ReferralSettings
)
from .utils import generate_unique_atlas_id, generate_referral_code
from django.contrib import messages
from admin_portal.models import Role, UserRole
from .forms import UserChangeForm, UserCreationForm

def promote_to_admin(modeladmin, request, queryset):
    """
    Admin action to promote regular users to admin status
    """
    # Get default admin role
    try:
        admin_role = Role.objects.get(name="Admin Manager")
    except Role.DoesNotExist:
        try:
            # Try to get any available role if Admin Manager doesn't exist
            admin_role = Role.objects.filter(is_system_role=True).first()
            if not admin_role:
                admin_role = Role.objects.first()
        except:
            messages.error(request, "No roles found to assign to the promoted admin.")
            return

    # Count how many users were successfully promoted
    promoted_count = 0
    
    for user in queryset:
        if user.is_admin:
            # Skip users that are already admins
            continue
            
        # Set admin flag
        user.is_admin = True
        user.save()
        
        # Assign admin role if it doesn't already exist
        if not UserRole.objects.filter(user=user, role=admin_role).exists():
            UserRole.objects.create(
                user=user,
                role=admin_role,
                assigned_by=request.user,
                is_active=True
            )
        
        promoted_count += 1
    
    if promoted_count > 0:
        messages.success(request, f"{promoted_count} user(s) successfully promoted to admin status with '{admin_role.name}' role.")
    else:
        messages.info(request, "No users were promoted. They may already be admins.")

promote_to_admin.short_description = "Promote selected users to admin status"

# Business verification actions
def approve_business_verifications(modeladmin, request, queryset):
    """
    Admin action to approve selected business verification applications
    """
    approved_count = 0
    
    for verification in queryset.filter(status='PENDING'):
        # Update verification status
        verification.status = 'APPROVED'
        verification.processed_at = timezone.now()
        verification.processed_by = request.user
        
        # Update user business verification status
        user = verification.user
        user.business_verification_status = 'VERIFIED'
        user.business_verified_at = timezone.now()
        user.business_verified_by = request.user
        
        # Save changes
        user.save()
        verification.save()
        
        # Send notification email to user
        try:
            from django.core.mail import send_mail
            from django.conf import settings
            
            subject = "Your Business Verification has been Approved"
            message = f"""
            Congratulations {user.full_name}!
            
            Your business verification for {verification.company_legal_name} has been approved.
            You can now access all verified business features on the platform.
            
            Thank you for your cooperation.
            
            Regards,
            The Atlas Team
            """
            
            from_email = settings.DEFAULT_FROM_EMAIL
            recipient_list = [user.email]
            send_mail(subject, message, from_email, recipient_list, fail_silently=True)
        except Exception as e:
            # Log the error but continue processing
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to send approval email: {e}")
        
        approved_count += 1
    
    if approved_count > 0:
        messages.success(request, f"{approved_count} business verification(s) successfully approved.")
    else:
        messages.info(request, "No pending verifications were found to approve.")

approve_business_verifications.short_description = "Approve selected business verifications"

def reject_business_verifications(modeladmin, request, queryset):
    """
    Admin action to reject selected business verifications
    """
    # We can only process a rejection if a reason is provided
    # The admin will need to use the change form to add a rejection reason
    pending_count = queryset.filter(status='PENDING').count()
    if pending_count > 0:
        messages.warning(request, f"Please edit each verification individually to provide a rejection reason. {pending_count} pending verification(s) found.")
    else:
        messages.info(request, "No pending verifications were found to reject.")

reject_business_verifications.short_description = "Reject selected business verifications (requires editing to add reason)"

# Agent related actions
def approve_agent_applications(modeladmin, request, queryset):
    """
    Admin action to approve selected agent applications
    """
    approved_count = 0
    
    for application in queryset.filter(status='PENDING'):
        # Update application status
        application.status = 'APPROVED'
        application.processed_at = timezone.now()
        application.processed_by = request.user
        
        # Update user agent status
        user = application.user
        user.is_agent = True
        user.is_agent_active = True
        user.agent_approved_at = timezone.now()
        user.agent_approved_by = request.user
        
        # Copy state from agent application to user profile for chat room registration
        if application.state:
            user.state = application.state
        
        # Set referrer if applicable
        if application.created_by and application.created_by.is_agent and application.created_by != user:
            user.agent_referred_by = application.created_by
        
        # Save changes
        user.save()
        application.save()
        
        # Send notification email to user
        try:
            from django.core.mail import send_mail
            from django.conf import settings
            
            subject = "Your Agent Application has been Approved"
            message = f"""
            Congratulations {application.first_name} {application.last_name}!
            
            Your application to become an Atlas agent has been approved.
            You can now log in to your account and start using agent features.
            
            Thank you for joining our agent network.
            
            Regards,
            The Atlas Team
            """
            
            from_email = settings.DEFAULT_FROM_EMAIL
            recipient_list = [application.email]
            send_mail(subject, message, from_email, recipient_list, fail_silently=True)
        except Exception as e:
            # Log the error but continue processing
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to send approval email: {e}")
        
        approved_count += 1
    
    if approved_count > 0:
        messages.success(request, f"{approved_count} agent application(s) successfully approved.")
    else:
        messages.info(request, "No pending applications were found to approve.")

approve_agent_applications.short_description = "Approve selected agent applications"

def reject_agent_applications(modeladmin, request, queryset):
    """
    Admin action to reject selected agent applications
    """
    # We can only process a rejection if a reason is provided
    # The admin will need to use the change form to add a rejection reason
    pending_count = queryset.filter(status='PENDING').count()
    if pending_count > 0:
        messages.warning(request, f"Please edit each application individually to provide a rejection reason. {pending_count} pending application(s) found.")
    else:
        messages.info(request, "No pending applications were found to reject.")

reject_agent_applications.short_description = "Reject selected agent applications (requires editing to add reason)"

# Inline for showing agent applications in the User admin
class AgentApplicationInline(admin.TabularInline):
    model = AgentApplication
    fk_name = 'user'  # Specify which foreign key to use
    extra = 0
    fields = ('status', 'first_name', 'last_name', 'state', 'submitted_at', 'processed_at', 'processed_by')
    readonly_fields = ('status', 'first_name', 'last_name', 'state', 'submitted_at', 'processed_at', 'processed_by')
    can_delete = False
    max_num = 0  # Don't allow adding new applications through this inline
    verbose_name_plural = 'Agent Applications History'
    
    def has_add_permission(self, request, obj=None):
        return False

# Inline for showing business verifications in the User admin
class BusinessVerificationInline(admin.TabularInline):
    model = BusinessVerification
    fk_name = 'user'  # Specify which foreign key to use
    extra = 0
    fields = ('status', 'company_legal_name', 'submitted_at', 'processed_at', 'processed_by')
    readonly_fields = ('status', 'company_legal_name', 'submitted_at', 'processed_at', 'processed_by')
    can_delete = False
    max_num = 0  # Don't allow adding new verifications through this inline
    verbose_name_plural = 'Business Verification History'
    
    def has_add_permission(self, request, obj=None):
        return False

# Inline for showing business owners in the business verification admin
class BusinessOwnerInline(admin.StackedInline):
    model = BusinessOwner
    extra = 0
    readonly_fields = ('photo_id_preview',)
    fields = ('ownership_percentage', 'phone_number', 'date_of_birth', 
              'country_of_citizenship', 'national_id_number', 'country_of_residence',
              'home_address', 'state', 'relationship_to_company', 'local_government',
              'city', 'photo_id', 'photo_id_preview')
    
    def photo_id_preview(self, obj):
        if obj.photo_id:
            return mark_safe(f'<a href="{obj.photo_id.url}" target="_blank"><img src="{obj.photo_id.url}" width="200" /></a>')
        return "No photo ID uploaded"
    photo_id_preview.short_description = "Photo ID Preview"

class ReferralEarningAdmin(admin.ModelAdmin):
    list_display = ('agent', 'referred_user', 'earning_type', 'amount', 'payment_status', 'subscription_reference', 'earning_percentage', 'created_at', 'paid_at')
    list_filter = ('earning_type', 'payment_status', 'created_at', 'paid_at')
    search_fields = ('agent__email', 'referred_user__email', 'agent__atlas_id', 'referred_user__atlas_id', 'referral_code_used', 'subscription_reference')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
    
    fieldsets = (
        ('Referral Information', {
            'fields': ('agent', 'referred_user', 'earning_type')
        }),
        ('Subscription Details', {
            'fields': ('subscription_reference', 'subscription_amount', 'earning_percentage'),
            'classes': ('collapse',),
        }),
        ('Referral Tracking', {
            'fields': ('referral_code_used',),
            'classes': ('collapse',),
        }),
        ('Payment Details', {
            'fields': ('amount', 'payment_status', 'paid_at', 'transaction_reference')
        }),
        ('Additional Info', {
            'fields': ('description',),
            'classes': ('collapse',),
        }),
        ('Timestamps', {
            'fields': ('created_at',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        if 'payment_status' in form.changed_data:
            if obj.payment_status == 'PAID' and not obj.paid_at:
                obj.paid_at = timezone.now()
        super().save_model(request, obj, form, change)

class ReferralInline(admin.TabularInline):
    model = ReferralEarning
    fk_name = 'agent'  # Specify that we want to show referrals where the user is the agent
    extra = 0
    readonly_fields = ('earning_type', 'amount', 'payment_status', 'created_at')
    can_delete = False
    
    def has_add_permission(self, request, obj=None):
        return False

@admin.register(AgentApplication)
class AgentApplicationAdmin(admin.ModelAdmin):
    list_display = ('user', 'first_name', 'last_name', 'state', 'status', 'submitted_at', 'processed_at')
    list_filter = ('status', 'state', 'submitted_at', 'processed_at')
    search_fields = ('user__email', 'first_name', 'last_name', 'email', 'state')
    readonly_fields = ('submitted_at',)
    actions = [approve_agent_applications, reject_agent_applications]

    fieldsets = (
        ('Application Information', {
            'fields': ('user', 'first_name', 'last_name', 'phone_number', 'email', 'address', 'state', 'referral_code_used')
        }),
        ('Bank Information', {
            'fields': ('bank_name', 'account_number')
        }),
        ('ID Verification', {
            'fields': ('id_type', 'id_number', 'id_document')
        }),
        ('Status', {
            'fields': ('status', 'submitted_at', 'processed_at', 'processed_by', 'rejection_reason')
        }),
    )

@admin.register(BusinessVerification)
class BusinessVerificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'company_legal_name', 'status', 'submitted_at', 'processed_at')
    list_filter = ('status', 'submitted_at', 'processed_at')
    search_fields = ('user__email', 'company_legal_name')
    readonly_fields = ('submitted_at',)
    actions = [approve_business_verifications, reject_business_verifications]
    inlines = [BusinessOwnerInline]

    fieldsets = (
        ('Business Information', {
            'fields': ('user', 'company_legal_name', 'industry', 'custom_industry', 'company_registration_number', 'incorporation_type')
        }),
        ('Address Information', {
            'fields': ('company_address', 'state', 'local_government', 'city')
        }),
        ('Business Details', {
            'fields': ('products_description', 'certificate_of_incorporation')
        }),
        ('Applicant Information', {
            'fields': ('are_you_an_owner_of_this_business', 'relationship_to_company', 'date_of_birth',
                      'country_of_citizenship', 'national_id_number', 'country_of_residence',
                      'home_address', 'applicant_state', 'applicant_local_government', 'applicant_city',
                      'photo_id')
        }),
        ('Status', {
            'fields': ('status', 'submitted_at', 'processed_at', 'processed_by', 'rejection_reason')
        }),
    )

from companies.models import Company

class CompanyInline(admin.StackedInline):
    model = Company
    can_delete = False
    verbose_name_plural = 'Company Information'
    extra = 0

class CustomUserAdmin(BaseUserAdmin):
    form = UserChangeForm
    add_form = UserCreationForm

    list_display = ('email', 'atlas_id', 'full_name', 'business_type', 'state', 'referral_code', 'is_admin', 'is_agent', 'is_agent_active', 
                   'is_super_agent', 'business_verification_status', 'total_earnings', 'is_active', 'is_staff')
    list_filter = ('business_type', 'is_admin', 'is_agent', 'is_agent_active', 'is_super_agent', 'business_verification_status', 'country', 'state',
                  'is_active', 'is_staff')
    search_fields = ('email', 'atlas_id', 'full_name', 'phone_number')
    ordering = ('email',)
    actions = [promote_to_admin]  # Add the promote to admin action

    fieldsets = (
        ('User Information', {
            'fields': ('email', 'password', 'atlas_id', 'full_name', 'business_type', 'phone_number', 'country', 'state', 'profile_image')
        }),
        ('Admin Status', {
            'fields': ('is_admin',),
            'description': 'Admin privileges for this user'
        }),
        ('Agent Information', {
            'fields': ('is_agent', 'is_agent_active', 'is_super_agent', 'referral_code', 'super_agent', 'can_use_super_agent_code'),
            'classes': ('collapse',),
            'description': 'Agent-specific settings and information'
        }),
        ('Referral Statistics', {
            'fields': ('total_earnings', 'referred_users_count'),
            'classes': ('collapse',),
            'description': 'Overview of referral performance'
        }),
        ('Business Verification', {
            'fields': ('business_verification_status', 'business_verified_at', 'business_verified_by'),
            'classes': ('collapse',),
            'description': 'Business verification status and audit info'
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions'),
            'classes': ('collapse',),
            'description': 'User permissions and access settings'
        }),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'full_name', 'password1', 'password2', 'is_agent', 'country', 'state', 'profile_image'),
        }),
    )

    readonly_fields = ('atlas_id', 'referral_code', 'total_earnings', 'referred_users_count', 'business_verified_at', 'business_verified_by')
    inlines = [CompanyInline, ReferralInline, AgentApplicationInline, BusinessVerificationInline]

    
    def total_earnings(self, obj):
        total = ReferralEarning.objects.filter(agent=obj, payment_status='PAID').aggregate(
            total=models.Sum('amount'))['total'] or 0
        return f"${total:,.2f}"
    total_earnings.short_description = 'Total Earnings'
    
    def referred_users_count(self, obj):
        return ReferralEarning.objects.filter(agent=obj).count()
    referred_users_count.short_description = 'Referred Users'
    
    def save_model(self, request, obj, form, change):
        creating = not obj.pk
        if creating and not obj.atlas_id:
            obj.atlas_id = generate_unique_atlas_id(User)
        if creating and obj.is_agent and not obj.referral_code:
            obj.referral_code = generate_referral_code()
        super().save_model(request, obj, form, change)

    class Media:
        css = {
            'all': ('admin/css/custom_admin.css',)
        }
        js = ('admin/js/custom_admin.js',)


@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):
    """
    Admin interface for newsletter subscribers
    """
    list_display = ('email', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('email',)
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
    
    fieldsets = (
        ('Subscription Information', {
            'fields': ('email', 'is_active', 'created_at')
        }),
    )
    
    actions = ['activate_subscriptions', 'deactivate_subscriptions']
    
    def activate_subscriptions(self, request, queryset):
        """
        Admin action to activate selected subscriptions
        """
        updated = queryset.update(is_active=True)
        messages.success(request, f"{updated} subscription(s) activated successfully.")
    activate_subscriptions.short_description = "Activate selected subscriptions"
    
    def deactivate_subscriptions(self, request, queryset):
        """
        Admin action to deactivate selected subscriptions
        """
        updated = queryset.update(is_active=False)
        messages.success(request, f"{updated} subscription(s) deactivated successfully.")
    deactivate_subscriptions.short_description = "Deactivate selected subscriptions"


@admin.register(ReferralSettings)
class ReferralSettingsAdmin(admin.ModelAdmin):
    """
    Admin interface for managing referral pricing and earnings. Enforce a singleton-like behavior.
    """
    list_display = (
        'super_agent_percentage', 'sub_agent_percentage', 'regular_referral_percentage',
        'referral_system_active', 'minimum_subscription_amount', 'updated_at'
    )
    readonly_fields = ('updated_at',)

    def has_add_permission(self, request):
        # Allow adding only if no settings exist
        if ReferralSettings.objects.exists():
            return False
        return super().has_add_permission(request)

    def changelist_view(self, request, extra_context=None):
        # Redirect to the existing settings if one exists
        obj = ReferralSettings.objects.first()
        if obj:
            from django.shortcuts import redirect
            return redirect(f"/admin/accounts/referralsettings/{obj.id}/change/")
        return super().changelist_view(request, extra_context=extra_context)


# Register models
admin.site.register(User, CustomUserAdmin)
admin.site.register(ReferralEarning, ReferralEarningAdmin)
admin.site.register(PreRegistration)
admin.site.register(BusinessOwner)

# Custom admin site configuration to improve agent viewing experience
admin.site.site_header = 'Atlas Administration'
admin.site.site_title = 'Atlas Admin Portal'
admin.site.index_title = 'Welcome to Atlas Administration Portal'
