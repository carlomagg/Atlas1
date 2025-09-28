from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    InvoiceViewSet, BusinessSearchView, InvoiceDocumentViewSet,
    StatementViewSet, SubscriptionPackageViewSet, SubscriptionViewSet,
    UserWalletViewSet, WalletTransactionViewSet, PaymentViewSet,
    DashboardView, PaystackWebhookView, DailyBoosterPackageViewSet, DailyBoosterViewSet
)

router = DefaultRouter()
router.register(r'invoices', InvoiceViewSet, basename='invoice')
router.register(r'invoice-documents', InvoiceDocumentViewSet, basename='invoice-document')
router.register(r'statements', StatementViewSet, basename='statement')
router.register(r'subscription-packages', SubscriptionPackageViewSet, basename='subscription-package')
router.register(r'subscriptions', SubscriptionViewSet, basename='subscription')
router.register(r'wallet', UserWalletViewSet, basename='wallet')
router.register(r'wallet-transactions', WalletTransactionViewSet, basename='wallet-transaction')
router.register(r'payments', PaymentViewSet, basename='payment')
router.register(r'daily-booster-packages', DailyBoosterPackageViewSet, basename='daily-booster-package')
router.register(r'daily-boosters', DailyBoosterViewSet, basename='daily-booster')

urlpatterns = [
    path('', include(router.urls)),
    path('search/businesses/', BusinessSearchView.as_view(), name='business-search'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('webhooks/paystack/', PaystackWebhookView.as_view(), name='paystack-webhook'),
]