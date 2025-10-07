from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
from cloudinary_storage.storage import RawMediaCloudinaryStorage

User = get_user_model()

def invoice_document_path(instance, filename):
    """Generate upload path for invoice supporting documents"""
    return f'invoices/documents/{instance.reference_number or "temp"}/{filename}'

class Invoice(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACCEPTED', 'Accepted'),
        ('REJECTED', 'Rejected')
    ]
    
    PAYMENT_MODES = [
        ('CASH', 'Cash'),
        ('BANK_TRANSFER', 'Bank Transfer')
    ]

    # Company and Reference Information
    company = models.ForeignKey(User, on_delete=models.CASCADE, related_name='company_invoices')
    atlas_wd_id = models.CharField(max_length=50)  # Auto-generated field
    reference_number = models.CharField(max_length=100, unique=True)
    
    # User Relations
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_invoices')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_invoices')
    
    # Status and Dates
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    transaction_date = models.DateField()
    
    # Payment Details
    payment_mode = models.CharField(max_length=20, choices=PAYMENT_MODES)
    total_amount = models.DecimalField(max_digits=15, decimal_places=2)
    additional_charges = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    final_total = models.DecimalField(max_digits=15, decimal_places=2)
    
    # Logistics Information
    driver_name = models.CharField(max_length=100)
    driver_contact = models.CharField(max_length=20)
    vehicle_number = models.CharField(max_length=20)
    
    # Document
    supporting_document = models.FileField(
        upload_to=invoice_document_path, 
        storage=RawMediaCloudinaryStorage(), 
        null=True, 
        blank=True,
        help_text="Supporting document (automatically uploaded to Cloudinary)"
    )
    
    # Additional Fields
    notes = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)

    def __str__(self):
        return f"Invoice {self.reference_number} - {self.company.company_name}"

    class Meta:
        ordering = ['-created_at']


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    product_name = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    rate = models.DecimalField(max_digits=15, decimal_places=2)
    total = models.DecimalField(max_digits=15, decimal_places=2)

    def __str__(self):
        return f"{self.product_name} - {self.invoice.reference_number}"

    def save(self, *args, **kwargs):
        self.total = self.quantity * self.rate
        super().save(*args, **kwargs)


class InvoiceDocument(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('SENT', 'Sent')
    ]

    UPLOAD_TYPE_CHOICES = [
        ('FILE', 'File Upload'),
        ('URL', 'Cloudinary URL')
    ]

    # User Relations
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_invoice_documents')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_invoice_documents')
    
    # Document - Two options: file upload or Cloudinary URL
    invoice_file = models.FileField(upload_to='invoices/documents/', null=True, blank=True)
    cloudinary_url = models.URLField(max_length=500, null=True, blank=True, help_text="Cloudinary URL for the invoice document")
    upload_type = models.CharField(max_length=10, choices=UPLOAD_TYPE_CHOICES, default='FILE')
    
    # Status and Dates
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Additional Fields
    notes = models.TextField(blank=True)

    def clean(self):
        from django.core.exceptions import ValidationError
        
        # Ensure exactly one of invoice_file or cloudinary_url is provided
        if not self.invoice_file and not self.cloudinary_url:
            raise ValidationError("Either invoice file or Cloudinary URL must be provided.")
        
        if self.invoice_file and self.cloudinary_url:
            raise ValidationError("Please provide either a file upload OR a Cloudinary URL, not both.")
        
        # Set upload_type based on what's provided
        if self.invoice_file:
            self.upload_type = 'FILE'
        elif self.cloudinary_url:
            self.upload_type = 'URL'

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    @property
    def document_url(self):
        """Return the appropriate URL for the document"""
        if self.upload_type == 'FILE' and self.invoice_file:
            return self.invoice_file.url
        elif self.upload_type == 'URL' and self.cloudinary_url:
            return self.cloudinary_url
        return None

    def __str__(self):
        return f"Invoice Document {self.id} - {self.created_by.company_name} to {self.recipient.company_name}"

    class Meta:
        ordering = ['-created_at']


