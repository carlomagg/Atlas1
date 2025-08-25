from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_nested.routers import NestedDefaultRouter
from . import views
from .views import ProductRequestViewSet

router = DefaultRouter()
router.register(r'category-groups', views.CategoryGroupViewSet)
router.register(r'categories', views.CategoryViewSet)
router.register(r'products', views.ProductViewSet, basename='products')
router.register(r'media', views.ProductMediaViewSet, basename='global-product-media')
router.register(r'product-requests', ProductRequestViewSet, basename='product-requests')
router.register(r'contact-requests', views.ContactSellerRequestViewSet, basename='contact-requests')

# Nested routes for product resources
products_router = NestedDefaultRouter(router, r'products', lookup='product')
# Keep legacy endpoints for backward compatibility but they should be considered deprecated
products_router.register(r'brochures', views.ProductBrochureViewSet, basename='product-brochures')
products_router.register(r'reviews', views.ProductReviewViewSet, basename='product-reviews')
# The unified media endpoint (preferred approach)
products_router.register(r'media', views.ProductMediaViewSet, basename='product-media')
products_router.register(r'additional-files', views.ProductAdditionalFileViewSet, basename='product-additional-files')

# Nested routes for category groups
category_groups_router = NestedDefaultRouter(router, r'category-groups', lookup='category_group')
category_groups_router.register(r'categories', views.CategoryViewSet, basename='category-group-categories')

app_name = 'products'

urlpatterns = [
    # Direct access to ProductViewSet CRUD operations by ID (highest priority)
    path('<int:pk>/', views.ProductViewSet.as_view({
        'get': 'retrieve',
        'put': 'update',
        'patch': 'partial_update',
        'delete': 'destroy'
    }), name='product-detail-by-id'),
    
    # List and Create product endpoints
    path('', views.ProductViewSet.as_view({'get': 'list', 'post': 'create'}), name='product-list-create'),
    
    # Direct access to nested resources
    path('<int:product_pk>/reviews/', views.ProductReviewViewSet.as_view({'get': 'list', 'post': 'create'}), name='product-reviews-list'),
    path('<int:product_pk>/reviews/<int:pk>/', views.ProductReviewViewSet.as_view({
        'get': 'retrieve',
        'put': 'update',
        'patch': 'partial_update',
        'delete': 'destroy'
    }), name='product-reviews-detail'),
    
    path('<int:product_pk>/media/', views.ProductMediaViewSet.as_view({'get': 'list', 'post': 'create'}), name='product-media-list'),
    path('<int:product_pk>/media/<int:pk>/', views.ProductMediaViewSet.as_view({
        'get': 'retrieve',
        'put': 'update',
        'patch': 'partial_update',
        'delete': 'destroy'
    }), name='product-media-detail'),
    path('<int:product_pk>/media/<int:pk>/set_primary/', views.ProductMediaViewSet.as_view({'post': 'set_primary'}), name='product-media-set-primary'),

    # Additional files endpoints (section files)
    path('<int:product_pk>/additional-files/', views.ProductAdditionalFileViewSet.as_view({'get': 'list', 'post': 'create'}), name='product-additional-files-list'),
    path('<int:product_pk>/additional-files/<int:pk>/', views.ProductAdditionalFileViewSet.as_view({
        'get': 'retrieve',
        'put': 'update',
        'patch': 'partial_update',
        'delete': 'destroy'
    }), name='product-additional-files-detail'),
    
    # Direct access to ProductViewSet actions 
    path('my-products/', views.ProductViewSet.as_view({'get': 'my_products'}), name='my-products'),
    path('featured/', views.ProductViewSet.as_view({'get': 'featured'}), name='featured-products'),
    path('pending-approval/', views.ProductViewSet.as_view({'get': 'pending_approval'}), name='pending-approval'),
    path('user-product-counts/', views.ProductViewSet.as_view({'get': 'user_product_counts'}), name='user-product-counts'),
    path('<int:pk>/check-visibility/', views.ProductViewSet.as_view({'get': 'check_visibility'}), name='check-visibility'),
    
    # Product listings and details
    path('list/', views.ProductListView.as_view(), name='product-list'),
    path('search/', views.GlobalProductSearchView.as_view(), name='global-product-search'),
    path('detail/<slug:slug>/', views.ProductDetailView.as_view(), name='product-detail'),
    
    # Product approval
    path('approve/<int:pk>/', views.ProductApprovalView.as_view(), name='product-approval'),
    
    # Custom product endpoints
    path('create-product-with-media/', views.create_product_with_media, name='create-product-with-media'),
    path('create-with-media/', views.create_product_with_media, name='create-product-with-media-alt'),
    
    # Video endpoints
    path('user-videos/', views.user_videos, name='user-videos'),
    path('user-videos/<int:user_id>/', views.user_videos, name='user-videos-by-id'),
    
    # Direct access to nested resources
    path('<int:product_pk>/contact/', views.ContactSellerRequestViewSet.as_view({
        'post': 'create',
        'get': 'list'
    }), name='product-contact-seller'),
    
    path('<int:product_pk>/contact/<int:pk>/', views.ContactSellerRequestViewSet.as_view({
        'get': 'retrieve',
        'put': 'update',
        'patch': 'partial_update',
        'delete': 'destroy'
    }), name='product-contact-seller-detail'),
    
    # Include router URLs after explicit patterns to avoid conflicts
    path('', include(router.urls)),
    path('', include(products_router.urls)),
    path('', include(category_groups_router.urls)),
] 