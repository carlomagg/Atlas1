from django.contrib import admin
from .models import Company, CompanyCertificate, CompanyBlogAward, ProductionSite, StorageSite, Exhibition


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'company_name', 'created_at')
    search_fields = ('company_name', 'user__email')


admin.site.register(CompanyCertificate)
admin.site.register(CompanyBlogAward)
admin.site.register(ProductionSite)
admin.site.register(StorageSite)
admin.site.register(Exhibition)



