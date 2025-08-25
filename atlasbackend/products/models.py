from django.db import models
from django.conf import settings
from cloudinary_storage.storage import RawMediaCloudinaryStorage
from django.utils.text import slugify
import uuid
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

class CategoryGroup(models.Model):
    """
    Model for grouping categories under logical collections
    (e.g., "Trending Products", "Industries", "Home Use")
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_category_groups')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Category Group'
        verbose_name_plural = 'Category Groups'
        ordering = ['name']
        
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.name

class Category(models.Model):
    """
    Model for product categories with hierarchical structure (parent-child)
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, blank=True, null=True, related_name='children')
    group = models.ForeignKey(CategoryGroup, on_delete=models.SET_NULL, blank=True, null=True, related_name='categories')
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_categories')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'
        ordering = ['name']
        
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def __str__(self):
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name
    
    def get_all_children(self, include_self=True):
        """Return all child categories recursively"""
        children = []
        if include_self:
            children.append(self)
        for child in self.children.all():
            _children = child.get_all_children(include_self=True)
            if _children:
                children.extend(_children)
        return children
    
    def get_ancestors(self, include_self=True):
        """Return all parent categories recursively"""
        ancestors = []
        if include_self:
            ancestors.append(self)
        if self.parent:
            ancestors.extend(self.parent.get_ancestors(include_self=True))
        return ancestors

def product_image_path(instance, filename):
    """Generate path for product images"""
    return f'products/{instance.product.id}/{uuid.uuid4()}/{filename}'

class ProductImage(models.Model):
    """
    Model for storing product images
    """
    product = models.ForeignKey('Product', on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to=product_image_path, storage=RawMediaCloudinaryStorage())
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-is_primary', '-created_at']
        
    def __str__(self):
        return f"Image for {self.product.title}"

def product_video_path(instance, filename):
    """Generate path for product videos"""
    return f'products/{instance.product.id}/videos/{uuid.uuid4()}/{filename}'

class ProductVideo(models.Model):
    """
    Model for storing product videos
    """
    product = models.ForeignKey('Product', on_delete=models.CASCADE, related_name='videos')
    video = models.FileField(upload_to=product_video_path, storage=RawMediaCloudinaryStorage())
    title = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"Video for {self.product.title}"

def product_brochure_path(instance, filename):
    """Generate path for product brochures"""
    return f'products/{instance.product.id}/brochures/{uuid.uuid4()}/{filename}'

class ProductBrochure(models.Model):
    """
    Model for storing product brochures
    """
    product = models.ForeignKey('Product', on_delete=models.CASCADE, related_name='brochures')
    file = models.FileField(upload_to=product_brochure_path, storage=RawMediaCloudinaryStorage())
    title = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"Brochure for {self.product.title}"

class ProductSpecification(models.Model):
    """
    Model for storing product specifications as key-value pairs
    """
    product = models.ForeignKey('Product', on_delete=models.CASCADE, related_name='specifications')
    name = models.CharField(max_length=255)
    value = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['created_at']
        
    def __str__(self):
        return f"{self.name}: {self.value} for {self.product.title}"

class Product(models.Model):
    """
    Main product model with all details from the form
    """
    # Status choices for product approval
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]
    
    # Basic info
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    product_type = models.CharField(max_length=100)
    keywords = models.CharField(max_length=255, blank=True, null=True, help_text="Comma separated keywords")
    article_model_no = models.CharField(max_length=100, blank=True, null=True)
    
    # Categorization
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    
    # Rich text fields (in order of appearance on the form)
    description = models.TextField(blank=True, null=True, verbose_name="Product Description")
    specification = models.TextField(blank=True, null=True, verbose_name="Product Specification")
    production_capacity = models.TextField(blank=True, null=True, verbose_name="Production Capacity")
    packaging_delivery = models.TextField(blank=True, null=True, verbose_name="Packaging & Delivery")
    benefits = models.TextField(blank=True, null=True, verbose_name="Benefits of Product")
    others = models.TextField(blank=True, null=True, verbose_name="Others")
    customer_feedback = models.TextField(blank=True, null=True, verbose_name="Customer Feedback")
    questions_answers = models.TextField(blank=True, null=True, verbose_name="Questions and Answers")
    
    # Relations
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='products')
    related_products = models.ManyToManyField('self', blank=True, symmetrical=False, related_name='related_to')
    
    # Approval fields
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    rejection_reason = models.TextField(blank=True, null=True)
    processed_at = models.DateTimeField(blank=True, null=True)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        related_name='processed_products',
        blank=True, 
        null=True
    )
    
    # Meta data
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    view_count = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['-created_at']
        
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
            
        # Ensure slug uniqueness
        if Product.objects.filter(slug=self.slug).exclude(id=self.id).exists():
            self.slug = f"{self.slug}-{uuid.uuid4().hex[:8]}"
            
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.title

