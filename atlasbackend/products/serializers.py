from rest_framework import serializers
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
    ContactSellerRequest
)
from django.conf import settings
from django.contrib.auth import get_user_model

User = get_user_model()

class UserBasicSerializer(serializers.ModelSerializer):
    """Basic user info for product listings"""
    class Meta:
        model = User
        fields = ['id', 'email', 'full_name', 'company_name', 'atlas_id', 'profile_image']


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
    class Meta:
        model = ProductMedia
        fields = ['id', 'file', 'media_type', 'title', 'is_primary', 'created_at']
        read_only_fields = ['created_at']


class ProductReviewSerializer(serializers.ModelSerializer):
    """Serializer for ProductReview model"""
    user_info = UserBasicSerializer(source='user', read_only=True)
    
    class Meta:
        model = ProductReview
        fields = ['id', 'rating', 'comment', 'user', 'user_info', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']
        extra_kwargs = {'user': {'write_only': True}}


class ProductListSerializer(serializers.ModelSerializer):
    """Simplified serializer for product listings"""
    category_info = CategorySerializer(source='category', read_only=True)
    seller_info = UserBasicSerializer(source='seller', read_only=True)
    primary_image = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    
    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'product_type', 'category', 'category_info',
            'seller', 'seller_info', 'primary_image',
            'is_featured', 'average_rating', 'view_count', 'created_at'
        ]
        read_only_fields = ['slug', 'created_at', 'view_count']
        extra_kwargs = {
            'category': {'write_only': True},
            'seller': {'write_only': True}
        }
    
    def get_primary_image(self, obj):
        primary_image = obj.images.filter(is_primary=True).first()
        if not primary_image:
            primary_image = obj.images.first()
        
        if primary_image:
            return ProductImageSerializer(primary_image).data.get('image')
        return None
    
    def get_average_rating(self, obj):
        reviews = obj.reviews.all()
        if reviews:
            return sum(review.rating for review in reviews) / len(reviews)
        return 0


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


class ProductDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for Product model including all fields and relations"""
    category_name = serializers.StringRelatedField(source='category')
    category_path = serializers.SerializerMethodField()
    seller_details = UserBasicSerializer(source='seller', read_only=True)
    media = ProductMediaSerializer(many=True, read_only=True)
    brochures = ProductBrochureSerializer(many=True, read_only=True)
    related_products = ProductSerializer(many=True, read_only=True)
    specifications = ProductSpecificationSerializer(many=True, read_only=True)
    
    class Meta:
        model = Product
        fields = [
            'id', 'title', 'slug', 'product_type', 'keywords', 
            'article_model_no', 'category', 'category_name', 
            'category_path', 'description', 'specification', 
            'specifications', 'production_capacity', 
            'packaging_delivery', 'benefits', 'others',
            'customer_feedback', 'questions_answers', 'seller',
            'seller_details', 'media', 'brochures', 'related_products',
            'is_active', 'is_featured', 'view_count', 
            'created_at', 'updated_at', 'status'
        ]
        
    def get_category_path(self, obj):
        """Get the full category path for product"""
        if not obj.category:
            return []
            
        ancestors = obj.category.get_ancestors(include_self=True)
        # Reverse the list to get correct order from root to leaf
        ancestors = list(reversed(ancestors))
        return [{"id": cat.id, "name": cat.name, "slug": cat.slug} for cat in ancestors]


class ProductCreateUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for creating and updating products
    """
    specifications = ProductSpecificationSerializer(many=True, required=False)
    
    class Meta:
        model = Product
        fields = [
            'id', 'title', 'description', 'category', 'subcategory',
            'price', 'currency', 'minimum_order_quantity', 'unit_type',
            'custom_unit', 'specifications', 'seller', 'status',
            'rejection_reason', 'is_featured', 'is_active'
        ]
        read_only_fields = ['status', 'rejection_reason']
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
            },
            'price': {
                'error_messages': {
                    'required': 'Please specify the price for your product.',
                    'invalid': 'Please enter a valid price amount.',
                    'min_value': 'The price cannot be negative.'
                }
            },
            'minimum_order_quantity': {
                'error_messages': {
                    'required': 'Please specify the minimum order quantity.',
                    'invalid': 'Please enter a valid quantity.',
                    'min_value': 'The minimum order quantity must be at least 1.'
                }
            },
            'unit_type': {
                'error_messages': {
                    'required': 'Please select a unit type for your product.',
                    'invalid_choice': 'Please select a valid unit type from the available options.'
                }
            }
        }
    
    def validate(self, data):
        """Validate the product data"""
        # Validate if the seller is creating the product
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            if not request.user.is_admin and 'seller' in data and data['seller'].id != request.user.id:
                raise serializers.ValidationError({
                    "seller": "You can only create products for yourself."
                })
        
        # Validate custom unit when unit type is 'others'
        if data.get('unit_type') == 'others' and not data.get('custom_unit'):
            raise serializers.ValidationError({
                "custom_unit": "Please specify a custom unit type since you selected 'Others'."
            })
        
        # Validate subcategory belongs to the selected category
        category = data.get('category')
        subcategory = data.get('subcategory')
        if category and subcategory and subcategory.category != category:
            raise serializers.ValidationError({
                "subcategory": "The selected subcategory does not belong to the chosen category."
            })
        
        return data
    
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
    class Meta:
        model = ContactSellerRequest
        fields = [
            'id', 'product', 'quantity', 'unit_type', 
            'custom_unit', 'sourcing_details', 'created_at'
        ]
        read_only_fields = ['created_at']
        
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
