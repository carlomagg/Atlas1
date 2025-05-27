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


class CategoryListSerializer(serializers.ModelSerializer):
    """Simple serializer for listing categories"""
    group_info = CategoryGroupListSerializer(source='group', read_only=True)
    
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'group', 'group_info']
        extra_kwargs = {'group': {'write_only': True}}


class CategorySerializer(serializers.ModelSerializer):
    """Detailed serializer for Category model with hierarchical support"""
    created_by_info = UserBasicSerializer(source='created_by', read_only=True)
    parent_info = CategoryListSerializer(source='parent', read_only=True)
    group_info = CategoryGroupSerializer(source='group', read_only=True)
    children = CategoryListSerializer(many=True, read_only=True)
    
    class Meta:
        model = Category
        fields = [
            'id', 'name', 'description', 'slug', 'parent', 'parent_info', 
            'group', 'group_info', 'children', 'created_by', 'created_by_info', 
            'created_at', 'updated_at'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at', 'children']
        extra_kwargs = {
            'created_by': {'write_only': True}, 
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
        return [{"id": cat.id, "name": cat.name, "slug": cat.slug} for cat in ancestors]


class ProductCreateUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for creating and updating products
    
    This serializer handles product creation and updates, including nested specifications.
    """
    specifications = ProductSpecificationSerializer(many=True, required=False, help_text="List of product specifications")
    
    class Meta:
        model = Product
        fields = [
            'id', 'title', 'product_type', 'keywords', 'article_model_no',
            'category', 'description', 'specification', 'specifications',
            'production_capacity', 'packaging_delivery', 'benefits', 
            'others', 'customer_feedback', 'questions_answers', 
            'seller', 'is_active', 'is_featured', 'status'
        ]
        read_only_fields = ['id']
        extra_kwargs = {
            'title': {'help_text': 'Product title'},
            'product_type': {'help_text': 'Type of product'},
            'keywords': {'help_text': 'Comma separated keywords for SEO', 'required': False},
            'article_model_no': {'help_text': 'Product model number', 'required': False},
            'category': {'help_text': 'Product category ID'},
            'description': {'help_text': 'Detailed product description', 'required': False},
            'specification': {'help_text': 'Technical specifications text', 'required': False},
            'production_capacity': {'help_text': 'Production capacity details', 'required': False},
            'packaging_delivery': {'help_text': 'Packaging and delivery information', 'required': False},
            'benefits': {'help_text': 'Product benefits', 'required': False},
            'others': {'help_text': 'Additional information', 'required': False},
            'customer_feedback': {'help_text': 'Customer feedback', 'required': False},
            'questions_answers': {'help_text': 'Frequently asked questions', 'required': False},
            'seller': {'help_text': 'User ID of the seller', 'required': False},
            'is_active': {'help_text': 'Whether the product is active', 'required': False},
            'is_featured': {'help_text': 'Whether the product is featured', 'required': False},
            'status': {'help_text': 'Product status (PENDING, APPROVED, REJECTED)', 'required': False}
        }
    
    def create(self, validated_data):
        specifications_data = validated_data.pop('specifications', [])
        product = Product.objects.create(**validated_data)
        
        # Create specifications
        for spec_data in specifications_data:
            ProductSpecification.objects.create(product=product, **spec_data)
        
        return product
    
    def update(self, instance, validated_data):
        specifications_data = validated_data.pop('specifications', [])
        
        # Update product fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        # Handle specifications - clear existing and create new ones
        if specifications_data:
            instance.specifications.all().delete()
            for spec_data in specifications_data:
                ProductSpecification.objects.create(product=instance, **spec_data)
        
        return instance
        
    def validate(self, data):
        """Ensure the category is valid"""
        # Validate if the seller is creating the product
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            if not request.user.is_admin and 'seller' in data and data['seller'].id != request.user.id:
                raise serializers.ValidationError("You can only create products for yourself.")
        return data 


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
