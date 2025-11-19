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
    ProductRequestReply,
    ProductAdditionalFile,
    ProductGroup
)
from django.utils import timezone
from django.contrib import messages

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

class ProductAdditionalFileInline(admin.TabularInline):
    model = ProductAdditionalFile
    extra = 1
    fields = ['field_type', 'title', 'file', 'created_at']
    readonly_fields = ['created_at']

class ProductRequestReplyInline(admin.TabularInline):
    model = ProductRequestReply
    extra = 0
    readonly_fields = ['created_at']
    fields = ['sender', 'message', 'attachment', 'created_at']
    ordering = ['created_at']  # Oldest first, newest at bottom

@admin.register(CategoryGroup)
class CategoryGroupAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'created_by', 'created_at']
    list_filter = ['created_at']
    search_fields = ['name__icontains', 'description__icontains', 'slug__icontains']
    readonly_fields = ['slug', 'created_at', 'updated_at']

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'parent', 'group', 'display_subcategories', 'slug', 'created_by', 'created_at']
    list_filter = ['parent', 'group', 'created_at']
    search_fields = ['name__icontains', 'description__icontains', 'slug__icontains', 'parent__name__icontains', 'children__name__icontains', 'group__name__icontains']
    readonly_fields = ['slug', 'created_at', 'updated_at']
    autocomplete_fields = ['parent', 'group']
    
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
    search_fields = ['title__icontains', 'description__icontains', 'keywords__icontains', 'article_model_no__icontains', 'category__name__icontains', 'category__parent__name__icontains', 'seller__full_name__icontains', 'seller__email__icontains']
    readonly_fields = ['slug', 'view_count', 'created_at', 'updated_at', 'processed_at']
    filter_horizontal = ['related_products']
    autocomplete_fields = ['category']
    inlines = [ProductMediaInline, ProductBrochureInline, ProductReviewInline, ProductSpecificationInline, ProductAdditionalFileInline]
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

@admin.register(ProductAdditionalFile)
class ProductAdditionalFileAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'field_type', 'title', 'file', 'created_at']
    list_filter = ['field_type', 'created_at', 'product__category']
    search_fields = ['title__icontains', 'product__title__icontains', 'product__seller__full_name__icontains', 'product__category__name__icontains']
    readonly_fields = ['created_at']
    raw_id_fields = ['product']

@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'user', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['comment__icontains', 'user__email__icontains', 'user__full_name__icontains', 'product__title__icontains', 'product__category__name__icontains']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(ProductMedia)
class ProductMediaAdmin(admin.ModelAdmin):
    list_display = ['id', 'product', 'media_type', 'title', 'is_primary', 'file', 'created_at']
    list_filter = ['media_type', 'is_primary', 'created_at', 'product__category']
    search_fields = ['title__icontains', 'product__title__icontains', 'product__seller__full_name__icontains', 'product__category__name__icontains', 'product__category__parent__name__icontains']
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

