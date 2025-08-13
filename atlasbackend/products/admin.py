from django.contrib import admin
from django.utils.safestring import mark_safe
from .models import (
    Category,
    CategoryGroup,
    Product,
    ProductImage,
    ProductVideo,
    ProductBrochure,
    ProductReview,
    ProductSpecification,
    ProductMedia,
    ContactSellerRequest,
    ProductRequest,
    ProductRequestReply
)
from django.utils import timezone
from django.contrib import messages

# Mark legacy media models as deprecated
class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    verbose_name = "Product Image (Deprecated)"
    verbose_name_plural = "Product Images (Deprecated)"
    help_text = "DEPRECATED: Please use Product Media instead."

class ProductVideoInline(admin.TabularInline):
    model = ProductVideo
    extra = 1
    verbose_name = "Product Video (Deprecated)"
    verbose_name_plural = "Product Videos (Deprecated)"
    help_text = "DEPRECATED: Please use Product Media instead."

class ProductBrochureInline(admin.TabularInline):
    model = ProductBrochure
    extra = 1

class ProductReviewInline(admin.TabularInline):
    model = ProductReview
    extra = 0
    readonly_fields = ['user', 'rating', 'comment', 'created_at', 'updated_at']
    can_delete = False

    def has_add_permission(self, request, obj):
        return False

class ProductSpecificationInline(admin.TabularInline):
    model = ProductSpecification
    extra = 3

class ProductMediaInline(admin.TabularInline):
    model = ProductMedia
    extra = 1

class ProductRequestReplyInline(admin.TabularInline):
    model = ProductRequestReply
    extra = 0
    readonly_fields = ['created_at']
    fields = ['sender', 'message', 'attachment', 'created_at']

