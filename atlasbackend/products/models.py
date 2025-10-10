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
        
        # Get all direct children
        direct_children = list(self.children.all())
        children.extend(direct_children)
        
        # Recursively get all grandchildren
        for child in direct_children:
            grandchildren = child.get_all_children(include_self=False)
            children.extend(grandchildren)
        
        return children
    
    def get_all_descendant_ids(self, include_self=True):
        """Return all descendant category IDs recursively (more efficient for filtering)"""
        ids = []
        if include_self:
            ids.append(self.id)
        
        # Get all direct children IDs
        direct_children = self.children.all()
        for child in direct_children:
            ids.append(child.id)
            # Recursively get grandchildren IDs
            ids.extend(child.get_all_descendant_ids(include_self=False))
        
        return ids
    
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
    subsidiary = models.ForeignKey(
        'companies.CompanySubsidiary', 
        on_delete=models.SET_NULL, 
        related_name='products',
        blank=True, 
        null=True,
        help_text="Brand/Subsidiary this product belongs to. If null, product belongs directly to parent company."
    )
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

    def get_subscription_badge(self):
        """Get the seller's active subscription badge"""
        try:
            from transactions.models import Subscription
            from django.utils import timezone
            
            # Auto-expire any expired subscriptions for this user
            now = timezone.now()
            Subscription.objects.filter(
                user=self.seller,
                status='ACTIVE',
                end_date__lt=now,
                end_date__isnull=False
            ).update(status='EXPIRED')
            
            # Now get active subscription
            active_subscription = Subscription.objects.filter(
                user=self.seller,
                status='ACTIVE'
            ).first()
            
            if active_subscription:
                package_name = active_subscription.package.name.lower()
                if 'basic' in package_name:
                    return 'basic'
                elif 'silver' in package_name:
                    return 'silver'
                elif 'gold' in package_name:
                    return 'gold'
                elif 'diamond' in package_name:
                    return 'diamond'
                elif 'platinum' in package_name:
                    return 'platinum'
            return None
        except:
            return None

    def get_daily_booster_badge(self):
        """Get active daily booster badge for this product"""
        try:
            from transactions.models import DailyBooster
            from django.utils import timezone
            
            # Auto-expire any expired boosters for this product
            now = timezone.now()
            DailyBooster.objects.filter(
                product=self,
                status='ACTIVE',
                end_date__lt=now,
                end_date__isnull=False
            ).update(status='EXPIRED')
            
            # Now get active booster
            active_booster = DailyBooster.objects.filter(
                product=self,
                status='ACTIVE'
            ).first()
            
            if active_booster:
                package_name = active_booster.package.name.lower()
                if 'basic' in package_name:
                    return 'boosted_basic'
                elif 'silver' in package_name:
                    return 'boosted_silver'
                elif 'gold' in package_name:
                    return 'boosted_gold'
                elif 'diamond' in package_name:
                    return 'boosted_diamond'
                elif 'platinum' in package_name:
                    return 'boosted_platinum'
            return None
        except:
            return None

    def is_boosted(self):
        """Check if product has an active daily booster"""
        try:
            from transactions.models import DailyBooster
            from django.utils import timezone
            
            # Auto-expire any expired boosters for this product
            now = timezone.now()
            DailyBooster.objects.filter(
                product=self,
                status='ACTIVE',
                end_date__lt=now,
                end_date__isnull=False
            ).update(status='EXPIRED')
            
            # Now check if any active boosters exist
            return DailyBooster.objects.filter(
                product=self,
                status='ACTIVE'
            ).exists()
        except:
            return False

    def get_brand_info(self):
        """Get brand/subsidiary information for this product"""
        if self.subsidiary:
            return {
                'type': 'subsidiary',
                'id': self.subsidiary.id,
                'name': self.subsidiary.name,
                'slug': self.subsidiary.slug,
                'logo': self.subsidiary.logo.url if self.subsidiary.logo else None,
                'parent_company': self.subsidiary.parent_company.company_name
            }
        else:
            # Product belongs directly to parent company
            try:
                company = self.seller.company
                return {
                    'type': 'company',
                    'id': company.id,
                    'name': company.company_name,
                    'slug': None,  # Companies don't have slugs in current model
                    'logo': company.company_logo.url if company.company_logo else None,
                    'parent_company': company.company_name
                }
            except:
                return {
                    'type': 'unbranded',
                    'id': None,
                    'name': 'Unbranded',
                    'slug': None,
                    'logo': None,
                    'parent_company': self.seller.company_name if hasattr(self.seller, 'company_name') else 'Unknown Company'
                }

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
        ordering = ['created_at']  # Oldest first, newest at bottom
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


class ProductGroup(models.Model):
    """
    Model for grouping products together into collections
    Sellers can create their own product groups for better organization and display
    """
    name = models.CharField(max_length=100, help_text="Name of the product group (e.g., 'Summer Sale', 'Best Sellers')")
    description = models.TextField(blank=True, null=True, help_text="Description of this product group")
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    
    # Relationships
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_product_groups')
    products = models.ManyToManyField('Product', blank=True, related_name='product_groups', help_text="Products in this group")
    
    # Settings
    is_active = models.BooleanField(default=True, help_text="Whether this group is active and visible")
    is_featured = models.BooleanField(default=False, help_text="Featured groups get priority display")
    display_order = models.PositiveIntegerField(default=0, help_text="Order for displaying groups (lower numbers first)")
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['display_order', '-created_at']
        verbose_name = 'Product Group'
        verbose_name_plural = 'Product Groups'
        # Ensure sellers can't create duplicate group names
        unique_together = [['created_by', 'name']]
    
    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            # Ensure slug uniqueness across all users
            if ProductGroup.objects.filter(slug=base_slug).exclude(id=self.id).exists():
                self.slug = f"{base_slug}-{uuid.uuid4().hex[:8]}"
            else:
                self.slug = base_slug
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.name} by {self.created_by.company_name or self.created_by.email}"
    
    def get_product_count(self):
        """Get count of products in this group"""
        return self.products.count()
    
    def get_approved_products(self):
        """Get only approved products in this group"""
        return self.products.filter(status='APPROVED', is_active=True)
    
    def get_approved_product_count(self):
        """Get count of approved products in this group"""
        return self.get_approved_products().count()
