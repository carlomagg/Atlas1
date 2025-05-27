from django.contrib import admin
from .models import Country, State, LocalGovernment


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'phone_code', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'code')
    ordering = ('name',)


@admin.register(State)
class StateAdmin(admin.ModelAdmin):
    list_display = ('name', 'get_country_name', 'code', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'country__name')
    ordering = ('country', 'name')
    
    def get_country_name(self, obj):
        return obj.country.name
    get_country_name.short_description = 'Country'
    get_country_name.admin_order_field = 'country__name'


@admin.register(LocalGovernment)
class LocalGovernmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'get_state_name', 'get_country_name', 'code', 'is_active')
    list_filter = ('is_active', 'state__country')
    search_fields = ('name', 'state__name', 'state__country__name')
    ordering = ('state', 'name')
    
    def get_state_name(self, obj):
        return obj.state.name
    get_state_name.short_description = 'State'
    get_state_name.admin_order_field = 'state__name'
    
    def get_country_name(self, obj):
        return obj.state.country.name
    get_country_name.short_description = 'Country'
    get_country_name.admin_order_field = 'state__country__name'
