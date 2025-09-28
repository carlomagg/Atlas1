from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
from .models import ITService, MediaService, ServiceBooking


@admin.register(ITService)
class ITServiceAdmin(admin.ModelAdmin):
    list_display = ['title', 'price_display', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['title', 'description']
    list_editable = ['is_active']
    ordering = ['-created_at']
    
    fieldsets = (
        ('Service Information', {
            'fields': ('title', 'description', 'image')
        }),
        ('Pricing', {
            'fields': ('price',),
            'description': 'Leave price empty if users should contact admin instead of paying directly.'
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
    )
    
    def price_display(self, obj):
        if obj.price:
            price = float(obj.price)
            return f"N{price:,.2f}"
        return "Contact Admin"
    price_display.short_description = "Price"


@admin.register(MediaService)
class MediaServiceAdmin(admin.ModelAdmin):
    list_display = ['title', 'price_display', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['title', 'description']
    list_editable = ['is_active']
    ordering = ['-created_at']
    
    fieldsets = (
        ('Service Information', {
            'fields': ('title', 'description', 'image')
        }),
        ('Pricing', {
            'fields': ('price',),
            'description': 'Leave price empty if users should contact admin instead of paying directly.'
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
    )
    
    def price_display(self, obj):
        if obj.price:
            price = float(obj.price)
            return f"N{price:,.2f}"
        return "Contact Admin"
    price_display.short_description = "Price"


@admin.register(ServiceBooking)
class ServiceBookingAdmin(admin.ModelAdmin):
    list_display = ['service_title', 'full_name', 'contact_display', 'service_type', 'payment_status_display', 'status', 'created_at']
    list_filter = ['service_type', 'status', 'is_paid', 'created_at']
    search_fields = ['service_title', 'full_name', 'email', 'atlas_id', 'message', 'payment_reference']
    list_editable = ['status']
    ordering = ['-created_at']
    readonly_fields = ['service_type', 'service_id', 'service_title', 'service_price', 'is_paid', 'payment_reference', 'paid_at', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Service Information', {
            'fields': ('service_type', 'service_id', 'service_title')
        }),
        ('Customer Information', {
            'fields': ('user', 'full_name', 'email', 'atlas_id')
        }),
        ('Booking Details', {
            'fields': ('message', 'status')
        }),
        ('Payment Information', {
            'fields': ('service_price', 'is_paid', 'payment_reference', 'paid_at'),
            'classes': ('collapse',)
        }),
        ('Admin Response', {
            'fields': ('admin_response', 'admin_responder', 'responded_at'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def contact_display(self, obj):
        if obj.email:
            return format_html('<a href="mailto:{}">{}</a>', obj.email, obj.email)
        elif obj.atlas_id:
            return f"Atlas ID: {obj.atlas_id}"
        return "No contact info"
    contact_display.short_description = "Contact"
    
    def payment_status_display(self, obj):
        if obj.is_paid:
            price = float(obj.service_price) if obj.service_price else 0
            price_str = f"N{price:,.2f}"
            return format_html('<span style="color: green;">[PAID] ({})</span>', price_str)
        elif obj.service_price:
            price = float(obj.service_price)
            price_str = f"N{price:,.2f}"
            return format_html('<span style="color: orange;">[UNPAID] ({})</span>', price_str)
        else:
            return format_html('<span style="color: blue;">[CONTACT ONLY]</span>')
    payment_status_display.short_description = "Payment Status"
    
    def save_model(self, request, obj, form, change):
        # If admin is responding and no responder is set, set current user
        if obj.admin_response and not obj.admin_responder:
            obj.admin_responder = request.user
            obj.responded_at = timezone.now()
        super().save_model(request, obj, form, change)
    
    actions = ['mark_as_in_progress', 'mark_as_completed']
    
    def mark_as_in_progress(self, request, queryset):
        queryset.update(status='in_progress')
        self.message_user(request, f"{queryset.count()} bookings marked as in progress.")
    mark_as_in_progress.short_description = "Mark selected bookings as in progress"
    
    def mark_as_completed(self, request, queryset):
        queryset.update(status='completed')
        self.message_user(request, f"{queryset.count()} bookings marked as completed.")
    mark_as_completed.short_description = "Mark selected bookings as completed"
