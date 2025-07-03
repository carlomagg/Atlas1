from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta

User = get_user_model()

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
    supporting_document = models.FileField(upload_to='invoices/documents/', null=True, blank=True)
    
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

    # User Relations
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_invoice_documents')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_invoice_documents')
    
    # Document
    invoice_file = models.FileField(upload_to='invoices/documents/')
    
    # Status and Dates
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Additional Fields
    notes = models.TextField(blank=True)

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
    
    # Document
    statement_file = models.FileField(upload_to='statements/documents/', null=True, blank=True)

    def __str__(self):
        return f"Statement {self.reference_number} - {self.company.company_name} ({self.start_date} to {self.end_date})"

    class Meta:
        ordering = ['-created_at']


class SubscriptionPackage(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    features = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    duration_days = models.IntegerField(default=30, help_text="Duration of subscription in days")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - ₦{self.price}"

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
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    payment_reference = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.email} - {self.package.name}"

    def activate_subscription(self):
        """Activate the subscription and set start/end dates"""
        self.status = 'ACTIVE'
        self.start_date = timezone.now()
        self.end_date = self.start_date + timedelta(days=self.package.duration_days)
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
            self.status = 'ACTIVE'
            self.save()

    class Meta:
        ordering = ['-created_at']