@admin.register(ProductRequest)
class ProductRequestAdmin(admin.ModelAdmin):
    list_display = [
        'product_name', 
        'created_by', 
        'business_type',
        'category_display',
        'status',
        'created_at',
        'is_buyer',
        'is_supplier',
        'only_paid_members'
    ]
    list_filter = [
        'status',
        'business_type',
        'category',
        'is_buyer',
        'is_supplier',
        'only_paid_members',
        'created_at'
    ]
    search_fields = [
        'product_name__icontains',
        'created_by__email__icontains',
        'created_by__full_name__icontains',
        'details__icontains',
        'country_text__icontains',
        'state_text__icontains',
        'local_government_text__icontains',
        'category__name__icontains',
        'category__parent__name__icontains',
        'category_text_input__icontains'
    ]
    readonly_fields = [
        'created_at',
        'last_activity_at',
        'closed_at'
    ]
    autocomplete_fields = ['category']
    inlines = [ProductRequestReplyInline]
    fieldsets = [
        ('Basic Information', {
            'fields': [
                'product_name',
                'category',
                'category_text_input',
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

    def category_display(self, obj):
        """Show linked category name or the free-text input as fallback."""
        return obj.category.name if obj.category else (obj.category_text_input or '-')

    category_display.short_description = 'Category'

@admin.register(ProductRequestReply)
class ProductRequestReplyAdmin(admin.ModelAdmin):
    list_display = ['product_request', 'sender', 'created_at']
    list_filter = ['created_at', 'sender']
    search_fields = ['message__icontains', 'sender__email__icontains', 'sender__full_name__icontains', 'product_request__product_name__icontains', 'product_request__category__name__icontains']
    readonly_fields = ['created_at']


@admin.register(ContactSellerRequest)
class ContactSellerRequestAdmin(admin.ModelAdmin):
    list_display = ['product', 'sender', 'quantity', 'unit_type', 'custom_unit', 'created_at']
    list_filter = ['unit_type', 'created_at', 'product__category']
    search_fields = ['product__title__icontains', 'product__category__name__icontains', 'product__category__parent__name__icontains', 'sender__email__icontains', 'sender__full_name__icontains', 'sourcing_details__icontains']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    raw_id_fields = ['product', 'sender']


@admin.register(ProductGroup)
class ProductGroupAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_by', 'product_count', 'approved_product_count', 'is_active', 'is_featured', 'display_order', 'privacy_status', 'created_at']
    list_filter = ['is_active', 'is_featured', 'created_by', 'created_at']
    search_fields = ['name__icontains', 'description__icontains', 'slug__icontains', 'created_by__company_name__icontains', 'created_by__email__icontains', 'created_by__full_name__icontains', 'products__title__icontains', 'products__category__name__icontains']
    readonly_fields = ['slug', 'created_at', 'updated_at', 'privacy_info']
    filter_horizontal = ['products']
    ordering = ['display_order', '-created_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'slug', 'description', 'created_by')
        }),
        ('Privacy & Visibility Settings', {
            'fields': ('is_active', 'is_featured', 'display_order', 'privacy_info'),
            'description': 'Groups are private to creators but publicly browsable when active with approved products'
        }),
        ('Products', {
            'fields': ('products',),
            'description': 'Select products to include in this group. Only approved products are visible in public browsing.'
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def product_count(self, obj):
        """Display total product count"""
        return obj.get_product_count()
    product_count.short_description = 'Total Products'
    
    def approved_product_count(self, obj):
        """Display approved product count"""
        return obj.get_approved_product_count()
    approved_product_count.short_description = 'Approved Products'
    
    def privacy_status(self, obj):
        """Display privacy and visibility status"""
        if not obj.is_active:
            return mark_safe('<span style="color: #999;">🔒 Private (Inactive)</span>')
        elif obj.get_approved_product_count() == 0:
            return mark_safe('<span style="color: #ff9500;">🔒 Private (No Approved Products)</span>')
        else:
            return mark_safe('<span style="color: #28a745;">🌐 Public Browsable</span>')
    privacy_status.short_description = 'Visibility Status'
    
    def privacy_info(self, obj):
        """Display detailed privacy information"""
        info = """
        <div style="background: #f8f9fa; padding: 10px; border-radius: 5px; margin: 5px 0;">
            <h4 style="margin: 0 0 10px 0; color: #495057;">🔐 Privacy Model</h4>
            <ul style="margin: 0; padding-left: 20px;">
                <li><strong>Private Management:</strong> Only the creator can manage this group</li>
                <li><strong>Public Discovery:</strong> Active groups with approved products are publicly browsable</li>
                <li><strong>Browse Endpoints:</strong>
                    <ul>
                        <li><code>/api/products/product-groups/browse/</code> - Browse all active groups</li>
                        <li><code>/api/products/product-groups/{id}/browse_products/</code> - View group products</li>
                    </ul>
                </li>
            </ul>
            <div style="margin-top: 10px; padding: 8px; background: #e3f2fd; border-radius: 3px;">
                <strong>Current Status:</strong> {status}
            </div>
        </div>
        """.format(
            id=obj.id,
            status="🌐 Publicly browsable" if obj.is_active and obj.get_approved_product_count() > 0 
            else "🔒 Private only"
        )
        return mark_safe(info)
    privacy_info.short_description = 'Privacy Information'
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        qs = super().get_queryset(request)
        qs = qs.select_related('created_by')
        
        # For now, let admins see all groups and users see all groups
        # The security is handled in the API endpoints and form validation
        # TODO: Implement proper admin-level filtering later if needed
        
        return qs
    
    def formfield_for_manytomany(self, db_field, request, **kwargs):
        """Limit product selection to user's own products"""
        if db_field.name == "products":
            # Get the object being edited from the URL or form
            obj_id = request.resolver_match.kwargs.get('object_id')
            
            if obj_id:
                # Editing existing group - show only creator's products
                try:
                    group = ProductGroup.objects.get(id=obj_id)
                    kwargs["queryset"] = Product.objects.filter(
                        seller=group.created_by,
                        is_active=True
                    ).select_related('seller', 'category').order_by('title')
                except ProductGroup.DoesNotExist:
                    kwargs["queryset"] = Product.objects.none()
            else:
                # Creating new group - show only current user's products
                kwargs["queryset"] = Product.objects.filter(
                    seller=request.user,
                    is_active=True
                ).select_related('seller', 'category').order_by('title')
                
            # Debug: Print the queryset count
            print(f"DEBUG: Products available for user {request.user}: {kwargs['queryset'].count()}")
            
        return super().formfield_for_manytomany(db_field, request, **kwargs)
    
    def has_change_permission(self, request, obj=None):
        """Only allow group owners or admins to edit groups"""
        if obj is None:
            return super().has_change_permission(request, obj)
        
        # Admin can edit any group
        if request.user.is_admin:
            return True
        
        # Group owner can edit their own group
        if obj.created_by == request.user:
            return True
        
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Only allow group owners or admins to delete groups"""
        if obj is None:
            return super().has_delete_permission(request, obj)
        
        # Admin can delete any group
        if request.user.is_admin:
            return True
        
        # Group owner can delete their own group
        if obj.created_by == request.user:
            return True
        
        return False
    
    def save_model(self, request, obj, form, change):
        """Ensure proper ownership and validate products"""
        if not change:
            # Set creator for new groups
            obj.created_by = request.user
        
        # Debug: Check what's in the form
        print(f"DEBUG save_model: Form data keys: {form.cleaned_data.keys()}")
        print(f"DEBUG save_model: Change: {change}")
        print(f"DEBUG save_model: Object ID: {obj.id}")
        
        # Save the object first
        super().save_model(request, obj, form, change)
    
    def save_related(self, request, form, formsets, change):
        """Handle many-to-many relationships after the main object is saved"""
        # Save the related objects first
        super().save_related(request, form, formsets, change)
        
        # Get the object from the form
        obj = form.instance
        
        # Debug: Print what products were selected
        if 'products' in form.cleaned_data:
            selected_products = form.cleaned_data['products']
            print(f"DEBUG: Selected products count: {selected_products.count()}")
            print(f"DEBUG: Selected products: {list(selected_products.values_list('title', flat=True))}")
            
            # Validate that all selected products belong to the group creator
            invalid_products = selected_products.exclude(seller=obj.created_by)
            
            if invalid_products.exists():
                from django.contrib import messages
                invalid_titles = list(invalid_products.values_list('title', flat=True))
                messages.warning(
                    request, 
                    f"Removed products that don't belong to you: {', '.join(invalid_titles)}"
                )
                # Remove invalid products from the group
                obj.products.remove(*invalid_products)
            
            # Show success message with product count
            valid_count = obj.products.count()
            from django.contrib import messages
            messages.success(request, f"Group '{obj.name}' saved successfully with {valid_count} products.")
        else:
            print("DEBUG: No products in form.cleaned_data")
    
    def changelist_view(self, request, extra_context=None):
        """Add extra context for changelist view"""
        extra_context = extra_context or {}
        extra_context['privacy_help'] = """
        <div style="background: #e8f4fd; border: 1px solid #bee5eb; padding: 15px; border-radius: 5px; margin-bottom: 15px;">
            <h3 style="margin: 0 0 10px 0; color: #0c5460;">🔐 Product Group Privacy Model</h3>
            <div style="display: flex; gap: 20px;">
                <div style="flex: 1;">
                    <h4 style="color: #495057;">🔒 Private Management</h4>
                    <ul style="margin: 0; padding-left: 15px; font-size: 13px;">
                        <li>Users can only manage their own groups</li>
                        <li>CRUD operations require group ownership</li>
                        <li>Private endpoints for group management</li>
                    </ul>
                </div>
                <div style="flex: 1;">
                    <h4 style="color: #495057;">🌐 Public Discovery</h4>
                    <ul style="margin: 0; padding-left: 15px; font-size: 13px;">
                        <li>Active groups are publicly browsable</li>
                        <li>Only approved products are visible</li>
                        <li>Users can discover and buy from any group</li>
                    </ul>
                </div>
            </div>
        </div>
        """
        return super().changelist_view(request, extra_context=extra_context)
