from rest_framework import status, viewsets, mixins, filters, generics
from rest_framework.decorators import action, api_view, parser_classes, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from django.shortcuts import get_object_or_404
from django.db.models import Q, F, Value, IntegerField, OuterRef, Subquery, Case, When, Avg, Max, Count
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
import json
import base64
from django.core.files.base import ContentFile
import logging
from rest_framework.pagination import PageNumberPagination

from .models import (
    Category,
    CategoryGroup,
    Product,
    ProductImage,
    ProductVideo,
    ProductBrochure,
    ProductReview,
    ProductMedia,
    ContactSellerRequest,
    ContactSellerReply,
    ProductRequest,
    ProductRequestReply,
    ProductAdditionalFile,
    ProductGroup
)
from .serializers import (
    CategorySerializer,
    CategoryListSerializer,
    CategoryCascadeSerializer,
    CategoryTreeSerializer,
    CategoryGroupSerializer,
    CategoryGroupListSerializer,
    ProductListSerializer,
    ProductDetailSerializer,
    ProductCreateUpdateSerializer,
    ProductImageSerializer,
    ProductVideoSerializer,
    ProductBrochureSerializer,
    ProductReviewSerializer,
    ProductMediaSerializer,
    ProductApprovalSerializer,
    ContactSellerRequestSerializer,
    ContactSellerReplySerializer,
    ProductRequestSerializer,
    ProductRequestReplySerializer,
    ProductAdditionalFileSerializer,
    ProductGroupListSerializer,
    ProductGroupDetailSerializer,
    ProductGroupCreateUpdateSerializer,
    ProductGroupProductsSerializer
)
from django_filters.rest_framework import DjangoFilterBackend
from messaging.models import Message
from transactions.models import Subscription


class IsOwnerOrAdmin(IsAuthenticated):
    """Permission to only allow owners of an object or admins to edit it"""
    
    def has_permission(self, request, view):
        # First check if the user is authenticated
        if not super().has_permission(request, view):
            return False
        
        # Always allow GET/HEAD/OPTIONS for authenticated users
        if request.method in ['GET', 'HEAD', 'OPTIONS']:
            return True
            
        # For other methods (POST, PUT, PATCH, DELETE), let has_object_permission decide
        # This is a safeguard for list endpoints - individual object permissions are checked in has_object_permission
        return True
    
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any authenticated request
        if request.method in ['GET', 'HEAD', 'OPTIONS']:
            return True
            
        # Admin can do anything
        if getattr(request.user, 'is_admin', False):
            return True
            
        # Check if the user owns the object
        if hasattr(obj, 'created_by'):
            return obj.created_by == request.user
        elif hasattr(obj, 'seller'):
            return obj.seller == request.user
        elif hasattr(obj, 'user'):
            return obj.user == request.user
        elif hasattr(obj, 'product') and hasattr(obj.product, 'seller'):
            # For related objects like ProductMedia/ProductImage/ProductVideo/Brochure
            return obj.product.seller == request.user
            
        return False


class IsBusinessVerified(IsAuthenticated):
    """Permission to only allow business verified users to access certain actions"""
    
    def has_permission(self, request, view):
        # First check if the user is authenticated
        if not super().has_permission(request, view):
            return False
        
        # Admin can do anything
        if getattr(request.user, 'is_admin', False):
            return True
            
        # Check if user's business is verified
        if getattr(request.user, 'business_verification_status', 'UNVERIFIED') != 'VERIFIED':
            return False
            
        return True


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
    All authenticated users can create, update, or delete category groups they own.
    """
    queryset = CategoryGroup.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']
    
    def get_permissions(self):
        """
        Only authenticated users can list and retrieve
        Any authenticated user can create
        Only the creator or admin can edit or delete
        """
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [IsAuthenticated]
        elif self.action == 'create':
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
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
    All authenticated users can create, update, or delete categories they own.
    """
    queryset = Category.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']
    filterset_fields = ['parent', 'group']
    
    def get_permissions(self):
        """
        Allow anonymous users to see all category information (lists, details, subcategories, ancestors)
        Any authenticated user can create
        Only the creator or admin can edit or delete
        """
        if self.action in ['list', 'retrieve', 'root_categories', 'by_group', 'subcategories', 'ancestors', 'cascade', 'tree', 'for_upload']:
            # Guests can see all category information
            self.permission_classes = [AllowAny]
        elif self.action == 'create':
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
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
    
    @action(detail=False, methods=['GET'])
    def cascade(self, request):
        """Return all categories with full hierarchical information for product upload"""
        queryset = self.filter_queryset(self.get_queryset())
        serializer = CategoryCascadeSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def tree(self, request):
        """Return complete category tree structure starting from root categories"""
        # Get only root categories (no parent) and build complete tree
        root_categories = self.filter_queryset(self.get_queryset().filter(parent=None)).order_by('name')
        serializer = CategoryTreeSerializer(root_categories, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def for_upload(self, request):
        """Return categories optimized for product upload with full path information"""
        queryset = self.filter_queryset(self.get_queryset()).order_by('name')
        
        # Add full path information for better UX during product upload
        categories_data = []
        for category in queryset:
            ancestors = category.get_ancestors(include_self=True)
            ancestors.reverse()  # Root first
            full_path = ' > '.join([ancestor.name for ancestor in ancestors])
            
            categories_data.append({
                'id': category.id,
                'name': category.name,
                'slug': category.slug,
                'full_path': full_path,
                'level': len(category.get_ancestors(include_self=False)),
                'parent_id': category.parent.id if category.parent else None,
                'parent_name': category.parent.name if category.parent else None,
                'has_children': category.children.exists(),
                'product_count': category.products.filter(status='APPROVED').count(),
                'group': {
                    'id': category.group.id,
                    'name': category.group.name,
                    'slug': category.group.slug
                } if category.group else None
            })
        
        return Response({
            'count': len(categories_data),
            'results': categories_data
        })


# Define custom pagination class
class CustomPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class ProductListView(generics.ListAPIView):
    """
    API endpoint for listing all products
    """
    serializer_class = ProductListSerializer
    filter_backends = [filters.SearchFilter, DjangoFilterBackend, filters.OrderingFilter]
    search_fields = ['title', 'keywords', 'description', 'product_type']
    filterset_fields = ['seller', 'is_featured', 'seller__business_type']
    ordering_fields = ['created_at', 'updated_at', 'view_count']
    ordering = ['-seller_boost', '-is_featured', '-created_at']
    permission_classes = [AllowAny]
    pagination_class = CustomPagination
    
    def get_queryset(self):
        """
        Filter products based on user role:
        - Admin users can see all products
        - Authenticated users can see their own products (including pending/rejected) and all approved products
        - Guest users can only see approved products
        """
        user = self.request.user
        
        # Base visibility
        if user.is_authenticated and user.is_admin:
            base_qs = Product.objects.all()
        elif user.is_authenticated:
            base_qs = Product.objects.filter(
                Q(seller=user) | Q(status='APPROVED')
            )
        else:
            # Guest users can only see approved products
            base_qs = Product.objects.filter(status='APPROVED')

        # Active subscription for the product's seller
        active_sub_qs = Subscription.objects.filter(
            user=OuterRef('seller'),
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).order_by('-end_date')

        # Annotate seller's package tier
        qs = base_qs.annotate(
            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
        )

        # Map package tier to boost priority and add rating annotations
        qs = qs.annotate(
            seller_boost=Case(
                When(package_tier='PLATINUM', then=Value(40)),
                When(package_tier='DIAMOND', then=Value(35)),
                When(package_tier='GOLD', then=Value(30)),
                When(package_tier='BASIC', then=Value(10)),
                default=Value(0),
                output_field=IntegerField(),
            ),
            avg_rating=Avg('reviews__rating'),
            max_rating=Max('reviews__rating'),
            review_count=Count('reviews')
        ).order_by('-seller_boost', '-is_featured', '-created_at').select_related(
            'seller', 'category', 'subsidiary'
        ).prefetch_related(
            'media', 'reviews'
        )

        # Apply category filtering with subcategory support
        params = self.request.query_params
        category_id = params.get('category')
        include_subcategories = params.get('include_subcategories', 'true').lower() == 'true'

        if category_id:
            try:
                category_obj = Category.objects.get(pk=category_id)
                if include_subcategories:
                    # Include products from this category and all its subcategories
                    category_ids = category_obj.get_all_descendant_ids(include_self=True)
                    qs = qs.filter(category__id__in=category_ids)
                else:
                    # Only products from this specific category
                    qs = qs.filter(category=category_id)
            except Category.DoesNotExist:
                # If category doesn't exist, return empty queryset
                qs = qs.none()

        return qs


class GlobalProductSearchView(generics.ListAPIView):
    """
    Public global search for products.

    Supports query parameters:
    - q: general text search across product title/keywords/description, company name, atlas_id, and full name
    - product_name: filter by product title (icontains)
    - company_name: filter by seller company name (icontains)
    - atlas_id: filter by seller's atlas_id (iexact)
    - business_type: filter by seller's business type (ASSOCIATION, RETAILER, MANUFACTURER, DISTRIBUTOR, AGENT, SERVICE_PROVIDER)

    Only returns approved and active products. Results are ordered by seller subscription boost,
    then featured, then newest.
    """
    serializer_class = ProductListSerializer
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get_queryset(self):
        # Base queryset: only approved and active products
        base_qs = Product.objects.filter(status='APPROVED', is_active=True)

        # Prepare subscription-based boost similar to other listing endpoints
        active_sub_qs = Subscription.objects.filter(
            user=OuterRef('seller'),
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).order_by('-end_date')

        qs = base_qs.annotate(
            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
        ).annotate(
            seller_boost=Case(
                When(package_tier='PLATINUM', then=Value(40)),
                When(package_tier='DIAMOND', then=Value(35)),
                When(package_tier='GOLD', then=Value(30)),
                When(package_tier='BASIC', then=Value(10)),
                default=Value(0),
                output_field=IntegerField(),
            ),
            avg_rating=Avg('reviews__rating'),
            max_rating=Max('reviews__rating'),
            review_count=Count('reviews')
        ).order_by('-seller_boost', '-is_featured', '-created_at').select_related(
            'seller', 'category', 'subsidiary'
        ).prefetch_related(
            'media', 'reviews'
        )

        # Apply filters
        params = self.request.query_params
        q = params.get('q')
        product_name = params.get('product_name')
        company_name = params.get('company_name')
        atlas_id = params.get('atlas_id')
        business_type = params.get('business_type')

        if q:
            qs = qs.filter(
                Q(title__icontains=q) |
                Q(keywords__icontains=q) |
                Q(description__icontains=q) |
                Q(seller__company_name__icontains=q) |
                Q(seller__atlas_id__iexact=q) |
                Q(seller__full_name__icontains=q)
            )

        if product_name:
            qs = qs.filter(title__icontains=product_name)

        if company_name:
            qs = qs.filter(seller__company_name__icontains=company_name)

        if atlas_id:
            qs = qs.filter(seller__atlas_id__iexact=atlas_id)

        if business_type:
            qs = qs.filter(seller__business_type=business_type)

        return qs


class SearchResultsView(generics.ListAPIView):
    """
    Dedicated search results page for products.
    
    This endpoint provides a separate page for search results with enhanced functionality:
    - Groups results by relevance
    - Shows search metadata (total results, search term, etc.)
    - Supports all search parameters from GlobalProductSearchView
    - Optimized for search results display
    
    Query parameters:
    - q: search term (required)
    - product_name: filter by product title
    - company_name: filter by company name
    - atlas_id: filter by Atlas ID
    - business_type: filter by business type
    - category: filter by category
    - min_price: minimum price filter
    - max_price: maximum price filter
    """
    serializer_class = ProductListSerializer
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get_queryset(self):
        # Base queryset: only approved and active products
        base_qs = Product.objects.filter(status='APPROVED', is_active=True)

        # Prepare subscription-based boost
        active_sub_qs = Subscription.objects.filter(
            user=OuterRef('seller'),
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).order_by('-end_date')

        qs = base_qs.annotate(
            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
        ).annotate(
            seller_boost=Case(
                When(package_tier='PLATINUM', then=Value(40)),
                When(package_tier='DIAMOND', then=Value(35)),
                When(package_tier='GOLD', then=Value(30)),
                When(package_tier='BASIC', then=Value(10)),
                default=Value(0),
                output_field=IntegerField(),
            ),
            avg_rating=Avg('reviews__rating'),
            max_rating=Max('reviews__rating'),
            review_count=Count('reviews')
        ).order_by('-seller_boost', '-is_featured', '-created_at')

        # Apply search filters
        params = self.request.query_params
        q = params.get('q')
        product_name = params.get('product_name')
        company_name = params.get('company_name')
        atlas_id = params.get('atlas_id')
        business_type = params.get('business_type')
        category = params.get('category')
        min_price = params.get('min_price')
        max_price = params.get('max_price')

        # Main search query (required)
        if q:
            qs = qs.filter(
                Q(title__icontains=q) |
                Q(keywords__icontains=q) |
                Q(description__icontains=q) |
                Q(seller__company_name__icontains=q) |
                Q(seller__atlas_id__iexact=q) |
                Q(seller__full_name__icontains=q)
            )
        else:
            # If no search term, return empty queryset
            return qs.none()

        # Additional filters
        if product_name:
            qs = qs.filter(title__icontains=product_name)

        if company_name:
            qs = qs.filter(seller__company_name__icontains=company_name)

        if atlas_id:
            qs = qs.filter(seller__atlas_id__iexact=atlas_id)

        if business_type:
            qs = qs.filter(seller__business_type=business_type)

        if category:
            qs = qs.filter(category_id=category)

        if min_price:
            try:
                min_price = float(min_price)
                qs = qs.filter(price__gte=min_price)
            except (ValueError, TypeError):
                pass

        if max_price:
            try:
                max_price = float(max_price)
                qs = qs.filter(price__lte=max_price)
            except (ValueError, TypeError):
                pass

        return qs

    def list(self, request, *args, **kwargs):
        """Override list to add search metadata"""
        queryset = self.filter_queryset(self.get_queryset())
        
        # Get search metadata
        search_term = request.query_params.get('q', '')
        total_results = queryset.count()
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            
            # Add search metadata to response
            response.data['search_metadata'] = {
                'search_term': search_term,
                'total_results': total_results,
                'filters_applied': {
                    'product_name': request.query_params.get('product_name'),
                    'company_name': request.query_params.get('company_name'),
                    'atlas_id': request.query_params.get('atlas_id'),
                    'business_type': request.query_params.get('business_type'),
                    'category': request.query_params.get('category'),
                    'min_price': request.query_params.get('min_price'),
                    'max_price': request.query_params.get('max_price'),
                }
            }
            return response

        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'results': serializer.data,
            'search_metadata': {
                'search_term': search_term,
                'total_results': total_results,
                'filters_applied': {
                    'product_name': request.query_params.get('product_name'),
                    'company_name': request.query_params.get('company_name'),
                    'atlas_id': request.query_params.get('atlas_id'),
                    'business_type': request.query_params.get('business_type'),
                    'category': request.query_params.get('category'),
                    'min_price': request.query_params.get('min_price'),
                    'max_price': request.query_params.get('max_price'),
                }
            }
        })