class Statement(models.Model):
    # Company Information
    company = models.ForeignKey(User, on_delete=models.CASCADE, related_name='company_statements')
    atlas_wd_id = models.CharField(max_length=50)  # Auto-generated field
    reference_number = models.CharField(max_length=100, unique=True)
    
    # Period Information
    start_date = models.DateField()
    end_date = models.DateField()
    
    # User Relations
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_statements')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_statements', null=True, blank=True)
    
    # Status and Dates
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Summary Information
    total_amount = models.DecimalField(max_digits=15, decimal_places=2)
    transaction_count = models.IntegerField(default=0)  # Number of transactions included in this statement
    
    # Invoice Summary
    invoice_total = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    invoice_count = models.IntegerField(default=0)
    
    # Payment Summary  
    payment_total = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    payment_count = models.IntegerField(default=0)
    
    # Wallet Activity Summary
    wallet_deposits = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    wallet_withdrawals = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    wallet_payments = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    
    # Subscription & Service Summary
    subscription_payments = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    service_payments = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    
    # Detailed breakdown stored as JSON
    activity_breakdown = models.JSONField(default=dict, blank=True)
    
    # Document
    statement_file = models.FileField(upload_to='statements/documents/', null=True, blank=True)

    def __str__(self):
        return f"Statement {self.reference_number} - {self.company.company_name} ({self.start_date} to {self.end_date})"

    class Meta:
        ordering = ['-created_at']


class SubscriptionPackage(models.Model):
    BUSINESS_TYPE_CHOICES = [
        ('MANUFACTURER', 'Manufacturer'),
        ('SERVICE_PROVIDER', 'Service Provider'),
        ('RETAILER', 'Retailer'),
        ('DISTRIBUTOR', 'Distributor'),
    ]
    
    TIER_CHOICES = [
        ('BASIC', 'Basic'),
        ('GOLD', 'Gold'),
        ('DIAMOND', 'Diamond'),
        ('PLATINUM', 'Platinum'),
    ]
    
    name = models.CharField(max_length=100)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    business_type = models.CharField(max_length=20, choices=BUSINESS_TYPE_CHOICES, help_text="Target business type for this package")
    tier = models.CharField(max_length=20, choices=TIER_CHOICES, help_text="Package tier level")
    features = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    duration_days = models.IntegerField(default=365, help_text="Duration of subscription in days (yearly = 365)")
    paystack_plan_code = models.CharField(max_length=100, blank=True, null=True, help_text="Paystack plan code for subscriptions")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_business_type_display()} - {self.get_tier_display()} - ₦{self.price}/year"

    def has_feature(self, feature_key):
        """Check if package has a specific feature"""
        return feature_key in self.features

    def get_feature_value(self, feature_key):
        """Get the value of a specific feature"""
        if self.has_feature(feature_key):
            return self.features[feature_key].get('value')
        return None

    class Meta:
        ordering = ['business_type', 'price']
        unique_together = ['business_type', 'tier']  # Each business type can only have one package per tier


