from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import ITService, MediaService, ServiceBooking

User = get_user_model()


class ITServiceSerializer(serializers.ModelSerializer):
    """Serializer for IT Services"""
    has_price = serializers.ReadOnlyField()
    image = serializers.SerializerMethodField()
    
    class Meta:
        model = ITService
        fields = ['id', 'title', 'description', 'image', 'price', 'has_price', 'created_at']
        read_only_fields = ['id', 'created_at']
    
    def get_image(self, obj):
        """Return full Cloudinary URL for image"""
        if obj.image:
            return obj.image.url
        return None


class MediaServiceSerializer(serializers.ModelSerializer):
    """Serializer for Media Services"""
    has_price = serializers.ReadOnlyField()
    image = serializers.SerializerMethodField()
    
    class Meta:
        model = MediaService
        fields = ['id', 'title', 'description', 'image', 'price', 'has_price', 'created_at']
        read_only_fields = ['id', 'created_at']
    
    def get_image(self, obj):
        """Return full Cloudinary URL for image"""
        if obj.image:
            return obj.image.url
        return None


class ServiceBookingCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating service bookings"""
    
    class Meta:
        model = ServiceBooking
        fields = [
            'service_type', 'service_id', 'full_name', 
            'email', 'atlas_id', 'message'
        ]
    
    def validate(self, data):
        """Validate that either email or atlas_id is provided"""
        if not data.get('email') and not data.get('atlas_id'):
            raise serializers.ValidationError(
                "Either email or Atlas ID must be provided."
            )
        
        # Validate that the service exists
        service_type = data.get('service_type')
        service_id = data.get('service_id')
        
        if service_type == 'it':
            if not ITService.objects.filter(id=service_id, is_active=True).exists():
                raise serializers.ValidationError("IT Service not found or inactive.")
        elif service_type == 'media':
            if not MediaService.objects.filter(id=service_id, is_active=True).exists():
                raise serializers.ValidationError("Media Service not found or inactive.")
        else:
            raise serializers.ValidationError("Invalid service type.")
        
        return data
    
    def create(self, validated_data):
        """Create booking and set service title and price"""
        service_type = validated_data['service_type']
        service_id = validated_data['service_id']
        
        # Get service title and price
        if service_type == 'it':
            service = ITService.objects.get(id=service_id)
        else:
            service = MediaService.objects.get(id=service_id)
        
        validated_data['service_title'] = service.title
        validated_data['service_price'] = service.price  # Store price at time of booking
        
        # Set user if authenticated
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            validated_data['user'] = request.user
            # If user is authenticated but no email provided, use user's email
            if not validated_data.get('email') and request.user.email:
                validated_data['email'] = request.user.email
            # If no full_name provided, try to get from user
            if not validated_data.get('full_name') or validated_data.get('full_name') == request.user.email:
                full_name = request.user.get_full_name() or request.user.company_name or request.user.email
                validated_data['full_name'] = full_name
        
        return super().create(validated_data)


class ServiceBookingSerializer(serializers.ModelSerializer):
    """Serializer for viewing service bookings"""
    contact_info = serializers.ReadOnlyField()
    service_object = serializers.SerializerMethodField()
    
    class Meta:
        model = ServiceBooking
        fields = [
            'id', 'service_type', 'service_id', 'service_title',
            'full_name', 'contact_info', 'message', 'status',
            'service_price', 'is_paid', 'paid_at',
            'admin_response', 'responded_at', 'created_at', 'service_object'
        ]
        read_only_fields = [
            'id', 'service_title', 'contact_info', 'service_price', 
            'is_paid', 'paid_at', 'admin_response', 'responded_at', 'created_at'
        ]
    
    def get_service_object(self, obj):
        """Get the service object details"""
        service = obj.get_service_object()
        if service:
            if obj.service_type == 'it':
                return ITServiceSerializer(service).data
            else:
                return MediaServiceSerializer(service).data
        return None


class ServicePaymentSerializer(serializers.Serializer):
    """Serializer for service payment via wallet"""
    service_type = serializers.ChoiceField(choices=ServiceBooking.SERVICE_TYPES)
    service_id = serializers.IntegerField()
    
    def validate(self, data):
        """Validate that the service exists and has a price"""
        service_type = data.get('service_type')
        service_id = data.get('service_id')
        
        if service_type == 'it':
            try:
                service = ITService.objects.get(id=service_id, is_active=True)
            except ITService.DoesNotExist:
                raise serializers.ValidationError("IT Service not found or inactive.")
        elif service_type == 'media':
            try:
                service = MediaService.objects.get(id=service_id, is_active=True)
            except MediaService.DoesNotExist:
                raise serializers.ValidationError("Media Service not found or inactive.")
        else:
            raise serializers.ValidationError("Invalid service type.")
        
        if not service.has_price:
            raise serializers.ValidationError("This service requires contacting admin. No payment needed.")
        
        data['service'] = service
        return data


class AdminServiceBookingSerializer(serializers.ModelSerializer):
    """Serializer for admin to respond to bookings"""
    contact_info = serializers.ReadOnlyField()
    
    class Meta:
        model = ServiceBooking
        fields = [
            'id', 'service_type', 'service_id', 'service_title',
            'full_name', 'email', 'atlas_id', 'contact_info', 'message', 
            'status', 'service_price', 'is_paid', 'payment_reference', 'paid_at',
            'admin_response', 'admin_responder', 'responded_at', 
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'service_type', 'service_id', 'service_title',
            'full_name', 'email', 'atlas_id', 'contact_info', 'message',
            'service_price', 'is_paid', 'payment_reference', 'paid_at',
            'admin_responder', 'responded_at', 'created_at', 'updated_at'
        ]
