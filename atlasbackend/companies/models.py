from django.db import models
from django.conf import settings
from cloudinary_storage.storage import RawMediaCloudinaryStorage
from cloudinary.models import CloudinaryField


class Company(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='company')

    company_name = models.CharField(max_length=255)
    company_image = CloudinaryField('company_image', folder='companies/images/', resource_type='image', blank=True, null=True)
    company_cover_photo = CloudinaryField('company_cover_photo', folder='companies/cover_photos/', resource_type='image', blank=True, null=True)
    company_logo = CloudinaryField('company_logo', folder='companies/logos/', resource_type='image', blank=True, null=True)

    about_us = models.TextField(blank=True, null=True)
    why_choose_us = models.TextField(blank=True, null=True)
    year_of_establishment = models.CharField(max_length=10, blank=True, null=True)
    number_of_employees = models.CharField(max_length=50, blank=True, null=True)
    annual_turnover = models.CharField(max_length=50, blank=True, null=True)
    brand_name = models.CharField(max_length=255, blank=True, null=True)
    website = models.URLField(max_length=255, blank=True, null=True)
    company_capacity = models.TextField(blank=True, null=True)
    additional_info = models.TextField(blank=True, null=True)
    questions_and_answers = models.TextField(blank=True, null=True)
    others = models.TextField(blank=True, null=True)

    address_country = models.CharField(max_length=100, blank=True, null=True)
    address_state = models.CharField(max_length=100, blank=True, null=True)
    address_city = models.CharField(max_length=100, blank=True, null=True)
    street = models.CharField(max_length=255, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.company_name or f"Company of {self.user.email}"


class CompanyCertificate(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='certificates')
    file = CloudinaryField('certificate', folder='companies/certificates/', resource_type='raw')
    title = models.CharField(max_length=255, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.title or f"Certificate {self.id}"


class CompanyBlogAward(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='blog_awards')
    file = CloudinaryField('blog_award', folder='companies/blog_awards/', resource_type='raw')
    title = models.CharField(max_length=255, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.title or f"Blog/Award {self.id}"


class ProductionSite(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='production_sites')
    name = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    file = CloudinaryField('production_site_file', folder='companies/production_sites/', resource_type='auto', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.name


class StorageSite(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='storage_sites')
    name = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    file = CloudinaryField('storage_site_file', folder='companies/storage_sites/', resource_type='auto', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.name


class Exhibition(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='exhibitions')
    name = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    file = CloudinaryField('exhibition_file', folder='companies/exhibitions/', resource_type='auto', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self) -> str:
        return self.name or f"Exhibition {self.id}"



