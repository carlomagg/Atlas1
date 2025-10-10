from rest_framework import serializers
from django.core.files.base import ContentFile
from typing import Optional
import base64
import mimetypes
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from .models import (
    Category,
    CategoryGroup,
    Product,
    ProductImage,
    ProductVideo,
    ProductBrochure,
    ProductReview,
    ProductMedia,
    ProductSpecification,
    ContactSellerRequest,
    ContactSellerReply,
    ProductRequest,
    ProductRequestReply,
    ProductAdditionalFile,
    ProductGroup
)
from django.conf import settings
from django.contrib.auth import get_user_model
from companies.serializers import CompanySerializer
from messaging.models import Message

User = get_user_model()

class UserBasicSerializer(serializers.ModelSerializer):
    """Basic user info for product listings"""
    company = CompanySerializer(read_only=True)
    country_name = serializers.CharField(source='country.name', read_only=True)
    
    class Meta:
        model = User
        fields = [
            'id', 'email', 'full_name', 'company_name', 'atlas_id', 'profile_image',
            'phone_number', 'business_type', 'member_status', 'country_name', 'state',
            'website', 'business_verification_status', 'business_verified_at',
            'is_agent', 'is_agent_active', 'agent_approved_at',
            'company'  # Including the full company profile
        ]


class CategoryGroupListSerializer(serializers.ModelSerializer):
    """Simple serializer for listing category groups"""
    class Meta:
        model = CategoryGroup
        fields = ['id', 'name', 'slug']


class CategoryGroupSerializer(serializers.ModelSerializer):
    """Detailed serializer for CategoryGroup model"""
    created_by_info = UserBasicSerializer(source='created_by', read_only=True)

    class Meta:
        model = CategoryGroup
        fields = [
            'id', 'name', 'description', 'slug',
            'created_by', 'created_by_info', 'created_at', 'updated_at'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at']
        extra_kwargs = {'created_by': {'write_only': True}}


class RecursiveCategorySerializer(serializers.ModelSerializer):
    """Serializer for recursive category structure"""
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'children']

    def get_children(self, obj):
        children = obj.children.all()
        if children:
            return RecursiveCategorySerializer(children, many=True).data
        return []


class CategoryCascadeSerializer(serializers.ModelSerializer):
    """Enhanced serializer for cascading category structure with full hierarchy information"""
    parent_info = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()
    ancestors = serializers.SerializerMethodField()
    full_path = serializers.SerializerMethodField()
    level = serializers.SerializerMethodField()
    has_children = serializers.SerializerMethodField()
    product_count = serializers.SerializerMethodField()
    group_info = CategoryGroupListSerializer(source='group', read_only=True)

    class Meta:
        model = Category
        fields = [
            'id', 'name', 'slug', 'description', 'parent', 'parent_info',
            'group', 'group_info', 'children', 'ancestors', 'full_path',
            'level', 'has_children', 'product_count', 'created_at'
        ]

    def get_parent_info(self, obj):
        """Get parent category basic info"""
        if obj.parent:
            return {
                'id': obj.parent.id,
                'name': obj.parent.name,
                'slug': obj.parent.slug
            }
        return None

    def get_children(self, obj):
        """Get immediate children with basic info"""
        children = obj.children.all()
        return [{
            'id': child.id,
            'name': child.name,
            'slug': child.slug,
            'has_children': child.children.exists(),
            'product_count': child.products.filter(status='APPROVED').count()
        } for child in children]

    def get_ancestors(self, obj):
        """Get all ancestor categories from root to immediate parent"""
        ancestors = obj.get_ancestors(include_self=False)
        # Reverse to show from root to immediate parent
        ancestors.reverse()
        return [{
            'id': ancestor.id,
            'name': ancestor.name,
            'slug': ancestor.slug,
            'level': len(ancestor.get_ancestors(include_self=False))
        } for ancestor in ancestors]

    def get_full_path(self, obj):
        """Get full category path from root to current category"""
        ancestors = obj.get_ancestors(include_self=True)
        ancestors.reverse()  # Root first
        return ' > '.join([ancestor.name for ancestor in ancestors])

    def get_level(self, obj):
        """Get the depth level of this category (0 = root)"""
        return len(obj.get_ancestors(include_self=False))

    def get_has_children(self, obj):
        """Check if category has subcategories"""
        return obj.children.exists()

    def get_product_count(self, obj):
        """Get count of approved products in this category"""
        return obj.products.filter(status='APPROVED').count()


class CategoryTreeSerializer(serializers.ModelSerializer):
    """Serializer for complete category tree structure"""
    children = serializers.SerializerMethodField()
    product_count = serializers.SerializerMethodField()
    total_product_count = serializers.SerializerMethodField()
    level = serializers.SerializerMethodField()
    group_info = CategoryGroupListSerializer(source='group', read_only=True)

    class Meta:
        model = Category
        fields = [
            'id', 'name', 'slug', 'description', 'group', 'group_info',
            'children', 'product_count', 'total_product_count', 'level'
        ]

    def get_children(self, obj):
        """Recursively get all children with their subtrees"""
        children = obj.children.all().order_by('name')
        if children:
            return CategoryTreeSerializer(children, many=True, context=self.context).data
        return []

    def get_product_count(self, obj):
        """Get count of approved products directly in this category"""
        return obj.products.filter(status='APPROVED').count()

    def get_total_product_count(self, obj):
        """Get total count of approved products in this category and all subcategories"""
        all_categories = obj.get_all_children(include_self=True)
        total_count = 0
        for category in all_categories:
            total_count += category.products.filter(status='APPROVED').count()
        return total_count

    def get_level(self, obj):
        """Get the depth level of this category (0 = root)"""
        return len(obj.get_ancestors(include_self=False))


