from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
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



