from rest_framework import serializers
from .models import Company, CompanyCertificate, CompanyBlogAward, ProductionSite, StorageSite, Exhibition


class CompanyCertificateSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = CompanyCertificate
        fields = ['id', 'file', 'url', 'title', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class CompanyBlogAwardSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = CompanyBlogAward
        fields = ['id', 'file', 'url', 'title', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class ProductionSiteSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = ProductionSite
        fields = ['id', 'file', 'url', 'name', 'description', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class StorageSiteSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = StorageSite
        fields = ['id', 'file', 'url', 'name', 'description', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class ExhibitionSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = Exhibition
        fields = ['id', 'file', 'url', 'name', 'description', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class CompanySerializer(serializers.ModelSerializer):
    certificates = CompanyCertificateSerializer(many=True, read_only=True)
    blog_awards = CompanyBlogAwardSerializer(many=True, read_only=True)
    production_sites = ProductionSiteSerializer(many=True, read_only=True)
    storage_sites = StorageSiteSerializer(many=True, read_only=True)
    exhibitions = ExhibitionSerializer(many=True, read_only=True)
    company_image_url = serializers.SerializerMethodField(read_only=True)
    company_cover_photo_url = serializers.SerializerMethodField(read_only=True)
    company_logo_url = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Company
        fields = [
            'id', 'user',
            'company_name', 'company_image', 'company_cover_photo', 'company_logo',
            'company_image_url', 'company_cover_photo_url', 'company_logo_url',
            'about_us', 'why_choose_us', 'year_of_establishment', 'number_of_employees',
            'annual_turnover', 'brand_name', 'website', 'company_capacity', 'certificates',
            'blog_awards', 'additional_info', 'questions_and_answers', 'others',
            'address_country', 'address_state', 'address_city', 'street',
            'production_sites', 'storage_sites', 'exhibitions', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']

    def get_company_image_url(self, obj):
        try:
            return obj.company_image.url if obj.company_image else None
        except Exception:
            return None

    def get_company_cover_photo_url(self, obj):
        try:
            return obj.company_cover_photo.url if obj.company_cover_photo else None
        except Exception:
            return None

    def get_company_logo_url(self, obj):
        try:
            return obj.company_logo.url if obj.company_logo else None
        except Exception:
            return None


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



