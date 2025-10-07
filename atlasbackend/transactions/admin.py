from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django import forms
from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.urls import path
from .models import (
    Invoice, InvoiceItem, InvoiceDocument, Statement,
    SubscriptionPackage, Subscription, UserWallet, 
    WalletTransaction, PaystackTransaction, DailyBoosterPackage, DailyBooster
)
from .forms import SubscriptionPackageAdminForm, DailyBoosterPackageAdminForm, FeatureFormSet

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
    list_display = ['user', 'formatted_balance', 'total_deposits', 'total_withdrawals', 'created_at']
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
