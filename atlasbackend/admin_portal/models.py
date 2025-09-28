from django.db import models
from django.contrib.auth import get_user_model
from cloudinary.models import CloudinaryField

User = get_user_model()

class Permission(models.Model):
    """
    Permission model defines what actions can be performed in the system.
    """
    CATEGORY_CHOICES = [
        ('USER', 'User Management'),
        ('CONTENT', 'Content Management'),
        ('SETTINGS', 'Settings Management'),
        ('REPORTS', 'Reports Management'),
        ('OTHER', 'Other')
    ]
    
    name = models.CharField(max_length=100, unique=True)
    codename = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='OTHER')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
        
    class Meta:
        ordering = ['category', 'name']


class Role(models.Model):
    """
    Role model assigns a collection of permissions to users.
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    permissions = models.ManyToManyField(Permission, related_name='roles')
    is_system_role = models.BooleanField(default=False, help_text='Indicates if this is a system-defined role that cannot be modified')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
        
    class Meta:
        ordering = ['name']


class UserRole(models.Model):
    """
    UserRole model maps roles to users with an effective date range.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_roles')
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='user_roles')
    assigned_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='assigned_roles')
    effective_from = models.DateTimeField(auto_now_add=True)
    effective_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.email} - {self.role.name}"
        
    class Meta:
        unique_together = ('user', 'role')
        ordering = ['user', 'role']


class ContactAdmin(models.Model):
    """
    Model to handle general contact admin form submissions
    """
    BUSINESS_PURPOSE_CHOICES = [
        ('buy_finished', 'Buy finished products or stock products, no customization requirements'),
        ('buy_custom', 'Buy custom products (e.g. OEM, ODM)'),
        ('represent_brands', 'Represent national products/brands'),
        ('find_agent', 'Find a purchasing agent in Atlas-WD'),
        ('new_business', 'New businesses looking for product solutions'),
        ('others', 'Others'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ]
    
    # Business purpose (from the form checkboxes)
    business_purposes = models.JSONField(
        default=list, 
        help_text="List of selected business purposes"
    )
    
    # Contact information
    full_name = models.CharField(max_length=100)
    company_name = models.CharField(max_length=200, blank=True, null=True)
    email_address = models.EmailField()
    country_region = models.CharField(max_length=100)
    
    # Message/Comments
    comments = models.TextField(help_text="User's message or comments")
    
    # Status and admin response
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    admin_response = models.TextField(blank=True, null=True, help_text="Admin's response to the inquiry")
    admin_responder = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        blank=True, 
        null=True, 
        related_name='admin_contact_responses'
    )
    responded_at = models.DateTimeField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Contact Admin"
        verbose_name_plural = "Contact Admin Submissions"
    
    def __str__(self):
        return f"{self.full_name} - {self.email_address} ({self.status})"
    
    @property
    def business_purposes_display(self):
        """Return a readable list of business purposes"""
        purpose_dict = dict(self.BUSINESS_PURPOSE_CHOICES)
        return [purpose_dict.get(purpose, purpose) for purpose in self.business_purposes]


