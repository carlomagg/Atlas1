from rest_framework import serializers
from .models import Country, State, LocalGovernment


class CountrySerializer(serializers.ModelSerializer):
    """Serializer for Country model, providing basic country information."""
    class Meta:
        model = Country
        fields = ['code', 'name', 'phone_code', 'flag']


class StateSerializer(serializers.ModelSerializer):
    """Serializer for State model, including country information."""
    country_name = serializers.StringRelatedField(source='country.name', read_only=True)
    
    class Meta:
        model = State
        fields = ['id', 'name', 'code', 'country', 'country_name']


class LocalGovernmentSerializer(serializers.ModelSerializer):
    """Serializer for LocalGovernment model, including state information."""
    state_name = serializers.StringRelatedField(source='state.name', read_only=True)
    
    class Meta:
        model = LocalGovernment
        fields = ['id', 'name', 'code', 'state', 'state_name'] 