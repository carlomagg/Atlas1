from django.contrib.auth.models import AbstractUser
from django.db import models
from django_countries.fields import CountryField
from django.core.validators import RegexValidator
from phonenumber_field.modelfields import PhoneNumberField
from cloudinary_storage.storage import RawMediaCloudinaryStorage
from cloudinary.models import CloudinaryField

class PreRegistration(models.Model):
    email = models.EmailField(unique=True)
    otp = models.CharField(max_length=4)
    otp_created_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return self.email

class User(AbstractUser):
    BUSINESS_TYPES = [
        ('ASSOCIATION', 'Association'),
        ('RETAILER', 'Retailer'),
        ('MANUFACTURER', 'Manufacturer/Importer'),
        ('DISTRIBUTOR', 'Distributor/Wholesaler'),
        ('AGENT', 'Agent'),
        ('SERVICE_PROVIDER', 'Service Provider'),
    ]

    TITLE_CHOICES = [
        ('MR', 'Mr'),
        ('MRS', 'Mrs'),
        ('MS', 'Ms'),
        ('MISS', 'Miss'),
        ('DR', 'Dr'),
    ]

    # Business verification status choices
    BUSINESS_VERIFICATION_STATUS = [
        ('UNVERIFIED', 'Unverified'),
        ('PENDING', 'Pending'),
        ('VERIFIED', 'Verified'),
        ('REJECTED', 'Rejected'),
    ]
    
    # Member status choices
    MEMBER_STATUS_CHOICES = [
        ('MEMBER', 'Member'),
        ('PREMIUM', 'Premium Member'),
        ('VIP', 'VIP Member'),
    ]

    # Privacy setting choices
    PRIVACY_CHOICES = [
        ('ALL_MEMBERS', 'Allow full details for all members'),
        ('PREMIUM_ONLY', 'Allow full contact details to premium members only'),
        ('PRIVATE', 'Do not allow company info or contact details to be viewed'),
    ]

    # We authenticate with email but still keep username for compatibility
    email = models.EmailField(unique=True)
    title = models.CharField(max_length=4, choices=TITLE_CHOICES)
    full_name = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255)
    country = CountryField()
    phone_number = PhoneNumberField()
    business_type = models.CharField(max_length=20, choices=BUSINESS_TYPES)
    state = models.CharField(max_length=100, null=True, blank=True, help_text='State/Region of the user')
    is_email_verified = models.BooleanField(default=True)  # Since we verify before creating user
    atlas_id = models.CharField(max_length=15, unique=True, null=True, blank=True)  # Format: ATL followed by numbers and letters
    is_admin = models.BooleanField(default=False, help_text='Designates whether the user has admin privileges')
    
    # Member status field - active immediately after registration
    member_status = models.CharField(max_length=10, choices=MEMBER_STATUS_CHOICES, default='MEMBER', help_text='User membership status')
    # User privacy setting controlling public exposure of contact/company info
    privacy_setting = models.CharField(max_length=20, choices=PRIVACY_CHOICES, default='ALL_MEMBERS', help_text='Controls who can view contact and company information')
    
    # Agent related fields
    is_agent = models.BooleanField(default=False, help_text='Designates whether the user is an agent')
    is_agent_active = models.BooleanField(default=False, help_text='Designates whether the agent account is active/approved')
    agent_approved_at = models.DateTimeField(null=True, blank=True)
    agent_approved_by = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_agents')
    agent_referred_by = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='referred_agents')
    
    # Referral fields - now free for all users
    referral_code = models.CharField(max_length=20, unique=True, null=True, blank=True, help_text='Unique referral code for the user (auto-generated)')
    total_referral_earnings = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text='Total earnings from referrals')
    # Optional: store the referral code used when this user registered
    referred_by_code = models.CharField(max_length=20, null=True, blank=True, help_text='Referral code used to create this user')
    
    # Multi-level agent referral fields
    super_agent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, 
                                   related_name='sub_agents', help_text='Super agent this agent belongs to')
    is_super_agent = models.BooleanField(default=False, help_text='Agent who has paid for referral code and can have sub-agents')
    can_use_super_agent_code = models.BooleanField(default=True, help_text='Can use super agent code for referrals')
    super_agent_joined_at = models.DateTimeField(null=True, blank=True, help_text='When this agent joined under a super agent')
    promoted_to_super_at = models.DateTimeField(null=True, blank=True, help_text='When this agent was promoted to super agent')
    
    # Business verification fields
    business_verification_status = models.CharField(
        max_length=20, 
        choices=BUSINESS_VERIFICATION_STATUS, 
        default='UNVERIFIED',
        help_text='Status of business verification'
    )
    business_verified_at = models.DateTimeField(null=True, blank=True)
    business_verified_by = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_businesses')

    # Additional optional profile fields
    profile_image = models.ImageField(upload_to='profile_images/', null=True, blank=True, storage=RawMediaCloudinaryStorage())
    website = models.URLField(max_length=255, null=True, blank=True, help_text='User website URL')
    backup_email = models.EmailField(null=True, blank=True)
    alternative_email = models.EmailField(null=True, blank=True)
    department = models.CharField(max_length=100, null=True, blank=True)
    social_media_contact = models.TextField(null=True, blank=True)
    position = models.CharField(max_length=100, null=True, blank=True)

    USERNAME_FIELD = 'email'
    # Do not require username since we don't use it for authentication
    REQUIRED_FIELDS = ['full_name']

    def __str__(self):
        return self.company_name or self.email

    def save(self, *args, **kwargs):
        """
        Ensure promoted admins can access the Django admin and API admin-only views
        by automatically marking them as staff.
        Auto-generate referral code on user creation.
        """
        if self.is_admin and not self.is_staff:
            self.is_staff = True
            
        # Auto-generate referral code if not exists (similar to atlas_id)
        if not self.referral_code:
            from .utils import generate_referral_code
            self.referral_code = generate_referral_code()
            
        super().save(*args, **kwargs)

    def has_perm(self, perm, obj=None):
        """
        Grant full permissions when the user is a superuser or a promoted admin.
        This makes is_admin behave like is_superuser for permission checks.
        """
        if self.is_superuser or self.is_admin:
            return True
        return super().has_perm(perm, obj=obj)

    def has_module_perms(self, app_label):
        """
        Allow access to any app when the user is a superuser or a promoted admin.
        """
        if self.is_superuser or self.is_admin:
            return True
        return super().has_module_perms(app_label)

