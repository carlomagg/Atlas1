from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django import forms
from django.shortcuts import render, redirect
from django.http import HttpResponseRedirect, JsonResponse
from django.urls import path, reverse
from django.contrib import messages
from django.contrib.auth import get_user_model
from .models import (
    Invoice, InvoiceItem, InvoiceDocument, Statement,
    SubscriptionPackage, Subscription, UserWallet, 
    WalletTransaction, PaystackTransaction, DailyBoosterPackage, DailyBooster
)
from .forms import SubscriptionPackageAdminForm, DailyBoosterPackageAdminForm, FeatureFormSet
from decimal import Decimal
import uuid

User = get_user_model()

class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 1
    fields = ['product_name', 'quantity', 'rate', 'total']
    readonly_fields = ['total']

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['reference_number', 'company', 'created_by', 'recipient', 'status', 'transaction_date', 'final_total']
    list_filter = ['status', 'transaction_date', 'company']
    search_fields = ['reference_number', 'company__name', 'created_by__email', 'recipient__email']
    readonly_fields = ['created_at', 'updated_at', 'atlas_wd_id']
    inlines = [InvoiceItemInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('company', 'atlas_wd_id', 'reference_number', 'status')
        }),
        ('User Information', {
            'fields': ('created_by', 'recipient')
        }),
        ('Financial Details', {
            'fields': ('payment_mode', 'total_amount', 'additional_charges', 'final_total')
        }),
        ('Logistics Information', {
            'fields': ('driver_name', 'driver_contact', 'vehicle_number')
        }),
        ('Documents and Notes', {
            'fields': ('supporting_document', 'notes', 'rejection_reason')
        }),
        ('Timestamps', {
            'fields': ('transaction_date', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(Statement)
class StatementAdmin(admin.ModelAdmin):
    list_display = [
        'reference_number', 'company', 'created_by', 'start_date', 'end_date', 
        'formatted_total_amount', 'transaction_count', 'invoice_count', 'payment_count'
    ]
    list_filter = ['start_date', 'end_date', 'company']
    search_fields = ['reference_number', 'company__company_name', 'created_by__email', 'recipient__email']
    readonly_fields = [
        'created_at', 'updated_at', 'atlas_wd_id', 'total_amount', 'transaction_count',
        'invoice_total', 'invoice_count', 'payment_total', 'payment_count',
        'wallet_deposits', 'wallet_withdrawals', 'wallet_payments',
        'subscription_payments', 'service_payments', 'activity_breakdown'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('company', 'atlas_wd_id', 'reference_number')
        }),
        ('Period Information', {
            'fields': ('start_date', 'end_date')
        }),
        ('User Information', {
            'fields': ('created_by', 'recipient')
        }),
        ('Overall Summary', {
            'fields': ('total_amount', 'transaction_count')
        }),
        ('Invoice Activities', {
            'fields': ('invoice_total', 'invoice_count'),
            'classes': ('collapse',)
        }),
        ('Payment Activities', {
            'fields': ('payment_total', 'payment_count'),
            'classes': ('collapse',)
        }),
        ('Wallet Activities', {
            'fields': ('wallet_deposits', 'wallet_withdrawals', 'wallet_payments'),
            'classes': ('collapse',)
        }),
        ('Subscription & Services', {
            'fields': ('subscription_payments', 'service_payments'),
            'classes': ('collapse',)
        }),
        ('Detailed Breakdown', {
            'fields': ('activity_breakdown',),
            'classes': ('collapse',)
        }),
        ('Documents', {
            'fields': ('statement_file',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def formatted_total_amount(self, obj):
        return f"₦{obj.total_amount:,.2f}"
    formatted_total_amount.short_description = 'Total Amount'
    
    def save_model(self, request, obj, form, change):
        # Auto-generate reference_number if not provided
        if not change:  # Only when creating a new statement
            import uuid
            import datetime
            
            # Generate a unique ID based on timestamp and UUID
            timestamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
            unique_id = str(uuid.uuid4().hex)[:8]
            obj.atlas_wd_id = f'ST-{timestamp}-{unique_id}'
            
            # Generate a reference number if not provided
            if not obj.reference_number:
                try:
                    company_prefix = obj.company.company_name[:3].upper()
                except (AttributeError, TypeError):
                    company_prefix = 'COM'  # Default prefix if company name is not available
                date_str = datetime.datetime.now().strftime('%Y%m%d')
                obj.reference_number = f'{company_prefix}-ST-{date_str}'
        
        super().save_model(request, obj, form, change)

@admin.register(InvoiceDocument)
class InvoiceDocumentAdmin(admin.ModelAdmin):
    list_display = ['id', 'created_by', 'recipient', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['created_by__email', 'recipient__email', 'notes']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('User Information', {
            'fields': ('created_by', 'recipient')
        }),
        ('Document', {
            'fields': ('invoice_file', 'status')
        }),
        ('Additional Information', {
            'fields': ('notes',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

@admin.register(SubscriptionPackage)
class SubscriptionPackageAdmin(admin.ModelAdmin):
    form = SubscriptionPackageAdminForm
    list_display = ['name', 'business_type', 'tier', 'formatted_price', 'duration_days', 'feature_count', 'is_active', 'created_at']
    list_filter = ['business_type', 'tier', 'is_active', 'duration_days']
    search_fields = ['name', 'description', 'business_type', 'tier']
    
    fieldsets = (
        ('Package Information', {
            'fields': ('name', 'description', 'business_type', 'tier', 'price', 'duration_days', 'is_active')
        }),
        ('Paystack Integration', {
            'fields': ('paystack_plan_code',),
            'classes': ('collapse',)
        }),
        ('Core Features', {
            'fields': ('max_listings', 'featured_listings', 'storage_gb', 'support_level'),
            'description': 'Basic subscription features'
        }),
        ('Additional Features', {
            'fields': ('bulk_upload', 'api_access', 'custom_branding', 'analytics_dashboard'),
            'classes': ('collapse',),
            'description': 'Optional features for enhanced packages'
        }),
        ('Premium Features', {
            'fields': ('white_label', 'custom_domain', 'sla_guarantee', 'priority_listing', 'export_data'),
            'classes': ('collapse',),
            'description': 'Premium features for high-tier packages'
        }),
        ('Raw JSON (Advanced)', {
            'fields': ('features',),
            'classes': ('collapse',),
            'description': 'Direct JSON editing - only use if you need custom features not covered above'
        }),
    )

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'add/',
                self.admin_site.admin_view(self.add_view_with_features),
                name='transactions_subscriptionpackage_add',
            ),
            path(
                '<path:object_id>/change/',
                self.admin_site.admin_view(self.change_view_with_features),
                name='transactions_subscriptionpackage_change',
            ),
        ]
        return custom_urls + urls

    def add_view_with_features(self, request, form_url='', extra_context=None):
        if request.method == 'POST':
            form = self.get_form(request)(request.POST)
            formset = FeatureFormSet(request.POST, prefix='features')
            if form.is_valid() and formset.is_valid():
                obj = form.save(commit=False)
                features = {}
                for feature_form in formset:
                    if feature_form.cleaned_data and not feature_form.cleaned_data.get('DELETE', False):
                        key = feature_form.cleaned_data.get('key')
                        if key:
                            features[key] = {
                                'description': feature_form.cleaned_data.get('name', ''),
                                'value': feature_form.cleaned_data.get('value', '')
                            }
                obj.features = features
                obj.save()
                return HttpResponseRedirect('../')
        else:
            form = self.get_form(request)()
            formset = FeatureFormSet(prefix='features')
        
        context = {
            **self.admin_site.each_context(request),
            'title': 'Add Subscription Package',
            'form': form,
            'formset': formset,
            'opts': self.model._meta,
            'add': True,
            **(extra_context or {})
        }
        return render(request, 'admin/transactions/subscriptionpackage/change_form.html', context)

    def change_view_with_features(self, request, object_id, form_url='', extra_context=None):
        obj = self.get_object(request, object_id)
        if obj is None:
            return self._get_obj_does_not_exist_redirect(request, self.model._meta, object_id)

        if request.method == 'POST':
            form = self.get_form(request)(request.POST, instance=obj)
            formset = FeatureFormSet(request.POST, prefix='features')
            if form.is_valid() and formset.is_valid():
                obj = form.save(commit=False)
                features = {}
                for feature_form in formset:
                    if feature_form.cleaned_data and not feature_form.cleaned_data.get('DELETE', False):
                        key = feature_form.cleaned_data.get('key')
                        if key:
                            features[key] = {
                                'description': feature_form.cleaned_data.get('name', ''),
                                'value': feature_form.cleaned_data.get('value', '')
                            }
                obj.features = features
                obj.save()
                return HttpResponseRedirect('../../')
        else:
            form = self.get_form(request)(instance=obj)
            initial_features = [
                {'key': key, 'name': data.get('description', ''), 'value': data.get('value', '')}
                for key, data in obj.features.items()
            ]
            formset = FeatureFormSet(initial=initial_features, prefix='features')
        
        context = {
            **self.admin_site.each_context(request),
            'title': f'Change Subscription Package: {obj}',
            'form': form,
            'formset': formset,
            'opts': self.model._meta,
            'add': False,
            'object_id': object_id,
            'original': obj,
            **(extra_context or {})
        }
        return render(request, 'admin/transactions/subscriptionpackage/change_form.html', context)

    def formatted_price(self, obj):
        """Display formatted price with currency"""
        return f"₦{obj.price:,.2f}/year"
    formatted_price.short_description = 'Price'
    
    def feature_count(self, obj):
        """Display number of features in the package"""
        return len(obj.features) if obj.features else 0
    feature_count.short_description = 'Features'

    class Media:
        css = {
            'all': ('admin/css/subscription_package.css',)
        }
        js = ('admin/js/subscription_package.js',)

@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ['user', 'package', 'status', 'start_date', 'end_date', 'next_payment_date', 'amount_paid']
    list_filter = ['status', 'package', 'auto_renew']
    search_fields = ['user__email', 'payment_reference', 'paystack_subscription_code']
    readonly_fields = ['start_date', 'end_date', 'next_payment_date', 'created_at', 'updated_at']
    raw_id_fields = ['user']
    
    fieldsets = (
        ('Subscription Details', {
            'fields': ('user', 'package', 'status', 'auto_renew')
        }),
        ('Payment Information', {
            'fields': ('amount_paid', 'payment_reference', 'paystack_subscription_code', 'paystack_customer_code')
        }),
        ('Dates', {
            'fields': ('start_date', 'end_date', 'next_payment_date', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'package')


class WalletTransactionInline(admin.TabularInline):
    model = WalletTransaction
    extra = 0
    readonly_fields = ['transaction_type', 'amount', 'balance_after', 'status', 'created_at']
    fields = ['transaction_type', 'amount', 'balance_after', 'description', 'status', 'created_at']
    can_delete = False
    
    def has_add_permission(self, request, obj=None):
        return False


@admin.register(UserWallet)
class UserWalletAdmin(admin.ModelAdmin):
    list_display = ['user', 'formatted_balance', 'total_deposits', 'total_withdrawals', 'subscription_actions', 'booster_actions', 'created_at']
    list_filter = ['created_at']
    search_fields = ['user__email', 'user__full_name', 'paystack_customer_code']
    readonly_fields = ['available_balance', 'total_deposits', 'total_withdrawals', 'created_at', 'updated_at']
    raw_id_fields = ['user']
    inlines = [WalletTransactionInline]
    
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'paystack_customer_code')
        }),
        ('Balance Information', {
            'fields': ('available_balance', 'total_deposits', 'total_withdrawals')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def formatted_balance(self, obj):
        return f"₦{obj.available_balance:,.2f}"
    formatted_balance.short_description = 'Available Balance'
    
    def subscription_actions(self, obj):
        """Add subscription management buttons"""
        user_id = obj.user.id
        return format_html(
            '<a class="button" href="{}?user_id={}" target="_blank" style="background-color: #417690; color: white; padding: 5px 10px; text-decoration: none; border-radius: 3px;">💳 Buy Subscription</a>',
            reverse('admin:transactions_userwallet_purchase_subscription'),
            user_id
        )
    subscription_actions.short_description = 'Subscription'
    subscription_actions.allow_tags = True
    
    def booster_actions(self, obj):
        """Add booster management buttons"""
        user_id = obj.user.id
        return format_html(
            '<a class="button" href="{}?user_id={}" target="_blank" style="background-color: #28a745; color: white; padding: 5px 10px; text-decoration: none; border-radius: 3px;">🚀 Buy Booster</a>',
            reverse('admin:transactions_userwallet_purchase_booster'),
            user_id
        )
    booster_actions.short_description = 'Booster'
    booster_actions.allow_tags = True
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('purchase-subscription/', self.admin_site.admin_view(self.purchase_subscription_view), name='transactions_userwallet_purchase_subscription'),
            path('purchase-booster/', self.admin_site.admin_view(self.purchase_booster_view), name='transactions_userwallet_purchase_booster'),
            path('process-subscription/', self.admin_site.admin_view(self.process_subscription), name='transactions_userwallet_process_subscription'),
            path('process-booster/', self.admin_site.admin_view(self.process_booster), name='transactions_userwallet_process_booster'),
        ]
        return custom_urls + urls
    
    def purchase_subscription_view(self, request):
        """Admin view for purchasing subscriptions"""
        user_id = request.GET.get('user_id')
        user = None
        
        if user_id:
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                messages.error(request, f'User with ID {user_id} not found.')
        
        # Get all active subscription packages
        packages = SubscriptionPackage.objects.filter(is_active=True)
        
        # Get user's current subscriptions
        user_subscriptions = []
        if user:
            user_subscriptions = Subscription.objects.filter(user=user).order_by('-created_at')[:5]
        
        context = {
            'title': 'Purchase Subscription for User',
            'user': user,
            'user_id': user_id,
            'packages': packages,
            'user_subscriptions': user_subscriptions,
            'opts': self.model._meta,
        }
        
        return render(request, 'admin/transactions/purchase_subscription.html', context)
    
    def purchase_booster_view(self, request):
        """Admin view for purchasing daily boosters"""
        user_id = request.GET.get('user_id')
        user = None
        user_products = []
        
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                # Get user's products
                from products.models import Product
                # Product model uses 'seller' as the owner field, not 'created_by'
                user_products = Product.objects.filter(seller=user)
            except User.DoesNotExist:
                messages.error(request, f'User with ID {user_id} not found.')
        
        # Get all active booster packages
        packages = DailyBoosterPackage.objects.filter(is_active=True)
        
        # Get user's current boosters
        user_boosters = []
        if user:
            user_boosters = DailyBooster.objects.filter(user=user).order_by('-created_at')[:5]
        
        context = {
            'title': 'Purchase Daily Booster for User',
            'user': user,
            'user_id': user_id,
            'packages': packages,
            'user_products': user_products,
            'user_boosters': user_boosters,
            'opts': self.model._meta,
        }
        
        return render(request, 'admin/transactions/purchase_booster.html', context)
    
    def process_subscription(self, request):
        """Process subscription purchase"""
        if request.method == 'POST':
            try:
                user_id = request.POST.get('user_id')
                package_id = request.POST.get('package_id')
                payment_method = request.POST.get('payment_method', 'wallet')
                
                user = User.objects.get(id=user_id)
                package = SubscriptionPackage.objects.get(id=package_id, is_active=True)
                
                # Check business type compatibility
                if hasattr(user, 'business_type') and user.business_type:
                    if user.business_type != package.business_type:
                        messages.error(request, f'Package is for {package.get_business_type_display()} but user is {user.get_business_type_display() if hasattr(user, "get_business_type_display") else user.business_type}')
                        return redirect(f'{reverse("admin:transactions_userwallet_purchase_subscription")}?user_id={user_id}')
                
                if payment_method == 'wallet':
                    wallet, created = UserWallet.objects.get_or_create(
                        user=user,
                        defaults={'available_balance': Decimal('0.00')}
                    )
                    
                    if wallet.has_sufficient_balance(package.price):
                        # Check for existing active subscription
                        existing_subscription = Subscription.objects.filter(
                            user=user,
                            status='ACTIVE',
                            end_date__gt=timezone.now()
                        ).first()
                        
                        if existing_subscription:
                            existing_subscription.status = 'CANCELLED'
                            existing_subscription.save()
                        
                        # Debit wallet
                        success = wallet.debit(
                            amount=package.price,
                            transaction_type='subscription',
                            description=f'Admin subscription purchase - {package.name} for {user.email}'
                        )
                        
                        if success:
                            # Create and activate subscription
                            subscription = Subscription.objects.create(
                                user=user,
                                package=package,
                                amount_paid=package.price,
                                payment_reference=f"ADMIN_WALLET_{uuid.uuid4().hex[:12].upper()}"
                            )
                            subscription.activate_subscription()
                            
                            messages.success(request, f'Subscription "{package.name}" purchased successfully for {user.email} using wallet payment.')
                        else:
                            messages.error(request, 'Wallet debit failed.')
                    else:
                        messages.error(request, f'Insufficient wallet balance. Available: ₦{wallet.available_balance}, Required: ₦{package.price}')
                else:
                    messages.info(request, 'Paystack payment method selected. Please use the API endpoint for Paystack payments.')
                
            except Exception as e:
                messages.error(request, f'Error processing subscription: {str(e)}')
        
        return redirect(f'{reverse("admin:transactions_userwallet_purchase_subscription")}?user_id={user_id}')
    
    def process_booster(self, request):
        """Process booster purchase"""
        if request.method == 'POST':
            try:
                user_id = request.POST.get('user_id')
                product_id = request.POST.get('product_id')
                package_id = request.POST.get('package_id')
                payment_method = request.POST.get('payment_method', 'wallet')
                
                user = User.objects.get(id=user_id)
                from products.models import Product
                product = Product.objects.get(id=product_id)
                package = DailyBoosterPackage.objects.get(id=package_id, is_active=True)
                
                # Validate product belongs to user
                # Product model uses 'seller' as the owner field
                if product.seller != user:
                    messages.error(request, 'Product does not belong to the specified user')
                    return redirect(f'{reverse("admin:transactions_userwallet_purchase_booster")}?user_id={user_id}')
                
                # Check for existing active booster
                existing_booster = DailyBooster.objects.filter(
                    product=product,
                    status='ACTIVE',
                    end_date__gt=timezone.now()
                ).first()
                
                if existing_booster:
                    messages.error(request, f'Product "{product.title}" already has an active booster until {existing_booster.end_date}')
                    return redirect(f'{reverse("admin:transactions_userwallet_purchase_booster")}?user_id={user_id}')
                
                if payment_method == 'wallet':
                    wallet, created = UserWallet.objects.get_or_create(
                        user=user,
                        defaults={'available_balance': Decimal('0.00')}
                    )
                    
                    if wallet.has_sufficient_balance(package.price):
                        # Debit wallet
                        success = wallet.debit(
                            amount=package.price,
                            transaction_type='boost',
                            description=f'Admin daily booster purchase - {package.name} for product "{product.title}" by {user.email}'
                        )
                        
                        if success:
                            # Create and activate booster
                            daily_booster = DailyBooster.objects.create(
                                user=user,
                                product=product,
                                package=package,
                                amount_paid=package.price,
                                payment_reference=f"ADMIN_BOOST_WALLET_{uuid.uuid4().hex[:12].upper()}",
                                payment_method='wallet',
                                status='PENDING'
                            )
                            
                            # Get wallet transaction for reference
                            wallet_transaction = WalletTransaction.objects.filter(
                                wallet=wallet,
                                description__contains=f'Admin daily booster purchase - {package.name}'
                            ).order_by('-created_at').first()
                            
                            daily_booster.wallet_transaction = wallet_transaction
                            daily_booster.activate_booster()
                            
                            messages.success(request, f'Daily booster "{package.name}" purchased successfully for product "{product.title}"')
                        else:
                            messages.error(request, 'Wallet debit failed.')
                    else:
                        messages.error(request, f'Insufficient wallet balance. Available: ₦{wallet.available_balance}, Required: ₦{package.price}')
                else:
                    messages.info(request, 'Paystack payment method selected. Please use the API endpoint for Paystack payments.')
                
            except Exception as e:
                messages.error(request, f'Error processing booster: {str(e)}')
        
        return redirect(f'{reverse("admin:transactions_userwallet_purchase_booster")}?user_id={user_id}')
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user')


@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ['wallet_user', 'transaction_type', 'formatted_amount', 'formatted_balance_after', 'status', 'created_at']
    list_filter = ['transaction_type', 'status', 'created_at']
    search_fields = ['wallet__user__email', 'description', 'paystack_reference']
    readonly_fields = ['wallet', 'balance_after', 'created_at', 'updated_at']
    raw_id_fields = ['wallet']
    
    fieldsets = (
        ('Transaction Details', {
            'fields': ('wallet', 'transaction_type', 'amount', 'balance_after', 'status')
        }),
        ('Description and References', {
            'fields': ('description', 'paystack_reference', 'paystack_transaction_id')
        }),
        ('Metadata', {
            'fields': ('metadata',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def wallet_user(self, obj):
        return obj.wallet.user.email
    wallet_user.short_description = 'User'
    
    def formatted_amount(self, obj):
        return f"₦{abs(obj.amount):,.2f}"
    formatted_amount.short_description = 'Amount'
    
    def formatted_balance_after(self, obj):
        return f"₦{obj.balance_after:,.2f}"
    formatted_balance_after.short_description = 'Balance After'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('wallet__user')


@admin.register(PaystackTransaction)
class PaystackTransactionAdmin(admin.ModelAdmin):
    list_display = ['user', 'reference', 'transaction_type', 'formatted_amount', 'status', 'paystack_status', 'webhook_verified', 'created_at']
    list_filter = ['transaction_type', 'status', 'paystack_status', 'webhook_verified', 'created_at']
    search_fields = ['user__email', 'reference', 'paystack_transaction_id', 'customer_code']
    readonly_fields = [
        'paystack_transaction_id', 'authorization_url', 'access_code', 'customer_code',
        'gateway_response', 'paid_at', 'channel', 'fees', 'webhook_verified', 'created_at', 'updated_at'
    ]
    raw_id_fields = ['user']
    
    fieldsets = (
        ('Transaction Details', {
            'fields': ('user', 'reference', 'transaction_type', 'amount', 'currency', 'status')
        }),
        ('Paystack Information', {
            'fields': ('paystack_transaction_id', 'paystack_status', 'authorization_url', 'access_code', 'customer_code')
        }),
        ('Payment Details', {
            'fields': ('gateway_response', 'paid_at', 'channel', 'fees'),
            'classes': ('collapse',)
        }),
        ('Webhook and Metadata', {
            'fields': ('webhook_verified', 'metadata'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def formatted_amount(self, obj):
        return f"₦{obj.amount:,.2f}"
    formatted_amount.short_description = 'Amount'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user')


@admin.register(DailyBoosterPackage)
class DailyBoosterPackageAdmin(admin.ModelAdmin):
    form = DailyBoosterPackageAdminForm
    list_display = ['name', 'price', 'duration_days', 'feature_count', 'is_active', 'created_at']
    list_filter = ['is_active', 'duration_days', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Package Information', {
            'fields': ('name', 'description', 'price', 'duration_days', 'is_active')
        }),
        ('Paystack Integration', {
            'fields': ('paystack_plan_code',),
            'classes': ('collapse',)
        }),
        ('Boost Features', {
            'fields': ('boost_priority', 'featured_badge', 'top_search_results'),
            'description': 'Core boosting features'
        }),
        ('Visibility Features', {
            'fields': ('homepage_visibility', 'social_media_boost', 'analytics_tracking'),
            'classes': ('collapse',),
            'description': 'Enhanced visibility and tracking features'
        }),
        ('Raw JSON (Advanced)', {
            'fields': ('features',),
            'classes': ('collapse',),
            'description': 'Direct JSON editing - only use if you need custom features not covered above'
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def formatted_price(self, obj):
        return f"₦{obj.price:,.2f}/day"
    formatted_price.short_description = 'Price'
    
    def feature_count(self, obj):
        """Display number of features in the package"""
        return len(obj.features) if obj.features else 0
    feature_count.short_description = 'Features'


@admin.register(DailyBooster)
class DailyBoosterAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'product_title', 'user_name', 'package_name', 
        'status', 'formatted_amount', 'payment_method', 
        'hours_remaining_display', 'created_at'
    ]
    list_filter = [
        'status', 'payment_method', 'package__name', 
        'created_at', 'start_date', 'end_date'
    ]
    search_fields = [
        'user__email', 'user__company_name', 'product__title', 
        'package__name', 'payment_reference'
    ]
    readonly_fields = [
        'created_at', 'updated_at', 'hours_remaining', 'is_active'
    ]
    
    fieldsets = (
        ('Booster Information', {
            'fields': ('user', 'product', 'package', 'status')
        }),
        ('Timing', {
            'fields': ('start_date', 'end_date', 'hours_remaining', 'is_active')
        }),
        ('Payment Details', {
            'fields': ('amount_paid', 'payment_reference', 'payment_method', 'wallet_transaction')
        }),
        ('Paystack Details', {
            'fields': ('paystack_subscription_code', 'paystack_customer_code'),
            'classes': ('collapse',)
        }),
        ('Analytics', {
            'fields': ('boost_priority', 'views_generated', 'clicks_generated'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def product_title(self, obj):
        return obj.product.title if obj.product else 'N/A'
    product_title.short_description = 'Product'
    
    def user_name(self, obj):
        return obj.user.company_name or obj.user.email
    user_name.short_description = 'User'
    
    def package_name(self, obj):
        return obj.package.name
    package_name.short_description = 'Package'
    
    def formatted_amount(self, obj):
        return f"₦{obj.amount_paid:,.2f}"
    formatted_amount.short_description = 'Amount'
    
    def hours_remaining_display(self, obj):
        if obj.status == 'ACTIVE':
            hours = obj.hours_remaining()
            if hours > 0:
                return f"{hours:.1f}h"
            else:
                return "Expired"
        return "N/A"
    hours_remaining_display.short_description = 'Time Left'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'product', 'package', 'wallet_transaction')