@admin.register(CategoryGroup)
class CategoryGroupAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'created_by', 'created_at']
    list_filter = ['created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['slug', 'created_at', 'updated_at']

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'parent', 'group', 'display_subcategories', 'slug', 'created_by', 'created_at']
    list_filter = ['parent', 'group', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['slug', 'created_at', 'updated_at']
    
    def get_queryset(self, request):
        """Return categories ordered by hierarchy"""
        qs = super().get_queryset(request)
        # First show root categories, then their children
        return qs.order_by('parent__id', 'name')
    
    def display_subcategories(self, obj):
        """Display direct subcategories for this category"""
        subcategories = obj.children.all()
        if subcategories:
            # Format subcategories as a bulleted list with styling
            subcategory_names = [f'<span style="color:#007bff;">{sub.name}</span>' for sub in subcategories]
            return mark_safe("<ul style='margin: 0; padding-left: 15px;'>" + 
                           "".join([f"<li>{name}</li>" for name in subcategory_names]) + 
                           "</ul>")
        return mark_safe("<span style='color:#999;font-style:italic;'>No subcategories</span>")
    
    display_subcategories.short_description = "Subcategories"

# Product approval actions
def approve_products(modeladmin, request, queryset):
    """
    Admin action to approve selected product listings
    """
    approved_count = 0
    
    for product in queryset.filter(status='PENDING'):
        # Update product status
        product.status = 'APPROVED'
        product.processed_at = timezone.now()
        product.processed_by = request.user
        product.save()
        
        # Send notification email to seller (if desired)
        # try:
        #     from django.core.mail import send_mail
        #     from django.conf import settings
        #     
        #     subject = "Your Product Has Been Approved"
        #     message = f"""
        #     Congratulations!
        #     
        #     Your product "{product.title}" has been approved and is now live on our platform.
        #     
        #     Regards,
        #     The Atlas Team
        #     """
        #     
        #     from_email = settings.DEFAULT_FROM_EMAIL
        #     recipient_list = [product.seller.email]
        #     send_mail(subject, message, from_email, recipient_list, fail_silently=True)
        # except Exception as e:
        #     # Log the error but continue processing
        #     import logging
        #     logger = logging.getLogger(__name__)
        #     logger.error(f"Failed to send product approval email: {e}")
        
        approved_count += 1
    
    if approved_count > 0:
        messages.success(request, f"{approved_count} product(s) successfully approved.")
    else:
        messages.info(request, "No pending products were found to approve.")

approve_products.short_description = "Approve selected products"

def reject_products(modeladmin, request, queryset):
    """
    Admin action to reject selected products
    """
    # We can only process a rejection if a reason is provided
    # The admin will need to use the change form to add a rejection reason
    pending_count = queryset.filter(status='PENDING').count()
    if pending_count > 0:
        messages.warning(request, f"Please edit each product individually to provide a rejection reason. {pending_count} pending product(s) found.")
    else:
        messages.info(request, "No pending products were found to reject.")

reject_products.short_description = "Reject selected products (requires editing to add reason)"

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'seller', 'status', 'is_active', 'is_featured', 'view_count', 'created_at']
    list_filter = ['category', 'status', 'is_active', 'is_featured', 'created_at']
    search_fields = ['title', 'description', 'keywords', 'article_model_no']
    readonly_fields = ['slug', 'view_count', 'created_at', 'updated_at', 'processed_at']
    filter_horizontal = ['related_products']
    inlines = [ProductMediaInline, ProductBrochureInline, ProductReviewInline, ProductSpecificationInline]
    actions = [approve_products, reject_products]
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'slug', 'product_type', 'keywords', 'article_model_no', 'seller')
        }),
        ('Categorization', {
            'fields': ('category',)
        }),
        ('Content', {
            'fields': ('description', 'specification', 'production_capacity', 
                      'packaging_delivery', 'benefits', 'others', 
                      'customer_feedback', 'questions_answers')
        }),
        ('Approval', {
            'fields': ('status', 'rejection_reason', 'processed_at', 'processed_by'),
        }),
        ('Status', {
            'fields': ('is_active', 'is_featured')
        }),
        ('Statistics', {
            'fields': ('view_count', 'created_at', 'updated_at')
        }),
        ('Related Products', {
            'fields': ('related_products',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        # If status is being changed to APPROVED or REJECTED, handle the logic
        if change and 'status' in form.changed_data:
            if obj.status in ['APPROVED', 'REJECTED']:
                obj.processed_at = timezone.now()
                obj.processed_by = request.user
        
        super().save_model(request, obj, form, change)

@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'user', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['comment', 'user__email', 'product__title']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(ProductMedia)
class ProductMediaAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'media_type', 'title', 'is_primary', 'file', 'created_at']
    list_filter = ['media_type', 'is_primary', 'created_at', 'product__category']
    search_fields = ['title', 'product__title', 'product__seller__full_name', 'product__category__name']
    readonly_fields = ['created_at']
    list_select_related = ['product', 'product__category', 'product__seller']
    
    actions = ['make_primary_image', 'migrate_legacy_media']
    
    def make_primary_image(self, request, queryset):
        """
        Set selected image as primary and unset others
        """
        for media in queryset:
            if media.media_type == 'image':
                # Unset primary flag from all other images for this product
                ProductMedia.objects.filter(
                    product=media.product,
                    media_type='image'
                ).exclude(id=media.id).update(is_primary=False)
                
                # Set this image as primary
                media.is_primary = True
                media.save()
        
        self.message_user(request, f"Selected images have been set as primary.")
    
    make_primary_image.short_description = "Set selected images as primary"
    
    def migrate_legacy_media(self, request, queryset=None):
        """
        Migrate all legacy ProductImage and ProductVideo to ProductMedia
        """
        from django.db import transaction
        from django.core.files.base import ContentFile
        import urllib.request
        import shutil
        import tempfile
        
        images_migrated = 0
        videos_migrated = 0
        errors = 0
        
        # Migrate ProductImage
        with transaction.atomic():
            for image in ProductImage.objects.all():
                try:
                    # Check if media already exists
                    if not ProductMedia.objects.filter(
                        product=image.product,
                        media_type='image',
                        created_at=image.created_at
                    ).exists():
                        # Create new media record
                        media = ProductMedia(
                            product=image.product,
                            media_type='image',
                            is_primary=image.is_primary,
                            created_at=image.created_at
                        )
                        
                        # Get image URL and save to media
                        if image.image:
                            # Try to copy the file directly
                            media.file.save(
                                image.image.name.split('/')[-1],
                                image.image,
                                save=False
                            )
                        
                        media.save()
                        images_migrated += 1
                except Exception as e:
                    errors += 1
                    print(f"Error migrating image {image.id}: {str(e)}")
        
        # Migrate ProductVideo
        with transaction.atomic():
            for video in ProductVideo.objects.all():
                try:
                    # Check if media already exists
                    if not ProductMedia.objects.filter(
                        product=video.product,
                        media_type='video',
                        title=video.title,
                        created_at=video.created_at
                    ).exists():
                        # Create new media record
                        media = ProductMedia(
                            product=video.product,
                            media_type='video',
                            title=video.title,
                            created_at=video.created_at
                        )
                        
                        # Get video URL and save to media
                        if video.video:
                            # Try to copy the file directly
                            media.file.save(
                                video.video.name.split('/')[-1],
                                video.video,
                                save=False
                            )
                        
                        media.save()
                        videos_migrated += 1
                except Exception as e:
                    errors += 1
                    print(f"Error migrating video {video.id}: {str(e)}")
        
        self.message_user(
            request, 
            f"Migration complete: {images_migrated} images and {videos_migrated} videos migrated successfully. {errors} errors encountered."
        )
    
    migrate_legacy_media.short_description = "Migrate legacy media to unified system"
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        # Optimize query with select_related
        return qs.select_related('product', 'product__category', 'product__seller')
    
    def get_actions(self, request):
        actions = super().get_actions(request)
        # Only show migrate_legacy_media action for admins
        if not request.user.is_admin:
            if 'migrate_legacy_media' in actions:
                del actions['migrate_legacy_media']
        return actions
        
    def changelist_view(self, request, extra_context=None):
        # Add a button to migrate all legacy media
        extra_context = extra_context or {}
        if request.user.is_admin:
            extra_context['migrate_all_button'] = True
        return super().changelist_view(request, extra_context=extra_context)

@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ['product', 'is_primary', 'created_at']
    list_filter = ['is_primary', 'created_at']
    search_fields = ['product__title']
    readonly_fields = ['created_at']
    
    def get_model_perms(self, request):
        """
        Add a deprecated warning in admin interface
        """
        return {'view': True, 'add': True, 'change': True, 'delete': True}
    
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['title'] = "Product Images (Deprecated - Use Product Media instead)"
        return super().changelist_view(request, extra_context=extra_context)

@admin.register(ProductVideo)
class ProductVideoAdmin(admin.ModelAdmin):
    list_display = ['product', 'title', 'created_at']
    list_filter = ['created_at']
    search_fields = ['title', 'product__title']
    readonly_fields = ['created_at']
    
    def get_model_perms(self, request):
        """
        Add a deprecated warning in admin interface
        """
        return {'view': True, 'add': True, 'change': True, 'delete': True}
    
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['title'] = "Product Videos (Deprecated - Use Product Media instead)"
        return super().changelist_view(request, extra_context=extra_context)

@admin.register(ProductRequest)
class ProductRequestAdmin(admin.ModelAdmin):
    list_display = [
        'product_name', 
        'created_by', 
        'business_type',
        'status',
        'created_at',
        'is_buyer',
        'is_supplier',
        'only_paid_members'
    ]
    list_filter = [
        'status',
        'business_type',
        'is_buyer',
        'is_supplier',
        'only_paid_members',
        'created_at'
    ]
    search_fields = [
        'product_name',
        'created_by__email',
        'created_by__full_name',
        'details',
        'country_text',
        'state_text',
        'local_government_text'
    ]
    readonly_fields = [
        'created_at',
        'last_activity_at',
        'closed_at'
    ]
    inlines = [ProductRequestReplyInline]
    fieldsets = [
        ('Basic Information', {
            'fields': [
                'product_name',
                'category',
                'business_type',
                'created_by'
            ]
        }),
        ('Location', {
            'fields': [
                'country_text',
                'state_text',
                'local_government_text'
            ]
        }),
        ('Request Details', {
            'fields': [
                'purchase_quantity',
                'piece_unit',
                'target_unit_price',
                'buying_frequency',
                'max_budget',
                'time_of_validity',
                'details',
                'attachment'
            ]
        }),
        ('Contact Preferences', {
            'fields': [
                'only_paid_members',
                'allow_all_members',
                'is_buyer',
                'is_supplier'
            ]
        }),
        ('Status Information', {
            'fields': [
                'status',
                'created_at',
                'last_activity_at',
                'closed_at'
            ]
        })
    ]

@admin.register(ProductRequestReply)
class ProductRequestReplyAdmin(admin.ModelAdmin):
    list_display = ['product_request', 'sender', 'created_at']
    list_filter = ['created_at', 'sender']
    search_fields = ['message', 'sender__email', 'product_request__product_name']
    readonly_fields = ['created_at']


@admin.register(ContactSellerRequest)
class ContactSellerRequestAdmin(admin.ModelAdmin):
    list_display = ['product', 'sender', 'quantity', 'unit_type', 'custom_unit', 'created_at']
    list_filter = ['unit_type', 'created_at', 'product__category']
    search_fields = ['product__title', 'sender__email', 'sender__full_name', 'sourcing_details']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    raw_id_fields = ['product', 'sender']
