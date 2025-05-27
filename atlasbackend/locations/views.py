from django.shortcuts import render
from rest_framework import viewsets, generics, status
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from .models import Country, State, LocalGovernment
from .serializers import CountrySerializer, StateSerializer, LocalGovernmentSerializer

# Create your views here.

class CountryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint to view all countries.
    """
    queryset = Country.objects.filter(is_active=True).order_by('name')
    serializer_class = CountrySerializer
    permission_classes = [AllowAny]


class StateByCountryAPIView(generics.ListAPIView):
    """
    API endpoint to view all states for a specific country.
    """
    serializer_class = StateSerializer
    permission_classes = [AllowAny]
    
    def get_queryset(self):
        country_code = self.kwargs.get('country_code')
        if not country_code:
            return State.objects.none()
        return State.objects.filter(country__code=country_code, is_active=True).order_by('name')
    
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        if not queryset.exists():
            return Response(
                {"message": f"No states found for the country code: {self.kwargs.get('country_code')}"},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class LocalGovernmentByStateAPIView(generics.ListAPIView):
    """
    API endpoint to view all local governments for a specific state.
    """
    serializer_class = LocalGovernmentSerializer
    permission_classes = [AllowAny]
    
    def get_queryset(self):
        state_id = self.kwargs.get('state_id')
        if not state_id:
            return LocalGovernment.objects.none()
        return LocalGovernment.objects.filter(state_id=state_id, is_active=True).order_by('name')
    
    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        if not queryset.exists():
            return Response(
                {"message": f"No local governments found for the state ID: {self.kwargs.get('state_id')}"},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
