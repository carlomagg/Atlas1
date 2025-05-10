from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_nested.routers import NestedDefaultRouter
from . import views

router = DefaultRouter()
router.register(r'category-groups', views.CategoryGroupViewSet)
router.register(r'categories', views.CategoryViewSet)
router.register(r'products', views.ProductViewSet)
router.register(r'media', views.ProductMediaViewSet, basename='global-product-media')

# Nested routes for product resources
products_router = NestedDefaultRouter(router, r'products', lookup='product')
# Keep legacy endpoints for backward compatibility but they should be considered deprecated
products_router.register(r'images', views.ProductImageViewSet, basename='product-images-deprecated')
products_router.register(r'videos', views.ProductVideoViewSet, basename='product-videos-deprecated')
products_router.register(r'brochures', views.ProductBrochureViewSet, basename='product-brochures')
products_router.register(r'reviews', views.ProductReviewViewSet, basename='product-reviews')
products_router.register(r'related', views.RelatedProductViewSet, basename='product-related')
# The unified media endpoint (preferred approach)
products_router.register(r'media', views.ProductMediaViewSet, basename='product-media')

# Nested routes for category groups
category_groups_router = NestedDefaultRouter(router, r'category-groups', lookup='category_group')
category_groups_router.register(r'categories', views.CategoryViewSet, basename='category-group-categories')

app_name = 'products'

urlpatterns = [
    path('', include(router.urls)),
    path('', include(products_router.urls)),
    path('', include(category_groups_router.urls)),
    path('create-product-with-media/', views.create_product_with_media, name='create-product-with-media'),
    path('user-videos/', views.user_videos, name='user-videos'),
    path('user-videos/<int:user_id>/', views.user_videos, name='user-videos-by-id'),
] 