class CategoryProductListView(generics.ListAPIView):
    """
    API endpoint for browsing products by category.
    
    Supports query parameters:
    - category: specific category ID (required)
    - include_subcategories: include products from subcategories (default: true)
    - q: optional text search within the category
    - business_type: filter by seller's business type
    
    Only returns approved and active products. Results are ordered by seller subscription boost,
    then featured, then newest.
    """
    serializer_class = ProductListSerializer
    permission_classes = [AllowAny]
    pagination_class = CustomPagination

    def get_queryset(self):
        # Base queryset: only approved and active products
        base_qs = Product.objects.filter(status='APPROVED', is_active=True)

        # Prepare subscription-based boost similar to other listing endpoints
        active_sub_qs = Subscription.objects.filter(
            user=OuterRef('seller'),
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).order_by('-end_date')

        qs = base_qs.annotate(
            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
        ).annotate(
            seller_boost=Case(
                When(package_tier='PLATINUM', then=Value(40)),
                When(package_tier='DIAMOND', then=Value(35)),
                When(package_tier='GOLD', then=Value(30)),
                When(package_tier='BASIC', then=Value(10)),
                default=Value(0),
                output_field=IntegerField(),
            ),
            avg_rating=Avg('reviews__rating'),
            max_rating=Max('reviews__rating'),
            review_count=Count('reviews')
        ).order_by('-seller_boost', '-is_featured', '-created_at')

        # Apply filters
        params = self.request.query_params
        category_id = params.get('category')
        include_subcategories = params.get('include_subcategories', 'true').lower() == 'true'
        q = params.get('q')
        business_type = params.get('business_type')

        # Category filtering (required)
        if category_id:
            try:
                category_obj = Category.objects.get(pk=category_id)
                if include_subcategories:
                    # Include products from this category and all its subcategories
                    category_ids = category_obj.get_all_descendant_ids(include_self=True)
                    qs = qs.filter(category__id__in=category_ids)
                else:
                    # Only products from this specific category
                    qs = qs.filter(category=category_id)
            except Category.DoesNotExist:
                # If category doesn't exist, return empty queryset
                qs = qs.none()
        else:
            # No category specified, return empty queryset
            qs = qs.none()

        # Optional text search within category
        if q:
            qs = qs.filter(
                Q(title__icontains=q) |
                Q(keywords__icontains=q) |
                Q(description__icontains=q) |
                Q(seller__company_name__icontains=q)
            )

        # Optional business type filter
        if business_type:
            qs = qs.filter(seller__business_type=business_type)

        return qs


class ProductDetailView(generics.RetrieveAPIView):
    """
    API endpoint for retrieving a single product's details
    """
    queryset = Product.objects.all()
    serializer_class = ProductDetailSerializer
    permission_classes = [AllowAny]
    lookup_field = 'slug'
    
    def get_queryset(self):
        """
        Filter products based on user role:
        - Admin users can see all products
        - Authenticated users can see their own products (including pending/rejected) and all approved products
        - Guest users can only see approved products
        """
        user = self.request.user
        
        if user.is_authenticated and user.is_admin:
            # Admins can see all products
            base_qs = Product.objects.all()
        elif user.is_authenticated:
            # For authenticated users, show:
            # 1. Their own products (regardless of status)
            # 2. All approved products
            base_qs = Product.objects.filter(
                Q(seller=user) | Q(status='APPROVED')
            )
        else:
            # Guest users can only see approved products
            base_qs = Product.objects.filter(status='APPROVED')
        
        # Add optimizations for related objects
        return base_qs.select_related(
            'seller', 'category', 'subsidiary'
        ).prefetch_related(
            'media', 'brochures', 'specifications', 'additional_files', 'reviews'
        )
    
    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        
        # Increment view count for the product (excluding seller views and guest views)
        if request.user.is_authenticated and instance.seller != request.user:
            instance.view_count = F('view_count') + 1
            instance.save(update_fields=['view_count'])
            instance.refresh_from_db(fields=['view_count'])
        elif not request.user.is_authenticated:
            # Still increment view count for guest users, but don't exclude any user
            instance.view_count = F('view_count') + 1
            instance.save(update_fields=['view_count'])
            instance.refresh_from_db(fields=['view_count'])
            
        serializer = self.get_serializer(instance)
        return Response(serializer.data)


