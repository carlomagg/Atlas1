from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django import forms
from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.urls import path
from .models import (
    Invoice, InvoiceItem, InvoiceDocument, Statement,
    SubscriptionPackage, Subscription
)
from .forms import SubscriptionPackageAdminForm, FeatureFormSet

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
    list_display = ['reference_number', 'company', 'created_by', 'recipient', 'start_date', 'end_date', 'total_amount', 'transaction_count']
    list_filter = ['start_date', 'end_date', 'company']
    search_fields = ['reference_number', 'company__company_name', 'created_by__email', 'recipient__email']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('company', 'reference_number')
        }),
        ('Period Information', {
            'fields': ('start_date', 'end_date')
        }),
        ('User Information', {
            'fields': ('created_by', 'recipient')
        }),
        ('Summary Information', {
            'fields': ('total_amount', 'transaction_count')
        }),
        ('Documents', {
            'fields': ('statement_file',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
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
    list_display = ['name', 'price', 'duration_days', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name', 'description']
    fieldsets = (
        (None, {
            'fields': ('name', 'description', 'price', 'duration_days', 'is_active')
        }),
        ('Features', {
            'fields': ('features',),
            'classes': ('collapse',),
            'description': 'Add features in JSON format. Example: {"feature_key": {"name": "Feature Name", "value": "Feature Value"}}'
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
                                'name': feature_form.cleaned_data.get('name', ''),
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
                                'name': feature_form.cleaned_data.get('name', ''),
                                'value': feature_form.cleaned_data.get('value', '')
                            }
                obj.features = features
                obj.save()
                return HttpResponseRedirect('../../')
        else:
            form = self.get_form(request)(instance=obj)
            initial_features = [
                {'key': key, 'name': data['name'], 'value': data['value']}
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

    def feature_count(self, obj):
        """Display number of features in the package"""
        return len(obj.features)
    feature_count.short_description = 'Number of Features'

    class Media:
        css = {
            'all': ('admin/css/subscription_package.css',)
        }
        js = ('admin/js/subscription_package.js',)

@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ['user', 'package', 'status', 'start_date', 'end_date', 'amount_paid']
    list_filter = ['status', 'package']
    search_fields = ['user__email', 'payment_reference']
    readonly_fields = ['start_date', 'end_date']
    raw_id_fields = ['user']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'package')