class AgentApplication(models.Model):
    """
    Model for storing agent applications
    """
    ID_CHOICES = [
        ('DRIVERS_LICENSE', 'Driver\'s License'),
        ('NIN', 'National Identity Number'),
        ('VOTERS_CARD', 'Voters Card'),
        ('INTERNATIONAL_PASSPORT', 'International Passport'),
    ]
    
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='agent_applications')
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone_number = PhoneNumberField()
    email = models.EmailField()
    address = models.TextField()
    state = models.CharField(max_length=100, null=True, blank=True, help_text='State/Region of the agent')
    bank_name = models.CharField(max_length=100)
    account_number = models.CharField(max_length=20)
    id_type = models.CharField(max_length=30, choices=ID_CHOICES)
    id_number = models.CharField(max_length=50)
    id_document = models.FileField(upload_to='agent_documents/', null=True, blank=True, storage=RawMediaCloudinaryStorage())
    
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Optional: store referral code provided with this agent application
    referral_code_used = models.CharField(max_length=20, null=True, blank=True)
    
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='processed_applications')
    
    # For tracking who created the application (in case an admin or agent creates it for another user)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_applications')
    
    # For storing rejection reason if applicable
    rejection_reason = models.TextField(blank=True, null=True)
    
    def clean(self):
        from django.core.exceptions import ValidationError
        # Check if user already has a pending or approved application
        existing_application = AgentApplication.objects.filter(
            user=self.user,
            status__in=['PENDING', 'APPROVED']
        ).exclude(pk=self.pk).first()
        
        if existing_application:
            if existing_application.status == 'PENDING':
                # Use a friendly message and a specific code; attach to non_field_errors
                raise ValidationError({
                    'non_field_errors': [
                        ValidationError('You already have a pending agent application.', code='already_pending')
                    ]
                })
            else:
                # Use a friendly message and a specific code; attach to non_field_errors
                raise ValidationError({
                    'non_field_errors': [
                        ValidationError('Your agent account is already approved.', code='already_approved')
                    ]
                })
    
    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Agent Application: {self.user.email} - {self.status}"
    
    class Meta:
        ordering = ['-submitted_at']

