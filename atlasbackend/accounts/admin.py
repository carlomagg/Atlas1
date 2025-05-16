from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.core.exceptions import ValidationError
from django import forms
from django.urls import reverse
from django.utils.html import format_html
from django.utils import timezone
from django.utils.safestring import mark_safe

from .models import User, PreRegistration, AgentApplication, BusinessVerification, BusinessOwner
from django.contrib import messages
from admin_portal.models import Role, UserRole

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
    fields = ('status', 'first_name', 'last_name', 'submitted_at', 'processed_at', 'processed_by')
    readonly_fields = ('status', 'first_name', 'last_name', 'submitted_at', 'processed_at', 'processed_by')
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

# Customize the User admin view
class UserCreationForm(forms.ModelForm):
    """A form for creating new users in the admin interface."""
    password1 = forms.CharField(label='Password', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Password confirmation', widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('email', 'username', 'full_name', 'title', 'company_name', 'country', 
                 'phone_number', 'business_type', 'is_admin', 'profile_image', 'website', 'member_status',
                 'backup_email', 'alternative_email', 'department', 'social_media_contact', 'position')

    def clean_password2(self):
        # Check that the two password entries match
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise ValidationError("Passwords don't match")
        return password2

    def save(self, commit=True):
        # Save the provided password in hashed format
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user

class UserChangeForm(forms.ModelForm):
    """A form for updating users in the admin interface."""
    password = ReadOnlyPasswordHashField(help_text=(
        "Raw passwords are not stored, so there is no way to see this "
        "user's password, but you can change the password using "
        "<a href=\"../password/\">this form</a>."
    ))

    class Meta:
        model = User
        fields = ('email', 'password', 'username', 'full_name', 'title', 'company_name', 'country', 'phone_number', 
                 'business_type', 'is_active', 'is_admin', 'is_email_verified', 'atlas_id',
                 'is_agent', 'is_agent_active', 'agent_approved_at', 'agent_approved_by', 'agent_referred_by',
                 'business_verification_status', 'business_verified_at', 'business_verified_by',
                 'profile_image', 'website', 'member_status', 'backup_email', 'alternative_email', 
                 'department', 'social_media_contact', 'position')

    def clean_password(self):
        # Regardless of what the user provides, return the initial value.
        # This is done here, rather than on the field, because the
        # field does not have access to the initial value
        return self.initial.get('password', '')