class CategoryListSerializer(serializers.ModelSerializer):
    """Simple serializer for listing categories"""
    group_info = CategoryGroupListSerializer(source='group', read_only=True)
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'group', 'group_info', 'children']
        extra_kwargs = {'group': {'write_only': True}}

    def get_children(self, obj):
        # For list view, only show immediate children to prevent deep recursion
        children = obj.children.all()
        return [{'id': child.id, 'name': child.name, 'slug': child.slug} for child in children]


class CategorySerializer(serializers.ModelSerializer):
    """Detailed serializer for Category model with hierarchical support"""
    created_by_info = UserBasicSerializer(source='created_by', read_only=True)
    parent_info = CategoryListSerializer(source='parent', read_only=True)
    group_info = CategoryGroupSerializer(source='group', read_only=True)
    children = RecursiveCategorySerializer(many=True, read_only=True)

    class Meta:
        model = Category
        fields = [
            'id', 'name', 'description', 'slug', 'parent', 'parent_info',
            'group', 'group_info', 'children', 'created_by', 'created_by_info',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at', 'children']
        extra_kwargs = {
            'created_by': {'write_only': True, 'required': False},
            'parent': {'required': False},
            'group': {'required': False}
        }


class ProductImageSerializer(serializers.ModelSerializer):
    """Serializer for ProductImage model"""
    class Meta:
        model = ProductImage
        fields = ['id', 'image', 'is_primary', 'created_at']
        read_only_fields = ['created_at']


class ProductVideoSerializer(serializers.ModelSerializer):
    """Serializer for ProductVideo model"""
    class Meta:
        model = ProductVideo
        fields = ['id', 'video', 'title', 'created_at']
        read_only_fields = ['created_at']


class ProductBrochureSerializer(serializers.ModelSerializer):
    """Serializer for ProductBrochure model"""
    class Meta:
        model = ProductBrochure
        fields = ['id', 'file', 'title', 'created_at']
        read_only_fields = ['created_at']


class ProductSpecificationSerializer(serializers.ModelSerializer):
    """Serializer for ProductSpecification model"""
    class Meta:
        model = ProductSpecification
        fields = ['id', 'name', 'value', 'created_at']
        read_only_fields = ['created_at']


class ProductMediaSerializer(serializers.ModelSerializer):
    """Serializer for ProductMedia model"""
    file_url = serializers.SerializerMethodField(read_only=True)
    product = serializers.SerializerMethodField(read_only=True)
    company = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = ProductMedia
        fields = [
            'id', 'file', 'file_url', 'media_type', 'title', 'is_primary', 'created_at',
            'product', 'company'
        ]
        read_only_fields = ['created_at']

    def get_file_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None

    def get_product(self, obj):
        p = getattr(obj, 'product', None)
        if not p:
            return None
        return {
            'id': p.id,
            'title': getattr(p, 'title', None),
            'slug': getattr(p, 'slug', None),
            'status': getattr(p, 'status', None),
            'is_active': getattr(p, 'is_active', None),
        }

    def get_company(self, obj):
        p = getattr(obj, 'product', None)
        seller = getattr(p, 'seller', None) if p else None
        if not seller:
            return None
        return {
            'id': seller.id,
            'company_name': getattr(seller, 'company_name', None),
            'atlas_id': getattr(seller, 'atlas_id', None),
        }


class ProductReviewSerializer(serializers.ModelSerializer):
    """Serializer for ProductReview model"""
    user_info = UserBasicSerializer(source='user', read_only=True)
    user_full_name = serializers.CharField(source='user.full_name', read_only=True)

    class Meta:
        model = ProductReview
        fields = ['id', 'rating', 'comment', 'user', 'user_info', 'user_full_name', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']
        extra_kwargs = {'user': {'write_only': True}}


class ProductListSerializer(serializers.ModelSerializer):
    """Simplified serializer for product listings"""
    category_info = CategorySerializer(source='category', read_only=True)
    seller_info = serializers.SerializerMethodField()
    company_info = serializers.SerializerMethodField()
    company = serializers.SerializerMethodField()
    subsidiary_info = serializers.SerializerMethodField()
    brand_info = serializers.SerializerMethodField()
    primary_image = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    highest_rating = serializers.SerializerMethodField()
    max_rating = serializers.SerializerMethodField()
    highest_review = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    seller_package = serializers.SerializerMethodField()
    seller_package_label = serializers.SerializerMethodField()
    subscription_badge = serializers.SerializerMethodField()
    daily_booster_badge = serializers.SerializerMethodField()
    is_boosted = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'product_type', 'category', 'category_info',
            'seller', 'seller_info', 'company_info', 'company', 'subsidiary', 'subsidiary_info', 'brand_info', 'primary_image',
            'is_featured', 'average_rating', 'highest_rating', 'max_rating', 'highest_review', 
            'review_count', 'view_count', 'created_at',
            'seller_package', 'seller_package_label', 'subscription_badge', 
            'daily_booster_badge', 'is_boosted'
        ]
        read_only_fields = ['slug', 'created_at', 'view_count']
        extra_kwargs = {
            'category': {'write_only': True},
            'seller': {'write_only': True}
        }

    def get_primary_image(self, obj):
        # Use unified ProductMedia (same as admin) rather than legacy ProductImage
        primary_media = obj.media.filter(media_type='image', is_primary=True).first()
        if not primary_media:
            primary_media = obj.media.filter(media_type='image').first()

        if primary_media:
            # Return the direct file URL string for list thumbnails
            return ProductMediaSerializer(primary_media).data.get('file')
        return None

    def get_average_rating(self, obj):
        # Use annotated value if available, otherwise fallback to manual calculation
        if hasattr(obj, 'avg_rating') and obj.avg_rating is not None:
            return round(obj.avg_rating, 2)
        reviews = obj.reviews.all()
        if reviews:
            return round(sum(review.rating for review in reviews) / len(reviews), 2)
        return 0

    def get_highest_rating(self, obj):
        # Use annotated value if available, otherwise fallback to manual calculation
        if hasattr(obj, 'max_rating') and obj.max_rating is not None:
            return obj.max_rating
        reviews = obj.reviews.all()
        if reviews:
            return max(review.rating for review in reviews)
        return 0

    def get_max_rating(self, obj):
        # Alias for highest_rating to support frontend expectations
        return self.get_highest_rating(obj)

    def get_highest_review(self, obj):
        # Another alias for highest_rating to support frontend expectations
        return self.get_highest_rating(obj)

    def get_review_count(self, obj):
        # Use annotated value if available, otherwise fallback to manual calculation
        if hasattr(obj, 'review_count') and obj.review_count is not None:
            return obj.review_count
        return obj.reviews.count()

    def get_seller_package(self, obj):
        # Returns the internal value of the seller's membership status (e.g., 'PREMIUM')
        return getattr(obj.seller, 'member_status', None)

    def get_seller_package_label(self, obj):
        # Returns the human-readable label for the seller's membership status (e.g., 'Premium Member')
        seller = getattr(obj, 'seller', None)
        return seller.get_member_status_display() if seller and hasattr(seller, 'get_member_status_display') else None

    def get_subscription_badge(self, obj):
        """Get the seller's active subscription badge"""
        return obj.get_subscription_badge()

    def get_daily_booster_badge(self, obj):
        """Get active daily booster badge for this product"""
        return obj.get_daily_booster_badge()

    def get_is_boosted(self, obj):
        """Check if product has an active daily booster"""
        return obj.is_boosted()

    def get_seller_info(self, obj):
        """Enhanced seller info with subsidiary navigation information"""
        seller = obj.seller
        
        # Basic seller information
        seller_data = {
            'id': seller.id,
            'email': seller.email,
            'full_name': seller.full_name,
            'company_name': seller.company_name,
            'atlas_id': seller.atlas_id,
            'profile_image': seller.profile_image.url if seller.profile_image else None,
            'phone_number': str(seller.phone_number) if seller.phone_number else None,
            'business_type': seller.business_type,
            'member_status': seller.member_status,
            'country_name': seller.country.name if seller.country else None,
            'state': seller.state,
            'website': seller.website,
            'business_verification_status': seller.business_verification_status,
            'business_verified_at': seller.business_verified_at.isoformat() if seller.business_verified_at else None,
            'is_agent': seller.is_agent,
            'is_agent_active': seller.is_agent_active,
            'agent_approved_at': seller.agent_approved_at.isoformat() if seller.agent_approved_at else None,
        }
        
        # Add subsidiary navigation information
        if obj.subsidiary:
            # This product belongs to a subsidiary
            seller_data.update({
                'subsidiary_slug': obj.subsidiary.slug,
                'subsidiary_id': obj.subsidiary.id,
                'subsidiary_name': obj.subsidiary.name,
                'is_subsidiary': True,
                'parent_company_id': obj.subsidiary.parent_company.id,
                'parent_company_name': obj.subsidiary.parent_company.company_name,
            })
        else:
            # This product belongs directly to parent company
            seller_data.update({
                'subsidiary_slug': None,
                'subsidiary_id': None,
                'subsidiary_name': None,
                'is_subsidiary': False,
                'parent_company_id': seller.company.id if hasattr(seller, 'company') else None,
                'parent_company_name': seller.company.company_name if hasattr(seller, 'company') else None,
            })
        
        return seller_data

    def get_company_info(self, obj):
        """Return the full company profile for backward compatibility"""
        seller = getattr(obj, 'seller', None)
        company = getattr(seller, 'company', None) if seller else None
        if company is None:
            return None
        # Import locally to avoid circular imports at module load time
        from companies.serializers import CompanySerializer as _CompanySerializer
        return _CompanySerializer(company, context=self.context).data

    def get_company(self, obj):
        """Alias for company_info to preserve older API consumers expecting 'company' field."""
        return self.get_company_info(obj)

    def get_subsidiary_info(self, obj):
        """Get subsidiary information if product belongs to a subsidiary"""
        if obj.subsidiary:
            from companies.serializers import CompanySubsidiaryListSerializer
            return CompanySubsidiaryListSerializer(obj.subsidiary).data
        return None

    def get_brand_info(self, obj):
        """Get brand information for this product (unified method)"""
        return obj.get_brand_info()


class ProductSerializer(serializers.ModelSerializer):
    """Base serializer for Product model"""
    category_name = serializers.StringRelatedField(source='category')
    media = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'product_type', 'category',
            'category_name', 'seller', 'media', 'is_active',
            'is_featured', 'created_at', 'status'
        ]

    def get_media(self, obj):
        # Get primary image or first image if no primary
        primary_media = obj.media.filter(media_type='image', is_primary=True).first()
        if not primary_media:
            primary_media = obj.media.filter(media_type='image').first()

        if primary_media:
            return ProductMediaSerializer(primary_media).data
        return None


