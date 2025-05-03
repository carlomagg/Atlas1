from django.contrib.auth.models import AbstractUser
from django.db import models
from django_countries.fields import CountryField
from django.core.validators import RegexValidator
from phonenumber_field.modelfields import PhoneNumberField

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
    ]

    TITLE_CHOICES = [
        ('MR', 'Mr'),
        ('MRS', 'Mrs'),
        ('MS', 'Ms'),
        ('DR', 'Dr'),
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
    
    # Agent related fields
    is_agent = models.BooleanField(default=False, help_text='Designates whether the user is an agent')
    is_agent_active = models.BooleanField(default=False, help_text='Designates whether the agent account is active/approved')
    agent_approved_at = models.DateTimeField(null=True, blank=True)
    agent_approved_by = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_agents')
    agent_referred_by = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='referred_agents')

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
    id_document = models.FileField(upload_to='agent_documents/', null=True, blank=True)
    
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
