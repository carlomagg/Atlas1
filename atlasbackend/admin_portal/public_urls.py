from django.urls import path
from .views import (
    QuickGuidePublicListView,
    QuickGuidePublicDetailView,
    QuickGuideTypesView,
    quick_guides_public_list
)

urlpatterns = [
    # Public Quick Guide endpoints (no authentication required)
    path('public/', QuickGuidePublicListView.as_view(), name='quick-guides-public-list'),
    path('public/<int:pk>/', QuickGuidePublicDetailView.as_view(), name='quick-guides-public-detail'),
    path('types/', QuickGuideTypesView.as_view(), name='quick-guides-types'),
    
    # Alternative function-based endpoint for testing
    path('public-alt/', quick_guides_public_list, name='quick-guides-public-alt'),
]