class QuickGuide(models.Model):
    """
    Model for Quick Guide resources that help new users understand the platform.
    Admins can upload videos, images, documents, and other files.
    """
    
    GUIDE_TYPE_CHOICES = [
        ('getting_started', 'Getting Started'),
        ('account_setup', 'Account Setup'),
        ('product_listing', 'Product Listing'),
        ('messaging', 'Messaging & Communication'),
        ('payments', 'Payments & Transactions'),
        ('agent_program', 'Agent Program'),
        ('business_verification', 'Business Verification'),
        ('troubleshooting', 'Troubleshooting'),
        ('faq', 'Frequently Asked Questions'),
        ('other', 'Other'),
    ]
    
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('archived', 'Archived'),
    ]
    
    FILE_TYPE_CHOICES = [
        ('video', 'Video'),
        ('image', 'Image'),
        ('document', 'Document'),
        ('audio', 'Audio'),
        ('other', 'Other'),
    ]
    
    # Basic information
    title = models.CharField(max_length=200, help_text="Title of the guide")
    description = models.TextField(help_text="Detailed description of what this guide covers")
    guide_type = models.CharField(max_length=30, choices=GUIDE_TYPE_CHOICES, default='other')
    
    # File upload - using CloudinaryField for various file types
    file = CloudinaryField(
        'file',
        resource_type='auto',  # Allows video, image, and raw files
        help_text="Upload video, image, document, or any other file type"
    )
    
    # File metadata
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES, default='other')
    file_size = models.PositiveIntegerField(null=True, blank=True, help_text="File size in bytes")
    original_filename = models.CharField(max_length=255, blank=True, help_text="Original filename when uploaded")
    
    # Content organization
    order = models.PositiveIntegerField(default=0, help_text="Order for displaying guides (lower numbers first)")
    tags = models.TextField(blank=True, help_text="Tags for categorizing and searching guides (separate with commas, e.g., 'introduction, basics, new-user')")
    
    # Status and visibility
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    is_featured = models.BooleanField(default=False, help_text="Show this guide prominently")
    is_beginner_friendly = models.BooleanField(default=True, help_text="Suitable for new users")
    
    # Analytics
    view_count = models.PositiveIntegerField(default=0, help_text="Number of times this guide has been viewed")
    download_count = models.PositiveIntegerField(default=0, help_text="Number of times this guide has been downloaded")
    
    # Admin information
    created_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        related_name='created_guides',
        help_text="Admin who created this guide"
    )
    updated_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='updated_guides',
        help_text="Admin who last updated this guide"
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True, help_text="When this guide was published")
    
    class Meta:
        ordering = ['guide_type', 'order', 'title']
        verbose_name = "Quick Guide"
        verbose_name_plural = "Quick Guides"
        indexes = [
            models.Index(fields=['guide_type', 'status']),
            models.Index(fields=['status', 'is_featured']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"{self.title} ({self.get_guide_type_display()})"
    
    @property
    def file_url(self):
        """Get the URL of the uploaded file"""
        if self.file:
            return self.file.url
        return None
    
    @property
    def file_extension(self):
        """Get file extension from original filename"""
        if self.original_filename:
            return self.original_filename.split('.')[-1].lower()
        return None
    
    @property
    def formatted_file_size(self):
        """Return human-readable file size"""
        if not self.file_size:
            return "Unknown size"
        
        # Convert bytes to human readable format
        for unit in ['B', 'KB', 'MB', 'GB']:
            if self.file_size < 1024.0:
                return f"{self.file_size:.1f} {unit}"
            self.file_size /= 1024.0
        return f"{self.file_size:.1f} TB"
    
    def increment_view_count(self):
        """Increment the view count"""
        self.view_count += 1
        self.save(update_fields=['view_count'])
    
    def increment_download_count(self):
        """Increment the download count"""
        self.download_count += 1
        self.save(update_fields=['download_count'])
    
    @property
    def tags_list(self):
        """Convert comma-separated tags to list"""
        if not self.tags:
            return []
        return [tag.strip() for tag in self.tags.split(',') if tag.strip()]
    
    def set_tags_from_list(self, tags_list):
        """Set tags from a list (for API usage)"""
        if isinstance(tags_list, list):
            self.tags = ', '.join(tags_list)
        else:
            self.tags = str(tags_list) if tags_list else ''


class RichTextImage(models.Model):
    """
    Model to track images uploaded for rich text editors
    """
    # Image details
    image_url = models.URLField(max_length=500, help_text="Cloudinary URL of the uploaded image")
    public_id = models.CharField(max_length=200, help_text="Cloudinary public ID")
    original_filename = models.CharField(max_length=255, help_text="Original filename of uploaded image")
    file_size = models.PositiveIntegerField(help_text="File size in bytes")
    
    # Image dimensions and format
    width = models.PositiveIntegerField(null=True, blank=True, help_text="Image width in pixels")
    height = models.PositiveIntegerField(null=True, blank=True, help_text="Image height in pixels")
    format = models.CharField(max_length=10, help_text="Image format (jpg, png, gif, etc.)")
    
    # Upload metadata
    uploaded_by = models.ForeignKey(
        'accounts.User', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        help_text="User who uploaded the image (null for anonymous uploads)"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True, help_text="When the image was uploaded")
    ip_address = models.GenericIPAddressField(null=True, blank=True, help_text="IP address of uploader")
    
    # Usage tracking
    usage_count = models.PositiveIntegerField(default=0, help_text="Number of times this image has been used")
    last_used = models.DateTimeField(null=True, blank=True, help_text="Last time this image was used")
    
    # Status
    is_active = models.BooleanField(default=True, help_text="Whether the image is active")
    
    class Meta:
        db_table = 'admin_portal_rich_text_image'
        verbose_name = 'Rich Text Image'
        verbose_name_plural = 'Rich Text Images'
        ordering = ['-uploaded_at']
        indexes = [
            models.Index(fields=['uploaded_at']),
            models.Index(fields=['uploaded_by']),
            models.Index(fields=['is_active']),
        ]
    
    def __str__(self):
        uploader = self.uploaded_by.company_name if self.uploaded_by else "Anonymous"
        return f"{self.original_filename} - {uploader} ({self.uploaded_at.strftime('%Y-%m-%d %H:%M')})"
    
    @property
    def formatted_file_size(self):
        """Return human-readable file size"""
        if not self.file_size:
            return "Unknown size"
        
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    
    @property
    def dimensions(self):
        """Return formatted dimensions"""
        if self.width and self.height:
            return f"{self.width} × {self.height}"
        return "Unknown"
    
    def increment_usage(self):
        """Increment usage count and update last used timestamp"""
        from django.utils import timezone
        self.usage_count += 1
        self.last_used = timezone.now()
        self.save(update_fields=['usage_count', 'last_used'])