class BusinessVerification(models.Model):
    """
    Model for storing business verification applications
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]
    
    INCORPORATION_TYPES = [
        ('SOLE_PROPRIETORSHIP', 'Sole Proprietorship'),
        ('PRIVATE_LIMITED_COMPANY', 'Private Limited Company'),
        ('PUBLIC_LIMITED_COMPANY', 'Public Limited Company'),
        ('PUBLIC_COMPANY_LIMITED_BY_GUARANTEE', 'Public Company Limited by Guarantee'),
        ('PRIVATE_UNLIMITED_COMPANY', 'Private Unlimited Company'),
    ]
    
    OWNER_RELATIONSHIP_CHOICES = [
        ('FOUNDER', 'Founder'),
        ('CO_FOUNDER', 'Co-Founder'),
        ('EXECUTIVE', 'Executive'),
        ('SENIOR_LEADERSHIP', 'Senior Leadership'),
        ('OTHERS', 'Others'),
    ]
    
    APPLICANT_OWNERSHIP_CHOICES = [
        ('OWN_25_OR_MORE', 'Yes, I own 25% or more'),
        ('OWN_LESS_THAN_25', 'Yes, I own less than 25%'),
        ('NOT_OWNER', 'No, I am not the owner'),
    ]
    
    INDUSTRY_CHOICES = [
        ('Electronics and Gadget', 'Electronics and Gadget'),
        ('Home & Living', 'Home & Living'),
        ('Fashion Apparel', 'Fashion Apparel'),
        ('Computer Product', 'Computer Product'),
        ('Construction & Decoration', 'Construction & Decoration'),
        ('Lights & Lightening', 'Lights & Lightening'),
        ('Arts & Crafts', 'Arts & Crafts'),
        ('Jewelry & Accessories', 'Jewelry & Accessories'),
        ('Others', 'Others')
    ]
    
    # Business Details
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='business_verifications')
    company_legal_name = models.CharField(max_length=255)
    industry = models.CharField(max_length=100, choices=INDUSTRY_CHOICES)
    custom_industry = models.CharField(max_length=255, null=True, blank=True, help_text='Custom industry specification when "Others" is selected')
    
    # Business Address
    company_address = models.CharField(max_length=255)
    state = models.CharField(max_length=100)
    local_government = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    
    # Organization Details
    products_description = models.TextField()
    
    # Incorporation Details
    company_registration_number = models.CharField(max_length=50)
    incorporation_type = models.CharField(max_length=50, choices=INCORPORATION_TYPES)
    certificate_of_incorporation = CloudinaryField('certificate', folder='business_verification/certificates/', resource_type='raw')
    
    # Applicant Details
    are_you_an_owner_of_this_business = models.CharField(max_length=20, choices=APPLICANT_OWNERSHIP_CHOICES)
    relationship_to_company = models.CharField(max_length=20, choices=OWNER_RELATIONSHIP_CHOICES)
    date_of_birth = models.DateField()
    country_of_citizenship = models.CharField(max_length=100)
    national_id_number = models.CharField(max_length=50)
    country_of_residence = models.CharField(max_length=100)
    home_address = models.CharField(max_length=255)
    applicant_state = models.CharField(max_length=100)
    applicant_local_government = models.CharField(max_length=100)
    applicant_city = models.CharField(max_length=100)
    photo_id = CloudinaryField('photo_id', folder='business_verification/photo_ids/', resource_type='image')
    
    # Meta information
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='processed_verifications')
    
    # For storing rejection reason if applicable
    rejection_reason = models.TextField(blank=True, null=True)
    
    # Has ownership of 25% or more
    has_ownership_25_percent = models.BooleanField(default=False)
    
    def __str__(self):
        return f"Business Verification: {self.user.email} - {self.status}"
    
    class Meta:
        ordering = ['-submitted_at']

class BusinessOwner(models.Model):
    """
    Model for storing additional business owners (for business verification)
    """
    business_verification = models.ForeignKey(BusinessVerification, on_delete=models.CASCADE, related_name='owners')
    name = models.CharField(max_length=255, null=True, blank=True)  # Making it optional
    ownership_percentage = models.IntegerField()
    phone_number = PhoneNumberField()
    date_of_birth = models.DateField()
    country_of_citizenship = models.CharField(max_length=100)
    national_id_number = models.CharField(max_length=50)
    country_of_residence = models.CharField(max_length=100)
    home_address = models.CharField(max_length=255)
    state = models.CharField(max_length=100)
    relationship_to_company = models.CharField(max_length=20, choices=BusinessVerification.OWNER_RELATIONSHIP_CHOICES)
    local_government = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    photo_id = CloudinaryField('photo_id', folder='business_verification/owner_photo_ids/', resource_type='image')
    
    def __str__(self):
        return f"Business Owner for {self.business_verification.company_legal_name}"

class ReferralEarning(models.Model):
    """
    Model for tracking referral earnings - now only from subscription purchases
    """
    EARNING_TYPES = [
        ('SUBSCRIPTION_PURCHASE', 'Subscription Purchase Commission'),
        ('COMMISSION', 'Sales Commission'),
        ('BONUS', 'Performance Bonus'),
    ]

    PAYMENT_STATUS = [
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
    ]

    agent = models.ForeignKey(User, on_delete=models.CASCADE, related_name='referral_earnings')
    referred_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='referrer_earnings')
    earning_type = models.CharField(max_length=25, choices=EARNING_TYPES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField(help_text='Description of the earning')
    created_at = models.DateTimeField(auto_now_add=True)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='PENDING')
    paid_at = models.DateTimeField(null=True, blank=True)
    transaction_reference = models.CharField(max_length=100, null=True, blank=True)
    
    # Subscription reference for earnings tracking
    subscription_reference = models.CharField(max_length=100, null=True, blank=True, help_text='Reference to the subscription that triggered this earning')
    subscription_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, help_text='Original subscription amount')
    earning_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text='Percentage used to calculate this earning')
    
    # Referral tracking fields
    referral_code_used = models.CharField(max_length=20, null=True, blank=True, help_text='Referral code used for this signup')

    def save(self, *args, **kwargs):
        # Update total earnings for the agent
        super().save(*args, **kwargs)
        if self.payment_status == 'PAID' and self.agent:
            from decimal import Decimal
            total = ReferralEarning.objects.filter(
                agent=self.agent,
                payment_status='PAID'
            ).aggregate(total=models.Sum('amount'))['total']
            self.agent.total_referral_earnings = Decimal(str(total or 0))
            self.agent.save()

    def __str__(self):
        return f"Referral Earning: {self.agent.email} - {self.amount} ({self.earning_type})"

    class Meta:
        ordering = ['-created_at']


class Subscriber(models.Model):
    """
    Model for storing newsletter subscribers
    """
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, help_text='Whether the subscription is active')

    def __str__(self):
        return self.email

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Newsletter Subscriber'
        verbose_name_plural = 'Newsletter Subscribers'

class ReferralSettings(models.Model):
    """
    Singleton model to manage referral earnings from the admin dashboard.
    Now focuses on percentage-based earnings from subscription purchases only.
    """
    # Multi-level referral earning percentages (applied to subscription package prices)
    super_agent_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=10.00,
        help_text='Percentage of subscription price earned by Super Agent (e.g., 10.00 for 10%)'
    )
    
    sub_agent_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=5.00,
        help_text='Percentage of subscription price earned by Sub Agent (e.g., 5.00 for 5%)'
    )
    
    # Single level referral for regular users
    regular_referral_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=8.00,
        help_text='Percentage for single-level referrals by regular users (e.g., 8.00 for 8%)'
    )
    
    # Enable/disable referral system
    referral_system_active = models.BooleanField(
        default=True,
        help_text='Enable or disable the entire referral system'
    )
    
    # Minimum subscription amount for referral earnings
    minimum_subscription_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=1000,
        help_text='Minimum subscription amount (₦) to qualify for referral earnings'
    )
    
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Referral Settings (Super: {self.super_agent_percentage}%, Sub: {self.sub_agent_percentage}%, Regular: {self.regular_referral_percentage}%)"

    @classmethod
    def get_solo(cls):
        obj = cls.objects.first()
        if not obj:
            obj = cls.objects.create()
        return obj

    class Meta:
        verbose_name = 'Referral Settings'
        verbose_name_plural = 'Referral Settings'
