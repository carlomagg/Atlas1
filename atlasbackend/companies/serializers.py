from rest_framework import serializers
from .models import Company, CompanyCertificate, CompanyBlogAward, ProductionSite, StorageSite, Exhibition


class CompanyCertificateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyCertificate
        fields = ['id', 'title', 'file', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']


class CompanyBlogAwardSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyBlogAward
        fields = ['id', 'title', 'file', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']


class ProductionSiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductionSite
        fields = ['id', 'name', 'description', 'file']
        read_only_fields = ['id']


class StorageSiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = StorageSite
        fields = ['id', 'name', 'description', 'file']
        read_only_fields = ['id']


class ExhibitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exhibition
        fields = ['id', 'name', 'description', 'file']
        read_only_fields = ['id']


class CompanySerializer(serializers.ModelSerializer):
    certificates = CompanyCertificateSerializer(many=True, read_only=True)
    blog_awards = CompanyBlogAwardSerializer(many=True, read_only=True)
    production_sites = ProductionSiteSerializer(many=True, read_only=True)
    storage_sites = StorageSiteSerializer(many=True, read_only=True)
    exhibitions = ExhibitionSerializer(many=True, read_only=True)

    class Meta:
        model = Company
        fields = [
            'id', 'user',
            'company_name', 'company_image', 'company_cover_photo', 'company_logo',
            'about_us', 'why_choose_us', 'year_of_establishment', 'number_of_employees',
            'annual_turnover', 'brand_name', 'website', 'company_capacity', 'certificates',
            'blog_awards', 'additional_info', 'questions_and_answers', 'others',
            'address_country', 'address_state', 'address_city', 'street',
            'production_sites', 'storage_sites', 'exhibitions', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']


class CompanyCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = [
            'company_name', 'company_image', 'company_cover_photo', 'company_logo',
            'about_us', 'why_choose_us', 'year_of_establishment', 'number_of_employees',
            'annual_turnover', 'brand_name', 'website', 'company_capacity',
            'additional_info', 'questions_and_answers', 'others',
            'address_country', 'address_state', 'address_city', 'street'
        ]

    def create(self, validated_data):
        user = self.context['request'].user
        company, _ = Company.objects.update_or_create(user=user, defaults=validated_data)
        return company

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance



