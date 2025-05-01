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

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'full_name']

    def __str__(self):
        return self.email
