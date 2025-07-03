from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    InvoiceViewSet, BusinessSearchView, InvoiceDocumentViewSet,
    StatementViewSet, SubscriptionPackageViewSet, SubscriptionViewSet
)

router = DefaultRouter()
router.register(r'invoices', InvoiceViewSet, basename='invoice')
router.register(r'invoice-documents', InvoiceDocumentViewSet, basename='invoice-document')
router.register(r'statements', StatementViewSet, basename='statement')
router.register(r'subscription-packages', SubscriptionPackageViewSet, basename='subscription-package')
router.register(r'subscriptions', SubscriptionViewSet, basename='subscription')

urlpatterns = [
    path('', include(router.urls)),
    path('search/businesses/', BusinessSearchView.as_view(), name='business-search'),
]