class ProductViewSet(viewsets.ModelViewSet):
    """
    ViewSet for products
    
    This ViewSet provides CRUD operations for products.
    
    list:
        Get a list of products with pagination
        
    create:
        Create a new product
        
        Example request body:
        ```
        {
            "title": "Product Title",
            "product_type": "Type of product",
            "keywords": "keyword1, keyword2, keyword3",
            "article_model_no": "ABC123",
            "category": 1,
            "description": "Detailed product description",
            "specification": "Technical specifications",
            "production_capacity": "Production capacity details",
            "packaging_delivery": "Packaging and delivery information",
            "benefits": "Product benefits",
            "others": "Additional information",
            "customer_feedback": "Customer feedback",
            "questions_answers": "FAQs",
            "is_active": true,
            "is_featured": false,
            "specifications": [
                {
                    "name": "Size",
                    "value": "Large"
                },
                {
                    "name": "Color",
                    "value": "Blue"
                }
            ]
        }
        ```
        
    retrieve:
        Get a single product by ID
        
    update:
        Update a product (requires all fields)
        
    partial_update:
        Update a product partially (only specified fields)
        
    destroy:
        Delete a product
    """
    queryset = Product.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend]
    search_fields = ['title', 'description', 'keywords', 'article_model_no']
    ordering_fields = ['title', 'created_at', 'view_count']
    filterset_fields = ['category', 'seller', 'is_featured', 'is_active', 'seller__business_type']
    
    def get_permissions(self):
        """
        Guest users can list and retrieve products
        Only authenticated users can create, edit or delete
        """
        if self.action in ['list', 'retrieve', 'featured', 'top_ranking', 'seller_products_by_category', 'seller_featured_products', 'by_business_type']:
            # Anyone (including guests) can list and view products
            self.permission_classes = [AllowAny]
        elif self.action in ['my_products']:
            # Only authenticated users can view their own products
            self.permission_classes = [IsAuthenticated]
        else:
            # Only the owner or admin can create, edit, update, delete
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
    
    def get_queryset(self):
        """
        Global visibility + global boost ordering.
        Admins see all. Authenticated users see own + approved. Guests see only approved.
        Ordered by: -seller_boost (by subscription), -is_featured, -created_at
        """
        user = self.request.user

        # Base visibility
        if user.is_authenticated and user.is_admin:
            base_qs = Product.objects.all()
        elif user.is_authenticated:
            base_qs = Product.objects.filter(
                Q(seller=user) | Q(status='APPROVED')
            )
        else:
            # Guest users can only see approved products
            base_qs = Product.objects.filter(status='APPROVED')

        # Active subscription for the product's seller
        active_sub_qs = Subscription.objects.filter(
            user=OuterRef('seller'),
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).order_by('-end_date')

        # Annotate seller's package name and boost
        qs = base_qs.annotate(
            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
        ).annotate(
            seller_boost=Case(
                When(package_tier='PLATINUM', then=Value(40)),
                When(package_tier='DIAMOND', then=Value(35)),
                When(package_tier='GOLD', then=Value(30)),
                When(package_tier='BASIC', then=Value(10)),
                default=Value(0),
                output_field=IntegerField(),
            ),
            avg_rating=Avg('reviews__rating'),
            max_rating=Max('reviews__rating'),
            review_count=Count('reviews')
        ).order_by('-seller_boost', '-is_featured', '-created_at').select_related(
            'seller', 'category', 'subsidiary'
        ).prefetch_related(
            'media', 'brochures', 'specifications', 'additional_files', 'reviews'
        )

        return qs
    
    def retrieve(self, request, *args, **kwargs):
        """
        Retrieve a product with detailed error handling
        """
        try:
            # Get the product ID from the URL
            product_id = kwargs.get('pk')
            
            try:
                # First check if the product exists
                product = Product.objects.get(pk=product_id)
                
                # Then check if the user should be able to see it
                user = request.user
                is_admin = getattr(user, 'is_admin', False) if user.is_authenticated else False
                is_seller = (product.seller == user) if user.is_authenticated else False
                is_approved = (product.status == 'APPROVED')
                
                # Users can see their own products or approved products
                # Guest users can only see approved products
                if user.is_authenticated:
                    can_view = is_admin or is_seller or is_approved
                else:
                    can_view = is_approved
                    
                if not can_view:
                    return Response(
                        {
                            "detail": "You do not have permission to view this product.",
                            "debug_info": {
                                "user_id": user.id if user.is_authenticated else None,
                                "seller_id": product.seller.id if product.seller else None,
                                "is_admin": is_admin,
                                "is_seller": is_seller,
                                "product_status": product.status,
                                "is_authenticated": user.is_authenticated
                            }
                        },
                        status=status.HTTP_403_FORBIDDEN
                    )
                
                # Increment view count only if viewer is not the seller
                if user.is_authenticated and not is_seller:
                    product.view_count = F('view_count') + 1
                    product.save()
                    product.refresh_from_db()
                elif not user.is_authenticated:
                    # Still increment view count for guest users
                    product.view_count = F('view_count') + 1
                    product.save()
                    product.refresh_from_db()
                
                serializer = self.get_serializer(product)
                return Response(serializer.data)
                
            except Product.DoesNotExist:
                return Response(
                    {"detail": f"Product with ID {product_id} does not exist."},
                    status=status.HTTP_404_NOT_FOUND
                )
                
        except Exception as e:
            return Response(
                {"detail": f"An error occurred: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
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
    def top_ranking(self, request):
        """
        Globally top-ranked products by subscription boost, then featured, then newest.
        
        Optional query parameters:
        - category: filter by specific category ID (includes subcategories automatically)
        
        Examples:
        - /api/products/top_ranking/ - All top ranking products
        - /api/products/top_ranking/?category=5 - Top ranking products in category 5 and all its subcategories
        """
        queryset = self.get_queryset()
        
        # Apply optional category filtering (always includes subcategories)
        params = request.query_params
        category_id = params.get('category')
        
        if category_id:
            try:
                category_obj = Category.objects.get(pk=category_id)
                # Always include products from this category and all its subcategories
                category_ids = category_obj.get_all_descendant_ids(include_self=True)
                queryset = queryset.filter(category__id__in=category_ids)
            except Category.DoesNotExist:
                # If category doesn't exist, return empty queryset
                queryset = queryset.none()
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ProductListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def my_products(self, request):
        """
        Return current user's products that belong directly to parent company
        
        Query parameters:
        - status: Filter by product status
        
        Note: This endpoint ONLY returns products that belong directly to the parent company.
        Products assigned to subsidiaries are NOT included here.
        Use subsidiary-specific endpoints to get subsidiary products.
        """
        # ALWAYS exclude subsidiary products - only show parent company products
        queryset = self.filter_queryset(
            self.get_queryset().filter(seller=request.user, subsidiary__isnull=True)
        )
        
        # Add status filtering if provided in query params
        status_param = request.query_params.get('status')
        if status_param and status_param in ['PENDING', 'APPROVED', 'REJECTED']:
            queryset = queryset.filter(status=status_param)
            
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ProductListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def pending_approval(self, request):
        """Return products pending admin approval (admin only)"""
        # Only admins can access this endpoint
        if not request.user.is_admin:
            return Response(
                {"detail": "You do not have permission to view pending products."},
                status=status.HTTP_403_FORBIDDEN
            )
            
        queryset = Product.objects.filter(status='PENDING')
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ProductListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def user_product_counts(self, request):
        """
        Return counts of the user's pending and rejected products for dashboard display
        
        Note: Only counts products that belong directly to parent company.
        Subsidiary products are counted separately in subsidiary endpoints.
        """
        user = request.user
        
        # Get counts for the current user's products (EXCLUDING subsidiary products)
        pending_count = Product.objects.filter(seller=user, status='PENDING', subsidiary__isnull=True).count()
        rejected_count = Product.objects.filter(seller=user, status='REJECTED', subsidiary__isnull=True).count()
        approved_count = Product.objects.filter(seller=user, status='APPROVED', subsidiary__isnull=True).count()
        
        return Response({
            "pending_count": pending_count,
            "rejected_count": rejected_count,
            "approved_count": approved_count,
            "total_count": pending_count + rejected_count + approved_count
        })
    
    @action(detail=False, methods=['GET'])
    def seller_products_by_category(self, request):
        """
        Get a specific seller's products filtered by category
        
        Query parameters:
        - seller_id: ID of the seller (required)
        - category: Category ID to filter by (required)
        - include_subcategories: Include products from subcategories (default: true)
        - status: Filter by product status (PENDING, APPROVED, REJECTED) - optional
        
        Example: /api/products/seller-products-by-category/?seller_id=123&category=5&include_subcategories=true
        """
        seller_id = request.query_params.get('seller_id')
        category_id = request.query_params.get('category')
        include_subcategories = request.query_params.get('include_subcategories', 'true').lower() == 'true'
        status_param = request.query_params.get('status')
        
        if not seller_id:
            return Response(
                {"detail": "seller_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        if not category_id:
            return Response(
                {"detail": "category parameter is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Verify seller exists
            from accounts.models import User
            seller = User.objects.get(id=seller_id)
        except User.DoesNotExist:
            return Response(
                {"detail": f"Seller with ID {seller_id} does not exist"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        try:
            # Verify category exists
            category_obj = Category.objects.get(pk=category_id)
        except Category.DoesNotExist:
            return Response(
                {"detail": f"Category with ID {category_id} does not exist"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Start with seller's products (EXCLUDING subsidiary products for parent company view)
        queryset = self.get_queryset().filter(seller=seller, subsidiary__isnull=True)
        
        # Apply category filtering
        if include_subcategories:
            # Include products from this category and all its subcategories
            category_ids = category_obj.get_all_descendant_ids(include_self=True)
            queryset = queryset.filter(category__id__in=category_ids)
        else:
            # Only products from this specific category
            queryset = queryset.filter(category=category_id)
        
        # Apply status filtering if provided
        if status_param and status_param in ['PENDING', 'APPROVED', 'REJECTED']:
            queryset = queryset.filter(status=status_param)
        
        # Optional simple search within results (avoid re-applying category filter via DjangoFilterBackend)
        search = request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(keywords__icontains=search) |
                Q(description__icontains=search)
            )
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ProductListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def seller_featured_products(self, request):
        """
        Get a specific seller's featured products
        
        Query parameters:
        - seller_id: ID of the seller (required)
        - category: Filter by category ID (optional)
        - include_subcategories: Include products from subcategories when category is specified (default: true)
        - status: Filter by product status (PENDING, APPROVED, REJECTED) - optional
        
        Example: /api/products/seller-featured-products/?seller_id=123
        Example: /api/products/seller-featured-products/?seller_id=123&category=5
        """
        seller_id = request.query_params.get('seller_id')
        category_id = request.query_params.get('category')
        include_subcategories = request.query_params.get('include_subcategories', 'true').lower() == 'true'
        status_param = request.query_params.get('status')
        
        if not seller_id:
            return Response(
                {"detail": "seller_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Verify seller exists
            from accounts.models import User
            seller = User.objects.get(id=seller_id)
        except User.DoesNotExist:
            return Response(
                {"detail": f"Seller with ID {seller_id} does not exist"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Start with seller's featured products (EXCLUDING subsidiary products for parent company view)
        queryset = self.get_queryset().filter(seller=seller, is_featured=True, subsidiary__isnull=True)
        
        # Apply category filtering if provided
        if category_id:
            try:
                category_obj = Category.objects.get(pk=category_id)
                if include_subcategories:
                    # Include products from this category and all its subcategories
                    category_ids = category_obj.get_all_descendant_ids(include_self=True)
                    queryset = queryset.filter(category__id__in=category_ids)
                else:
                    # Only products from this specific category
                    queryset = queryset.filter(category=category_id)
            except Category.DoesNotExist:
                return Response(
                    {"detail": f"Category with ID {category_id} does not exist"},
                    status=status.HTTP_404_NOT_FOUND
                )
        
        # Apply status filtering if provided
        if status_param and status_param in ['PENDING', 'APPROVED', 'REJECTED']:
            queryset = queryset.filter(status=status_param)
        
        # Apply other filters from query params
        queryset = self.filter_queryset(queryset)
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ProductListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def by_business_type(self, request):
        """
        Return products filtered by seller's business type
        
        Query parameters:
        - business_type: ASSOCIATION, RETAILER, MANUFACTURER, DISTRIBUTOR, AGENT, SERVICE_PROVIDER
        
        Example: /api/products/by_business_type/?business_type=DISTRIBUTOR
        """
        business_type = request.query_params.get('business_type')
        
        if not business_type:
            return Response(
                {"detail": "business_type parameter is required. Valid values: ASSOCIATION, RETAILER, MANUFACTURER, DISTRIBUTOR, AGENT, SERVICE_PROVIDER"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validate business_type
        from accounts.models import User
        valid_business_types = [choice[0] for choice in User.BUSINESS_TYPES]
        if business_type not in valid_business_types:
            return Response(
                {"detail": f"Invalid business_type. Valid values: {', '.join(valid_business_types)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Filter products by business type
        queryset = self.filter_queryset(self.get_queryset().filter(seller__business_type=business_type))
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = ProductListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['GET'])
    def check_visibility(self, request, pk=None):
        """Debug endpoint to check if a user can see a product and why"""
        try:
            product = Product.objects.get(pk=pk)
            user = request.user
            
            is_admin = getattr(user, 'is_admin', False)
            is_seller = (product.seller == user)
            is_approved = (product.status == 'APPROVED')
            can_view = is_admin or is_seller or is_approved
            
            return Response({
                "product_id": product.id,
                "product_title": product.title,
                "product_status": product.status,
                "user_id": user.id,
                "seller_id": product.seller.id if product.seller else None,
                "is_admin": is_admin,
                "is_seller": is_seller,
                "is_approved": is_approved,
                "can_view": can_view,
                "reason": "You can view this product because " + (
                    "you are an admin" if is_admin else
                    "you are the seller" if is_seller else
                    "it is approved" if is_approved else
                    "VISIBILITY ERROR - you should not be able to see this"
                )
            })
            
        except Product.DoesNotExist:
            return Response(
                {"detail": f"Product with ID {pk} does not exist."},
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=False, methods=['GET'])
    def my_products_by_categories(self, request):
        """
        Get current user's products organized by categories
        
        Returns a list of categories that the current user has products in,
        along with the products in each category.
        
        Query parameters:
        - include_subcategories: Include products from subcategories when grouping (default: true)
        - status: Filter by product status (PENDING, APPROVED, REJECTED) - optional
        - category: Filter by specific category ID - optional
        
        Example: /api/products/my-products-by-categories/
        Example: /api/products/my-products-by-categories/?status=APPROVED
        Example: /api/products/my-products-by-categories/?category=5&include_subcategories=true
        """
        user = request.user
        include_subcategories = request.query_params.get('include_subcategories', 'true').lower() == 'true'
        status_param = request.query_params.get('status')
        category_id = request.query_params.get('category')
        
        # Start with user's products (EXCLUDING subsidiary products)
        queryset = Product.objects.filter(seller=user, subsidiary__isnull=True)
        
        # Apply status filtering if provided
        if status_param and status_param in ['PENDING', 'APPROVED', 'REJECTED']:
            queryset = queryset.filter(status=status_param)
        
        # Apply category filtering if provided
        if category_id:
            try:
                category_obj = Category.objects.get(pk=category_id)
                if include_subcategories:
                    # Include products from this category and all its subcategories
                    category_ids = category_obj.get_all_descendant_ids(include_self=True)
                    queryset = queryset.filter(category__id__in=category_ids)
                else:
                    # Only products from this specific category
                    queryset = queryset.filter(category=category_id)
            except Category.DoesNotExist:
                return Response(
                    {"detail": f"Category with ID {category_id} does not exist"},
                    status=status.HTTP_404_NOT_FOUND
                )
        
        # Get all categories that have products (direct categories only)
        direct_categories = Category.objects.filter(
            products__in=queryset
        ).distinct()
        
        # Build a comprehensive category hierarchy
        all_categories = set()
        
        # Add direct categories and their ancestors
        for category in direct_categories:
            # Add the category itself
            all_categories.add(category)
            # Add all ancestors (parent, grandparent, etc.)
            ancestors = category.get_ancestors()
            all_categories.update(ancestors)
        
        # Convert to list and sort by hierarchy level, then by name
        categories_list = list(all_categories)
        categories_list.sort(key=lambda cat: (len(cat.get_ancestors()), cat.name))
        
        # Build response data with hierarchical structure
        categories_data = []
        
        def build_category_tree(parent_category=None, level=0):
            """Recursively build category tree with products"""
            # Get categories at this level
            if parent_category is None:
                level_categories = [cat for cat in categories_list if cat.parent is None]
            else:
                level_categories = [cat for cat in categories_list if cat.parent == parent_category]
            
            for category in level_categories:
                # Get products for this category
                if include_subcategories:
                    # Include products from this category and all its subcategories
                    category_ids = category.get_all_descendant_ids(include_self=True)
                    category_products = queryset.filter(category__id__in=category_ids)
                else:
                    # Only products from this specific category
                    category_products = queryset.filter(category=category)
                
                # Only include categories that have products (direct or in subcategories)
                if category_products.exists():
                    # Serialize products
                    products_serializer = ProductListSerializer(category_products, many=True)
                    
                    # Build category data
                    category_data = {
                        'category': {
                            'id': category.id,
                            'name': category.name,
                            'slug': category.slug,
                            'full_path': ' > '.join([ancestor.name for ancestor in category.get_ancestors(include_self=True)]),
                            'level': len(category.get_ancestors()),
                            'parent_id': category.parent.id if category.parent else None,
                            'parent_name': category.parent.name if category.parent else None,
                            'has_children': any(cat.parent == category for cat in categories_list),
                            'group': {
                                'id': category.group.id,
                                'name': category.group.name,
                                'slug': category.group.slug
                            } if category.group else None
                        },
                        'product_count': category_products.count(),
                        'direct_product_count': queryset.filter(category=category).count(),
                        'products': products_serializer.data
                    }
                    categories_data.append(category_data)
                
                # Recursively build children
                build_category_tree(category, level + 1)
        
        # Build the tree starting from root categories
        build_category_tree()
        
        # Summary data
        total_products = queryset.count()
        total_categories = len(categories_data)
        
        return Response({
            'summary': {
                'total_products': total_products,
                'total_categories': total_categories,
                'filters_applied': {
                    'status': status_param,
                    'category': category_id,
                    'include_subcategories': include_subcategories
                }
            },
            'categories': categories_data
        })

    @action(detail=True, methods=['GET'])
    def related(self, request, pk=None):
        """
        Return related product suggestions for a given product.

        Ordering:
        - Same seller first
        - Then by seller subscription boost (Premium > Platinum > Gold > others)
        - Then featured products
        - Then newest

        Only includes active and approved products, excluding the product itself.
        """
        # Fetch base product or 404
        base_product = get_object_or_404(Product, pk=pk)

        # Base queryset: approved and active, not the same product
        base_qs = Product.objects.filter(status='APPROVED', is_active=True).exclude(id=base_product.id)

        # Compute subscription-based boost per seller
        active_sub_qs = Subscription.objects.filter(
            user=OuterRef('seller'),
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).order_by('-end_date')

        # Annotate: package name, seller_boost, same_seller flag
        qs = base_qs.annotate(
            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
        ).annotate(
            seller_boost=Case(
                When(package_tier='PLATINUM', then=Value(40)),
                When(package_tier='DIAMOND', then=Value(35)),
                When(package_tier='GOLD', then=Value(30)),
                When(package_tier='BASIC', then=Value(10)),
                default=Value(0),
                output_field=IntegerField(),
            ),
            same_seller=Case(
                When(seller=base_product.seller, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            ),
        ).order_by('-same_seller', '-seller_boost', '-is_featured', '-created_at')

        # Optional: restrict to same category if requested ?same_category=true
        same_category = request.query_params.get('same_category')
        if same_category and same_category.lower() in ['1', 'true', 'yes']:
            qs = qs.filter(category=base_product.category)

        # Optional: limit top N without pagination if ?limit=N is provided
        limit_param = request.query_params.get('limit')
        if limit_param is not None:
            try:
                limit = max(0, min(int(limit_param), 100))  # safety cap
            except ValueError:
                limit = 0
            if limit > 0:
                qs = qs[:limit]
            serializer = ProductListSerializer(qs, many=True)
            return Response(serializer.data)

        # Otherwise paginate normally if pagination is configured
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = ProductListSerializer(qs, many=True)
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
            self.permission_classes = [AllowAny]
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
            self.permission_classes = [AllowAny]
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
            self.permission_classes = [AllowAny]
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

class ProductAdditionalFileViewSet(viewsets.ModelViewSet):
    """
    ViewSet for additional product files linked to specific text sections
    (description, specification, production_capacity, packaging_delivery, benefits, others,
    customer_feedback, questions_answers)
    """
    queryset = ProductAdditionalFile.objects.all()
    serializer_class = ProductAdditionalFileSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [AllowAny]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()

    def get_queryset(self):
        if 'product_pk' in self.kwargs:
            return ProductAdditionalFile.objects.filter(product_id=self.kwargs['product_pk'])
        return ProductAdditionalFile.objects.all()

    def perform_create(self, serializer):
        product = get_object_or_404(Product, id=self.kwargs['product_pk'])
        # Only admin or product seller can add
        if not self.request.user.is_admin and product.seller != self.request.user:
            return Response(
                {"detail": "You do not have permission to add files to this product."},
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
            self.permission_classes = [AllowAny]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()
    
    def get_queryset(self):
        if 'product_pk' in self.kwargs:
            return ProductReview.objects.filter(product_id=self.kwargs['product_pk'])
        return ProductReview.objects.all()
    
    def perform_create(self, serializer):
        product = get_object_or_404(Product, id=self.kwargs['product_pk'])
        
        # Users cannot review their own products
        if product.seller == self.request.user:
            from rest_framework import serializers as drf_serializers
            raise drf_serializers.ValidationError({
                "detail": "You cannot review your own product.",
                "product_id": product.id
            })
        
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
    
    This ViewSet provides endpoints to manage images and videos for products.
    
    list:
        Get a list of media items for a product or all media if no product_pk is provided
        
    create:
        Create a new media item
        
        Example request body:
        ```
        {
            "file": <file>, # For multipart/form-data
            "media_type": "image", # or "video"
            "title": "Product image title",
            "is_primary": true # Optional, only for images
        }
        ```
        
        For JSON requests with base64 encoded files:
        ```
        {
            "file": "base64_encoded_file_content",
            "filename": "image.jpg",
            "media_type": "image", # or "video"
            "title": "Product image title",
            "is_primary": true # Optional, only for images
        }
        ```
        
    retrieve:
        Get a single media item by ID
        
    update:
        Update a media item
        
    partial_update:
        Update a media item partially
        
    destroy:
        Delete a media item
        
    set_primary:
        Set an image as the primary image for a product
    """
    queryset = ProductMedia.objects.all()
    serializer_class = ProductMediaSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['media_type']
    ordering_fields = ['created_at']
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            self.permission_classes = [AllowAny]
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
    """
    Create a product with associated media in a single request.
    
    This endpoint accepts multipart/form-data or application/json content types.
    
    For multipart/form-data, the payload should have the following structure:
    - product_data (JSON string): The product data
    - media_files (files): The media files to upload
    - additional_files (files): Optional files for product fields
    
    For application/json, the payload should have the following structure:
    ```
    {
        "product": {
            "title": "Product Title",
            "product_type": "Type of product",
            "keywords": "keyword1, keyword2, keyword3",
            "article_model_no": "ABC123",
            "category": 1,
            "description": "Detailed product description",
            "specification": "Technical specifications",
            "production_capacity": "Production capacity details",
            "packaging_delivery": "Packaging and delivery information",
            "benefits": "Product benefits",
            "others": "Additional information",
            "customer_feedback": "Customer feedback",
            "questions_answers": "FAQs",
            "is_active": true,
            "is_featured": false,
            "specifications": [
                {
                    "name": "Size",
                    "value": "Large"
                },
                {
                    "name": "Color",
                    "value": "Blue"
                }
            ]
        },
        "media": [
            {
                "file": "base64_encoded_file_content",
                "filename": "image1.jpg",
                "media_type": "image",
                "title": "Primary Image",
                "is_primary": true
            },
            {
                "file": "base64_encoded_file_content",
                "filename": "video1.mp4",
                "media_type": "video",
                "title": "Product Demo Video"
            }
        ],
        "additional_files": [
            {
                "file": "base64_encoded_file_content",
                "filename": "specs.pdf",
                "field_type": "specification",
                "title": "Detailed Specifications"
            },
            {
                "file": "base64_encoded_file_content",
                "filename": "benefits.pdf",
                "field_type": "benefits",
                "title": "Product Benefits Document"
            }
        ]
    }
    ```
    
    Returns:
        201 Created - Product and media created successfully
        400 Bad Request - Invalid data provided
        401 Unauthorized - User not authenticated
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
                # For non-admin users, set pending status and make sure seller is set
                if not request.user.is_admin:
                    product = product_serializer.save(seller=request.user, status='PENDING')
                else:
                    # Admins can create products with APPROVED status directly
                    status_value = product_data.get('status', 'PENDING')
                    product = product_serializer.save(status=status_value)
                    
                    # If admin approves immediately, set processed info
                    if status_value == 'APPROVED':
                        product.processed_at = timezone.now()
                        product.processed_by = request.user
                        product.save()
                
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
                
                # Process additional files for JSON requests
                additional_files = request_data.get('additional_files', [])
                for i, file_item in enumerate(additional_files):
                    if 'base64_data' not in file_item or 'field_type' not in file_item:
                        continue
                    
                    try:
                        # Extract file format and content
                        base64_data = file_item.get('base64_data', '')
                        if not base64_data or ',' not in base64_data:
                            continue
                            
                        format_data, base64_content = base64_data.split(',', 1)
                        file_format = format_data.split(';')[0].split('/')[1]
                        
                        # Create a ContentFile from the base64 data
                        binary_data = base64.b64decode(base64_content)
                        file_name = f"additional_{i}.{file_format}"
                        file_content = ContentFile(binary_data, name=file_name)
                        
                        additional_file_data = {
                            'file': file_content,
                            'field_type': file_item['field_type'],
                            'title': file_item.get('title', f"Additional File {i+1}"),
                        }
                        
                        additional_file_serializer = ProductAdditionalFileSerializer(data=additional_file_data)
                        if additional_file_serializer.is_valid():
                            additional_file_serializer.save(product=product)
                        else:
                            # Log the error but continue processing other files
                            print(f"Error saving additional file {i+1}: {additional_file_serializer.errors}")
                    except Exception as e:
                        print(f"Error processing additional file {i+1}: {str(e)}")
                
                # Return the created product with details
                return Response(
                    ProductDetailSerializer(product).data,
                    status=status.HTTP_201_CREATED
                )
            
            return Response(product_serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
        else:
            # Handle multipart/form-data request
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
                # For non-admin users, set pending status and make sure seller is set
                if not request.user.is_admin:
                    product = product_serializer.save(seller=request.user, status='PENDING')
                else:
                    # Admins can create products with APPROVED status directly
                    status_value = product_data.get('status', 'PENDING')
                    product = product_serializer.save(status=status_value)
                    
                    # If admin approves immediately, set processed info
                    if status_value == 'APPROVED':
                        product.processed_at = timezone.now()
                        product.processed_by = request.user
                        product.save()
                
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
                
                # Process additional files
                additional_files = request.FILES.getlist('additional_files')
                field_types = request.POST.getlist('field_types', [])
                file_titles = request.POST.getlist('file_titles', [])
                
                for i, file in enumerate(additional_files):
                    field_type = field_types[i] if i < len(field_types) else None
                    if not field_type:
                        continue
                        
                    title = file_titles[i] if i < len(file_titles) else f"Additional File {i+1}"
                    
                    additional_file_data = {
                        'file': file,
                        'field_type': field_type,
                        'title': title
                    }
                    
                    additional_file_serializer = ProductAdditionalFileSerializer(data=additional_file_data)
                    if additional_file_serializer.is_valid():
                        additional_file_serializer.save(product=product)
                    else:
                        # Log the error but continue processing other files
                        print(f"Error saving additional file {i+1}: {additional_file_serializer.errors}")
                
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


class ProductApprovalView(generics.UpdateAPIView):
    """
    API endpoint for admins to approve or reject products
    """
    queryset = Product.objects.filter(status='PENDING')
    serializer_class = ProductApprovalSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        return context
    
    def perform_update(self, serializer):
        product = serializer.save()
        
        # Send notification email to the seller (if desired)
        # status = product.status
        # if status in ['APPROVED', 'REJECTED']:
        #     self.send_status_notification(product, status)
    
    # def send_status_notification(self, product, status):
    #     from django.conf import settings
    #     from django.core.mail import send_mail
    #     
    #     subject = f"Your Product Has Been {status.title()}"
    #     
    #     if status == 'APPROVED':
    #         message = f"""
    #         Congratulations!
    #         
    #         Your product "{product.title}" has been approved and is now live on our platform.
    #         
    #         Regards,
    #         The Atlas Team
    #         """
    #     else:
    #         message = f"""
    #         We regret to inform you that your product "{product.title}" has been rejected.
    #         
    #         Reason: {product.rejection_reason}
    #         
    #         Please make the necessary changes and resubmit your product.
    #         
    #         Regards,
    #         The Atlas Team
    #         """
    #     
    #     from_email = settings.DEFAULT_FROM_EMAIL
    #     recipient_list = [product.seller.email]
    #     send_mail(subject, message, from_email, recipient_list, fail_silently=True) 


class ContactSellerRequestViewSet(viewsets.ModelViewSet):
    """
    ViewSet for handling contact seller requests
    """
    serializer_class = ContactSellerRequestSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    
    def get_queryset(self):
        """
        Filter contact requests:
        - For sellers: show requests for their products
        - For buyers: show their sent requests
        """
        user = self.request.user
        if user.is_admin:
            return ContactSellerRequest.objects.all()
            
        return ContactSellerRequest.objects.filter(
            Q(product__seller=user) |  # Requests for user's products
            Q(sender=user)  # Requests sent by user
        )
    
    def create(self, request, *args, **kwargs):
        # Get the product
        product_id = self.kwargs.get('product_pk')
        if not product_id:
            return Response(
                {"detail": "Product ID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        # Check if product exists and is active
        try:
            product = Product.objects.get(id=product_id, is_active=True)
        except Product.DoesNotExist:
            return Response(
                {"detail": "Product not found or inactive"},
                status=status.HTTP_404_NOT_FOUND
            )
            
        # Prevent sellers from contacting themselves
        if product.seller == request.user:
            return Response(
                {"detail": "You cannot contact yourself about your own product"},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        # Add product to request data
        request.data['product'] = product_id
        
        # Create the contact request
        response = super().create(request, *args, **kwargs)
        
        if response.status_code == status.HTTP_201_CREATED:
            # Get the created contact request
            contact_request = ContactSellerRequest.objects.get(id=response.data['id'])
            
            # Create a message in the inbox
            from messaging.models import Message
            
            # Format the message body with contact request details
            unit = contact_request.custom_unit if contact_request.unit_type == 'others' else contact_request.get_unit_type_display()
            message_body = f"""
Product Inquiry Details:
-----------------------
Product: {product.title}
Quantity: {contact_request.quantity} {unit}
Sourcing Details: {contact_request.sourcing_details}
            """
            
            # Create the message
            Message.objects.create(
                sender=request.user,
                recipient=product.seller,
                subject=f"Product Inquiry: {product.title}",
                body=message_body,
                related_product=product
            )
            
        return response 

    @action(detail=True, methods=['get'])
    def replies(self, request, pk=None):
        """List all replies for a contact seller request (ordered ascending)."""
        contact_request = self.get_object()
        qs = contact_request.replies.order_by('created_at')
        serializer = ContactSellerReplySerializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def reply(self, request, pk=None):
        """Create a reply for a contact seller request. Supports attachment, attachment_link, and base64."""
        contact_request = self.get_object()

        # Permission: only participants (seller or original sender) can reply
        user = request.user
        if user != contact_request.sender and user != contact_request.product.seller and not getattr(user, 'is_admin', False):
            return Response({"detail": "You are not allowed to reply to this request."}, status=status.HTTP_403_FORBIDDEN)

        serializer = ContactSellerReplySerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save(contact_request=contact_request, sender=user)

            # Optional: send inbox notification via messaging
            try:
                from messaging.models import Message
                recipient = contact_request.product.seller if user == contact_request.sender else contact_request.sender
                msg_kwargs = {
                    'sender': user,
                    'recipient': recipient,
                    'subject': f"Contact request reply: {contact_request.product.title}",
                    'body': request.data.get('message', '')
                }
                # Attach uploaded file if present in multipart
                if 'attachment' in request.FILES:
                    msg_kwargs['attachment'] = request.FILES['attachment']
                    msg_kwargs['attachment_name'] = request.FILES['attachment'].name
                Message.objects.create(**msg_kwargs)
            except Exception:
                pass

            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductRequestViewSet(viewsets.ModelViewSet):
    serializer_class = ProductRequestSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['status', 'business_type', 'is_buyer', 'is_supplier']
    ordering_fields = ['created_at', 'last_activity_at']
    ordering = ['-created_at']
    parser_classes = [MultiPartParser, FormParser, JSONParser]  # Added JSONParser

    def get_queryset(self):
        queryset = ProductRequest.objects.all()
        
        # Filter by active status by default, unless status is specified
        if not self.request.query_params.get('status'):
            queryset = queryset.exclude(status__in=['CLOSED', 'EXPIRED'])
        
        # Handle category filtering for both ForeignKey and text categories
        category_param = self.request.query_params.get('category')
        if category_param:
            # Try to filter by ForeignKey category ID first
            try:
                category_id = int(category_param)
                queryset = queryset.filter(category_id=category_id)
            except (ValueError, TypeError):
                # If not a number, filter by text category
                queryset = queryset.filter(category_text_input__iexact=category_param)
            
        return queryset

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
    
    def create(self, request, *args, **kwargs):
        """
        Override create to check business verification before allowing product request creation
        """
        # Check if user's business is verified before allowing creation of product requests
        if not getattr(request.user, 'is_admin', False):  # Skip check for admin users
            if getattr(request.user, 'business_verification_status', 'UNVERIFIED') != 'VERIFIED':
                return Response(
                    {"detail": "Please verify your business to have access."},
                    status=status.HTTP_403_FORBIDDEN
                )
        
        return super().create(request, *args, **kwargs)
    
    # Removed business verification check from retrieve - users can view individual product requests
    
    def update(self, request, *args, **kwargs):
        """
        Override update to check business verification before allowing product request updates
        """
        # Check if user's business is verified before allowing updates
        if not getattr(request.user, 'is_admin', False):  # Skip check for admin users
            if getattr(request.user, 'business_verification_status', 'UNVERIFIED') != 'VERIFIED':
                return Response(
                    {"detail": "Please verify your business to have access."},
                    status=status.HTTP_403_FORBIDDEN
                )
        
        return super().update(request, *args, **kwargs)
    
    def destroy(self, request, *args, **kwargs):
        """
        Delete a product request - only the owner can delete their own request
        """
        # Check if user's business is verified before allowing deletion
        if not getattr(request.user, 'is_admin', False):  # Skip check for admin users
            if getattr(request.user, 'business_verification_status', 'UNVERIFIED') != 'VERIFIED':
                return Response(
                    {"detail": "Please verify your business to have access."},
                    status=status.HTTP_403_FORBIDDEN
                )
        
        product_request = self.get_object()
        
        # Only creator can delete their request
        if product_request.created_by != request.user:
            return Response(
                {"detail": "Only the creator can delete this product request"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=['GET'], permission_classes=[AllowAny])
    def notification_counts(self, request):
        """Public endpoint: counts of product requests by status.

        Respects basic filters similar to the viewset's filterset_fields:
        - business_type, category, is_buyer, is_supplier
        If a specific status filter is provided, it will filter the base queryset
        for total_active as well, otherwise total_active excludes CLOSED/EXPIRED by default.
        """
        qs = ProductRequest.objects.all()

        # Apply simple filters from query params
        params = request.query_params
        if 'business_type' in params:
            qs = qs.filter(business_type=params.get('business_type'))
        if 'category' in params:
            qs = qs.filter(category=params.get('category'))
        if 'is_buyer' in params:
            val = params.get('is_buyer')
            qs = qs.filter(is_buyer=(val.lower() == 'true'))
        if 'is_supplier' in params:
            val = params.get('is_supplier')
            qs = qs.filter(is_supplier=(val.lower() == 'true'))

        # If a status is passed, narrow base queryset; else keep default behavior
        status_param = params.get('status')
        base_qs = qs.filter(status=status_param) if status_param else qs

        counts = {
            'total_active': base_qs.exclude(status__in=['CLOSED', 'EXPIRED']).count(),
            'active': qs.filter(status='ACTIVE').count(),
            'in_progress': qs.filter(status='IN_PROGRESS').count(),
            'closed': qs.filter(status='CLOSED').count(),
            'expired': qs.filter(status='EXPIRED').count(),
        }
        return Response(counts)

    @action(detail=True, methods=['post'])
    def close(self, request, pk=None):
        # Check if user's business is verified before allowing access
        if not getattr(request.user, 'is_admin', False):  # Skip check for admin users
            if getattr(request.user, 'business_verification_status', 'UNVERIFIED') != 'VERIFIED':
                return Response(
                    {"detail": "Please verify your business to have access."},
                    status=status.HTTP_403_FORBIDDEN
                )
        
        product_request = self.get_object()
        
        # Only creator can close their request
        if product_request.created_by != request.user:
            return Response(
                {"detail": "Only the creator can close this request"},
                status=status.HTTP_403_FORBIDDEN
            )
            
        product_request.close_request()
        serializer = self.get_serializer(product_request)
        return Response(serializer.data)

    @action(detail=False, methods=['GET'], permission_classes=[AllowAny])
    def available_categories(self, request):
        """
        Get all categories that have product requests.
        This handles both ForeignKey categories and text-based categories.
        """
        product_requests = ProductRequest.objects.select_related('category').all()
        category_counts = {}
        text_categories = {}
        
        for pr in product_requests:
            # Handle ForeignKey categories
            if pr.category:
                cat_id = pr.category.id
                if cat_id not in category_counts:
                    category_counts[cat_id] = {
                        'id': pr.category.id,
                        'name': pr.category.name,
                        'parent_name': pr.category.parent.name if pr.category.parent else None,
                        'count': 0,
                        'type': 'fk'
                    }
                category_counts[cat_id]['count'] += 1
            
            # Handle text-based categories
            elif pr.category_text_input:
                text_cat = pr.category_text_input.strip()
                if text_cat not in text_categories:
                    text_categories[text_cat] = {
                        'id': text_cat,  # Use text as ID for text categories
                        'name': text_cat,
                        'parent_name': None,
                        'count': 0,
                        'type': 'text'
                    }
                text_categories[text_cat]['count'] += 1
        
        # Combine both types of categories
        categories_data = []
        
        # Add ForeignKey categories
        for cat_data in category_counts.values():
            category_info = {
                'id': cat_data['id'],
                'name': cat_data['name'],
                'full_name': f"{cat_data['parent_name']} > {cat_data['name']}" if cat_data['parent_name'] else cat_data['name'],
                'request_count': cat_data['count'],
                'type': 'fk'
            }
            categories_data.append(category_info)
        
        # Add text categories
        for cat_data in text_categories.values():
            category_info = {
                'id': cat_data['name'],  # Use name as ID for text categories
                'name': cat_data['name'],
                'full_name': cat_data['name'],
                'request_count': cat_data['count'],
                'type': 'text'
            }
            categories_data.append(category_info)
        
        # Sort by name
        categories_data.sort(key=lambda x: x['name'])
        
        return Response({
            'categories': categories_data,
            'total_categories': len(categories_data)
        })

    @action(detail=False, methods=['GET'], permission_classes=[AllowAny])
    def filter_options(self, request):
        """
        Get all available filter options for product requests including categories.
        This provides a comprehensive view of all filterable data.
        """
        # Get all categories used in product requests
        product_requests = ProductRequest.objects.select_related('category').all()
        
        categories = {}
        statuses = set()
        business_types = set()
        
        for pr in product_requests:
            # Collect categories
            if pr.category:
                categories[pr.category.id] = {
                    'id': pr.category.id,
                    'name': pr.category.name,
                    'full_name': f"{pr.category.parent.name} > {pr.category.name}" if pr.category.parent else pr.category.name
                }
            
            # Collect other filter options
            statuses.add(pr.status)
            business_types.add(pr.business_type)
        
        return Response({
            'categories': list(categories.values()),
            'statuses': list(statuses),
            'business_types': list(business_types),
            'total_requests': product_requests.count()
        })

    @action(detail=False, methods=['GET'], permission_classes=[AllowAny])
    def debug_categories(self, request):
        """
        Debug endpoint to check category data and relationships
        """
        # Get all product requests with their categories
        requests_with_categories = ProductRequest.objects.select_related('category').all()
        
        debug_data = {
            'total_requests': requests_with_categories.count(),
            'requests_with_fk_categories': 0,
            'requests_with_text_categories': 0,
            'requests_without_categories': 0,
            'fk_category_details': [],
            'text_category_details': []
        }
        
        for pr in requests_with_categories:
            if pr.category:
                debug_data['requests_with_fk_categories'] += 1
                debug_data['fk_category_details'].append({
                    'request_id': pr.id,
                    'product_name': pr.product_name,
                    'category_id': pr.category.id,
                    'category_name': pr.category.name,
                    'category_parent': pr.category.parent.name if pr.category.parent else None
                })
            elif pr.category_text_input:
                debug_data['requests_with_text_categories'] += 1
                debug_data['text_category_details'].append({
                    'request_id': pr.id,
                    'product_name': pr.product_name,
                    'category_text_input': pr.category_text_input
                })
            else:
                debug_data['requests_without_categories'] += 1
        
        return Response(debug_data)

    @action(detail=True, methods=['post'])
    def reply(self, request, pk=None):
        product_request = self.get_object()
        
        # Check if user's business is verified before allowing replies
        if not getattr(request.user, 'is_admin', False):  # Skip check for admin users
            if getattr(request.user, 'business_verification_status', 'UNVERIFIED') != 'VERIFIED':
                return Response(
                    {"detail": "Please verify your business to have access."},
                    status=status.HTTP_403_FORBIDDEN
                )
        
        # Check if user can reply (membership gates)
        # If allow_all_members is True, anyone can reply regardless of membership.
        # Otherwise, block basic members when only_paid_members is True.
        if not getattr(product_request, 'allow_all_members', True):
            if getattr(product_request, 'only_paid_members', False):
                if getattr(request.user, 'member_status', 'MEMBER') == 'MEMBER':
                    return Response(
                        {"detail": "Only premium members can reply to this request"},
                        status=status.HTTP_403_FORBIDDEN
                    )
            
        # Don't allow replies to closed/expired requests
        if product_request.status in ['CLOSED', 'EXPIRED']:
            return Response(
                {"detail": "Cannot reply to closed or expired requests"},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        # Create reply
        serializer = ProductRequestReplySerializer(
            data=request.data,
            context={'request': request}
        )
        if serializer.is_valid():
            serializer.save(
                product_request=product_request,
                sender=request.user
            )
            
            # Mark request as in progress when first reply is received
            product_request.mark_in_progress()
            # Inbox message creation is now handled inside ProductRequestReplySerializer.create()
            
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST) 

    @action(detail=True, methods=['post'])
    def mark_reply_read(self, request, pk=None):
        """Mark a specific reply on this product request as read (creator only)."""
        product_request = self.get_object()
        if product_request.created_by != request.user:
            return Response({"detail": "Only the creator can mark replies as read."}, status=status.HTTP_403_FORBIDDEN)

        reply_id = request.data.get('reply_id')
        if not reply_id:
            return Response({"detail": "reply_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            reply = ProductRequestReply.objects.get(id=reply_id, product_request=product_request)
        except ProductRequestReply.DoesNotExist:
            return Response({"detail": "Reply not found for this request"}, status=status.HTTP_404_NOT_FOUND)

        reply.mark_as_read()
        return Response({"status": "reply marked as read", "reply_id": reply.id})

    @action(detail=True, methods=['post'])
    def mark_reply_unread(self, request, pk=None):
        """Mark a specific reply on this product request as unread (creator only)."""
        product_request = self.get_object()
        if product_request.created_by != request.user:
            return Response({"detail": "Only the creator can mark replies as unread."}, status=status.HTTP_403_FORBIDDEN)

        reply_id = request.data.get('reply_id')
        if not reply_id:
            return Response({"detail": "reply_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            reply = ProductRequestReply.objects.get(id=reply_id, product_request=product_request)
        except ProductRequestReply.DoesNotExist:
            return Response({"detail": "Reply not found for this request"}, status=status.HTTP_404_NOT_FOUND)

        reply.mark_as_unread()
        return Response({"status": "reply marked as unread", "reply_id": reply.id})

    @action(detail=True, methods=['post'])
    def mark_all_replies_read(self, request, pk=None):
        """Mark all replies on this product request as read (creator only)."""
        product_request = self.get_object()
        if product_request.created_by != request.user:
            return Response({"detail": "Only the creator can mark replies as read."}, status=status.HTTP_403_FORBIDDEN)

        qs = product_request.replies.filter(is_read=False)
        updated = 0
        for r in qs:
            r.mark_as_read()
            updated += 1
        return Response({"status": "ok", "updated": updated})

    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """Return total unread product request replies for the authenticated user."""
        count = ProductRequestReply.objects.filter(
            product_request__created_by=request.user,
            is_read=False
        ).count()
        return Response({"unread_replies": count})


class ProductGroupViewSet(viewsets.ModelViewSet):
    """
    ViewSet for product groups - allows sellers to create collections of their products
    
    Provides CRUD operations for product groups with seller-specific functionality:
    - Sellers can create, view, update, and delete their own product groups
    - Public can view active product groups and their products
    - Admin can manage all product groups
    """
    queryset = ProductGroup.objects.all()
    permission_classes = [AllowAny]  # Default to public access, restrict in get_permissions() as needed
    filter_backends = [filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'display_order', 'created_at']
    filterset_fields = ['is_active', 'is_featured', 'created_by']
    pagination_class = CustomPagination
    
    def get_permissions(self):
        """
        Set permissions based on action:
        - list: Public access when user_id provided, authenticated otherwise
        - my_groups_with_products: Public access when user_id provided, authenticated for own groups
        - my_groups, seller_groups: Require authentication
        - create, update, delete: Only owner or admin
        """
        user_id = self.request.query_params.get('user_id')
        
        if self.action == 'list' and user_id:
            # Allow public access to list when user_id is provided (for public company pages)
            self.permission_classes = [AllowAny]
        elif self.action == 'my_groups_with_products':
            # Allow public access when user_id is provided (for public company pages)
            if user_id:
                self.permission_classes = [AllowAny]
            else:
                self.permission_classes = [IsAuthenticated]
        elif self.action in ['my_groups', 'seller_groups', 'list', 'retrieve', 'products', 'featured']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [IsOwnerOrAdmin]
        return super().get_permissions()
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'list':
            # If user_id is provided, return detailed serializer with products
            user_id = self.request.query_params.get('user_id')
            if user_id:
                return ProductGroupDetailSerializer
            return ProductGroupListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return ProductGroupCreateUpdateSerializer
        elif self.action == 'products':
            return ProductGroupProductsSerializer
        return ProductGroupDetailSerializer
    
    def get_queryset(self):
        """
        Filter queryset based on user role and action:
        - Public users: Only active groups (or specific user's groups with user_id param)
        - Authenticated users: Active groups + their own groups
        - Admin: All groups
        """
        user = self.request.user
        
        # Check for user_id parameter (for viewing specific seller's groups)
        user_id = self.request.query_params.get('user_id')
        
        if self.action in ['my_groups']:
            # Only user's own groups
            if user.is_authenticated:
                return ProductGroup.objects.filter(created_by=user)
            return ProductGroup.objects.none()
        elif self.action in ['seller_groups']:
            # Specific seller's groups (from query param)
            seller_id = self.request.query_params.get('seller_id')
            if seller_id:
                return ProductGroup.objects.filter(created_by_id=seller_id, is_active=True)
            return ProductGroup.objects.none()
        elif user_id:
            # Public access to specific user's groups (filtered by user_id parameter)
            try:
                from accounts.models import User
                target_user = User.objects.get(id=user_id)
                # For public access, only show active groups
                return ProductGroup.objects.filter(created_by=target_user, is_active=True)
            except User.DoesNotExist:
                return ProductGroup.objects.none()
        elif user.is_authenticated and user.is_admin:
            # Admin sees all groups
            return ProductGroup.objects.all()
        elif user.is_authenticated:
            # Authenticated users see only their own groups (groups are private)
            return ProductGroup.objects.filter(created_by=user)
        else:
            # No public access to groups without user_id parameter
            return ProductGroup.objects.none()
    
    def list(self, request, *args, **kwargs):
        """
        Override list method to handle approved_only parameter for public access
        """
        queryset = self.filter_queryset(self.get_queryset())
        
        # Handle approved_only parameter for public access
        user_id = request.query_params.get('user_id')
        approved_only = request.query_params.get('approved_only', 'true').lower() == 'true'
        
        if user_id and approved_only:
            # For public access, prefetch only approved products
            from django.db import models
            queryset = queryset.prefetch_related(
                models.Prefetch(
                    'products',
                    queryset=Product.objects.filter(status='APPROVED', is_active=True).order_by('-created_at')
                )
            )
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    def perform_create(self, serializer):
        """Set the current user as creator"""
        serializer.save(created_by=self.request.user)
    
    @action(detail=False, methods=['GET'])
    def my_groups(self, request):
        """Return current user's product groups"""
        print(f"DEBUG my_groups: User: {request.user}")
        print(f"DEBUG my_groups: User authenticated: {request.user.is_authenticated}")
        print(f"DEBUG my_groups: User ID: {getattr(request.user, 'id', 'None')}")
        
        queryset = self.filter_queryset(self.get_queryset())
        print(f"DEBUG my_groups: Initial queryset count: {queryset.count()}")
        
        # Add status filtering if provided
        status_param = request.query_params.get('status')
        if status_param == 'active':
            queryset = queryset.filter(is_active=True)
        elif status_param == 'inactive':
            queryset = queryset.filter(is_active=False)
        
        print(f"DEBUG my_groups: Final queryset count: {queryset.count()}")
        print(f"DEBUG my_groups: Query params: {request.query_params}")
        
        # Debug: Show what groups exist for this user
        if request.user.is_authenticated:
            all_user_groups = ProductGroup.objects.filter(created_by=request.user)
            print(f"DEBUG my_groups: Total groups for user: {all_user_groups.count()}")
            for group in all_user_groups:
                print(f"DEBUG my_groups: Group: {group.name} (ID: {group.id}, Active: {group.is_active})")
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductGroupListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductGroupListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def test_endpoint(self, request):
        """Simple test endpoint to verify API is working"""
        user_id = request.query_params.get('user_id')
        
        # Test the main functionality
        test_info = {
            'status': 'success',
            'message': 'Product groups API is working',
            'user_authenticated': request.user.is_authenticated,
            'user_id': request.user.id if request.user.is_authenticated else None,
            'query_params': dict(request.query_params),
            'endpoint_tests': {}
        }
        
        if user_id:
            try:
                from accounts.models import User
                target_user = User.objects.get(id=user_id)
                groups_count = ProductGroup.objects.filter(created_by=target_user, is_active=True).count()
                test_info['endpoint_tests']['user_exists'] = True
                test_info['endpoint_tests']['user_company'] = target_user.company_name
                test_info['endpoint_tests']['active_groups_count'] = groups_count
            except User.DoesNotExist:
                test_info['endpoint_tests']['user_exists'] = False
        
        return Response(test_info)

    @action(detail=False, methods=['GET'])
    def debug_groups(self, request):
        """Debug endpoint to check groups and user info"""
        debug_info = {
            'user': str(request.user),
            'user_id': getattr(request.user, 'id', None),
            'is_authenticated': request.user.is_authenticated,
            'is_admin': getattr(request.user, 'is_admin', False),
            'total_groups_in_db': ProductGroup.objects.count(),
            'user_groups_count': ProductGroup.objects.filter(created_by=request.user).count() if request.user.is_authenticated else 0,
            'user_groups': []
        }
        
        if request.user.is_authenticated:
            user_groups = ProductGroup.objects.filter(created_by=request.user)
            debug_info['user_groups'] = [
                {
                    'id': group.id,
                    'name': group.name,
                    'is_active': group.is_active,
                    'created_by_id': group.created_by.id,
                    'created_by_name': str(group.created_by)
                }
                for group in user_groups
            ]
        
        return Response(debug_info)
    
    @action(detail=False, methods=['GET'])
    def my_groups_with_products(self, request):
        """
        Get seller's groups with all products in each group
        Perfect for displaying seller's grouped products on public company pages
        
        Query parameters:
        - user_id: ID of seller (for public access to any seller's groups)
        - status: Filter groups by active/inactive (default: active for public)
        - approved_only: Show only approved products (default: true for public, false for owners)
        - page_size: Number of products per group (default: 20)
        
        Returns groups with nested products for easy display
        """
        try:
            user_id = request.query_params.get('user_id')
            
            # Determine target user
            if user_id:
                # Public access - viewing specific seller's groups
                try:
                    from accounts.models import User
                    target_user = User.objects.get(id=user_id)
                except User.DoesNotExist:
                    return Response(
                        {"detail": f"Seller with ID {user_id} does not exist"},
                        status=status.HTTP_404_NOT_FOUND
                    )
                is_owner = request.user.is_authenticated and request.user == target_user
            else:
                # Authenticated access - viewing own groups
                if not request.user.is_authenticated:
                    return Response(
                        {"detail": "Authentication required when user_id is not provided"},
                        status=status.HTTP_401_UNAUTHORIZED
                    )
                target_user = request.user
                is_owner = True
            
            print(f"DEBUG my_groups_with_products: Target user: {target_user}, Is owner: {is_owner}")
            
            # Get user's groups
            queryset = ProductGroup.objects.filter(created_by=target_user).select_related('created_by')
            
            # Filter by status if provided
            status_param = request.query_params.get('status')
            if user_id and not status_param:
                # Default to active for public access
                status_param = 'active'
            
            if status_param == 'active':
                queryset = queryset.filter(is_active=True)
            elif status_param == 'inactive':
                queryset = queryset.filter(is_active=False)
            elif status_param == 'all':
                # Show all groups (only for owners)
                if not is_owner:
                    queryset = queryset.filter(is_active=True)
            
            # Check if we should show only approved products
            approved_only_param = request.query_params.get('approved_only')
            if approved_only_param is not None:
                approved_only = approved_only_param.lower() == 'true'
            else:
                # Smart defaults: true for public access, false for owners
                approved_only = not is_owner
            
            # Get page size for products per group
            try:
                page_size = int(request.query_params.get('page_size', 20))
                page_size = min(page_size, 50)  # Max 50 products per group
            except (ValueError, TypeError):
                page_size = 20
            
            print(f"DEBUG my_groups_with_products: Found {queryset.count()} groups")
            
            # Build response with groups and their products
            groups_data = []
            for group in queryset:
                try:
                    # Get products for this group
                    if approved_only:
                        products = group.get_approved_products()
                    else:
                        products = group.products.filter(is_active=True)
                    
                    # Apply subscription-based ordering to products
                    try:
                        from transactions.models import Subscription
                        from django.db.models import OuterRef, Subquery, Case, When, Value, IntegerField, Avg, Max, Count
                        from django.utils import timezone
                        
                        active_sub_qs = Subscription.objects.filter(
                            user=OuterRef('seller'),
                            status='ACTIVE',
                            end_date__gt=timezone.now()
                        ).order_by('-end_date')
                        
                        products = products.annotate(
                            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
                        ).annotate(
                            seller_boost=Case(
                                When(package_tier='PLATINUM', then=Value(40)),
                                When(package_tier='DIAMOND', then=Value(35)),
                                When(package_tier='GOLD', then=Value(30)),
                                When(package_tier='BASIC', then=Value(10)),
                                default=Value(0),
                                output_field=IntegerField(),
                            ),
                            avg_rating=Avg('reviews__rating'),
                            max_rating=Max('reviews__rating'),
                            review_count=Count('reviews')
                        ).order_by('-seller_boost', '-is_featured', '-created_at')
                    except Exception as e:
                        print(f"DEBUG: Error in subscription ordering: {e}")
                        # Fallback to simple ordering
                        products = products.order_by('-is_featured', '-created_at')
                    
                    # Limit products per group for performance (after annotations)
                    products = products[:page_size]
                    
                    # Serialize products
                    try:
                        products_serializer = ProductListSerializer(products, many=True)
                        serialized_products = products_serializer.data
                    except Exception as e:
                        print(f"DEBUG: Error serializing products: {e}")
                        serialized_products = []
                    
                    # Only include groups that have products (for public access)
                    if not is_owner and len(serialized_products) == 0:
                        continue
                
                    # Build group data with nested products
                    try:
                        group_data = {
                            'id': group.id,
                            'name': group.name,
                            'description': group.description,
                            'is_active': group.is_active,
                            'is_featured': group.is_featured,
                            'display_order': group.display_order,
                            'product_count': group.get_product_count(),
                            'approved_product_count': group.get_approved_product_count(),
                            'created_at': group.created_at,
                            'updated_at': group.updated_at,
                            'products': serialized_products
                        }
                        
                        groups_data.append(group_data)
                        print(f"DEBUG my_groups_with_products: Group '{group.name}' has {len(serialized_products)} products")
                    except Exception as e:
                        print(f"DEBUG: Error building group data for group {group.id}: {e}")
                        continue
                        
                except Exception as e:
                    print(f"DEBUG: Error processing group {group.id}: {e}")
                    continue
            
            # Sort groups by display_order, then by created_at
            groups_data.sort(key=lambda x: (x['display_order'], x['created_at']))
        
            return Response({
                'count': len(groups_data),
                'results': groups_data,
                'seller_info': {
                    'id': target_user.id,
                    'company_name': target_user.company_name,
                    'atlas_id': target_user.atlas_id
                } if user_id else None
            })
        except Exception as e:
            print(f"DEBUG: Unexpected error in my_groups_with_products: {e}")
            import traceback
            traceback.print_exc()
            return Response({
                'error': 'An unexpected error occurred while fetching product groups',
                'detail': str(e),
                'count': 0,
                'results': []
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['GET'])
    def seller_groups(self, request):
        """
        Get product groups for a specific seller
        
        Query parameters:
        - seller_id: ID of the seller (required)
        - status: Filter by active/inactive status (optional)
        
        Example: /api/products/product-groups/seller-groups/?seller_id=123
        """
        seller_id = request.query_params.get('seller_id')
        if not seller_id:
            return Response(
                {"detail": "seller_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Verify seller exists
            from accounts.models import User
            seller = User.objects.get(id=seller_id)
        except User.DoesNotExist:
            return Response(
                {"detail": f"Seller with ID {seller_id} does not exist"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Users can only view their own groups unless they're admin
        if not request.user.is_admin and request.user != seller:
            return Response(
                {"detail": "You can only view your own product groups"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        queryset = self.filter_queryset(self.get_queryset())
        
        # Add status filtering if provided
        status_param = request.query_params.get('status')
        if status_param == 'active':
            queryset = queryset.filter(is_active=True)
        elif status_param == 'inactive':
            queryset = queryset.filter(is_active=False)
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductGroupListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductGroupListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['GET'])
    def featured(self, request):
        """Return only featured product groups"""
        queryset = self.filter_queryset(
            self.get_queryset().filter(is_featured=True, is_active=True)
        )
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductGroupListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductGroupListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['GET'])
    def products(self, request, pk=None):
        """
        Get products in a specific group
        
        Query parameters:
        - status: Filter products by status (PENDING, APPROVED, REJECTED)
        - approved_only: Show only approved products (default: true for public, false for owners)
        
        Example: /api/products/product-groups/123/products/?approved_only=true
        """
        group = self.get_object()
        user = request.user
        
        # Determine if we should show only approved products
        approved_only = request.query_params.get('approved_only', 'true').lower() == 'true'
        
        # Group owners and admins can see all products, others see only approved
        if user.is_authenticated and (user == group.created_by or user.is_admin):
            if approved_only:
                products = group.get_approved_products()
            else:
                products = group.products.all()
        else:
            # Public users always see only approved products
            products = group.get_approved_products()
        
        # Apply status filtering if provided (only for owners/admins)
        status_param = request.query_params.get('status')
        if status_param and user.is_authenticated and (user == group.created_by or user.is_admin):
            if status_param in ['PENDING', 'APPROVED', 'REJECTED']:
                products = products.filter(status=status_param)
        
        # Apply subscription-based ordering (same as other product endpoints)
        active_sub_qs = Subscription.objects.filter(
            user=OuterRef('seller'),
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).order_by('-end_date')
        
        products = products.annotate(
            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
        ).annotate(
            seller_boost=Case(
                When(package_tier='PLATINUM', then=Value(40)),
                When(package_tier='DIAMOND', then=Value(35)),
                When(package_tier='GOLD', then=Value(30)),
                When(package_tier='BASIC', then=Value(10)),
                default=Value(0),
                output_field=IntegerField(),
            ),
            avg_rating=Avg('reviews__rating'),
            max_rating=Max('reviews__rating'),
            review_count=Count('reviews')
        ).order_by('-seller_boost', '-is_featured', '-created_at')
        
        page = self.paginate_queryset(products)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductListSerializer(products, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['POST'])
    def add_product(self, request, pk=None):
        """
        Add a product to this group
        
        Request body:
        {
            "product_id": 123
        }
        """
        print(f"DEBUG add_product: User: {request.user}, Group ID: {pk}")
        print(f"DEBUG add_product: Request data: {request.data}")
        
        group = self.get_object()
        product_id = request.data.get('product_id')
        
        print(f"DEBUG add_product: Group: {group.name}, Created by: {group.created_by}")
        print(f"DEBUG add_product: Product ID: {product_id}")
        
        if not product_id:
            return Response(
                {"detail": "product_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            product = Product.objects.get(id=product_id)
            print(f"DEBUG add_product: Product found: {product.title}, Seller: {product.seller}")
        except Product.DoesNotExist:
            print(f"DEBUG add_product: Product {product_id} not found")
            return Response(
                {"detail": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check if user owns the group (must own the group unless admin)
        if not request.user.is_admin and group.created_by != request.user:
            print(f"DEBUG add_product: User doesn't own group")
            return Response(
                {"detail": "You can only add products to your own groups"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Check if user can add this product (must own the product unless admin)
        if not request.user.is_admin and product.seller != request.user:
            print(f"DEBUG add_product: User doesn't own product")
            return Response(
                {"detail": "You can only add your own products to groups"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Check if product is already in the group
        if group.products.filter(id=product.id).exists():
            print(f"DEBUG add_product: Product already in group")
            return Response(
                {"detail": f"Product '{product.title}' is already in group '{group.name}'"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Add product to group
        group.products.add(product)
        
        # Verify it was added
        product_count = group.products.count()
        print(f"DEBUG add_product: Product added successfully. Total products in group: {product_count}")
        
        return Response(
            {
                "detail": f"Product '{product.title}' added to group '{group.name}'",
                "group_id": group.id,
                "product_id": product.id,
                "total_products": product_count
            },
            status=status.HTTP_200_OK
        )
    
    @action(detail=True, methods=['POST'])
    def remove_product(self, request, pk=None):
        """
        Remove a product from this group
        
        Request body:
        {
            "product_id": 123
        }
        """
        print(f"DEBUG remove_product: User: {request.user}, Group ID: {pk}")
        print(f"DEBUG remove_product: Request data: {request.data}")
        
        group = self.get_object()
        product_id = request.data.get('product_id')
        
        print(f"DEBUG remove_product: Group: {group.name}, Created by: {group.created_by}")
        print(f"DEBUG remove_product: Product ID: {product_id}")
        
        if not product_id:
            return Response(
                {"detail": "product_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            product = Product.objects.get(id=product_id)
            print(f"DEBUG remove_product: Product found: {product.title}")
        except Product.DoesNotExist:
            print(f"DEBUG remove_product: Product {product_id} not found")
            return Response(
                {"detail": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check if user owns the group (must own the group unless admin)
        if not request.user.is_admin and group.created_by != request.user:
            print(f"DEBUG remove_product: User doesn't own group")
            return Response(
                {"detail": "You can only remove products from your own groups"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Check if product is actually in the group
        if not group.products.filter(id=product.id).exists():
            print(f"DEBUG remove_product: Product not in group")
            return Response(
                {"detail": f"Product '{product.title}' is not in group '{group.name}'"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Remove product from group
        group.products.remove(product)
        
        # Verify it was removed
        product_count = group.products.count()
        print(f"DEBUG remove_product: Product removed successfully. Total products in group: {product_count}")
        
        return Response(
            {
                "detail": f"Product '{product.title}' removed from group '{group.name}'",
                "group_id": group.id,
                "product_id": product.id,
                "total_products": product_count
            },
            status=status.HTTP_200_OK
        )
    
    @action(detail=False, methods=['GET'], permission_classes=[AllowAny])
    def browse(self, request):
        """
        Public endpoint for browsing all active product groups from all sellers
        Similar to product browsing - allows users to discover and buy from grouped products
        
        Query parameters:
        - search: Search in group name and description
        - seller: Filter by seller ID
        - featured: Filter featured groups (true/false)
        - ordering: Order by name, display_order, created_at (add - for desc)
        
        Example: /api/products/product-groups/browse/?featured=true&search=electronics
        """
        # Get all active groups from all sellers (public browsing)
        queryset = ProductGroup.objects.filter(is_active=True).select_related('created_by')
        
        # Apply search filter
        search = request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )
        
        # Filter by seller if provided
        seller_id = request.query_params.get('seller')
        if seller_id:
            try:
                queryset = queryset.filter(created_by_id=seller_id)
            except ValueError:
                return Response(
                    {"detail": "Invalid seller ID"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Filter by featured status
        featured = request.query_params.get('featured')
        if featured is not None:
            if featured.lower() == 'true':
                queryset = queryset.filter(is_featured=True)
            elif featured.lower() == 'false':
                queryset = queryset.filter(is_featured=False)
        
        # Apply ordering
        ordering = request.query_params.get('ordering', '-created_at')
        valid_orderings = ['name', '-name', 'display_order', '-display_order', 'created_at', '-created_at']
        if ordering in valid_orderings:
            queryset = queryset.order_by(ordering)
        else:
            queryset = queryset.order_by('-created_at')
        
        # Only show groups that have approved products
        queryset = queryset.annotate(
            approved_product_count=Count('products', filter=Q(products__status='APPROVED', products__is_active=True))
        ).filter(approved_product_count__gt=0)
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductGroupListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductGroupListSerializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['GET'], permission_classes=[AllowAny])
    def browse_products(self, request, pk=None):
        """
        Public endpoint for viewing products in a specific group
        Allows users to see and buy products from any seller's group
        
        Query parameters:
        - search: Search in product title and description
        - category: Filter by category ID
        - min_price: Minimum price filter (if products had prices)
        - ordering: Order products (default: subscription-based ordering)
        
        Example: /api/products/product-groups/123/browse_products/?search=laptop
        """
        try:
            group = ProductGroup.objects.select_related('created_by').get(
                id=pk, 
                is_active=True
            )
        except ProductGroup.DoesNotExist:
            return Response(
                {"detail": "Product group not found or not active"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Get only approved and active products from the group
        products = group.products.filter(
            status='APPROVED',
            is_active=True
        ).select_related('seller', 'category').prefetch_related('images', 'reviews')
        
        # Apply search filter
        search = request.query_params.get('search')
        if search:
            products = products.filter(
                Q(title__icontains=search) | 
                Q(description__icontains=search) |
                Q(keywords__icontains=search)
            )
        
        # Filter by category if provided
        category_id = request.query_params.get('category')
        if category_id:
            try:
                products = products.filter(category_id=category_id)
            except ValueError:
                return Response(
                    {"detail": "Invalid category ID"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Apply subscription-based ordering (same as other product endpoints)
        from transactions.models import Subscription
        from django.db.models import OuterRef, Subquery, Case, When, Value, IntegerField, Avg, Max, Count
        from django.utils import timezone
        
        active_sub_qs = Subscription.objects.filter(
            user=OuterRef('seller'),
            status='ACTIVE',
            end_date__gt=timezone.now()
        ).order_by('-end_date')
        
        products = products.annotate(
            package_tier=Subquery(active_sub_qs.values('package__tier')[:1])
        ).annotate(
            seller_boost=Case(
                When(package_tier='PLATINUM', then=Value(40)),
                When(package_tier='DIAMOND', then=Value(35)),
                When(package_tier='GOLD', then=Value(30)),
                When(package_tier='BASIC', then=Value(10)),
                default=Value(0),
                output_field=IntegerField(),
            ),
            avg_rating=Avg('reviews__rating'),
            max_rating=Max('reviews__rating'),
            review_count=Count('reviews')
        ).order_by('-seller_boost', '-is_featured', '-created_at')
        
        # Custom ordering if provided
        ordering = request.query_params.get('ordering')
        if ordering:
            valid_orderings = ['title', '-title', 'created_at', '-created_at', 'view_count', '-view_count']
            if ordering in valid_orderings:
                products = products.order_by(ordering)
        
        page = self.paginate_queryset(products)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            response_data = self.get_paginated_response(serializer.data).data
            # Add group information to the response
            response_data['group_info'] = {
                'id': group.id,
                'name': group.name,
                'description': group.description,
                'seller': {
                    'id': group.created_by.id,
                    'company_name': group.created_by.company_name,
                    'email': group.created_by.email
                }
            }
            return Response(response_data)
        
        serializer = ProductListSerializer(products, many=True)
        return Response({
            'group_info': {
                'id': group.id,
                'name': group.name,
                'description': group.description,
                'seller': {
                    'id': group.created_by.id,
                    'company_name': group.created_by.company_name,
                    'email': group.created_by.email
                }
            },
            'results': serializer.data
        })
