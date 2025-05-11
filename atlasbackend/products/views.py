from rest_framework import status, viewsets, mixins, filters
from rest_framework.decorators import action, api_view, parser_classes, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from django.shortcuts import get_object_or_404
from django.db.models import Q, F
from django.utils import timezone
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
import json
import base64
from django.core.files.base import ContentFile

from .models import (
    Category,
    CategoryGroup,
    Product,
    ProductImage,
    ProductVideo,
    ProductBrochure,
    ProductReview,
    ProductMedia
)
from .serializers import (
    CategorySerializer,
    CategoryListSerializer,
    CategoryGroupSerializer,
    CategoryGroupListSerializer,
    ProductListSerializer,
    ProductDetailSerializer,
    ProductCreateUpdateSerializer,
    ProductImageSerializer,
    ProductVideoSerializer,
    ProductBrochureSerializer,
    ProductReviewSerializer,
    ProductMediaSerializer
)
from django_filters.rest_framework import DjangoFilterBackend


class IsOwnerOrAdmin(IsAuthenticated):
    """Permission to only allow owners of an object or admins to edit it"""
    
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any authenticated request
        if request.method in ['GET', 'HEAD', 'OPTIONS']:
            return True
            
        # Admin can do anything
        if request.user.is_admin:
            return True
            
        # Check if the user owns the object
        if hasattr(obj, 'created_by'):
            return obj.created_by == request.user
        elif hasattr(obj, 'seller'):
            return obj.seller == request.user
        elif hasattr(obj, 'user'):
            return obj.user == request.user
            
        return False


class IsAdminUserForCreate(IsAuthenticated):
    """
    Allow GET requests to authenticated users, but only allow admin users to create
    """
    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        
        # Allow GET/HEAD/OPTIONS for authenticated users
        if request.method in ['GET', 'HEAD', 'OPTIONS']:
            return True
            
        # Only admin can create
        if request.method == 'POST':
            return request.user.is_admin
            
        return True


class CategoryGroupViewSet(viewsets.ModelViewSet):
    """
    ViewSet for category groups
    Only admins can create, update, or delete category groups.
    """
    queryset = CategoryGroup.objects.all()
    permission_classes = [IsAdminUserForCreate]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']
    
    def get_permissions(self):
        """
        Only authenticated users can list and retrieve
        Only admins can create, update or delete category groups
        """
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsAdminUser]
        return super().get_permissions()
    
    def get_serializer_class(self):
        if self.action == 'list':
            return CategoryGroupListSerializer
        return CategoryGroupSerializer
    
    def perform_create(self, serializer):
        # Set the current user as creator
        serializer.save(created_by=self.request.user)
    
    @action(detail=True, methods=['GET'])
    def categories(self, request, pk=None):
        """Return all categories in this group"""
        group = self.get_object()
        queryset = group.categories.all()
        serializer = CategoryListSerializer(queryset, many=True)
        return Response(serializer.data)


class CategoryViewSet(viewsets.ModelViewSet):
    """
    ViewSet for product categories with hierarchical structure
    Only admins can create, update, or delete categories.
    """
    queryset = Category.objects.all()
    permission_classes = [IsAdminUserForCreate]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']
    filterset_fields = ['parent', 'group']
    
    def get_permissions(self):
        """
        Only authenticated users can list and retrieve
        Only admins can create, update or delete categories
        """
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsAdminUser]
        return super().get_permissions()
    
    def get_serializer_class(self):
        if self.action == 'list':
            return CategoryListSerializer
        return CategorySerializer
    
    def perform_create(self, serializer):
        # Set the current user as creator
        serializer.save(created_by=self.request.user)
    
    @action(detail=False, methods=['GET'])
    def root_categories(self, request):
        """Return only root categories (categories without parents)"""
        queryset = self.filter_queryset(self.get_queryset().filter(parent=None))
        serializer = CategoryListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def by_group(self, request):
        """Return categories filtered by group slug"""
        group_slug = request.query_params.get('group_slug', None)
        if group_slug:
            queryset = self.filter_queryset(self.get_queryset().filter(group__slug=group_slug))
            serializer = CategoryListSerializer(queryset, many=True)
            return Response(serializer.data)
        return Response({"detail": "Group slug parameter is required"}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['GET'])
    def subcategories(self, request, pk=None):
        """Return all subcategories of the specified category"""
        category = self.get_object()
        queryset = category.get_all_children(include_self=False)
        serializer = CategoryListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['GET'])
    def ancestors(self, request, pk=None):
        """Return all ancestor categories of the specified category"""
        category = self.get_object()
        ancestors = category.get_ancestors(include_self=False)
        serializer = CategoryListSerializer(ancestors, many=True)
        return Response(serializer.data)