class Subscription(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACTIVE', 'Active'),
        ('EXPIRED', 'Expired'),
        ('CANCELLED', 'Cancelled'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    package = models.ForeignKey(SubscriptionPackage, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    next_payment_date = models.DateTimeField(null=True, blank=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    payment_reference = models.CharField(max_length=100, unique=True)
    paystack_subscription_code = models.CharField(max_length=100, blank=True, null=True)
    paystack_customer_code = models.CharField(max_length=100, blank=True, null=True)
    auto_renew = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.email} - {self.package.name}"

    def activate_subscription(self):
        """Activate the subscription and set start/end dates"""
        self.status = 'ACTIVE'
        self.start_date = timezone.now()
        self.end_date = self.start_date + timedelta(days=self.package.duration_days)
        self.next_payment_date = self.end_date
        self.save()

    def is_active(self):
        """Check if subscription is currently active"""
        now = timezone.now()
        return (
            self.status == 'ACTIVE' and
            self.start_date and
            self.end_date and
            self.start_date <= now <= self.end_date
        )

    def days_remaining(self):
        """Get number of days remaining in subscription"""
        if not self.is_active() or not self.end_date:
            return 0
        remaining = self.end_date - timezone.now()
        return max(0, remaining.days)

    def renew(self):
        """Renew the subscription for another period"""
        if self.status in ['ACTIVE', 'EXPIRED']:
            current_end = self.end_date if self.end_date > timezone.now() else timezone.now()
            self.start_date = current_end
            self.end_date = current_end + timedelta(days=self.package.duration_days)
            self.next_payment_date = self.end_date
            self.status = 'ACTIVE'
            self.save()

    class Meta:
        ordering = ['-created_at']


class UserWallet(models.Model):
    """User's wallet for storing balance and managing payments"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='wallet')
    available_balance = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    total_deposits = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    total_withdrawals = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    paystack_customer_code = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.email} - ₦{self.available_balance}"

    def credit(self, amount, transaction_type='deposit', description=''):
        """Credit the wallet with specified amount"""
        self.available_balance += Decimal(str(amount))
        if transaction_type == 'deposit':
            self.total_deposits += Decimal(str(amount))
        self.save()
        
        # Create transaction record
        WalletTransaction.objects.create(
            wallet=self,
            transaction_type=transaction_type,
            amount=amount,
            balance_after=self.available_balance,
            description=description,
            status='completed'
        )

    def debit(self, amount, transaction_type='payment', description=''):
        """Debit the wallet with specified amount"""
        amount = Decimal(str(amount))
        if self.available_balance >= amount:
            self.available_balance -= amount
            if transaction_type == 'withdrawal':
                self.total_withdrawals += amount
            self.save()
            
            # Create transaction record
            WalletTransaction.objects.create(
                wallet=self,
                transaction_type=transaction_type,
                amount=-amount,  # Negative for debits
                balance_after=self.available_balance,
                description=description,
                status='completed'
            )
            return True
        return False

    def has_sufficient_balance(self, amount):
        """Check if wallet has sufficient balance"""
        return self.available_balance >= Decimal(str(amount))

    class Meta:
        ordering = ['-created_at']


class WalletTransaction(models.Model):
    """Individual wallet transactions"""
    TRANSACTION_TYPES = [
        ('deposit', 'Deposit'),
        ('withdrawal', 'Withdrawal'),
        ('payment', 'Payment'),
        ('refund', 'Refund'),
        ('commission', 'Commission'),
        ('subscription', 'Subscription Payment'),
        ('boost', 'Product Boost'),
        ('feature', 'Featured Listing'),
        ('referral_earning', 'Referral Earning'),
        ('referral_payment', 'Referral Payment'),
        ('super_agent_earning', 'Super Agent Commission'),
        ('sub_agent_earning', 'Sub Agent Commission'),
        ('agent_signup_bonus', 'Agent Signup Bonus'),
        ('user_signup_bonus', 'User Signup Bonus'),
        ('referral_link_payment', 'Referral Link Payment'),
        ('service_payment', 'Service Payment'),
        ('it_service_payment', 'IT Service Payment'),
        ('media_service_payment', 'Media Service Payment'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]

    wallet = models.ForeignKey(UserWallet, on_delete=models.CASCADE, related_name='transactions')
    transaction_type = models.CharField(max_length=25, choices=TRANSACTION_TYPES)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    balance_after = models.DecimalField(max_digits=15, decimal_places=2)
    description = models.TextField(blank=True)
    paystack_reference = models.CharField(max_length=100, blank=True, null=True)
    paystack_transaction_id = models.CharField(max_length=100, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.wallet.user.email} - {self.transaction_type} - ₦{self.amount}"

    class Meta:
        ordering = ['-created_at']


class PaystackTransaction(models.Model):
    """Store Paystack transaction details for reconciliation"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('abandoned', 'Abandoned'),
    ]

    TRANSACTION_TYPES = [
        ('deposit', 'Wallet Deposit'),
        ('subscription', 'Subscription Payment'),
        ('referral_payment', 'Referral Payment'),
        ('boost', 'Daily Booster Payment'),
        ('one_time', 'One-time Payment'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='paystack_transactions')
    reference = models.CharField(max_length=100, unique=True)
    paystack_transaction_id = models.CharField(max_length=100, blank=True, null=True)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    currency = models.CharField(max_length=3, default='NGN')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    paystack_status = models.CharField(max_length=50, blank=True)
    authorization_url = models.URLField(blank=True, null=True)
    access_code = models.CharField(max_length=100, blank=True, null=True)
    customer_code = models.CharField(max_length=100, blank=True, null=True)
    gateway_response = models.TextField(blank=True)
    paid_at = models.DateTimeField(blank=True, null=True)
    channel = models.CharField(max_length=50, blank=True)
    fees = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    metadata = models.JSONField(default=dict, blank=True)
    webhook_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.email} - {self.reference} - ₦{self.amount}"

    class Meta:
        ordering = ['-created_at']


class DailyBoosterPackage(models.Model):
    """
    Daily Booster packages - same as subscription packages but for daily product boosting
    """
    name = models.CharField(max_length=100)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    features = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    duration_days = models.IntegerField(default=1, help_text="Duration of daily boost in days (always 1 for daily)")
    paystack_plan_code = models.CharField(max_length=100, blank=True, null=True, help_text="Paystack plan code for daily boosters")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} Daily Booster - ₦{self.price}"

    def has_feature(self, feature_key):
        """Check if package has a specific feature"""
        return feature_key in self.features

    def get_feature_value(self, feature_key):
        """Get the value of a specific feature"""
        if self.has_feature(feature_key):
            return self.features[feature_key].get('value')
        return None

    class Meta:
        ordering = ['price']
        verbose_name = 'Daily Booster Package'
        verbose_name_plural = 'Daily Booster Packages'


class DailyBooster(models.Model):
    """
    Daily Booster - similar to Subscription but for daily product boosting
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACTIVE', 'Active'),
        ('EXPIRED', 'Expired'),
        ('CANCELLED', 'Cancelled'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='daily_boosters')
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, related_name='daily_boosters')
    package = models.ForeignKey(DailyBoosterPackage, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    payment_reference = models.CharField(max_length=100, unique=True)
    payment_method = models.CharField(max_length=20, default='wallet')  # wallet or paystack
    paystack_subscription_code = models.CharField(max_length=100, blank=True, null=True)
    paystack_customer_code = models.CharField(max_length=100, blank=True, null=True)
    wallet_transaction = models.ForeignKey(
        WalletTransaction, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='daily_booster'
    )
    
    # Boost metrics
    boost_priority = models.IntegerField(default=1, help_text="Higher number = higher priority in search results")
    views_generated = models.PositiveIntegerField(default=0)
    clicks_generated = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.company_name or self.user.email} - {self.product.title} - {self.package.name} Daily Booster"

    def activate_booster(self):
        """Activate the daily booster and set start/end dates"""
        self.status = 'ACTIVE'
        self.start_date = timezone.now()
        self.end_date = self.start_date + timedelta(days=self.package.duration_days)
        self.save()

    def is_active(self):
        """Check if daily booster is currently active"""
        now = timezone.now()
        return (
            self.status == 'ACTIVE' and
            self.start_date and
            self.end_date and
            self.start_date <= now <= self.end_date
        )

    def hours_remaining(self):
        """Get number of hours remaining in daily booster"""
        if not self.is_active() or not self.end_date:
            return 0
        remaining = self.end_date - timezone.now()
        return max(0, remaining.total_seconds() / 3600)  # Convert to hours

    def expire_booster(self):
        """Mark booster as expired"""
        self.status = 'EXPIRED'
        self.save()

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Daily Booster'
        verbose_name_plural = 'Daily Boosters'
        indexes = [
            models.Index(fields=['product', 'status']),
            models.Index(fields=['start_date', 'end_date']),
            models.Index(fields=['boost_priority']),
        ]