class ProductAdditionalFileSerializer(serializers.ModelSerializer):
    """Serializer for ProductAdditionalFile model"""
    class Meta:
        model = ProductAdditionalFile
        fields = ['id', 'file', 'field_type', 'title', 'created_at']
        read_only_fields = ['created_at']

class ProductDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for Product model"""
    category_name = serializers.StringRelatedField(source='category')
    seller_info = serializers.SerializerMethodField()
    company_info = serializers.SerializerMethodField()
    company = serializers.SerializerMethodField()
    subsidiary_info = serializers.SerializerMethodField()
    brand_info = serializers.SerializerMethodField()
    media = ProductMediaSerializer(many=True, read_only=True)
    brochures = ProductBrochureSerializer(many=True, read_only=True)
    specifications = ProductSpecificationSerializer(many=True, read_only=True)
    seller_package = serializers.SerializerMethodField()
    seller_package_label = serializers.SerializerMethodField()
    subscription_badge = serializers.SerializerMethodField()
    daily_booster_badge = serializers.SerializerMethodField()
    is_boosted = serializers.SerializerMethodField()
    
    # Additional files for each field
    description_files = serializers.SerializerMethodField()
    specification_files = serializers.SerializerMethodField()
    production_capacity_files = serializers.SerializerMethodField()
    packaging_delivery_files = serializers.SerializerMethodField()
    benefits_files = serializers.SerializerMethodField()
    others_files = serializers.SerializerMethodField()
    customer_feedback_files = serializers.SerializerMethodField()
    questions_answers_files = serializers.SerializerMethodField()
    
    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'product_type', 'keywords',
            'article_model_no', 'category', 'category_name',
            'description', 'description_files',
            'specification', 'specification_files',
            'production_capacity', 'production_capacity_files',
            'packaging_delivery', 'packaging_delivery_files',
            'benefits', 'benefits_files',
            'others', 'others_files',
            'customer_feedback', 'customer_feedback_files',
            'questions_answers', 'questions_answers_files',
            'seller', 'seller_info', 'company_info', 'company', 'subsidiary', 'subsidiary_info', 'brand_info', 'status', 'rejection_reason',
            'is_active', 'is_featured', 'created_at', 'updated_at',
            'view_count', 'media', 'brochures', 'specifications',
            'seller_package', 'seller_package_label', 'subscription_badge',
            'daily_booster_badge', 'is_boosted'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at', 'view_count']
    
    def get_seller_name(self, obj):
        return obj.seller.get_full_name() if obj.seller else None

    def get_field_files(self, obj, field_type):
        """Helper method to get files for a specific field"""
        files = obj.additional_files.filter(field_type=field_type)
        return ProductAdditionalFileSerializer(files, many=True).data if files.exists() else []

    def get_description_files(self, obj):
        return self.get_field_files(obj, 'description')

    def get_specification_files(self, obj):
        return self.get_field_files(obj, 'specification')

    def get_production_capacity_files(self, obj):
        return self.get_field_files(obj, 'production_capacity')

    def get_packaging_delivery_files(self, obj):
        return self.get_field_files(obj, 'packaging_delivery')

    def get_benefits_files(self, obj):
        return self.get_field_files(obj, 'benefits')

    def get_others_files(self, obj):
        return self.get_field_files(obj, 'others')

    def get_customer_feedback_files(self, obj):
        return self.get_field_files(obj, 'customer_feedback')

    def get_questions_answers_files(self, obj):
        return self.get_field_files(obj, 'questions_answers')

    def get_seller_package(self, obj):
        # Returns the internal value of the seller's membership status (e.g., 'PREMIUM')
        return getattr(obj.seller, 'member_status', None)

    def get_seller_package_label(self, obj):
        # Returns the human-readable label for the seller's membership status (e.g., 'Premium Member')
        seller = getattr(obj, 'seller', None)
        return seller.get_member_status_display() if seller and hasattr(seller, 'get_member_status_display') else None

    def get_subscription_badge(self, obj):
        """Get the seller's active subscription badge"""
        return obj.get_subscription_badge()

    def get_daily_booster_badge(self, obj):
        """Get active daily booster badge for this product"""
        return obj.get_daily_booster_badge()

    def get_is_boosted(self, obj):
        """Check if product has an active daily booster"""
        return obj.is_boosted()

    def get_seller_info(self, obj):
        """Enhanced seller info with subsidiary navigation information"""
        seller = obj.seller
        
        # Basic seller information
        seller_data = {
            'id': seller.id,
            'email': seller.email,
            'full_name': seller.full_name,
            'company_name': seller.company_name,
            'atlas_id': seller.atlas_id,
            'profile_image': seller.profile_image.url if seller.profile_image else None,
            'phone_number': str(seller.phone_number) if seller.phone_number else None,
            'business_type': seller.business_type,
            'member_status': seller.member_status,
            'country_name': seller.country.name if seller.country else None,
            'state': seller.state,
            'website': seller.website,
            'business_verification_status': seller.business_verification_status,
            'business_verified_at': seller.business_verified_at.isoformat() if seller.business_verified_at else None,
            'is_agent': seller.is_agent,
            'is_agent_active': seller.is_agent_active,
            'agent_approved_at': seller.agent_approved_at.isoformat() if seller.agent_approved_at else None,
        }
        
        # Add subsidiary navigation information
        if obj.subsidiary:
            # This product belongs to a subsidiary
            seller_data.update({
                'subsidiary_slug': obj.subsidiary.slug,
                'subsidiary_id': obj.subsidiary.id,
                'subsidiary_name': obj.subsidiary.name,
                'is_subsidiary': True,
                'parent_company_id': obj.subsidiary.parent_company.id,
                'parent_company_name': obj.subsidiary.parent_company.company_name,
            })
        else:
            # This product belongs directly to parent company
            seller_data.update({
                'subsidiary_slug': None,
                'subsidiary_id': None,
                'subsidiary_name': None,
                'is_subsidiary': False,
                'parent_company_id': seller.company.id if hasattr(seller, 'company') else None,
                'parent_company_name': seller.company.company_name if hasattr(seller, 'company') else None,
            })
        
        return seller_data

    def get_subsidiary_info(self, obj):
        """Get subsidiary information if product belongs to a subsidiary"""
        if obj.subsidiary:
            from companies.serializers import CompanySubsidiaryDetailSerializer
            return CompanySubsidiaryDetailSerializer(obj.subsidiary).data
        return None

    def get_brand_info(self, obj):
        """Get brand information for this product (unified method)"""
        return obj.get_brand_info()

    def get_company_info(self, obj):
        """Return the full company profile for backward compatibility"""
        seller = getattr(obj, 'seller', None)
        company = getattr(seller, 'company', None) if seller else None
        if company is None:
            return None
        # Import locally to avoid circular imports at module load time
        from companies.serializers import CompanySerializer as _CompanySerializer
        return _CompanySerializer(company, context=self.context).data

    def get_company(self, obj):
        """Return basic company information"""
        seller = getattr(obj, 'seller', None)
        if not seller:
            return None
        
        return {
            'id': seller.id,
            'company_name': seller.company_name,
            'atlas_id': seller.atlas_id,
            'business_type': seller.business_type,
            'country_name': seller.country.name if seller.country else None,
            'state': seller.state,
            'business_verification_status': seller.business_verification_status,
        }


class ProductCreateUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for creating and updating products
    """
    specifications = ProductSpecificationSerializer(many=True, required=False)

    class Meta:
        model = Product
        fields = [
            'id', 'title', 'product_type', 'keywords', 'article_model_no',
            'category', 'subsidiary', 'description', 'specification', 'production_capacity',
            'packaging_delivery', 'benefits', 'others', 'customer_feedback',
            'questions_answers', 'specifications', 'seller', 'status',
            'rejection_reason', 'is_featured', 'is_active'
        ]
        read_only_fields = ['status', 'rejection_reason', 'seller']
        extra_kwargs = {
            'title': {
                'error_messages': {
                    'required': 'Please provide a title for your product.',
                    'blank': 'The product title cannot be empty.',
                    'max_length': 'The title is too long. Please keep it under {max_length} characters.'
                }
            },
            'description': {
                'error_messages': {
                    'required': 'Please provide a description for your product.',
                    'blank': 'The product description cannot be empty.'
                }
            },
            'category': {
                'error_messages': {
                    'required': 'Please select a category for your product.',
                    'does_not_exist': 'The selected category does not exist. Please choose a valid category.'
                }
            }
        }

    def create(self, validated_data):
        """Create a new product with specifications"""
        specifications_data = validated_data.pop('specifications', [])

        # Set the current user as seller
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['seller'] = request.user

        # Create the product
        product = super().create(validated_data)

        # Create specifications
        for spec_data in specifications_data:
            ProductSpecification.objects.create(product=product, **spec_data)

        return product

    def update(self, instance, validated_data):
        """Update a product and its specifications"""
        specifications_data = validated_data.pop('specifications', [])

        # Remove seller from validated_data if present to prevent changes
        validated_data.pop('seller', None)

        # Update the product
        instance = super().update(instance, validated_data)

        # Update specifications
        if specifications_data:
            # Remove existing specifications
            instance.specifications.all().delete()
            # Create new specifications
            for spec_data in specifications_data:
                ProductSpecification.objects.create(product=instance, **spec_data)

        return instance

    def validate_specifications(self, value):
        """Validate product specifications"""
        if value:
            for spec in value:
                if not spec.get('name'):
                    raise serializers.ValidationError("Each specification must have a name.")
                if not spec.get('value'):
                    raise serializers.ValidationError("Each specification must have a value.")
        return value


class ProductApprovalSerializer(serializers.ModelSerializer):
    """
    Serializer for admins to approve or reject products
    """
    status = serializers.ChoiceField(choices=['APPROVED', 'REJECTED'])
    rejection_reason = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = Product
        fields = ['status', 'rejection_reason']

    def validate(self, attrs):
        # If status is REJECTED, rejection_reason is required
        if attrs.get('status') == 'REJECTED' and not attrs.get('rejection_reason'):
            raise serializers.ValidationError({"rejection_reason": "Rejection reason is required when rejecting a product"})
        return attrs

    def update(self, instance, validated_data):
        from django.utils import timezone

        # Get the admin processing the product
        admin = self.context['request'].user

        # Update the product status
        instance.status = validated_data.get('status', instance.status)

        # If rejecting, add the rejection reason
        if instance.status == 'REJECTED':
            instance.rejection_reason = validated_data.get('rejection_reason')

        # Mark as processed
        instance.processed_at = timezone.now()
        instance.processed_by = admin

        instance.save()
        return instance


class ContactSellerRequestSerializer(serializers.ModelSerializer):
    """Serializer for contact seller form submissions"""
    sender_details = UserBasicSerializer(source='sender', read_only=True)
    class Meta:
        model = ContactSellerRequest
        fields = [
            'id', 'product', 'quantity', 'unit_type',
            'custom_unit', 'sourcing_details', 'created_at',
            'sender', 'sender_details'
        ]
        read_only_fields = ['created_at', 'sender']

    def validate(self, data):
        # Validate that custom_unit is provided when unit_type is 'others'
        if data.get('unit_type') == 'others' and not data.get('custom_unit'):
            raise serializers.ValidationError({
                'custom_unit': 'Custom unit is required when unit type is Others'
            })
        return data

    def create(self, validated_data):
        # Set the sender as the current user
        validated_data['sender'] = self.context['request'].user
        return super().create(validated_data)


class ContactSellerReplySerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source='sender.get_full_name', read_only=True)
    attachment_link = serializers.URLField(required=False, allow_blank=True, allow_null=True, write_only=True)
    attachment_base64 = serializers.CharField(required=False, allow_blank=True, allow_null=True, write_only=True)
    attachment_filename = serializers.CharField(required=False, allow_blank=True, allow_null=True, write_only=True)

    class Meta:
        model = ContactSellerReply
        fields = [
            'id', 'contact_request', 'sender', 'sender_name', 'message',
            'attachment', 'attachment_link', 'attachment_base64', 'attachment_filename',
            'created_at'
        ]
        read_only_fields = ['sender', 'created_at', 'contact_request']

    def create(self, validated_data):
        request = self.context.get('request')
        # URL-based attachment
        attachment_link = validated_data.pop('attachment_link', None)
        if attachment_link and not validated_data.get('attachment'):
            file_obj = self._download_from_url(attachment_link)
            validated_data['attachment'] = file_obj
        # Base64-based attachment
        if not validated_data.get('attachment'):
            b64 = validated_data.pop('attachment_base64', None)
            fname = validated_data.pop('attachment_filename', None)
            if b64:
                file_obj = self._contentfile_from_base64(b64, fname)
                validated_data['attachment'] = file_obj
        validated_data['sender'] = request.user
        return super().create(validated_data)

    def _download_from_url(self, url: str) -> ContentFile:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise serializers.ValidationError({'attachment_link': 'Invalid URL provided'})
        try:
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; AtlasBackend/1.0)'})
            with urlopen(req, timeout=20) as resp:
                content = resp.read()
                content_type = resp.headers.get('Content-Type')
        except Exception as e:
            raise serializers.ValidationError({'attachment_link': f'Could not download file: {e}'})

        filename = parsed.path.split('/')[-1] or 'attachment'
        if '.' not in filename and content_type:
            ext = mimetypes.guess_extension(content_type.split(';')[0].strip())
            if ext:
                filename = f'{filename}{ext}'
        return ContentFile(content, name=filename)

    def _contentfile_from_base64(self, data: str, filename: Optional[str]) -> ContentFile:
        try:
            if ',' in data:
                data = data.split(',', 1)[1]
            file_bytes = base64.b64decode(data)
        except Exception:
            raise serializers.ValidationError({'attachment_base64': 'Invalid base64 data'})
        name = filename or 'attachment'
        return ContentFile(file_bytes, name=name)


class ProductGroupListSerializer(serializers.ModelSerializer):
    """Simple serializer for listing product groups"""
    created_by_info = serializers.SerializerMethodField()
    product_count = serializers.SerializerMethodField()
    approved_product_count = serializers.SerializerMethodField()
    
    class Meta:
        model = ProductGroup
        fields = [
            'id', 'name', 'slug', 'description', 'is_active', 'is_featured',
            'display_order', 'created_by_info', 'product_count', 'approved_product_count',
            'created_at', 'updated_at'
        ]
    
    def get_created_by_info(self, obj):
        """Get basic creator info"""
        return {
            'id': obj.created_by.id,
            'company_name': obj.created_by.company_name,
            'atlas_id': obj.created_by.atlas_id,
            'email': obj.created_by.email
        }
    
    def get_product_count(self, obj):
        """Get total product count in group"""
        return obj.get_product_count()
    
    def get_approved_product_count(self, obj):
        """Get approved product count in group"""
        return obj.get_approved_product_count()


class ProductGroupDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for ProductGroup with products"""
    created_by_info = UserBasicSerializer(source='created_by', read_only=True)
    products = ProductListSerializer(many=True, read_only=True)
    product_count = serializers.SerializerMethodField()
    approved_product_count = serializers.SerializerMethodField()
    
    class Meta:
        model = ProductGroup
        fields = [
            'id', 'name', 'slug', 'description', 'is_active', 'is_featured',
            'display_order', 'created_by', 'created_by_info', 'products',
            'product_count', 'approved_product_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at']
        extra_kwargs = {'created_by': {'write_only': True}}
    
    def get_product_count(self, obj):
        """Get total product count in group"""
        return obj.get_product_count()
    
    def get_approved_product_count(self, obj):
        """Get approved product count in group"""
        return obj.get_approved_product_count()


class ProductGroupCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating product groups"""
    product_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        write_only=True,
        help_text="List of product IDs to add to this group"
    )
    
    class Meta:
        model = ProductGroup
        fields = [
            'id', 'name', 'description', 'is_active', 'is_featured',
            'display_order', 'product_ids'
        ]
        read_only_fields = ['id']
    
    def validate_product_ids(self, value):
        """Validate that all product IDs exist and belong to the current user"""
        if value:
            request = self.context.get('request')
            if request and hasattr(request, 'user'):
                user = request.user
                # Check if all products exist and belong to the user (unless admin)
                if not user.is_admin:
                    user_products = Product.objects.filter(seller=user).values_list('id', flat=True)
                    invalid_ids = [pid for pid in value if pid not in user_products]
                    if invalid_ids:
                        raise serializers.ValidationError(
                            f"Products with IDs {invalid_ids} do not exist or don't belong to you."
                        )
                else:
                    # Admin can add any products
                    existing_ids = Product.objects.filter(id__in=value).values_list('id', flat=True)
                    invalid_ids = [pid for pid in value if pid not in existing_ids]
                    if invalid_ids:
                        raise serializers.ValidationError(
                            f"Products with IDs {invalid_ids} do not exist."
                        )
        return value
    
    def create(self, validated_data):
        """Create product group with products"""
        product_ids = validated_data.pop('product_ids', [])
        print(f"DEBUG ProductGroupCreateUpdateSerializer.create: product_ids = {product_ids}")
        
        # Set the current user as creator
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['created_by'] = request.user
            print(f"DEBUG ProductGroupCreateUpdateSerializer.create: created_by = {request.user}")
        
        # Create the product group
        product_group = super().create(validated_data)
        print(f"DEBUG ProductGroupCreateUpdateSerializer.create: Group created with ID {product_group.id}")
        
        # Add products to the group
        if product_ids:
            products = Product.objects.filter(id__in=product_ids)
            print(f"DEBUG ProductGroupCreateUpdateSerializer.create: Found {products.count()} products to add")
            product_group.products.set(products)
            print(f"DEBUG ProductGroupCreateUpdateSerializer.create: Products added. Total: {product_group.products.count()}")
        else:
            print("DEBUG ProductGroupCreateUpdateSerializer.create: No product_ids provided")
        
        return product_group
    
    def update(self, instance, validated_data):
        """Update product group and its products"""
        product_ids = validated_data.pop('product_ids', None)
        print(f"DEBUG ProductGroupCreateUpdateSerializer.update: product_ids = {product_ids}")
        print(f"DEBUG ProductGroupCreateUpdateSerializer.update: Group ID = {instance.id}")
        
        # Update the product group
        instance = super().update(instance, validated_data)
        
        # Update products if provided
        if product_ids is not None:
            products = Product.objects.filter(id__in=product_ids)
            print(f"DEBUG ProductGroupCreateUpdateSerializer.update: Found {products.count()} products to set")
            instance.products.set(products)
            print(f"DEBUG ProductGroupCreateUpdateSerializer.update: Products set. Total: {instance.products.count()}")
        else:
            print("DEBUG ProductGroupCreateUpdateSerializer.update: No product_ids provided")
        
        return instance


class ProductGroupProductsSerializer(serializers.ModelSerializer):
    """Serializer for managing products in a group"""
    products = ProductListSerializer(many=True, read_only=True)
    
    class Meta:
        model = ProductGroup
        fields = ['id', 'name', 'slug', 'products']

class ProductRequestReplySerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source='sender.get_full_name', read_only=True)
    sender_business_name = serializers.CharField(source='sender.company_name', read_only=True)
    sender_email = serializers.EmailField(source='sender.email', read_only=True)
    attachment_link = serializers.URLField(required=False, allow_blank=True, allow_null=True, write_only=True)
    # Optional target recipient when the request creator is replying back to a supplier
    recipient_id = serializers.IntegerField(required=False, write_only=True)
    is_read = serializers.BooleanField(read_only=True)
    read_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = ProductRequestReply
        fields = [
            'id', 'product_request', 'sender', 'sender_name',
            'sender_business_name', 'sender_email', 'message', 'attachment', 'attachment_link',
            'recipient_id',
            'created_at', 'is_read', 'read_at'
        ]
        read_only_fields = ['sender', 'created_at']

    def create(self, validated_data):
        request = self.context.get('request')
        # Support URL-based attachment
        attachment_link = validated_data.pop('attachment_link', None)
        if attachment_link and not validated_data.get('attachment'):
            file_obj = self._download_from_url(attachment_link)
            validated_data['attachment'] = file_obj
        validated_data['sender'] = request.user

        # Extract and remove recipient_id from model create kwargs
        recipient_id = validated_data.pop('recipient_id', None)

        # Create the ProductRequestReply first
        reply = super().create(validated_data)

        # Build inbox Message: determine recipient
        product_request = reply.product_request
        sender = reply.sender

        # If the sender is not the request creator, deliver to creator
        if sender.id != product_request.created_by_id:
            recipient = product_request.created_by
        else:
            # Creator is replying; a recipient_id must be provided (supplier who replied before)
            if not recipient_id:
                raise serializers.ValidationError({
                    'recipient_id': 'recipient_id is required when the request creator replies.'
                })
            # Soft validation: ensure this recipient has participated on this request
            from django.contrib.auth import get_user_model
            User = get_user_model()
            try:
                recipient = User.objects.get(id=recipient_id)
                # Verify recipient has actually replied to this request before
                if not ProductRequestReply.objects.filter(
                    product_request=product_request, 
                    sender=recipient
                ).exists():
                    raise serializers.ValidationError({
                        'recipient_id': 'Recipient has not participated in this product request conversation.'
                    })
            except User.DoesNotExist:
                raise serializers.ValidationError({'recipient_id': 'Recipient user not found'})
        
        # Additional validation: ensure recipient is not the same as sender
        if recipient.id == sender.id:
            raise serializers.ValidationError({
                'recipient_id': 'Cannot send message to yourself.'
            })

        # Prepare message payload
        msg_kwargs = {
            'sender': sender,
            'recipient': recipient,
            'subject': f"Reply on request: {product_request.product_name}",
            'body': reply.message or '',
            'related_product': getattr(product_request, 'related_product', None),  # Link to product if available
        }
        
        # Handle attachment - prioritize reply attachment over multipart upload
        if reply.attachment:
            msg_kwargs['attachment'] = reply.attachment
            msg_kwargs['attachment_name'] = getattr(reply.attachment, 'name', 'attachment')
        elif request and hasattr(request, 'FILES') and 'attachment' in request.FILES:
            msg_kwargs['attachment'] = request.FILES['attachment']
            msg_kwargs['attachment_name'] = request.FILES['attachment'].name

        # Create inbox message with proper error handling
        try:
            Message.objects.create(**msg_kwargs)
        except Exception as e:
            # Log the error for debugging but don't block reply creation
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Failed to create inbox message for ProductRequestReply {reply.id}: {str(e)}")
            logger.error(f"Message kwargs: {msg_kwargs}")
            # Continue without raising exception

        return reply

    def _download_from_url(self, url: str) -> ContentFile:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise serializers.ValidationError({'attachment_link': 'Invalid URL provided'})
        try:
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; AtlasBackend/1.0)'})
            with urlopen(req, timeout=20) as resp:
                content = resp.read()
                content_type = resp.headers.get('Content-Type')
        except Exception as e:
            raise serializers.ValidationError({'attachment_link': f'Could not download file: {e}'})

        filename = parsed.path.split('/')[-1] or 'attachment'
        if '.' not in filename and content_type:
            ext = mimetypes.guess_extension(content_type.split(';')[0].strip())
            if ext:
                filename = f'{filename}{ext}'
        return ContentFile(content, name=filename)

class ProductRequestSerializer(serializers.ModelSerializer):
    replies = serializers.SerializerMethodField()
    category_name = serializers.CharField(source='category.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    created_by_business_name = serializers.CharField(source='created_by.company_name', read_only=True)
    attachment_link = serializers.URLField(required=False, allow_blank=True, allow_null=True, write_only=True)
    # Short API field mapping to model's category_text_input
    category_text = serializers.CharField(source='category_text_input', required=False, allow_blank=True, allow_null=True)
    # Base64 upload support (write-only)
    attachment_base64 = serializers.CharField(required=False, allow_blank=True, allow_null=True, write_only=True)
    attachment_filename = serializers.CharField(required=False, allow_blank=True, allow_null=True, write_only=True)

    class Meta:
        model = ProductRequest
        fields = [
            'id', 'product_name', 'category', 'category_name', 'category_text',
            'country_text', 'state_text', 'local_government_text',
            'business_type', 'time_of_validity',
            'purchase_quantity', 'piece_unit', 'target_unit_price',
            'buying_frequency', 'max_budget',
            'only_paid_members', 'allow_all_members',
            'is_buyer', 'is_supplier', 'details', 'attachment', 'attachment_link',
            'attachment_base64', 'attachment_filename',
            'status', 'created_at', 'last_activity_at',
            'created_by', 'created_by_name', 'created_by_business_name',
            'replies'
        ]
        read_only_fields = ['created_by', 'status', 'created_at', 'last_activity_at']
        extra_kwargs = {
            'category': {
                'required': False,
                'allow_null': True,
            }
        }

    def get_replies(self, obj):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        # No user in context: do not expose replies
        if not user or not user.is_authenticated:
            return []
        # Admin sees all
        if getattr(user, 'is_admin', False):
            qs = obj.replies.select_related('sender').all()
        # Creator sees all replies to their request
        elif obj.created_by_id == user.id:
            qs = obj.replies.select_related('sender').all()
        # Others only see their own replies to this request
        else:
            qs = obj.replies.select_related('sender').filter(sender_id=user.id)
        return ProductRequestReplySerializer(qs.order_by().order_by('created_at'), many=True, context={'request': request}).data  # Clear default ordering, then order oldest first, newest at bottom

    def validate(self, data):
        # Validate contact preferences
        if data.get('only_paid_members') and data.get('allow_all_members'):
            raise serializers.ValidationError({
                "contact_preference": "Cannot select both 'only paid members' and 'allow all members'"
            })

        # Validate buyer/supplier role
        if data.get('is_buyer') and data.get('is_supplier'):
            raise serializers.ValidationError({
                "role": "Cannot be both buyer and supplier"
            })
        elif not data.get('is_buyer') and not data.get('is_supplier'):
            raise serializers.ValidationError({
                "role": "Must select either buyer or supplier role"
            })

        return data

    def create(self, validated_data):
        request = self.context.get('request')
        # Support URL-based attachment
        attachment_link = validated_data.pop('attachment_link', None)
        if attachment_link and not validated_data.get('attachment'):
            file_obj = self._download_from_url(attachment_link)
            validated_data['attachment'] = file_obj
        # Support Base64-based attachment
        if not validated_data.get('attachment'):
            b64 = validated_data.pop('attachment_base64', None)
            fname = validated_data.pop('attachment_filename', None)
            if b64:
                file_obj = self._contentfile_from_base64(b64, fname)
                validated_data['attachment'] = file_obj
        validated_data['created_by'] = request.user
        return super().create(validated_data) 

    def _download_from_url(self, url: str) -> ContentFile:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise serializers.ValidationError({'attachment_link': 'Invalid URL provided'})
        try:
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; AtlasBackend/1.0)'})
            with urlopen(req, timeout=20) as resp:
                content = resp.read()
                content_type = resp.headers.get('Content-Type')
        except Exception as e:
            raise serializers.ValidationError({'attachment_link': f'Could not download file: {e}'})

        filename = parsed.path.split('/')[-1] or 'attachment'
        if '.' not in filename and content_type:
            ext = mimetypes.guess_extension(content_type.split(';')[0].strip())
            if ext:
                filename = f'{filename}{ext}'
        return ContentFile(content, name=filename)