class ProductViewSet(viewsets.ModelViewSet):
    """
    ViewSet for products
    """
    queryset = Product.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend]
    search_fields = ['title', 'description', 'keywords', 'article_model_no']
    ordering_fields = ['title', 'created_at', 'view_count']
    filterset_fields = ['category', 'seller', 'is_featured', 'is_active']
    
    def get_permissions(self):
        """
        Only authenticated users can list and retrieve
        Only the creator or admin can edit or delete
        """
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()
    
    def get_serializer_class(self):
        """
        Return appropriate serializer class based on action
        """
        if self.action == 'list':
            return ProductListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return ProductCreateUpdateSerializer
        return ProductDetailSerializer
    
    def retrieve(self, request, *args, **kwargs):
        """
        Increment view count on product retrieve
        """
        instance = self.get_object()
        instance.view_count = F('view_count') + 1
        instance.save()
        instance.refresh_from_db()  # Refresh to get the updated value
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
    
    def perform_create(self, serializer):
        """
        Set the current user as seller if not provided and user is not admin
        """
        if not self.request.user.is_admin and 'seller' not in serializer.validated_data:
            serializer.save(seller=self.request.user)
        else:
            serializer.save()
    
    @action(detail=False, methods=['GET'])
    def featured(self, request):
        """Return only featured products"""
        queryset = self.filter_queryset(self.get_queryset().filter(is_featured=True, is_active=True))
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ProductListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def my_products(self, request):
        """Return only current user's products"""
        queryset = self.filter_queryset(self.get_queryset().filter(seller=request.user))
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ProductListSerializer(queryset, many=True)
        return Response(serializer.data)


