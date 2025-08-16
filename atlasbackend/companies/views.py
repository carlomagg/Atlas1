from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.db import transaction
from django.shortcuts import get_object_or_404
from .models import Company, CompanyCertificate, CompanyBlogAward, ProductionSite, StorageSite, Exhibition
from .serializers import (
    CompanySerializer, CompanyCreateUpdateSerializer,
    CompanyCertificateSerializer, CompanyBlogAwardSerializer,
    ProductionSiteSerializer, StorageSiteSerializer, ExhibitionSerializer
)


class IsOwnerOrAdmin(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        if isinstance(obj, Company):
            return obj.user_id == user.id or getattr(user, 'is_admin', False)
        # For related models, check ownership via company
        company = getattr(obj, 'company', None)
        if company is not None:
            return company.user_id == user.id or getattr(user, 'is_admin', False)
        return False


class CompanyViewSet(viewsets.ModelViewSet):
    queryset = Company.objects.select_related('user').all()
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return CompanyCreateUpdateSerializer
        return CompanySerializer

    def get_queryset(self):
        if self.action == 'list':
            # Only list the current user's company
            return Company.objects.filter(user=self.request.user)
        return super().get_queryset()

    def perform_create(self, serializer):
        serializer.save()

    @action(detail=False, methods=['get'], url_path='me')
    def me(self, request):
        company = Company.objects.filter(user=request.user).first()
        if not company:
            return Response({"detail": "No company profile yet."}, status=status.HTTP_404_NOT_FOUND)
        return Response(CompanySerializer(company, context={'request': request}).data)

    @action(detail=False, methods=['post'], url_path='full-submit')
    def full_submit(self, request):
        """
        Create or update the current user's company and accept uploads for
        certificates, blog awards, production sites, storage sites, and exhibitions
        in a SINGLE multipart/form-data request.

        Accepted file fields (all optional, repeatable). For arrays, both
        keys with and without [] are accepted (e.g. certificates and certificates[]):
        - company_image, company_cover_photo, company_logo (single file each)
        - certificates / certificates[]
        - blog_awards / blog_awards[]
        - production_sites / production_sites[]
        - storage_sites / storage_sites[]
        - exhibitions / exhibitions[]

        Non-file company fields are read from request.data and processed via
        CompanyCreateUpdateSerializer (upsert semantics).
        """
        user = request.user

        with transaction.atomic():
            # Upsert company core fields (including company_* image files if present)
            company_payload = {k: v for k, v in request.data.items()}
            serializer = CompanyCreateUpdateSerializer(data=company_payload, context={'request': request})
            serializer.is_valid(raise_exception=True)
            company = serializer.save()

            # Helper to bulk create from repeated file lists
            def handle_files(base_field_name, model_cls):
                # Accept both base_field_name and base_field_name[]
                files = []
                files.extend(request.FILES.getlist(base_field_name))
                files.extend(request.FILES.getlist(f"{base_field_name}[]"))
                created = []
                for f in files:
                    obj = model_cls.objects.create(company=company, file=f)
                    created.append(obj)
                return created

            created_map = {
                'certificates': handle_files('certificates', CompanyCertificate),
                'blog_awards': handle_files('blog_awards', CompanyBlogAward),
                'production_sites': handle_files('production_sites', ProductionSite),
                'storage_sites': handle_files('storage_sites', StorageSite),
                'exhibitions': handle_files('exhibitions', Exhibition),
            }

            # Prepare minimal response summarizing what changed
            response_data = {
                'company': CompanySerializer(company, context={'request': request}).data,
                'certificates': CompanyCertificateSerializer(created_map['certificates'], many=True, context={'request': request}).data,
                'blog_awards': CompanyBlogAwardSerializer(created_map['blog_awards'], many=True, context={'request': request}).data,
                'production_sites': ProductionSiteSerializer(created_map['production_sites'], many=True, context={'request': request}).data,
                'storage_sites': StorageSiteSerializer(created_map['storage_sites'], many=True, context={'request': request}).data,
                'exhibitions': ExhibitionSerializer(created_map['exhibitions'], many=True, context={'request': request}).data,
            }

        return Response(response_data, status=status.HTTP_200_OK)


class BaseOwnedModelViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]

    def get_queryset(self):
        return self.queryset.filter(company__user=self.request.user)

    def perform_create(self, serializer):
        company = get_object_or_404(Company, user=self.request.user)
        serializer.save(company=company)


class CompanyCertificateViewSet(BaseOwnedModelViewSet):
    queryset = CompanyCertificate.objects.all()
    serializer_class = CompanyCertificateSerializer


class CompanyBlogAwardViewSet(BaseOwnedModelViewSet):
    queryset = CompanyBlogAward.objects.all()
    serializer_class = CompanyBlogAwardSerializer


class ProductionSiteViewSet(BaseOwnedModelViewSet):
    queryset = ProductionSite.objects.all()
    serializer_class = ProductionSiteSerializer


class StorageSiteViewSet(BaseOwnedModelViewSet):
    queryset = StorageSite.objects.all()
    serializer_class = StorageSiteSerializer


class ExhibitionViewSet(BaseOwnedModelViewSet):
    queryset = Exhibition.objects.all()
    serializer_class = ExhibitionSerializer



