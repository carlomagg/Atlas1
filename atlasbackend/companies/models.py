from django.db import models
from django.conf import settings
from cloudinary_storage.storage import RawMediaCloudinaryStorage
from cloudinary.models import CloudinaryField
from django.utils.text import slugify
import uuid


class Company(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='company')

    company_name = models.CharField(max_length=255)
    company_image = CloudinaryField('company_image', folder='companies/images/', resource_type='image', blank=True, null=True)
    company_cover_photo = CloudinaryField('company_cover_photo', folder='companies/cover_photos/', resource_type='image', blank=True, null=True)
    company_logo = CloudinaryField('company_logo', folder='companies/logos/', resource_type='image', blank=True, null=True)

    about_us = models.TextField(blank=True, null=True)
    why_choose_us = models.TextField(blank=True, null=True)
    year_of_establishment = models.CharField(max_length=10, blank=True, null=True)
    number_of_employees = models.CharField(max_length=50, blank=True, null=True)
    annual_turnover = models.CharField(max_length=50, blank=True, null=True)
    brand_name = models.CharField(max_length=255, blank=True, null=True)
    website = models.URLField(max_length=255, blank=True, null=True)
    company_capacity = models.TextField(blank=True, null=True)
    additional_info = models.TextField(blank=True, null=True)
    questions_and_answers = models.TextField(blank=True, null=True)
    others = models.TextField(blank=True, null=True)

    address_country = models.CharField(max_length=100, blank=True, null=True)
    address_state = models.CharField(max_length=100, blank=True, null=True)
    address_city = models.CharField(max_length=100, blank=True, null=True)
    street = models.CharField(max_length=255, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.company_name or f"Company of {self.user.email}"


class CompanySubsidiary(models.Model):
    """
    Model for company subsidiaries/brands - allows companies to create multiple brands
    Each subsidiary is a child of the parent company but maintains distinct identity
    """
    parent_company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='subsidiaries')
    
    # Basic brand information
    name = models.CharField(max_length=255, help_text="Brand/Subsidiary name")
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    description = models.TextField(blank=True, null=True, help_text="Brand description and story")
    
    # Brand visuals
    logo = CloudinaryField('subsidiary_logo', folder='subsidiaries/logos/', resource_type='image', blank=True, null=True)
    cover_image = CloudinaryField('subsidiary_cover', folder='subsidiaries/covers/', resource_type='image', blank=True, null=True)
    brand_image = CloudinaryField('subsidiary_image', folder='subsidiaries/images/', resource_type='image', blank=True, null=True)
    
    # Brand details
    tagline = models.CharField(max_length=255, blank=True, null=True, help_text="Brand tagline or slogan")
    website = models.URLField(max_length=255, blank=True, null=True, help_text="Brand-specific website")
    email = models.EmailField(blank=True, null=True, help_text="Brand-specific contact email")
    phone = models.CharField(max_length=50, blank=True, null=True, help_text="Brand-specific phone number")
    
    # Brand story and details
    brand_story = models.TextField(blank=True, null=True, help_text="Detailed brand story and background")
    target_market = models.TextField(blank=True, null=True, help_text="Target market and customer base")
    brand_values = models.TextField(blank=True, null=True, help_text="Brand values and mission")
    
    # Brand address (can be different from parent company)
    address_country = models.CharField(max_length=100, blank=True, null=True)
    address_state = models.CharField(max_length=100, blank=True, null=True)
    address_city = models.CharField(max_length=100, blank=True, null=True)
    street_address = models.CharField(max_length=255, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    
    # Status and metadata
    is_active = models.BooleanField(default=True, help_text="Whether this subsidiary/brand is active")
    is_featured = models.BooleanField(default=False, help_text="Featured subsidiary for company showcase")
    
    # Analytics
    view_count = models.PositiveIntegerField(default=0, help_text="Number of times this subsidiary page was viewed")
    product_count = models.PositiveIntegerField(default=0, help_text="Number of products under this subsidiary")
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Company Subsidiary"
        verbose_name_plural = "Company Subsidiaries"
        ordering = ['-is_featured', '-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['parent_company', 'name'],
                name='unique_subsidiary_name_per_company'
            )
        ]
    
    def save(self, *args, **kwargs):
        # Generate slug if not provided
        if not self.slug:
            base_slug = slugify(self.name)
            self.slug = base_slug
            
            # Ensure slug uniqueness
            counter = 1
            while CompanySubsidiary.objects.filter(slug=self.slug).exclude(id=self.id).exists():
                self.slug = f"{base_slug}-{counter}"
                counter += 1
        
        super().save(*args, **kwargs)
        
        # Update product count after save
        self.update_product_count()
    
    def update_product_count(self):
        """Update the product count for this subsidiary"""
        try:
            from products.models import Product
            # Count all products regardless of status for accurate count
            count = Product.objects.filter(subsidiary=self).count()
            if self.product_count != count:
                CompanySubsidiary.objects.filter(id=self.id).update(product_count=count)
        except Exception as e:
            print(f"Error updating product count for subsidiary {self.id}: {e}")
            pass
    
    def get_absolute_url(self):
        """Get the URL for this subsidiary's page"""
        return f"/subsidiaries/{self.slug}/"
    
    def get_products_url(self):
        """Get the URL for this subsidiary's products"""
        return f"/subsidiaries/{self.slug}/products/"
    
    def __str__(self) -> str:
        return f"{self.name} ({self.parent_company.company_name})"