class ProductImageViewSet(viewsets.ModelViewSet):
    """
    ViewSet for product images
    """
    queryset = ProductImage.objects.all()
    serializer_class = ProductImageSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()
    
    def get_queryset(self):
        if 'product_pk' in self.kwargs:
            return ProductImage.objects.filter(product_id=self.kwargs['product_pk'])
        return ProductImage.objects.all()
    
    def perform_create(self, serializer):
        product = get_object_or_404(Product, id=self.kwargs['product_pk'])
        # Check if user is allowed to add images to this product
        if not self.request.user.is_admin and product.seller != self.request.user:
            return Response(
                {"detail": "You do not have permission to add images to this product."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer.save(product=product)
        
        # If this is marked as primary, make all other images non-primary
        if serializer.validated_data.get('is_primary', False):
            ProductImage.objects.filter(
                product=product
            ).exclude(
                id=serializer.instance.id
            ).update(is_primary=False)
    
    @action(detail=True, methods=['POST'])
    def set_primary(self, request, pk=None, product_pk=None):
        """
        Set this image as the primary image for the product
        """
        image = self.get_object()
        
        # Make all other images non-primary
        ProductImage.objects.filter(
            product=image.product
        ).exclude(
            id=image.id
        ).update(is_primary=False)
        
        # Set this image as primary
        image.is_primary = True
        image.save()
        
        return Response({"status": "success"})


class ProductVideoViewSet(viewsets.ModelViewSet):
    """
    ViewSet for product videos
    """
    queryset = ProductVideo.objects.all()
    serializer_class = ProductVideoSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()
    
    def get_queryset(self):
        if 'product_pk' in self.kwargs:
            return ProductVideo.objects.filter(product_id=self.kwargs['product_pk'])
        return ProductVideo.objects.all()
    
    def perform_create(self, serializer):
        product = get_object_or_404(Product, id=self.kwargs['product_pk'])
        # Check if user is allowed to add videos to this product
        if not self.request.user.is_admin and product.seller != self.request.user:
            return Response(
                {"detail": "You do not have permission to add videos to this product."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer.save(product=product)


class ProductBrochureViewSet(viewsets.ModelViewSet):
    """
    ViewSet for product brochures
    """
    queryset = ProductBrochure.objects.all()
    serializer_class = ProductBrochureSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()
    
    def get_queryset(self):
        if 'product_pk' in self.kwargs:
            return ProductBrochure.objects.filter(product_id=self.kwargs['product_pk'])
        return ProductBrochure.objects.all()
    
    def perform_create(self, serializer):
        product = get_object_or_404(Product, id=self.kwargs['product_pk'])
        # Check if user is allowed to add brochures to this product
        if not self.request.user.is_admin and product.seller != self.request.user:
            return Response(
                {"detail": "You do not have permission to add brochures to this product."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer.save(product=product)


class ProductReviewViewSet(viewsets.ModelViewSet):
    """
    ViewSet for product reviews
    """
    queryset = ProductReview.objects.all()
    serializer_class = ProductReviewSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()
    
    def get_queryset(self):
        if 'product_pk' in self.kwargs:
            return ProductReview.objects.filter(product_id=self.kwargs['product_pk'])
        return ProductReview.objects.all()
    
    def perform_create(self, serializer):
        product = get_object_or_404(Product, id=self.kwargs['product_pk'])
        
        # Check if user has already reviewed this product
        if ProductReview.objects.filter(product=product, user=self.request.user).exists():
            return Response(
                {"detail": "You have already reviewed this product."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Users cannot review their own products
        if product.seller == self.request.user:
            return Response(
                {"detail": "You cannot review your own product."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer.save(product=product, user=self.request.user)


class RelatedProductViewSet(mixins.CreateModelMixin, 
                           mixins.DestroyModelMixin, 
                           mixins.ListModelMixin, 
                           viewsets.GenericViewSet):
    """
    ViewSet for managing related products
    """
    queryset = Product.objects.all()
    serializer_class = ProductListSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        if 'product_pk' in self.kwargs:
            product = get_object_or_404(Product, id=self.kwargs['product_pk'])
            return product.related_products.all()
        return Product.objects.none()
    
    def create(self, request, product_pk=None):
        """
        Add a related product
        """
        product = get_object_or_404(Product, id=product_pk)
        
        # Check if user is allowed to add related products
        if not request.user.is_admin and product.seller != request.user:
            return Response(
                {"detail": "You do not have permission to add related products."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get the related product ID from request
        related_product_id = request.data.get('related_product_id')
        if not related_product_id:
            return Response(
                {"detail": "Related product ID is required."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Check if the related product exists
        related_product = get_object_or_404(Product, id=related_product_id)
        
        # Add the related product
        product.related_products.add(related_product)
        
        return Response({"detail": "Related product added."}, status=status.HTTP_201_CREATED)
    
    def destroy(self, request, pk=None, product_pk=None):
        """
        Remove a related product
        """
        product = get_object_or_404(Product, id=product_pk)
        
        # Check if user is allowed to remove related products
        if not request.user.is_admin and product.seller != request.user:
            return Response(
                {"detail": "You do not have permission to remove related products."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get the related product
        related_product = get_object_or_404(Product, id=pk)
        
        # Remove the related product
        product.related_products.remove(related_product)
        
        return Response({"detail": "Related product removed."}, status=status.HTTP_204_NO_CONTENT)


class ProductMediaViewSet(viewsets.ModelViewSet):
    """
    ViewSet for product media (images and videos)
    """
    queryset = ProductMedia.objects.all()
    serializer_class = ProductMediaSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['media_type']
    ordering_fields = ['created_at']
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()
    
    def get_queryset(self):
        queryset = ProductMedia.objects.all()
        
        if 'product_pk' in self.kwargs:
            queryset = queryset.filter(product_id=self.kwargs['product_pk'])
            
        # Filter by media type if provided in query parameters
        media_type = self.request.query_params.get('media_type')
        if media_type:
            queryset = queryset.filter(media_type=media_type)
            
        # Get all videos for a user if user_id is provided
        user_id = self.request.query_params.get('user_id')
        if user_id:
            queryset = queryset.filter(
                product__seller_id=user_id,
                media_type='video'
            )
            
        return queryset
    
    def perform_create(self, serializer):
        product = get_object_or_404(Product, id=self.kwargs['product_pk'])
        # Check if user is allowed to add media to this product
        if not self.request.user.is_admin and product.seller != self.request.user:
            return Response(
                {"detail": "You do not have permission to add media to this product."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # If this image is marked as primary, make all other images non-primary
        if serializer.validated_data.get('media_type') == 'image' and serializer.validated_data.get('is_primary', False):
            ProductMedia.objects.filter(
                product=product,
                media_type='image'
            ).update(is_primary=False)
        
        serializer.save(product=product)
    
    @action(detail=False, methods=['GET'])
    def user_videos(self, request):
        """
        Get all videos uploaded by a specific user
        """
        user_id = request.query_params.get('user_id')
        if not user_id:
            user_id = request.user.id  # Use current user if no user_id provided
            
        queryset = ProductMedia.objects.filter(
            product__seller_id=user_id,
            media_type='video'
        )
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
            
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
        
    @action(detail=True, methods=['POST'])
    def set_primary(self, request, pk=None, product_pk=None):
        """
        Set this image as the primary image for the product (only applicable for images)
        """
        media = self.get_object()
        
        if media.media_type != 'image':
            return Response(
                {"detail": "Only images can be set as primary."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Make all other images non-primary
        ProductMedia.objects.filter(
            product=media.product,
            media_type='image'
        ).exclude(id=media.id).update(is_primary=False)
        
        # Set this image as primary
        media.is_primary = True
        media.save()
        
        return Response({"detail": "Image set as primary."})


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser, JSONParser])
@permission_classes([IsAuthenticated])
def create_product_with_media(request):
    """Create a product with images, videos, and brochures in a single request using the unified media system.
    Supports both multipart/form-data and JSON requests.
    
    For multipart/form-data requests:
    - product_data: JSON string with product details
    - images: List of image files
    - videos: List of video files
    - video_titles: List of titles for videos (optional)
    - brochures: List of brochure files
    - brochure_titles: List of titles for brochures (optional)
    
    For JSON requests:
    - product_data: Object with product details
    - media_items: Array of objects with the following structure:
        {
            "media_type": "image" or "video",
            "base64_data": "data:image/jpeg;base64,/9j/4AAQSkZ...",
            "title": "Optional title",
            "is_primary": true/false (Optional, only for images)
        }
    - brochure_items: Array of objects with the following structure:
        {
            "base64_data": "data:application/pdf;base64,JVBERi0x...",
            "title": "Optional title"
        }
    """
    
    try:
        # Determine if this is a JSON request or a multipart/form-data request
        content_type = request.content_type.lower()
        is_json_request = 'application/json' in content_type
        
        if is_json_request:
            # Handle JSON request
            request_data = request.data
            product_data = request_data.get('product_data', {})
            
            # Set the seller to the current user if not provided and user is not admin
            if not request.user.is_admin and 'seller' not in product_data:
                product_data['seller'] = request.user.id
            
            # If user is not admin, ensure they're only creating products for themselves
            if not request.user.is_admin and 'seller' in product_data and int(product_data['seller']) != request.user.id:
                return Response(
                    {"detail": "You can only create products for yourself."},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Create the product with proper context
            product_serializer = ProductCreateUpdateSerializer(
                data=product_data,
                context={'request': request}
            )
            
            if product_serializer.is_valid():
                # For non-admin users, make sure seller is set even if validation doesn't require it
                if not request.user.is_admin:
                    product = product_serializer.save(seller=request.user)
                else:
                    product = product_serializer.save()
                
                # For JSON requests, we expect media data to be in a specific format
                # Each media item should have a 'base64_data', 'media_type', and optionally 'title' and 'is_primary'
                media_items = request_data.get('media_items', [])
                
                # Process media items
                for i, media_item in enumerate(media_items):
                    media_type = media_item.get('media_type')
                    if not media_type or media_type not in ['image', 'video']:
                        continue
                    
                    # Create a ContentFile from the base64 data
                    if 'base64_data' not in media_item:
                        continue
                        
                    try:
                        # Extract file format from base64 data (assuming proper format: data:image/jpeg;base64,...)
                        base64_data = media_item.get('base64_data', '')
                        if not base64_data or ',' not in base64_data:
                            continue
                            
                        format_data, base64_content = base64_data.split(',', 1)
                        file_format = format_data.split(';')[0].split('/')[1]
                        
                        # Create a ContentFile from the base64 data
                        binary_data = base64.b64decode(base64_content)
                        file_name = f"{media_type}_{i}.{file_format}"
                        file_content = ContentFile(binary_data, name=file_name)
                        
                        # Prepare media data
                        media_data = {
                            'file': file_content,
                            'media_type': media_type,
                            'title': media_item.get('title', f"{media_type.capitalize()} {i+1}"),
                        }
                        
                        # Set is_primary for images only
                        if media_type == 'image':
                            # If is_primary is explicitly set to True or it's the first image and no others have is_primary
                            is_primary = media_item.get('is_primary', i == 0)
                            media_data['is_primary'] = is_primary
                        
                        # Save the media item
                        media_serializer = ProductMediaSerializer(data=media_data)
                        if media_serializer.is_valid():
                            media_serializer.save(product=product)
                        else:
                            # Log the error but continue processing other files
                            print(f"Error saving {media_type} {i+1}: {media_serializer.errors}")
                    except Exception as e:
                        print(f"Error processing media item {i+1}: {str(e)}")
                
                # Process brochures for JSON requests
                brochure_items = request_data.get('brochure_items', [])
                for i, brochure_item in enumerate(brochure_items):
                    if 'base64_data' not in brochure_item:
                        continue
                    
                    try:
                        # Extract file format and content
                        base64_data = brochure_item.get('base64_data', '')
                        if not base64_data or ',' not in base64_data:
                            continue
                            
                        format_data, base64_content = base64_data.split(',', 1)
                        file_format = format_data.split(';')[0].split('/')[1]
                        
                        # Create a ContentFile from the base64 data
                        binary_data = base64.b64decode(base64_content)
                        file_name = f"brochure_{i}.{file_format}"
                        file_content = ContentFile(binary_data, name=file_name)
                        
                        brochure_data = {
                            'file': file_content,
                            'title': brochure_item.get('title', f"Brochure {i+1}"),
                        }
                        
                        brochure_serializer = ProductBrochureSerializer(data=brochure_data)
                        if brochure_serializer.is_valid():
                            brochure_serializer.save(product=product)
                        else:
                            # Log the error but continue processing other files
                            print(f"Error saving brochure {i+1}: {brochure_serializer.errors}")
                    except Exception as e:
                        print(f"Error processing brochure item {i+1}: {str(e)}")
                
                # Return the created product with details
                return Response(
                    ProductDetailSerializer(product).data,
                    status=status.HTTP_201_CREATED
                )
            
            return Response(product_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
        else:
            # Handle multipart/form-data request (original implementation)
            # Extract product data from the form
            product_data = json.loads(request.data.get('product_data', '{}'))
            
            # Set the seller to the current user if not provided and user is not admin
            if not request.user.is_admin and 'seller' not in product_data:
                product_data['seller'] = request.user.id
            
            # If user is not admin, ensure they're only creating products for themselves
            if not request.user.is_admin and 'seller' in product_data and int(product_data['seller']) != request.user.id:
                return Response(
                    {"detail": "You can only create products for yourself."},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Create the product with proper context
            product_serializer = ProductCreateUpdateSerializer(
                data=product_data,
                context={'request': request}
            )
            
            if product_serializer.is_valid():
                # For non-admin users, make sure seller is set even if validation doesn't require it
                if not request.user.is_admin:
                    product = product_serializer.save(seller=request.user)
                else:
                    product = product_serializer.save()
                
                # Process images using the unified ProductMedia model
                images = request.FILES.getlist('images')
                for i, image_file in enumerate(images):
                    media_data = {
                        'file': image_file,
                        'media_type': 'image',
                        'is_primary': i == 0  # First image is primary
                    }
                    media_serializer = ProductMediaSerializer(data=media_data)
                    if media_serializer.is_valid():
                        media_serializer.save(product=product)
                    else:
                        # Log the error but continue processing other files
                        print(f"Error saving image {i+1}: {media_serializer.errors}")
                
                # Process videos using the unified ProductMedia model
                videos = request.FILES.getlist('videos')
                video_titles = request.POST.getlist('video_titles', [])
                for i, video_file in enumerate(videos):
                    title = video_titles[i] if i < len(video_titles) else f"Video {i+1}"
                    media_data = {
                        'file': video_file,
                        'media_type': 'video',
                        'title': title
                    }
                    media_serializer = ProductMediaSerializer(data=media_data)
                    if media_serializer.is_valid():
                        media_serializer.save(product=product)
                    else:
                        # Log the error but continue processing other files
                        print(f"Error saving video {i+1}: {media_serializer.errors}")
                
                # Process brochures
                brochures = request.FILES.getlist('brochures')
                brochure_titles = request.POST.getlist('brochure_titles', [])
                for i, brochure_file in enumerate(brochures):
                    title = brochure_titles[i] if i < len(brochure_titles) else f"Brochure {i+1}"
                    brochure_data = {
                        'file': brochure_file,
                        'title': title
                    }
                    brochure_serializer = ProductBrochureSerializer(data=brochure_data)
                    if brochure_serializer.is_valid():
                        brochure_serializer.save(product=product)
                    else:
                        # Log the error but continue processing other files
                        print(f"Error saving brochure {i+1}: {brochure_serializer.errors}")
                
                # Return the created product with details
                return Response(
                    ProductDetailSerializer(product).data,
                    status=status.HTTP_201_CREATED
                )
            
            return Response(product_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_videos(request, user_id=None):
    """Get all videos uploaded by a specific user using the unified media system"""
    
    if not user_id:
        user_id = request.user.id  # Use current user if no user_id provided
        
    # Get all videos uploaded by the user using ProductMedia model
    videos = ProductMedia.objects.filter(
        product__seller_id=user_id,
        media_type='video'
    )
    
    # Return the video data
    serializer = ProductMediaSerializer(videos, many=True)
    return Response(serializer.data) 