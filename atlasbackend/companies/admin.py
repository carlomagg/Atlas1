from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import Company, CompanyCertificate, CompanyBlogAward, ProductionSite, StorageSite, Exhibition, AboutUsMedia, CompanyAddress, CompanySubsidiary


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'company_name', 'address_count', 'head_office_display', 'created_at')
    search_fields = ('company_name', 'user__email', 'user__company_name')
    list_filter = ('created_at', 'updated_at')
    readonly_fields = ('created_at', 'updated_at', 'address_summary')
    inlines = []  # will be populated after inline class definition
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('user', 'company_name', 'company_image', 'company_cover_photo', 'company_logo')
        }),
        ('Company Details', {
            'fields': ('about_us', 'why_choose_us', 'year_of_establishment', 'number_of_employees', 
                      'annual_turnover', 'brand_name', 'website', 'company_capacity')
        }),
        ('Legacy Address (Deprecated)', {
            'fields': ('address_country', 'address_state', 'address_city', 'street'),
            'classes': ('collapse',),
            'description': 'Use the Addresses section below for managing multiple addresses'
        }),
        ('Additional Information', {
            'fields': ('additional_info', 'questions_and_answers', 'others'),
            'classes': ('collapse',)
        }),
        ('Address Summary', {
            'fields': ('address_summary',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

    def address_count(self, obj):
        count = obj.addresses.count()
        if count > 0:
            url = reverse('admin:companies_companyaddress_changelist') + f'?company__id__exact={obj.id}'
            return format_html('<a href="{}">{} addresses</a>', url, count)
        return '0 addresses'
    address_count.short_description = 'Addresses'

    def head_office_display(self, obj):
        head_office = obj.addresses.filter(is_head_office=True).first()
        if head_office:
            return format_html(
                '<span style="color: green;">✓</span> {}, {}', 
                head_office.city or 'N/A', 
                head_office.country or 'N/A'
            )
        return format_html('<span style="color: red;">✗</span> No head office set')
    head_office_display.short_description = 'Head Office'

    def address_summary(self, obj):
        addresses = obj.addresses.all().order_by('-is_head_office', 'country', 'city')
        if not addresses:
            return format_html('<em>No addresses added yet. Use the "Addresses" section below to add addresses.</em>')
        
        html_parts = []
        for addr in addresses:
            office_type = "🏢 HEAD OFFICE" if addr.is_head_office else "🏪 Branch"
            location = f"{addr.street_address or ''}, {addr.city or ''}, {addr.state_region or ''}, {addr.country or ''}".strip(', ')
            contact = []
            if addr.phone_number:
                contact.append(f"📞 {addr.phone_number}")
            if addr.email:
                contact.append(f"✉️ {addr.email}")
            
            contact_str = " | ".join(contact)
            html_parts.append(
                f'<div style="margin-bottom: 10px; padding: 8px; border-left: 3px solid {"#28a745" if addr.is_head_office else "#6c757d"}; background-color: {"#f8fff8" if addr.is_head_office else "#f8f9fa"};">'
                f'<strong>{office_type}</strong><br>'
                f'📍 {location}<br>'
                f'{contact_str}'
                f'</div>'
            )
        
        return format_html(''.join(html_parts))
    address_summary.short_description = 'Address Overview'


class CompanyAddressInline(admin.TabularInline):
    model = CompanyAddress
    extra = 1  # Show 1 empty form by default for adding new addresses
    min_num = 0
    max_num = 10  # Reasonable limit
    fields = (
        'country', 'state_region', 'city', 'street_address', 'postal_code',
        'phone_number', 'email', 'is_head_office', 'latitude', 'longitude'
    )
    readonly_fields = ()
    
    class Media:
        css = {
            'all': ('admin/css/custom_address_inline.css',)
        }
        js = ('admin/js/address_management.js',)


@admin.register(CompanyAddress)
class CompanyAddressAdmin(admin.ModelAdmin):
    list_display = ('id', 'company_link', 'address_display', 'office_type', 'contact_info', 'created_at')
    list_filter = ('country', 'state_region', 'is_head_office', 'created_at')
    search_fields = ('company__company_name', 'company__user__email', 'street_address', 'city', 'state_region', 'country', 'phone_number', 'email')
    ordering = ('company', '-is_head_office', 'country', 'state_region', 'city')
    list_per_page = 25
    
    fieldsets = (
        ('Company', {
            'fields': ('company',)
        }),
        ('Location Details', {
            'fields': ('country', 'state_region', 'city', 'street_address', 'postal_code')
        }),
        ('Contact Information', {
            'fields': ('phone_number', 'email')
        }),
        ('Geographic Coordinates', {
            'fields': ('latitude', 'longitude'),
            'classes': ('collapse',)
        }),
        ('Office Type', {
            'fields': ('is_head_office',),
            'description': 'Only one head office is allowed per company. Setting this will automatically unset other head offices.'
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    readonly_fields = ('created_at', 'updated_at')

    def company_link(self, obj):
        url = reverse('admin:companies_company_change', args=[obj.company.id])
        return format_html('<a href="{}">{}</a>', url, obj.company.company_name)
    company_link.short_description = 'Company'

    def address_display(self, obj):
        parts = [obj.street_address, obj.city, obj.state_region, obj.country]
        address = ', '.join(filter(None, parts))
        return address or 'Incomplete address'
    address_display.short_description = 'Address'

    def office_type(self, obj):
        if obj.is_head_office:
            return format_html('<span style="color: green; font-weight: bold;">🏢 HEAD OFFICE</span>')
        return format_html('<span style="color: #6c757d;">🏪 Branch</span>')
    office_type.short_description = 'Type'

    def contact_info(self, obj):
        contact_parts = []
        if obj.phone_number:
            contact_parts.append(f"📞 {obj.phone_number}")
        if obj.email:
            contact_parts.append(f"✉️ {obj.email}")
        return ' | '.join(contact_parts) if contact_parts else 'No contact info'
    contact_info.short_description = 'Contact'

# Define CompanySubsidiaryInline first
class CompanySubsidiaryInline(admin.TabularInline):
    """Inline for managing subsidiaries within company admin"""
    model = CompanySubsidiary
    extra = 0
    min_num = 0
    max_num = 5  # Reasonable limit for inline display
    fields = ('name', 'tagline', 'logo_thumb', 'is_active', 'is_featured', 'product_count', 'view_count')
    readonly_fields = ('product_count', 'view_count', 'logo_thumb')
    show_change_link = True  # Allow clicking to go to full subsidiary admin
    
    def logo_thumb(self, obj):
        """Thumbnail logo for inline view"""
        if obj.logo:
            return format_html('<img src="{}" style="width: 30px; height: 30px; object-fit: cover; border-radius: 3px;" />', obj.logo.url)
        return format_html('<span style="color: #999; font-size: 11px;">No logo</span>')
    logo_thumb.short_description = 'Logo'

# Attach inline after both classes are defined
CompanyAdmin.inlines = [CompanyAddressInline, CompanySubsidiaryInline]

# Custom admin actions
def set_as_head_office(modeladmin, request, queryset):
    """Set selected address as head office (only works for single selection)"""
    if queryset.count() != 1:
        modeladmin.message_user(request, "Please select exactly one address to set as head office.", level='ERROR')
        return
    
    address = queryset.first()
    # Unset other head offices for this company
    CompanyAddress.objects.filter(company=address.company, is_head_office=True).update(is_head_office=False)
    # Set this as head office
    address.is_head_office = True
    address.save()
    
    modeladmin.message_user(request, f"Successfully set {address} as head office for {address.company.company_name}")

set_as_head_office.short_description = "Set selected address as head office"

def duplicate_address(modeladmin, request, queryset):
    """Duplicate selected addresses"""
    duplicated_count = 0
    for address in queryset:
        # Create a copy
        new_address = CompanyAddress.objects.create(
            company=address.company,
            country=address.country,
            state_region=address.state_region,
            city=address.city,
            street_address=f"{address.street_address} (Copy)" if address.street_address else None,
            postal_code=address.postal_code,
            phone_number=address.phone_number,
            email=address.email,
            latitude=address.latitude,
            longitude=address.longitude,
            is_head_office=False  # Never duplicate as head office
        )
        duplicated_count += 1
    
    modeladmin.message_user(request, f"Successfully duplicated {duplicated_count} address(es)")

duplicate_address.short_description = "Duplicate selected addresses"

# Add actions to CompanyAddressAdmin
CompanyAddressAdmin.actions = [set_as_head_office, duplicate_address]


@admin.register(AboutUsMedia)
class AboutUsMediaAdmin(admin.ModelAdmin):
    list_display = ('id', 'company', 'file_type', 'title', 'order', 'uploaded_at')
    list_filter = ('file_type', 'uploaded_at')
    search_fields = ('title', 'description', 'company__company_name')
    ordering = ('company', 'order', 'uploaded_at')


admin.site.register(CompanyCertificate)
admin.site.register(CompanyBlogAward)
admin.site.register(ProductionSite)
admin.site.register(StorageSite)
admin.site.register(Exhibition)


@admin.register(CompanySubsidiary)
class CompanySubsidiaryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name_link', 'parent_company_link', 'logo_preview', 'is_active', 'is_featured', 'product_count', 'view_count', 'created_at')
    list_display_links = ('id', 'name_link')
    list_filter = ('is_active', 'is_featured', 'created_at', 'updated_at', 'parent_company')
    search_fields = ('name', 'description', 'tagline', 'parent_company__company_name', 'parent_company__user__email')
    ordering = ('parent_company', '-is_featured', '-created_at')
    readonly_fields = ('slug', 'product_count', 'view_count', 'created_at', 'updated_at', 'logo_preview_large', 'cover_preview', 'brand_image_preview')
    list_per_page = 25
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('parent_company', 'name', 'slug', 'description', 'tagline')
        }),
        ('Brand Visuals', {
            'fields': ('logo', 'logo_preview_large', 'cover_image', 'cover_preview', 'brand_image', 'brand_image_preview'),
            'description': 'Upload brand images. Recommended sizes: Logo (200x200px), Cover (1200x400px), Brand Image (800x600px)'
        }),
        ('Contact Details', {
            'fields': ('website', 'email', 'phone'),
            'classes': ('collapse',)
        }),
        ('Brand Story', {
            'fields': ('brand_story', 'target_market', 'brand_values'),
            'classes': ('collapse',)
        }),
        ('Address Information', {
            'fields': ('address_country', 'address_state', 'address_city', 'street_address', 'postal_code'),
            'classes': ('collapse',)
        }),
        ('Status & Settings', {
            'fields': ('is_active', 'is_featured')
        }),
        ('Analytics', {
            'fields': ('product_count', 'view_count'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def name_link(self, obj):
        """Clickable subsidiary name that links to edit page"""
        url = reverse('admin:companies_companysubsidiary_change', args=[obj.id])
        return format_html('<a href="{}" style="font-weight: bold; color: #0066cc;">{}</a>', url, obj.name)
    name_link.short_description = 'Subsidiary Name'
    
    def parent_company_link(self, obj):
        """Link to parent company admin page"""
        url = reverse('admin:companies_company_change', args=[obj.parent_company.id])
        return format_html('<a href="{}">{}</a>', url, obj.parent_company.company_name)
    parent_company_link.short_description = 'Parent Company'
    
    def logo_preview(self, obj):
        """Small logo preview for list view"""
        if obj.logo:
            return format_html('<img src="{}" style="width: 40px; height: 40px; object-fit: cover; border-radius: 4px;" />', obj.logo.url)
        return format_html('<span style="color: #999;">No logo</span>')
    logo_preview.short_description = 'Logo'
    
    def logo_preview_large(self, obj):
        """Large logo preview for detail view"""
        if obj.logo:
            return format_html(
                '<div style="margin: 10px 0;">'
                '<img src="{}" style="max-width: 200px; max-height: 200px; object-fit: contain; border: 1px solid #ddd; border-radius: 4px;" />'
                '<br><small style="color: #666;">Current Logo</small>'
                '</div>', 
                obj.logo.url
            )
        return format_html('<span style="color: #999;">No logo uploaded</span>')
    logo_preview_large.short_description = 'Current Logo'
    
    def cover_preview(self, obj):
        """Cover image preview for detail view"""
        if obj.cover_image:
            return format_html(
                '<div style="margin: 10px 0;">'
                '<img src="{}" style="max-width: 400px; max-height: 150px; object-fit: cover; border: 1px solid #ddd; border-radius: 4px;" />'
                '<br><small style="color: #666;">Current Cover Image</small>'
                '</div>', 
                obj.cover_image.url
            )
        return format_html('<span style="color: #999;">No cover image uploaded</span>')
    cover_preview.short_description = 'Current Cover'
    
    def brand_image_preview(self, obj):
        """Brand image preview for detail view"""
        if obj.brand_image:
            return format_html(
                '<div style="margin: 10px 0;">'
                '<img src="{}" style="max-width: 300px; max-height: 200px; object-fit: cover; border: 1px solid #ddd; border-radius: 4px;" />'
                '<br><small style="color: #666;">Current Brand Image</small>'
                '</div>', 
                obj.brand_image.url
            )
        return format_html('<span style="color: #999;">No brand image uploaded</span>')
    brand_image_preview.short_description = 'Current Brand Image'
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        return super().get_queryset(request).select_related('parent_company', 'parent_company__user')
    
    actions = ['make_active', 'make_inactive', 'make_featured', 'remove_featured', 'update_product_counts', 'duplicate_subsidiary']
    
    def make_active(self, request, queryset):
        """Mark selected subsidiaries as active"""
        updated = queryset.update(is_active=True)
        self.message_user(request, f"Successfully activated {updated} subsidiary(ies)")
    make_active.short_description = "Mark selected subsidiaries as active"
    
    def make_inactive(self, request, queryset):
        """Mark selected subsidiaries as inactive"""
        updated = queryset.update(is_active=False)
        self.message_user(request, f"Successfully deactivated {updated} subsidiary(ies)")
    make_inactive.short_description = "Mark selected subsidiaries as inactive"
    
    def make_featured(self, request, queryset):
        """Mark selected subsidiaries as featured"""
        updated = queryset.update(is_featured=True)
        self.message_user(request, f"Successfully featured {updated} subsidiary(ies)")
    make_featured.short_description = "Mark selected subsidiaries as featured"
    
    def remove_featured(self, request, queryset):
        """Remove featured status from selected subsidiaries"""
        updated = queryset.update(is_featured=False)
        self.message_user(request, f"Successfully removed featured status from {updated} subsidiary(ies)")
    remove_featured.short_description = "Remove featured status from selected subsidiaries"
    
    def update_product_counts(self, request, queryset):
        """Update product counts for selected subsidiaries"""
        updated_count = 0
        for subsidiary in queryset:
            subsidiary.update_product_count()
            updated_count += 1
        self.message_user(request, f"Successfully updated product counts for {updated_count} subsidiary(ies)")
    update_product_counts.short_description = "Update product counts for selected subsidiaries"
    
    def duplicate_subsidiary(self, request, queryset):
        """Duplicate selected subsidiaries"""
        duplicated_count = 0
        for subsidiary in queryset:
            # Create a copy with modified name
            new_subsidiary = CompanySubsidiary.objects.create(
                parent_company=subsidiary.parent_company,
                name=f"{subsidiary.name} (Copy)",
                description=subsidiary.description,
                tagline=subsidiary.tagline,
                website=subsidiary.website,
                email=subsidiary.email,
                phone=subsidiary.phone,
                brand_story=subsidiary.brand_story,
                target_market=subsidiary.target_market,
                brand_values=subsidiary.brand_values,
                address_country=subsidiary.address_country,
                address_state=subsidiary.address_state,
                address_city=subsidiary.address_city,
                street_address=subsidiary.street_address,
                postal_code=subsidiary.postal_code,
                is_active=False,  # Start as inactive
                is_featured=False  # Not featured by default
            )
            duplicated_count += 1
        
        self.message_user(request, f"Successfully duplicated {duplicated_count} subsidiary(ies)")
    duplicate_subsidiary.short_description = "Duplicate selected subsidiaries"
    
    def has_add_permission(self, request):
        """Allow admins to add subsidiaries"""
        return request.user.is_superuser or request.user.is_staff
    
    def has_change_permission(self, request, obj=None):
        """Allow admins to change subsidiaries"""
        return request.user.is_superuser or request.user.is_staff
    
    def has_delete_permission(self, request, obj=None):
        """Allow admins to delete subsidiaries"""
        return request.user.is_superuser or request.user.is_staff



