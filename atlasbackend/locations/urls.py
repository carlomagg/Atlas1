from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CountryViewSet, StateByCountryAPIView, LocalGovernmentByStateAPIView

# Create a router for viewsets
router = DefaultRouter()
router.register(r'countries', CountryViewSet)

urlpatterns = [
    # Include router URLs
    path('', include(router.urls)),
    
    # State and local government endpoints
    path('states/by-country/<str:country_code>/', StateByCountryAPIView.as_view(), name='states-by-country'),
    path('local-governments/by-state/<int:state_id>/', LocalGovernmentByStateAPIView.as_view(), name='local-governments-by-state'),
] 