class ProductReview(models.Model):
    """
    Model for product reviews
    """
    RATING_CHOICES = [
        (1, '1 - Poor'),
        (2, '2 - Fair'),
        (3, '3 - Good'),
        (4, '4 - Very Good'),
        (5, '5 - Excellent'),
    ]
    
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='product_reviews')
    rating = models.PositiveSmallIntegerField(choices=RATING_CHOICES)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        # Multiple reviews per user per product are allowed
        
    def __str__(self):
        return f"Review by {self.user.email} for {self.product.title}"

def product_media_path(instance, filename):
    """Generate path for product media (images or videos)"""
    media_type = "images" if instance.media_type == "image" else "videos"
    return f'products/{instance.product.id}/{media_type}/{uuid.uuid4()}/{filename}'

class ProductMedia(models.Model):
    """
    Model for storing product media (images or videos)
    """
    MEDIA_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
    ]
    
    product = models.ForeignKey('Product', on_delete=models.CASCADE, related_name='media')
    media_type = models.CharField(max_length=10, choices=MEDIA_TYPE_CHOICES)
    file = models.FileField(upload_to=product_media_path, storage=RawMediaCloudinaryStorage())
    title = models.CharField(max_length=100, blank=True, null=True)
    is_primary = models.BooleanField(default=False)  # Only applicable for images
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Product Media'
        verbose_name_plural = 'Product Media'
        # Adding index to improve performance and reduce lock time
        indexes = [
            models.Index(fields=['product', 'media_type']),
            models.Index(fields=['is_primary']),
        ]
        
    def __str__(self):
        return f"{self.get_media_type_display()} for {self.product.title}"

class ContactSellerRequest(models.Model):
    """
    Model for storing contact seller form submissions
    """
    UNIT_CHOICES = [
        ('pieces', 'Pieces'),
        ('bags', 'Bags'),
        ('boxes', 'Boxes'),
        ('foot', 'Foot'),
        ('meter', 'Meter'),
        ('pairs', 'Pairs'),
        ('reams', 'Reams'),
        ('rolls', 'Rolls'),
        ('sets', 'Sets'),
        ('square_meter', 'Square Meter'),
        ('square_feet', 'Square Feet'),
        ('tons', 'Tons'),
        ('yards', 'Yards'),
        ('others', 'Others'),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='contact_requests')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_contact_requests')
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit_type = models.CharField(max_length=20, choices=UNIT_CHOICES)
    custom_unit = models.CharField(max_length=50, blank=True, null=True)  # For when unit_type is 'others'
    sourcing_details = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"Contact request for {self.product.title} by {self.sender.email}"

