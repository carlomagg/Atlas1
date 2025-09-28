from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.db import transaction, models
from django.shortcuts import get_object_or_404
from .models import Company, CompanyCertificate, CompanyBlogAward, ProductionSite, StorageSite, Exhibition, AboutUsMedia, CompanyAddress, CompanySubsidiary
from .serializers import (
    CompanySerializer, CompanyCreateUpdateSerializer,
    CompanyCertificateSerializer, CompanyBlogAwardSerializer,
    ProductionSiteSerializer, StorageSiteSerializer, ExhibitionSerializer, AboutUsMediaSerializer,
    CompanyAddressSerializer, CompanySubsidiaryListSerializer, CompanySubsidiaryDetailSerializer,
    CompanySubsidiaryCreateUpdateSerializer, CompanySubsidiaryPublicSerializer
)


class IsOwnerOrAdmin(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        if isinstance(obj, Company):
            return obj.user_id == user.id or getattr(user, 'is_admin', False)
        elif isinstance(obj, CompanySubsidiary):
            return obj.parent_company.user_id == user.id or getattr(user, 'is_admin', False)
        # For related models, check ownership via company
        company = getattr(obj, 'company', None)
        if company is not None:
            return company.user_id == user.id or getattr(user, 'is_admin', False)
        return False


class CompanyViewSet(viewsets.ModelViewSet):
    queryset = Company.objects.select_related('user').all()
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return CompanyCreateUpdateSerializer
        return CompanySerializer

    def get_queryset(self):
        if self.action == 'list':
            # Only list the current user's company
            return Company.objects.filter(user=self.request.user)
        return super().get_queryset()

    def perform_create(self, serializer):
        serializer.save()
    
    def update(self, request, *args, **kwargs):
        """Override update to return CompanySerializer response with addresses"""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        # Return response using CompanySerializer to include addresses
        response_serializer = CompanySerializer(instance, context={'request': request})
        return Response(response_serializer.data)
    
    def partial_update(self, request, *args, **kwargs):
        """Override partial_update to return CompanySerializer response with addresses"""
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    @action(detail=False, methods=['get', 'patch'], url_path='me')
    def me(self, request):
        company = Company.objects.filter(user=request.user).first()
        if not company:
            return Response({"detail": "No company profile yet."}, status=status.HTTP_404_NOT_FOUND)
        
        if request.method == 'GET':
            return Response(CompanySerializer(company, context={'request': request}).data)
        
        elif request.method == 'PATCH':
            # Handle PATCH request for /api/companies/me/
            serializer = CompanyCreateUpdateSerializer(company, data=request.data, partial=True, context={'request': request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            # Return response using CompanySerializer to include addresses
            response_serializer = CompanySerializer(company, context={'request': request})
            return Response(response_serializer.data)

    @action(detail=False, methods=['post'], url_path='full-submit')
    def full_submit(self, request):
        """
        Create or update the current user's company and accept uploads for
        certificates, blog awards, production sites, storage sites, exhibitions, and about_us_media
        in a SINGLE multipart/form-data request.

        Accepted file fields (all optional, repeatable). For arrays, both
        keys with and without [] are accepted (e.g. certificates and certificates[]):
        - company_image, company_cover_photo, company_logo (single file each)
        - certificates / certificates[]
        - blog_awards / blog_awards[]
        - production_sites / production_sites[]
        - storage_sites / storage_sites[]
        - exhibitions / exhibitions[]
        - about_us_media / about_us_media[] (images, videos, documents for about_us section)

        Non-file company fields are read from request.data and processed via
        CompanyCreateUpdateSerializer (upsert semantics).
        """
        user = request.user

        with transaction.atomic():
            # Upsert company core fields (including company_* image files if present)
            company_payload = {k: v for k, v in request.data.items()}
            serializer = CompanyCreateUpdateSerializer(data=company_payload, context={'request': request})
            serializer.is_valid(raise_exception=True)
            company = serializer.save()

            # Helper to bulk create from repeated file lists
            def handle_files(base_field_name, model_cls):
                # Accept both base_field_name and base_field_name[]
                files = []
                files.extend(request.FILES.getlist(base_field_name))
                files.extend(request.FILES.getlist(f"{base_field_name}[]"))
                created = []
                for f in files:
                    obj = model_cls.objects.create(company=company, file=f)
                    created.append(obj)
                return created

            created_map = {
                'certificates': handle_files('certificates', CompanyCertificate),
                'blog_awards': handle_files('blog_awards', CompanyBlogAward),
                'production_sites': handle_files('production_sites', ProductionSite),
                'storage_sites': handle_files('storage_sites', StorageSite),
                'exhibitions': handle_files('exhibitions', Exhibition),
                'about_us_media': handle_files('about_us_media', AboutUsMedia),
            }

            # Prepare minimal response summarizing what changed
            response_data = {
                'company': CompanySerializer(company, context={'request': request}).data,
                'certificates': CompanyCertificateSerializer(created_map['certificates'], many=True, context={'request': request}).data,
                'blog_awards': CompanyBlogAwardSerializer(created_map['blog_awards'], many=True, context={'request': request}).data,
                'production_sites': ProductionSiteSerializer(created_map['production_sites'], many=True, context={'request': request}).data,
                'storage_sites': StorageSiteSerializer(created_map['storage_sites'], many=True, context={'request': request}).data,
                'exhibitions': ExhibitionSerializer(created_map['exhibitions'], many=True, context={'request': request}).data,
                'about_us_media': AboutUsMediaSerializer(created_map['about_us_media'], many=True, context={'request': request}).data,
            }

        return Response(response_data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='locations', permission_classes=[permissions.AllowAny])
    def locations(self, request, pk=None):
        """Public endpoint: View all company locations grouped by Country -> State/Region -> City.

        Response structure:
        {
          "company": {id, name},
          "head_office": {...},
          "groups": {
            "Nigeria": {
              "Lagos": {
                "Ikeja": [address, ...]
              }
            }
          },
          "total_locations": 3
        }
        """
        company = get_object_or_404(Company.objects.select_related('user'), pk=pk)
        addresses = CompanyAddress.objects.filter(company=company).order_by('-is_head_office', 'country', 'state_region', 'city')

        def addr_dict(a):
            return CompanyAddressSerializer(a).data

        grouped = {}
        head_office = None
        for a in addresses:
            if a.is_head_office and head_office is None:
                head_office = addr_dict(a)
            country = a.country or 'Unknown Country'
            state = a.state_region or 'Unknown State/Region'
            city = a.city or 'Unknown City'
            grouped.setdefault(country, {}).setdefault(state, {}).setdefault(city, []).append(addr_dict(a))

        return Response({
            'company': {'id': company.id, 'company_name': company.company_name},
            'head_office': head_office,
            'groups': grouped,
            'total_locations': addresses.count(),
        })
    
    @action(detail=True, methods=['get'], url_path='subsidiaries', permission_classes=[permissions.AllowAny])
    def get_company_subsidiaries(self, request, pk=None):
        """
        Get all active subsidiaries for a specific company (public for marketing/navigation)
        URL: /api/companies/{company_id}/subsidiaries/
        
        Returns all active subsidiaries belonging to this company for public viewing and navigation
        """
        company = get_object_or_404(Company.objects.select_related('user'), pk=pk)
        
        # Get all active subsidiaries for this company (public view)
        subsidiaries = CompanySubsidiary.objects.filter(
            parent_company=company,
            is_active=True
        ).order_by('-is_featured', 'name')
        
        serializer = CompanySubsidiaryListSerializer(subsidiaries, many=True, context={'request': request})
        
        return Response({
            "company": {
                "id": company.id,
                "company_name": company.company_name,
                "atlas_id": company.atlas_id,
                "business_type": company.business_type
            },
            "subsidiaries": serializer.data,
            "subsidiaries_count": subsidiaries.count(),
            "navigation": {
                "company_id": company.id,
                "subsidiaries": [
                    {
                        "id": sub.id,
                        "name": sub.name,
                        "slug": sub.slug,
                        "is_featured": sub.is_featured,
                        "product_count": sub.product_count
                    } for sub in subsidiaries
                ]
            }
        })


class BaseOwnedModelViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]

    def get_queryset(self):
        return self.queryset.filter(company__user=self.request.user)

    def perform_create(self, serializer):
        company = get_object_or_404(Company, user=self.request.user)
        serializer.save(company=company)


class CompanyCertificateViewSet(BaseOwnedModelViewSet):
    queryset = CompanyCertificate.objects.all()
    serializer_class = CompanyCertificateSerializer


class CompanyBlogAwardViewSet(BaseOwnedModelViewSet):
    queryset = CompanyBlogAward.objects.all()
    serializer_class = CompanyBlogAwardSerializer


class ProductionSiteViewSet(BaseOwnedModelViewSet):
    queryset = ProductionSite.objects.all()
    serializer_class = ProductionSiteSerializer


class StorageSiteViewSet(BaseOwnedModelViewSet):
    queryset = StorageSite.objects.all()
    serializer_class = StorageSiteSerializer


class ExhibitionViewSet(BaseOwnedModelViewSet):
    queryset = Exhibition.objects.all()
    serializer_class = ExhibitionSerializer


class AboutUsMediaViewSet(BaseOwnedModelViewSet):
    queryset = AboutUsMedia.objects.all()
    serializer_class = AboutUsMediaSerializer


class CompanyAddressViewSet(BaseOwnedModelViewSet):
    queryset = CompanyAddress.objects.all()
    serializer_class = CompanyAddressSerializer


class CompanySubsidiaryViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing company subsidiaries/brands
    
    Provides CRUD operations for subsidiaries with proper permissions:
    - List: Show user's company subsidiaries
    - Create: Create new subsidiary for user's company
    - Retrieve: Get subsidiary details (owner or public)
    - Update: Update subsidiary (owner only)
    - Delete: Delete subsidiary (owner only)
    
    Public endpoints:
    - public_detail: View subsidiary details publicly
    - public_list: List all active subsidiaries publicly
    """
    queryset = CompanySubsidiary.objects.select_related('parent_company', 'parent_company__user').all()
    permission_classes = [permissions.AllowAny]  # We'll handle permissions in get_permissions()
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    lookup_field = 'slug'
    
    def get_permissions(self):
        """
        Instantiate and return the list of permissions that this view requires.
        """
        if self.action in ['list', 'retrieve', 'public_detail', 'public_list', 'public_products', 'public_products_by_category']:
            # Public read access
            permission_classes = [permissions.AllowAny]
        else:
            # Write operations require authentication and ownership
            permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
        
        return [permission() for permission in permission_classes]
    
    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action in ['create', 'update', 'partial_update']:
            return CompanySubsidiaryCreateUpdateSerializer
        elif self.action in ['public_detail', 'public_list']:
            return CompanySubsidiaryPublicSerializer
        elif self.action == 'list':
            return CompanySubsidiaryListSerializer
        else:
            return CompanySubsidiaryDetailSerializer
    
    def get_queryset(self):
        """Filter queryset based on action and user permissions"""
        user = self.request.user
        
        if self.action in ['public_list', 'public_detail', 'public_products', 'public_products_by_category']:
            # Public access - only active subsidiaries
            return self.queryset.filter(is_active=True)
        elif self.action == 'list':
            # User's own subsidiaries
            if user.is_authenticated and hasattr(user, 'company'):
                return self.queryset.filter(parent_company=user.company)
            else:
                return self.queryset.none()
        elif user.is_authenticated and getattr(user, 'is_admin', False):
            # Admin can see all
            return self.queryset
        elif user.is_authenticated and hasattr(user, 'company'):
            # User can see their own subsidiaries
            return self.queryset.filter(parent_company=user.company)
        else:
            return self.queryset.none()
    
    def perform_create(self, serializer):
        """Ensure subsidiary is created for the current user's company"""
        if not hasattr(self.request.user, 'company'):
            from rest_framework.exceptions import ValidationError
            raise ValidationError("You must have a company profile to create subsidiaries.")
        
        # Ensure subsidiary is active by default if not explicitly set
        validated_data = serializer.validated_data
        if 'is_active' not in validated_data:
            validated_data['is_active'] = True
            
        serializer.save(parent_company=self.request.user.company)
    
    def retrieve(self, request, *args, **kwargs):
        """Override retrieve to increment view count"""
        instance = self.get_object()
        
        # Increment view count
        CompanySubsidiary.objects.filter(id=instance.id).update(
            view_count=models.F('view_count') + 1
        )
        
        # Refresh instance to get updated view count
        instance.refresh_from_db()
        
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'], url_path='public', permission_classes=[permissions.AllowAny])
    def public_detail(self, request, slug=None):
        """
        Public endpoint to view subsidiary details
        URL: /api/companies/subsidiaries/{slug}/public/
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug, 
            is_active=True
        )
        
        # Increment view count
        CompanySubsidiary.objects.filter(id=subsidiary.id).update(
            view_count=models.F('view_count') + 1
        )
        
        # Refresh instance to get updated view count
        subsidiary.refresh_from_db()
        
        serializer = CompanySubsidiaryPublicSerializer(subsidiary, context={'request': request})
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'], url_path='public', permission_classes=[permissions.AllowAny])
    def public_list(self, request):
        """
        Public endpoint to list all active subsidiaries
        URL: /api/companies/subsidiaries/public/
        
        Query parameters:
        - featured: Filter by featured subsidiaries (true/false)
        - search: Search in name, description, tagline
        """
        queryset = self.get_queryset()  # Already filtered for active subsidiaries
        
        featured = request.query_params.get('featured')
        if featured and featured.lower() == 'true':
            queryset = queryset.filter(is_featured=True)
        
        search = request.query_params.get('search')
        if search:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(description__icontains=search) |
                Q(tagline__icontains=search)
            )
        
        # Order by featured first, then by creation date
        queryset = queryset.order_by('-is_featured', '-created_at')
        
        # Paginate results
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = CompanySubsidiaryPublicSerializer(page, many=True, context={'request': request})
            return self.get_paginated_response(serializer.data)
        
        serializer = CompanySubsidiaryPublicSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'], url_path='products', permission_classes=[permissions.AllowAny])
    def public_products(self, request, slug=None):
        """
        Public endpoint to view products from a specific subsidiary
        URL: /api/companies/subsidiaries/{slug}/products/
        
        Query parameters:
        - status: Filter by product status (default: APPROVED for public)
        - featured: Filter by featured products (true/false)
        - category: Filter by category ID
        - search: Search in product title, description
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug, 
            is_active=True
        )
        
        # Import here to avoid circular imports
        from products.models import Product
        from products.serializers import ProductListSerializer
        
        # Get products for this subsidiary
        queryset = Product.objects.filter(subsidiary=subsidiary).select_related(
            'seller', 'seller__company', 'category', 'subsidiary'
        ).prefetch_related('images')
        
        # For public access, only show approved products
        if not (request.user.is_authenticated and 
                hasattr(request.user, 'company') and 
                request.user.company == subsidiary.parent_company):
            queryset = queryset.filter(status='APPROVED')
        
        # Additional filtering
        featured = request.query_params.get('featured')
        if featured and featured.lower() == 'true':
            queryset = queryset.filter(is_featured=True)
        
        category_id = request.query_params.get('category')
        if category_id:
            queryset = queryset.filter(category_id=category_id)
        
        search = request.query_params.get('search')
        if search:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search) |
                Q(keywords__icontains=search)
            )
        
        # Order by featured first, then by creation date
        queryset = queryset.order_by('-is_featured', '-created_at')
        
        # Paginate results
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True, context={'request': request})
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductListSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'], url_path='products/category/(?P<category_id>[^/.]+)', permission_classes=[permissions.AllowAny])
    def public_products_by_category(self, request, slug=None, category_id=None):
        """
        Public endpoint to view products from a specific subsidiary filtered by category
        URL: /api/companies/subsidiaries/{slug}/products/category/{category_id}/
        
        Query parameters:
        - include_subcategories: Include products from subcategories (default: true)
        - featured: Filter by featured products (true/false)
        - search: Search in product title, description
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug, 
            is_active=True
        )
        
        # Import here to avoid circular imports
        from products.models import Product, Category
        from products.serializers import ProductListSerializer
        
        # Get the category
        category = get_object_or_404(Category, id=category_id)
        
        # Get products for this subsidiary and category
        queryset = Product.objects.filter(subsidiary=subsidiary).select_related(
            'seller', 'seller__company', 'category', 'subsidiary'
        ).prefetch_related('images')
        
        # Filter by category (with subcategories if requested)
        include_subcategories = request.query_params.get('include_subcategories', 'true').lower() == 'true'
        if include_subcategories:
            category_ids = category.get_all_descendant_ids(include_self=True)
            queryset = queryset.filter(category_id__in=category_ids)
        else:
            queryset = queryset.filter(category=category)
        
        # For public access, only show approved products
        if not (request.user.is_authenticated and 
                hasattr(request.user, 'company') and 
                request.user.company == subsidiary.parent_company):
            queryset = queryset.filter(status='APPROVED')
        
        # Additional filtering
        featured = request.query_params.get('featured')
        if featured and featured.lower() == 'true':
            queryset = queryset.filter(is_featured=True)
        
        search = request.query_params.get('search')
        if search:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search) |
                Q(keywords__icontains=search)
            )
        
        # Order by featured first, then by creation date
        queryset = queryset.order_by('-is_featured', '-created_at')
        
        # Paginate results
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True, context={'request': request})
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductListSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)
    
    # ===== SUBSIDIARY PRODUCT MANAGEMENT ENDPOINTS =====
    
    @action(detail=True, methods=['get'], url_path='manage/products', permission_classes=[permissions.IsAuthenticated])
    def manage_products(self, request, slug=None):
        """
        Management endpoint for subsidiary owners to view ALL their subsidiary products
        URL: /api/companies/subsidiaries/{slug}/manage/products/
        
        Query parameters:
        - status: Filter by product status (PENDING, APPROVED, REJECTED)
        - featured: Filter by featured products (true/false)
        - category: Filter by category ID
        - search: Search in product title, description
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug, 
            is_active=True
        )
        
        # Check ownership
        if not (request.user.is_authenticated and 
                hasattr(request.user, 'company') and 
                request.user.company == subsidiary.parent_company):
            return Response(
                {"detail": "You do not have permission to manage this subsidiary's products."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Import here to avoid circular imports
        from products.models import Product
        from products.serializers import ProductListSerializer
        
        # Get ALL products for this subsidiary (including pending/rejected)
        queryset = Product.objects.filter(subsidiary=subsidiary).select_related(
            'seller', 'seller__company', 'category', 'subsidiary'
        ).prefetch_related('images')
        
        # Apply filters
        status_param = request.query_params.get('status')
        if status_param and status_param in ['PENDING', 'APPROVED', 'REJECTED']:
            queryset = queryset.filter(status=status_param)
        
        featured_param = request.query_params.get('featured')
        if featured_param and featured_param.lower() in ['true', 'false']:
            is_featured = featured_param.lower() == 'true'
            queryset = queryset.filter(is_featured=is_featured)
        
        category_param = request.query_params.get('category')
        if category_param:
            try:
                queryset = queryset.filter(category_id=int(category_param))
            except (ValueError, TypeError):
                pass
        
        search_param = request.query_params.get('search')
        if search_param:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(title__icontains=search_param) |
                Q(description__icontains=search_param) |
                Q(keywords__icontains=search_param)
            )
        
        # Order by newest first
        queryset = queryset.order_by('-created_at')
        
        # Paginate results
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True, context={'request': request})
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductListSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'], url_path='manage/products/(?P<product_id>[^/.]+)/move', permission_classes=[permissions.IsAuthenticated])
    def move_product_to_subsidiary(self, request, slug=None, product_id=None):
        """
        Move a product TO this subsidiary from parent company or another subsidiary
        URL: /api/companies/subsidiaries/{slug}/manage/products/{product_id}/move/
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug, 
            is_active=True
        )
        
        # Check ownership
        if not (request.user.is_authenticated and 
                hasattr(request.user, 'company') and 
                request.user.company == subsidiary.parent_company):
            return Response(
                {"detail": "You do not have permission to manage this subsidiary's products."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Import here to avoid circular imports
        from products.models import Product
        from products.serializers import ProductDetailSerializer
        
        try:
            product = Product.objects.get(id=product_id, seller=request.user)
        except Product.DoesNotExist:
            return Response(
                {"detail": "Product not found or you don't have permission to move it."},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Move product to this subsidiary
        old_subsidiary = product.subsidiary
        product.subsidiary = subsidiary
        product.save()
        
        # Update product counts
        if old_subsidiary:
            old_subsidiary.update_product_count()
        subsidiary.update_product_count()
        
        serializer = ProductDetailSerializer(product, context={'request': request})
        return Response({
            "message": f"Product '{product.title}' moved to subsidiary '{subsidiary.name}'",
            "product": serializer.data
        })
    
    @action(detail=True, methods=['post'], url_path='manage/products/(?P<product_id>[^/.]+)/remove', permission_classes=[permissions.IsAuthenticated])
    def remove_product_from_subsidiary(self, request, slug=None, product_id=None):
        """
        Remove a product FROM this subsidiary (move back to parent company)
        URL: /api/companies/subsidiaries/{slug}/manage/products/{product_id}/remove/
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug, 
            is_active=True
        )
        
        # Check ownership
        if not (request.user.is_authenticated and 
                hasattr(request.user, 'company') and 
                request.user.company == subsidiary.parent_company):
            return Response(
                {"detail": "You do not have permission to manage this subsidiary's products."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Import here to avoid circular imports
        from products.models import Product
        from products.serializers import ProductDetailSerializer
        
        try:
            product = Product.objects.get(id=product_id, seller=request.user, subsidiary=subsidiary)
        except Product.DoesNotExist:
            return Response(
                {"detail": "Product not found in this subsidiary or you don't have permission to remove it."},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Remove product from subsidiary (move to parent company)
        product.subsidiary = None
        product.save()
        
        # Update product count
        subsidiary.update_product_count()
        
        serializer = ProductDetailSerializer(product, context={'request': request})
        return Response({
            "message": f"Product '{product.title}' removed from subsidiary '{subsidiary.name}' and moved to parent company",
            "product": serializer.data
        })
    
    @action(detail=True, methods=['post'], url_path='manage/products/bulk-move', permission_classes=[permissions.IsAuthenticated])
    def bulk_move_products_to_subsidiary(self, request, slug=None):
        """
        Bulk move multiple products TO this subsidiary
        URL: /api/companies/subsidiaries/{slug}/manage/products/bulk-move/
        
        Payload: {
            "product_ids": [123, 124, 125]
        }
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug, 
            is_active=True
        )
        
        # Check ownership
        if not (request.user.is_authenticated and 
                hasattr(request.user, 'company') and 
                request.user.company == subsidiary.parent_company):
            return Response(
                {"detail": "You do not have permission to manage this subsidiary's products."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        product_ids = request.data.get('product_ids', [])
        if not product_ids or not isinstance(product_ids, list):
            return Response(
                {"detail": "product_ids array is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Import here to avoid circular imports
        from products.models import Product
        
        # Get products that belong to the user
        products = Product.objects.filter(id__in=product_ids, seller=request.user)
        
        if not products.exists():
            return Response(
                {"detail": "No valid products found to move"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Track old subsidiaries for count updates
        old_subsidiaries = set()
        moved_count = 0
        
        for product in products:
            if product.subsidiary:
                old_subsidiaries.add(product.subsidiary)
            product.subsidiary = subsidiary
            moved_count += 1
        
        # Bulk update
        Product.objects.bulk_update(products, ['subsidiary'])
        
        # Update product counts
        for old_sub in old_subsidiaries:
            old_sub.update_product_count()
        subsidiary.update_product_count()
        
        return Response({
            "message": f"Successfully moved {moved_count} products to subsidiary '{subsidiary.name}'",
            "moved_count": moved_count,
            "subsidiary": {
                "id": subsidiary.id,
                "name": subsidiary.name,
                "slug": subsidiary.slug,
                "product_count": subsidiary.product_count
            }
        })
    
    @action(detail=True, methods=['get'], url_path='debug/products', permission_classes=[permissions.IsAuthenticated])
    def debug_subsidiary_products(self, request, slug=None):
        """
        Debug endpoint to check subsidiary product data
        URL: /api/companies/subsidiaries/{slug}/debug/products/
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug
        )
        
        # Check ownership
        if not (request.user.is_authenticated and 
                hasattr(request.user, 'company') and 
                request.user.company == subsidiary.parent_company):
            return Response(
                {"detail": "You do not have permission to debug this subsidiary."},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Import here to avoid circular imports
        from products.models import Product
        
        # Get all products for this subsidiary
        products = Product.objects.filter(subsidiary=subsidiary).select_related('category')
        
        debug_data = {
            "subsidiary": {
                "id": subsidiary.id,
                "name": subsidiary.name,
                "slug": subsidiary.slug,
                "product_count": subsidiary.product_count,
                "actual_product_count": products.count()
            },
            "products": []
        }
        
        for product in products:
            debug_data["products"].append({
                "id": product.id,
                "title": product.title,
                "category_id": product.category.id if product.category else None,
                "category_name": product.category.name if product.category else "NO CATEGORY",
                "subsidiary_id": product.subsidiary.id if product.subsidiary else None,
                "subsidiary_name": product.subsidiary.name if product.subsidiary else "NO SUBSIDIARY",
                "brand_info": product.get_brand_info(),
                "status": product.status,
                "created_at": product.created_at
            })
        
        return Response(debug_data)
    
    @action(detail=True, methods=['get'], url_path='parent-company', permission_classes=[permissions.AllowAny])
    def get_parent_company(self, request, slug=None):
        """
        Get parent company information for navigation
        URL: /api/companies/subsidiaries/{slug}/parent-company/
        
        Returns parent company details so users can navigate from subsidiary to parent
        """
        subsidiary = get_object_or_404(
            CompanySubsidiary.objects.select_related('parent_company'), 
            slug=slug, 
            is_active=True
        )
        
        # Import here to avoid circular imports
        from .serializers import CompanySerializer
        
        parent_company = subsidiary.parent_company
        serializer = CompanySerializer(parent_company, context={'request': request})
        
        return Response({
            "parent_company": serializer.data,
            "navigation": {
                "company_id": parent_company.id,
                "company_name": parent_company.company_name,
                "atlas_id": parent_company.atlas_id,
                "business_type": parent_company.business_type
            }
        })