class CompanyAddress(models.Model):
    """Multiple business addresses for a company.

    The first or designated address can be set as head office via is_head_office.
    """
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='addresses')
    country = models.CharField(max_length=100)
    state_region = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    street_address = models.CharField(max_length=255, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    phone_number = models.CharField(max_length=50, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    is_head_office = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Company Address"
        verbose_name_plural = "Company Addresses"
        constraints = [
            models.UniqueConstraint(
                fields=['company'],
                condition=models.Q(is_head_office=True),
                name='unique_head_office_per_company',
            )
        ]

    def __str__(self) -> str:
        base = self.street_address or self.city or self.state_region or self.country or 'Address'
        return f"{base} ({'Head Office' if self.is_head_office else 'Branch'})"

    def save(self, *args, **kwargs):
        # If creating a first address for this company and head office not specified, set it as head office by default
        if not self.pk and not self.is_head_office:
            if not CompanyAddress.objects.filter(company=self.company).exists():
                self.is_head_office = True

        super().save(*args, **kwargs)
        # Ensure only one head office per company; if this is set as head office, unset others
        if self.is_head_office:
            CompanyAddress.objects.filter(company=self.company, is_head_office=True).exclude(pk=self.pk).update(is_head_office=False)


class CompanyCertificate(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='certificates')
    file = CloudinaryField('certificate', folder='companies/certificates/', resource_type='raw')
    title = models.CharField(max_length=255, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.title or f"Certificate {self.id}"


class CompanyBlogAward(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='blog_awards')
    file = CloudinaryField('blog_award', folder='companies/blog_awards/', resource_type='raw')
    title = models.CharField(max_length=255, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.title or f"Blog/Award {self.id}"


class ProductionSite(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='production_sites')
    name = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    file = CloudinaryField('production_site_file', folder='companies/production_sites/', resource_type='auto', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.name


class StorageSite(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='storage_sites')
    name = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    file = CloudinaryField('storage_site_file', folder='companies/storage_sites/', resource_type='auto', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.name


class Exhibition(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='exhibitions')
    name = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    file = CloudinaryField('exhibition_file', folder='companies/exhibitions/', resource_type='auto', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.name or f"Exhibition {self.id}"


class AboutUsMedia(models.Model):
    """Media files (images, videos, documents) for the about_us section"""
    
    FILE_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
        ('document', 'Document'),
    ]
    
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='about_us_media')
    file = CloudinaryField('about_us_file', folder='companies/about_us/', resource_type='auto')
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES, blank=True, null=True)
    title = models.CharField(max_length=255, blank=True, null=True, help_text="Optional title/caption for the file")
    description = models.TextField(blank=True, null=True, help_text="Optional description for the file")
    order = models.PositiveIntegerField(default=0, help_text="Order of display (0 = first)")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'uploaded_at']
        verbose_name = "About Us Media"
        verbose_name_plural = "About Us Media Files"

    def __str__(self) -> str:
        return self.title or f"{self.file_type.title()} {self.id}"

    def save(self, *args, **kwargs):
        # Auto-detect file type if not set
        if not self.file_type and self.file:
            # Try to get resource_type from Cloudinary field
            if hasattr(self.file, 'resource_type') and self.file.resource_type:
                if self.file.resource_type == 'image':
                    self.file_type = 'image'
                elif self.file.resource_type == 'video':
                    self.file_type = 'video'
                else:
                    self.file_type = 'document'
            else:
                # Fallback: detect from file extension or content type
                file_name = str(self.file)
                if hasattr(self.file, 'name') and self.file.name:
                    file_name = self.file.name
                
                file_name_lower = file_name.lower()
                
                # Image extensions
                if any(file_name_lower.endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg', '.tiff', '.ico']):
                    self.file_type = 'image'
                # Video extensions
                elif any(file_name_lower.endswith(ext) for ext in ['.mp4', '.avi', '.mov', '.wmv', '.flv', '.webm', '.mkv', '.m4v']):
                    self.file_type = 'video'
                # Default to document for everything else
                else:
                    self.file_type = 'document'
        
        # Ensure file_type is set (fallback to document)
        if not self.file_type:
            self.file_type = 'document'
            
        super().save(*args, **kwargs)



