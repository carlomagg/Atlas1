from django.db import models
from django.contrib.auth import get_user_model
from cloudinary.models import CloudinaryField

User = get_user_model()


class BaseService(models.Model):
    """Base model for all services"""
    title = models.CharField(max_length=200)
    description = models.TextField()
    image = CloudinaryField('image', blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, help_text="Optional price. If not set, users will contact admin.")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        abstract = True
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title
    
    @property
    def has_price(self):
        """Check if service has a price set"""
        return self.price is not None and self.price > 0


class ITService(BaseService):
    """IT Services offered by the platform"""
    
    class Meta:
        verbose_name = "IT Service"
        verbose_name_plural = "IT Services"


class MediaService(BaseService):
    """Media Services offered by the platform"""
    
    class Meta:
        verbose_name = "Media Service"
        verbose_name_plural = "Media Services"


class ServiceBooking(models.Model):
    """Model to handle service booking/contact requests"""
    
    SERVICE_TYPES = [
        ('it', 'IT Service'),
        ('media', 'Media Service'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    # Service information
    service_type = models.CharField(max_length=10, choices=SERVICE_TYPES)
    service_id = models.PositiveIntegerField(help_text="ID of the specific service (IT or Media)")
    service_title = models.CharField(max_length=200, help_text="Title of the service for reference")
    
    # User information
    user = models.ForeignKey(User, on_delete=models.CASCADE, blank=True, null=True, help_text="User if logged in")
    full_name = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    atlas_id = models.CharField(max_length=50, blank=True, null=True, help_text="Atlas ID if user prefers this over email")
    
    # Booking details
    message = models.TextField(help_text="Description of what the user wants")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Payment information
    service_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, help_text="Price at time of booking")
    is_paid = models.BooleanField(default=False)
    payment_reference = models.CharField(max_length=100, blank=True, null=True, help_text="Wallet transaction reference")
    paid_at = models.DateTimeField(blank=True, null=True)
    
    # Admin response
    admin_response = models.TextField(blank=True, null=True, help_text="Admin's response to the booking request")
    admin_responder = models.ForeignKey(User, on_delete=models.SET_NULL, blank=True, null=True, related_name='admin_responses')
    responded_at = models.DateTimeField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Service Booking"
        verbose_name_plural = "Service Bookings"
    
    def __str__(self):
        return f"{self.service_title} - {self.full_name} ({self.status})"
    
    @property
    def contact_info(self):
        """Return the preferred contact method"""
        if self.email:
            return self.email
        elif self.atlas_id:
            return f"Atlas ID: {self.atlas_id}"
        return "No contact info"
    
    def get_service_object(self):
        """Get the actual service object based on type and ID"""
        if self.service_type == 'it':
            try:
                return ITService.objects.get(id=self.service_id)
            except ITService.DoesNotExist:
                return None
        elif self.service_type == 'media':
            try:
                return MediaService.objects.get(id=self.service_id)
            except MediaService.DoesNotExist:
                return None
        return None
