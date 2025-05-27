from django.contrib.auth.models import AbstractUser
from django.db import models
from django_countries.fields import CountryField
from django.core.validators import RegexValidator
from phonenumber_field.modelfields import PhoneNumberField
from cloudinary_storage.storage import RawMediaCloudinaryStorage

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
<<<<<<< HEAD
=======
        ('AGENT', 'Agent'),
>>>>>>> 17ec1f4b7ae64e6aa0baf3bacc20c9e364001602
    ]

    TITLE_CHOICES = [
        ('MR', 'Mr'),
        ('MRS', 'Mrs'),
        ('MS', 'Ms'),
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

    email = models.EmailField(unique=True)
    title = models.CharField(max_length=3, choices=TITLE_CHOICES)
    full_name = models.CharField(max_length=255)
    company_name = models.CharField(max_length=255)
    country = CountryField()
    phone_number = PhoneNumberField()
    business_type = models.CharField(max_length=20, choices=BUSINESS_TYPES)
    is_email_verified = models.BooleanField(default=True)  # Since we verify before creating user
    atlas_id = models.CharField(max_length=15, unique=True, null=True, blank=True)  # Format: ATL followed by numbers and letters
    is_admin = models.BooleanField(default=False, help_text='Designates whether the user has admin privileges')
    
    # Member status field - active immediately after registration
    member_status = models.CharField(max_length=10, choices=MEMBER_STATUS_CHOICES, default='MEMBER', help_text='User membership status')
    
    # Agent related fields
    is_agent = models.BooleanField(default=False, help_text='Designates whether the user is an agent')
    is_agent_active = models.BooleanField(default=False, help_text='Designates whether the agent account is active/approved')
    agent_approved_at = models.DateTimeField(null=True, blank=True)
    agent_approved_by = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_agents')
    agent_referred_by = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='referred_agents')
    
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
    REQUIRED_FIELDS = ['username', 'full_name']

    def __str__(self):
        return self.email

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
    bank_name = models.CharField(max_length=100)
    account_number = models.CharField(max_length=20)
    id_type = models.CharField(max_length=30, choices=ID_CHOICES)
    id_number = models.CharField(max_length=50)
    id_document = models.FileField(upload_to='agent_documents/', null=True, blank=True, storage=RawMediaCloudinaryStorage())
    
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='processed_applications')
    
    # For tracking who created the application (in case an admin or agent creates it for another user)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_applications')
    
    # For storing rejection reason if applicable
    rejection_reason = models.TextField(blank=True, null=True)
    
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
    
    OWNERSHIP_CHOICES = [
        ('YES_25_OR_MORE', 'Yes, at least one person owns 25% or more of this company'),
        ('NO_25_OR_MORE', 'No, no one owns 25% or more of the company'),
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
    certificate_of_incorporation = models.FileField(upload_to='business_verification/certificates/', storage=RawMediaCloudinaryStorage())
    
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
    photo_id = models.FileField(upload_to='business_verification/photo_ids/', storage=RawMediaCloudinaryStorage())
    
    # Meta information
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='processed_verifications')
    
    # For storing rejection reason if applicable
    rejection_reason = models.TextField(blank=True, null=True)
    
    # Ownership Information
    ownership_status = models.CharField(max_length=20, choices=OWNERSHIP_CHOICES, default='YES_25_OR_MORE')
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
    photo_id = models.FileField(upload_to='business_verification/owner_ids/', storage=RawMediaCloudinaryStorage())
    
    def __str__(self):
        return f"Business Owner for {self.business_verification.company_legal_name}"
