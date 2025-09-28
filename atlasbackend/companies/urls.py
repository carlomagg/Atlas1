from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_nested.routers import NestedDefaultRouter
from .views import (
    CompanyViewSet, CompanyCertificateViewSet, CompanyBlogAwardViewSet,
    ProductionSiteViewSet, StorageSiteViewSet, ExhibitionViewSet, AboutUsMediaViewSet,
    CompanyAddressViewSet, CompanySubsidiaryViewSet
)

router = DefaultRouter()
router.register(r'companies', CompanyViewSet, basename='companies')
router.register(r'my-addresses', CompanyAddressViewSet, basename='my-addresses')
router.register(r'subsidiaries', CompanySubsidiaryViewSet, basename='subsidiaries')

# Nested resources under the current user's company
companies_router = NestedDefaultRouter(router, r'companies', lookup='company')
companies_router.register(r'certificates', CompanyCertificateViewSet, basename='company-certificates')
companies_router.register(r'blog-awards', CompanyBlogAwardViewSet, basename='company-blog-awards')
companies_router.register(r'production-sites', ProductionSiteViewSet, basename='production-sites')
companies_router.register(r'storage-sites', StorageSiteViewSet, basename='storage-sites')
companies_router.register(r'exhibitions', ExhibitionViewSet, basename='exhibitions')
companies_router.register(r'about-us-media', AboutUsMediaViewSet, basename='about-us-media')
companies_router.register(r'addresses', CompanyAddressViewSet, basename='company-addresses')

app_name = 'companies'

urlpatterns = [
    path('', include(router.urls)),
    path('', include(companies_router.urls)),
]