class UserAdmin(BaseUserAdmin):
    # The forms to add and change user instances
    form = UserChangeForm
    add_form = UserCreationForm
    inlines = [AgentApplicationInline, BusinessVerificationInline]
    
    # Add actions
    actions = [promote_to_admin]

    # The fields to be used in displaying the User model.
    list_display = ('email', 'full_name', 'atlas_id', 'is_admin', 'is_agent', 'is_agent_active', 'agent_status_display', 'business_verification_status', 'member_status')
    list_filter = ('is_admin', 'is_active', 'is_email_verified', 'is_agent', 'is_agent_active', 'business_verification_status', 'member_status')
    fieldsets = (
        (None, {'fields': ('email', 'password', 'username', 'atlas_id')}),
        ('Personal info', {'fields': ('title', 'full_name', 'company_name', 'country', 'phone_number', 'business_type')}),
        ('Member Info', {'fields': ('member_status', 'website')}),
        ('Additional Profile Info', {'fields': ('profile_image', 'profile_image_display', 'backup_email', 'alternative_email', 'department', 'social_media_contact', 'position')}),
        ('Permissions', {'fields': ('is_active', 'is_admin', 'is_email_verified', 'is_superuser', 'groups', 'user_permissions')}),
        ('Agent Info', {'fields': ('is_agent', 'is_agent_active', 'agent_approved_at', 'agent_approved_by', 'agent_referred_by', 'agent_details_display')}),
        ('Business Verification', {'fields': ('business_verification_status', 'business_verified_at', 'business_verified_by', 'business_verification_details_display')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    # Override to use email as the primary field for searching and ordering
    search_fields = ('email', 'full_name', 'atlas_id')
    ordering = ('email',)
    readonly_fields = ('agent_details_display', 'business_verification_details_display', 'profile_image_display')

    # Set up the Add User admin view with specific fields
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'full_name', 'title', 'company_name', 'country', 'phone_number', 'business_type', 'is_admin', 'password1', 'password2'),
        }),
        ('Member Info', {
            'classes': ('wide',),
            'fields': ('member_status', 'website'),
        }),
        ('Additional Profile Info', {
            'classes': ('wide',),
            'fields': ('profile_image', 'backup_email', 'alternative_email', 'department', 'social_media_contact', 'position'),
        }),
    )
    
    def agent_status_display(self, obj):
        if not obj.is_agent:
            return "Not an Agent"
        elif obj.is_agent and obj.is_agent_active:
            return "Active Agent"
        else:
            return "Inactive Agent"
    agent_status_display.short_description = "Agent Status"
    
    def agent_details_display(self, obj):
        if not obj.is_agent:
            return "Not an agent"
        
        # Try to get the latest approved application
        latest_app = AgentApplication.objects.filter(user=obj, status='APPROVED').order_by('-processed_at').first()
        
        if not latest_app:
            return "No approved application found"
        
        # Format the data in a nice HTML display
        html = """
        <div style="padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
            <h3>Agent Application Details</h3>
            <table>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">First Name:</th>
                    <td>{first_name}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Last Name:</th>
                    <td>{last_name}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Phone:</th>
                    <td>{phone}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Email:</th>
                    <td>{email}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Address:</th>
                    <td>{address}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Bank:</th>
                    <td>{bank}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Account Number:</th>
                    <td>{account}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">ID Type:</th>
                    <td>{id_type}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">ID Number:</th>
                    <td>{id_number}</td>
                </tr>
            </table>
            
            <p><strong>Submitted:</strong> {submitted_at}</p>
            <p><strong>Approved:</strong> {processed_at} by {processed_by}</p>
            
            <p>
                <a href="{app_url}" target="_blank" class="button" style="display: inline-block; padding: 5px 10px; background: #79aec8; color: white; text-decoration: none; border-radius: 4px;">
                    View Application
                </a>
                {id_document_link}
            </p>
        </div>
        """
        
        # Prepare ID document link if it exists
        id_document_link = ""
        if latest_app.id_document:
            id_document_link = """
            <a href="{doc_url}" target="_blank" class="button" style="display: inline-block; margin-left: 10px; padding: 5px 10px; background: #417690; color: white; text-decoration: none; border-radius: 4px;">
                View ID Document
            </a>
            """.format(doc_url=latest_app.id_document.url)
        
        # Create the URL to the application details page
        app_url = reverse('admin:accounts_agentapplication_change', args=[latest_app.id])
        
        # Format the HTML with the application data
        formatted_html = html.format(
            first_name=latest_app.first_name,
            last_name=latest_app.last_name,
            phone=latest_app.phone_number,
            email=latest_app.email,
            address=latest_app.address,
            bank=latest_app.bank_name,
            account=latest_app.account_number,
            id_type=latest_app.get_id_type_display(),
            id_number=latest_app.id_number,
            submitted_at=latest_app.submitted_at.strftime('%Y-%m-%d %H:%M'),
            processed_at=latest_app.processed_at.strftime('%Y-%m-%d %H:%M') if latest_app.processed_at else 'N/A',
            processed_by=latest_app.processed_by.email if latest_app.processed_by else 'N/A',
            app_url=app_url,
            id_document_link=id_document_link
        )
        
        return mark_safe(formatted_html)
    
    agent_details_display.short_description = "Agent Application Details"
    
    def business_verification_details_display(self, obj):
        if obj.business_verification_status == 'NOT_VERIFIED':
            return "Not verified"
        
        # Try to get the latest verification application
        latest_verification = BusinessVerification.objects.filter(user=obj).order_by('-submitted_at').first()
        
        if not latest_verification:
            return "No business verification found"
        
        # Format the data in a nice HTML display
        html = """
        <div style="padding: 10px; border: 1px solid #ddd; border-radius: 5px;">
            <h3>Business Verification Details</h3>
            <table>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Company Name:</th>
                    <td>{company_name}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Registration Number:</th>
                    <td>{registration_number}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Industry:</th>
                    <td>{industry}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Incorporation Type:</th>
                    <td>{incorporation_type}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Business Address:</th>
                    <td>{address}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">State:</th>
                    <td>{state}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Local Government:</th>
                    <td>{local_government}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">City:</th>
                    <td>{city}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Products Description:</th>
                    <td>{products_description}</td>
                </tr>
                <tr>
                    <th style="text-align: left; padding-right: 15px;">Status:</th>
                    <td><strong>{status}</strong></td>
                </tr>
            </table>
            
            <p><strong>Submitted:</strong> {submitted_at}</p>
            <p><strong>Processed:</strong> {processed_at} by {processed_by}</p>
            
            <p>
                <a href="{verification_url}" target="_blank" class="button" style="display: inline-block; padding: 5px 10px; background: #79aec8; color: white; text-decoration: none; border-radius: 4px;">
                    View Verification Details
                </a>
                {certificate_link}
                {photo_id_link}
            </p>
        </div>
        """
        
        # Prepare certificate and photo ID links if they exist
        certificate_link = ""
        if latest_verification.certificate_of_incorporation:
            certificate_link = """
            <a href="{cert_url}" target="_blank" class="button" style="display: inline-block; margin-left: 10px; padding: 5px 10px; background: #417690; color: white; text-decoration: none; border-radius: 4px;">
                View Certificate
            </a>
            """.format(cert_url=latest_verification.certificate_of_incorporation.url)
        
        photo_id_link = ""
        if latest_verification.photo_id:
            photo_id_link = """
            <a href="{id_url}" target="_blank" class="button" style="display: inline-block; margin-left: 10px; padding: 5px 10px; background: #417690; color: white; text-decoration: none; border-radius: 4px;">
                View Photo ID
            </a>
            """.format(id_url=latest_verification.photo_id.url)
        
        # Create the URL to the verification details page
        verification_url = reverse('admin:accounts_businessverification_change', args=[latest_verification.id])
        
        # Format the HTML with the verification data
        formatted_html = html.format(
            company_name=latest_verification.company_legal_name,
            registration_number=latest_verification.company_registration_number,
            industry=latest_verification.industry,
            incorporation_type=latest_verification.get_incorporation_type_display(),
            address=latest_verification.company_address,
            state=latest_verification.state,
            local_government=latest_verification.local_government,
            city=latest_verification.city,
            products_description=latest_verification.products_description,
            status=latest_verification.get_status_display(),
            submitted_at=latest_verification.submitted_at.strftime('%Y-%m-%d %H:%M'),
            processed_at=latest_verification.processed_at.strftime('%Y-%m-%d %H:%M') if latest_verification.processed_at else 'N/A',
            processed_by=latest_verification.processed_by.email if latest_verification.processed_by else 'N/A',
            verification_url=verification_url,
            certificate_link=certificate_link,
            photo_id_link=photo_id_link
        )
        
        return mark_safe(formatted_html)
    
    business_verification_details_display.short_description = "Business Verification Details"

    def profile_image_display(self, obj):
        if obj.profile_image:
            return mark_safe(f'<img src="{obj.profile_image.url}" width="150" />')
        return "No profile image"
    profile_image_display.short_description = "Profile Image Preview"

