from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from phonenumber_field.serializerfields import PhoneNumberField
from django_countries.serializers import CountryFieldMixin
from .models import PreRegistration
from .utils import generate_unique_atlas_id
import phonenumbers

User = get_user_model()

class InitialRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = PreRegistration
        fields = ('email',)

class OTPVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=4)

class CompleteRegistrationSerializer(CountryFieldMixin, serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True, required=True)
    phone_number = PhoneNumberField()
    email = serializers.EmailField(read_only=True)  # Email will be taken from verified PreRegistration

    class Meta:
        model = User
        fields = ('email', 'password', 'confirm_password', 'title', 'full_name', 
                 'company_name', 'country', 'phone_number', 'business_type')
        extra_kwargs = {
            'title': {'required': True},
            'full_name': {'required': True},
            'company_name': {'required': True},
            'country': {'required': True},
            'business_type': {'required': True},
        }

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        
        # Validate that phone number country code matches the selected country 
        try:
            phone_number = attrs.get('phone_number')
            country = attrs.get('country')
            
            if phone_number and country:
                # Convert the selected country to its two-letter code
                selected_country = str(country)
                
                # Get phone number region
                phone_obj = phonenumbers.parse(str(phone_number))
                phone_country = phonenumbers.region_code_for_number(phone_obj)
                
                if phone_country and phone_country != selected_country:
                    raise serializers.ValidationError({
                        "phone_number": f"Phone number's country code must match the selected country. Expected {selected_country}, got {phone_country}."
                    })
        except Exception as e:
            # If there's any error in validation, log it but don't block the registration
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Phone number validation error: {e}")
        
        return attrs

    def create(self, validated_data):
        validated_data.pop('confirm_password')
        
        # Generate a unique Atlas ID
        atlas_id = generate_unique_atlas_id(User)
        
        # Email will be added in the view from the verified PreRegistration
        user = User.objects.create_user(
            username=self.context['email'],
            email=self.context['email'],
            atlas_id=atlas_id,  # Add the Atlas ID
            **validated_data
        )
        return user

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)

class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()

class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=4)
    new_password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True, required=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs 

class UserSerializer(CountryFieldMixin, serializers.ModelSerializer):
    """
    Serializer for User CRUD operations.
    Used for listing users, retrieving user details, and updating users.
    """
    phone_number = PhoneNumberField()
    
    class Meta:
        model = User
        fields = ('id', 'email', 'atlas_id', 'title', 'full_name', 'company_name', 
                  'country', 'phone_number', 'business_type', 'is_email_verified',
                  'is_active', 'date_joined', 'last_login')
        read_only_fields = ('id', 'email', 'atlas_id', 'date_joined', 'last_login')
    
    def validate(self, attrs):
        # Validate that phone number country code matches the selected country
        try:
            phone_number = attrs.get('phone_number')
            country = attrs.get('country')
            
            if phone_number and country:
                # Convert the selected country to its two-letter code
                selected_country = str(country)
                
                # Get phone number region
                phone_obj = phonenumbers.parse(str(phone_number))
                phone_country = phonenumbers.region_code_for_number(phone_obj)
                
                if phone_country and phone_country != selected_country:
                    raise serializers.ValidationError({
                        "phone_number": f"Phone number's country code must match the selected country. Expected {selected_country}, got {phone_country}."
                    })
        except Exception as e:
            # If there's any error in validation, log it but don't block the update
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Phone number validation error: {e}")
        
        return attrs
        
    def update(self, instance, validated_data):
        # Update and return the instance
        instance.title = validated_data.get('title', instance.title)
        instance.full_name = validated_data.get('full_name', instance.full_name)
        instance.company_name = validated_data.get('company_name', instance.company_name)
        instance.country = validated_data.get('country', instance.country)
        instance.phone_number = validated_data.get('phone_number', instance.phone_number)
        instance.business_type = validated_data.get('business_type', instance.business_type)
        instance.is_email_verified = validated_data.get('is_email_verified', instance.is_email_verified)
        instance.is_active = validated_data.get('is_active', instance.is_active)
        instance.save()
        return instance 