class ContactSellerReply(models.Model):
    """
    Reply model for ongoing conversations on ContactSellerRequest
    """
    contact_request = models.ForeignKey(ContactSellerRequest, on_delete=models.CASCADE, related_name='replies')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_contact_replies')
    message = models.TextField()
    attachment = models.FileField(upload_to='contact_seller_replies/', storage=RawMediaCloudinaryStorage(), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name_plural = 'Contact seller replies'

    def __str__(self):
        return f"Reply to contact request for {self.contact_request.product.title} by {self.sender.get_full_name()}"

class ProductRequest(models.Model):
    STATUS_CHOICES = (
        ('ACTIVE', 'Active'),
        ('IN_PROGRESS', 'In Progress'),
        ('CLOSED', 'Closed'),
        ('EXPIRED', 'Expired'),
    )

    TIME_VALIDITY_CHOICES = (
        ('1_WEEK', '1 Week'),
        ('2_WEEKS', '2 Weeks'),
        ('1_MONTH', '1 Month'),
        ('3_MONTHS', '3 Months'),
        ('6_MONTHS', '6 Months'),
    )

    BUYING_FREQUENCY_CHOICES = (
        ('WEEKLY', 'Weekly'),
        ('MONTHLY', 'Monthly'),
        ('QUARTERLY', 'Quarterly'),
        ('YEARLY', 'Yearly'),
        ('ONE_TIME', 'One Time'),
    )

    PIECE_UNIT_CHOICES = (
        ('UNITS', 'Units'),
        ('KG', 'Kilograms'),
        ('TON', 'Tons'),
        ('PIECES', 'Pieces'),
        ('BOXES', 'Boxes'),
    )

    # Basic Information
    product_name = models.CharField(max_length=255)
    category = models.ForeignKey('products.Category', on_delete=models.SET_NULL, null=True)
    # Optional free-text category input (does not link to Category model)
    category_text_input = models.CharField(max_length=255, null=True, blank=True)
    
    # Location Information (text fields)
    country_text = models.CharField(max_length=100, null=True, blank=True)
    state_text = models.CharField(max_length=100, null=True, blank=True)
    local_government_text = models.CharField(max_length=100, null=True, blank=True)
    
    # Business Information
    business_type = models.CharField(max_length=50, choices=User.BUSINESS_TYPES)
    time_of_validity = models.CharField(max_length=20, choices=TIME_VALIDITY_CHOICES, null=True, blank=True)
    
    # Quantity and Price Information
    purchase_quantity = models.IntegerField()
    piece_unit = models.CharField(max_length=20, choices=PIECE_UNIT_CHOICES, null=True, blank=True)
    target_unit_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    buying_frequency = models.CharField(max_length=20, choices=BUYING_FREQUENCY_CHOICES, null=True, blank=True)
    max_budget = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    
    # Contact Preferences
    only_paid_members = models.BooleanField(default=False)
    allow_all_members = models.BooleanField(default=True)
    is_buyer = models.BooleanField(default=True)
    is_supplier = models.BooleanField(default=False)
    
    # Details and Files
    details = models.TextField()
    attachment = models.FileField(upload_to='product_requests/', storage=RawMediaCloudinaryStorage(), null=True, blank=True)
    
    # Request Status Management
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE')
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    
    # User Information
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='product_requests')
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"{self.product_name} - {self.created_by.get_full_name()}"

    def close_request(self):
        self.status = 'CLOSED'
        self.closed_at = timezone.now()
        self.save()

    def mark_in_progress(self):
        if self.status == 'ACTIVE':
            self.status = 'IN_PROGRESS'
            self.save()

class ProductRequestReply(models.Model):
    product_request = models.ForeignKey(ProductRequest, on_delete=models.CASCADE, related_name='replies')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_request_replies')
    message = models.TextField()
    attachment = models.FileField(upload_to='product_request_replies/', storage=RawMediaCloudinaryStorage(), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Read tracking for the recipient (the product_request creator)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']
        verbose_name_plural = 'Product request replies'

    def __str__(self):
        return f"Reply to {self.product_request.product_name} by {self.sender.get_full_name()}"

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])

    def mark_as_unread(self):
        if self.is_read:
            self.is_read = False
            self.read_at = None
            self.save(update_fields=['is_read', 'read_at'])

def product_additional_file_path(instance, filename):
    """Generate path for additional product files"""
    return f'products/{instance.product.id}/additional_files/{uuid.uuid4()}/{filename}'

class ProductAdditionalFile(models.Model):
    """
    Model for storing additional product files (PDFs, images, etc.)
    These are optional files that complement or replace text fields
    """
    FIELD_CHOICES = [
        ('description', 'Product Description'),
        ('specification', 'Product Specification'),
        ('production_capacity', 'Production Capacity'),
        ('packaging_delivery', 'Packaging & Delivery'),
        ('benefits', 'Benefits of Product'),
        ('others', 'Others'),
        ('customer_feedback', 'Customer Feedback'),
        ('questions_answers', 'Questions and Answers'),
    ]
    
    product = models.ForeignKey('Product', on_delete=models.CASCADE, related_name='additional_files')
    file = models.FileField(upload_to=product_additional_file_path, storage=RawMediaCloudinaryStorage())
    field_type = models.CharField(max_length=50, choices=FIELD_CHOICES, help_text="The field this file is associated with")
    title = models.CharField(max_length=100, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Additional Product File'
        verbose_name_plural = 'Additional Product Files'
        
    def __str__(self):
        return f"Additional file ({self.get_field_type_display()}) for {self.product.title}"