# Custom BusinessVerificationForm for handling rejections
class BusinessVerificationForm(forms.ModelForm):
    class Meta:
        model = BusinessVerification
        fields = '__all__'
        
    def clean(self):
        cleaned_data = super().clean()
        status = cleaned_data.get('status')
        rejection_reason = cleaned_data.get('rejection_reason')
        
        # If status is being changed to REJECTED, a rejection reason is required
        if status == 'REJECTED' and not rejection_reason:
            raise forms.ValidationError({
                'rejection_reason': 'A rejection reason is required when rejecting a verification.'
            })
        
        return cleaned_data

class BusinessVerificationAdmin(admin.ModelAdmin):
    form = BusinessVerificationForm
    list_display = ('id', 'user_email', 'company_legal_name', 'status', 'submitted_at', 'processed_at', 'view_certificate')
    list_filter = ('status', 'incorporation_type', 'industry')
    search_fields = ('company_legal_name', 'user__email', 'user__full_name')
    ordering = ('-submitted_at',)
    readonly_fields = ('submitted_at', 'updated_at', 'processed_at', 'user_link', 'certificate_display', 'photo_id_display')
    actions = [approve_business_verifications, reject_business_verifications]
    inlines = [BusinessOwnerInline]
    
    fieldsets = (
        ('Business Information', {
            'fields': ('user', 'user_link', 'company_legal_name', 'industry', 'products_description')
        }),
        ('Business Address', {
            'fields': ('company_address', 'state', 'local_government', 'city')
        }),
        ('Incorporation Details', {
            'fields': ('company_registration_number', 'incorporation_type', 'certificate_of_incorporation', 'certificate_display')
        }),
        ('Applicant Details', {
            'fields': ('are_you_an_owner_of_this_business', 'relationship_to_company', 'date_of_birth', 
                      'country_of_citizenship', 'national_id_number', 'country_of_residence',
                      'home_address', 'applicant_state', 'applicant_local_government', 'applicant_city',
                      'photo_id', 'photo_id_display')
        }),
        ('Ownership Information', {
            'fields': ('has_ownership_25_percent', 'ownership_status')
        }),
        ('Status', {
            'fields': ('status', 'submitted_at', 'processed_at', 'processed_by', 'rejection_reason')
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'processed_by')
    
    def user_email(self, obj):
        return obj.user.email
    user_email.short_description = 'User Email'
    
    def user_link(self, obj):
        if obj.user:
            url = reverse('admin:accounts_user_change', args=[obj.user.id])
            return format_html('<a href="{}">{}</a>', url, obj.user.email)
        return "No user"
    user_link.short_description = 'User'
    
    def certificate_display(self, obj):
        if obj.certificate_of_incorporation:
            return mark_safe(f'<a href="{obj.certificate_of_incorporation.url}" target="_blank">View Certificate</a>')
        return "No certificate uploaded"
    certificate_display.short_description = "Certificate of Incorporation Link"
    
    def photo_id_display(self, obj):
        if obj.photo_id:
            return mark_safe(f'<a href="{obj.photo_id.url}" target="_blank">View Photo ID</a>')
        return "No photo ID uploaded"
    photo_id_display.short_description = "Photo ID Link"
    
    def view_certificate(self, obj):
        if obj.certificate_of_incorporation:
            return format_html('<a href="{}" target="_blank">View</a>', obj.certificate_of_incorporation.url)
        return "N/A"
    view_certificate.short_description = 'Certificate'
    
    def save_model(self, request, obj, form, change):
        # If status is being changed to APPROVED or REJECTED, handle the logic
        if change and 'status' in form.changed_data:
            if obj.status == 'APPROVED':
                # Update user's business verification status
                obj.processed_at = timezone.now()
                obj.processed_by = request.user
                
                obj.user.business_verification_status = 'VERIFIED'
                obj.user.business_verified_at = timezone.now()
                obj.user.business_verified_by = request.user
                obj.user.save()
                
            elif obj.status == 'REJECTED':
                # If rejecting, mark the user's verification status as rejected
                obj.processed_at = timezone.now()
                obj.processed_by = request.user
                
                obj.user.business_verification_status = 'REJECTED'
                obj.user.save()
                
        super().save_model(request, obj, form, change)

class BusinessOwnerAdmin(admin.ModelAdmin):
    list_display = ('id', 'business_verification_company', 'ownership_percentage', 'relationship_to_company')
    list_filter = ('relationship_to_company',)
    search_fields = ('business_verification__company_legal_name', 'business_verification__user__email')
    readonly_fields = ('photo_id_display', 'photo_id_preview')
    
    fieldsets = (
        ('Owner Information', {
            'fields': ('business_verification', 'ownership_percentage', 'relationship_to_company')
        }),
        ('Personal Details', {
            'fields': ('phone_number', 'date_of_birth', 'country_of_citizenship', 'national_id_number', 
                      'country_of_residence', 'home_address', 'state', 'local_government', 'city')
        }),
        ('Document', {
            'fields': ('photo_id', 'photo_id_display', 'photo_id_preview')
        }),
    )
    
    def business_verification_company(self, obj):
        return obj.business_verification.company_legal_name
    business_verification_company.short_description = "Company"
    
    def photo_id_display(self, obj):
        if obj.photo_id:
            return mark_safe(f'<a href="{obj.photo_id.url}" target="_blank">View Photo ID</a>')
        return "No photo ID uploaded"
    photo_id_display.short_description = "Photo ID Link"
    
    def photo_id_preview(self, obj):
        if obj.photo_id:
            return mark_safe(f'<img src="{obj.photo_id.url}" width="300" />')
        return "No photo ID uploaded"
    photo_id_preview.short_description = "Photo ID Preview"

# Register the User model with the customized admin interface
admin.site.register(User, UserAdmin)

# Register the PreRegistration model
class PreRegistrationAdmin(admin.ModelAdmin):
    list_display = ('email', 'otp', 'otp_created_at', 'is_verified')
    list_filter = ('is_verified',)
    search_fields = ('email',)
    ordering = ('-otp_created_at',)

admin.site.register(PreRegistration, PreRegistrationAdmin)

# Custom AgentApplicationForm for handling rejections
class AgentApplicationForm(forms.ModelForm):
    class Meta:
        model = AgentApplication
        fields = '__all__'
        
    def clean(self):
        cleaned_data = super().clean()
        status = cleaned_data.get('status')
        rejection_reason = cleaned_data.get('rejection_reason')
        
        # If status is being changed to REJECTED, a rejection reason is required
        if status == 'REJECTED' and not rejection_reason:
            raise forms.ValidationError({
                'rejection_reason': 'A rejection reason is required when rejecting an application.'
            })
        
        return cleaned_data

class AgentApplicationAdmin(admin.ModelAdmin):
    form = AgentApplicationForm
    list_display = ('id', 'user_email', 'applicant_name', 'status', 'submitted_at', 'processed_at', 'view_document')
    list_filter = ('status', 'id_type')
    search_fields = ('first_name', 'last_name', 'email', 'user__email')
    ordering = ('-submitted_at',)
    readonly_fields = ('submitted_at', 'updated_at', 'processed_at', 'user_link', 'created_by_link', 'id_document_display')
    actions = [approve_agent_applications, reject_agent_applications]
    
    fieldsets = (
        ('User Selection', {
            'fields': ('user',)
        }),
        ('Agent Information', {
            'fields': ('first_name', 'last_name', 'phone_number', 'email')
        }),
        ('Bank Information', {
            'fields': ('bank_name', 'account_number')
        }),
        ('ID Information', {
            'fields': ('id_type', 'id_number', 'id_document', 'id_document_display')
        }),
        ('Address', {
            'fields': ('address',)
        }),
        ('Application Status', {
            'fields': ('status', 'submitted_at', 'processed_at', 'processed_by', 'created_by_link', 'rejection_reason')
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'processed_by', 'created_by')
    
    def user_email(self, obj):
        return obj.user.email if obj.user else "No user"
    user_email.short_description = 'User Email'
    
    def applicant_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"
    applicant_name.short_description = 'Applicant Name'
    
    def user_link(self, obj):
        if obj.user:
            url = reverse('admin:accounts_user_change', args=[obj.user.id])
            return format_html('<a href="{}">{}</a>', url, obj.user.email)
        return "No user"
    user_link.short_description = 'User'
    
    def created_by_link(self, obj):
        if obj.created_by:
            url = reverse('admin:accounts_user_change', args=[obj.created_by.id])
            return format_html('<a href="{}">{}</a>', url, obj.created_by.email)
        return "Direct application"
    created_by_link.short_description = 'Created By'
    
    def id_document_display(self, obj):
        if obj.id_document:
            return mark_safe(f'<a href="{obj.id_document.url}" target="_blank">View Document</a>')
        return "No document uploaded"
    id_document_display.short_description = "ID Document"
    
    def view_document(self, obj):
        if obj.id_document:
            return format_html('<a href="{}" target="_blank">View</a>', obj.id_document.url)
        return "N/A"
    view_document.short_description = 'Document'
    
    def save_model(self, request, obj, form, change):
        # If this is a new application, set created_by to the current user
        if not change and not obj.created_by:
            obj.created_by = request.user
        
        # If status is being changed to APPROVED or REJECTED, handle the logic
        if change and 'status' in form.changed_data:
            if obj.status == 'APPROVED':
                # Update user's agent status
                obj.processed_at = timezone.now()
                obj.processed_by = request.user
                
                obj.user.is_agent = True
                obj.user.is_agent_active = True
                obj.user.agent_approved_at = timezone.now()
                obj.user.agent_approved_by = request.user
                
                # Set referrer if applicable
                if obj.created_by and obj.created_by.is_agent and obj.created_by != obj.user:
                    obj.user.agent_referred_by = obj.created_by
                
                obj.user.save()
                
            elif obj.status == 'REJECTED':
                # If rejecting, just update the processed info
                obj.processed_at = timezone.now()
                obj.processed_by = request.user
                
        super().save_model(request, obj, form, change)

admin.site.register(AgentApplication, AgentApplicationAdmin)
admin.site.register(BusinessVerification, BusinessVerificationAdmin)
admin.site.register(BusinessOwner, BusinessOwnerAdmin)

# Custom admin site configuration to improve agent viewing experience
admin.site.site_header = 'Atlas Administration'
admin.site.site_title = 'Atlas Admin Portal'
admin.site.index_title = 'Welcome to Atlas Administration Portal'
