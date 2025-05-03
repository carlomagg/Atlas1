from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from phonenumber_field.serializerfields import PhoneNumberField
from django_countries.serializers import CountryFieldMixin
from .models import PreRegistration, AgentApplication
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

class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, required=True)
    new_password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True, required=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect.")
        return value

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
                  'is_active', 'date_joined', 'last_login', 'is_agent', 'is_agent_active',
                  'agent_approved_at')
        read_only_fields = ('id', 'email', 'atlas_id', 'date_joined', 'last_login',
                           'is_agent', 'is_agent_active', 'agent_approved_at')
    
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

class PreRegistrationSerializer(serializers.ModelSerializer):
    """
    Serializer for the PreRegistration model.
    """
    class Meta:
        model = PreRegistration
        fields = ['id', 'email', 'otp', 'otp_created_at', 'is_verified']
        read_only_fields = ['otp_created_at'] 

# Agent-related serializers
class AgentApplicationSerializer(serializers.ModelSerializer):
    """
    Serializer for creating and updating agent applications
    """
    id_document = serializers.FileField(required=False)
    
    class Meta:
        model = AgentApplication
        fields = [
            'id', 'first_name', 'last_name', 'phone_number', 'email', 
            'address', 'bank_name', 'account_number', 'id_type', 
            'id_number', 'id_document', 'status', 'submitted_at', 
            'updated_at', 'rejection_reason'
        ]
        read_only_fields = ['id', 'status', 'submitted_at', 'updated_at', 'rejection_reason']
    
    def create(self, validated_data):
        # Get the user submitting the application
        user = self.context['request'].user
        
        # Set the user and created_by fields
        validated_data['user'] = user
        validated_data['created_by'] = user
        
        # Create the application
        application = AgentApplication.objects.create(**validated_data)
        return application

class AdminAgentApplicationSerializer(serializers.ModelSerializer):
    """
    Serializer for admins to create agent applications on behalf of users
    """
    user_id = serializers.IntegerField(write_only=True)
    id_document = serializers.FileField(required=False)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_full_name = serializers.CharField(source='user.full_name', read_only=True)
    
    class Meta:
        model = AgentApplication
        fields = [
            'id', 'user_id', 'user_email', 'user_full_name',
            'first_name', 'last_name', 'phone_number', 'email', 
            'address', 'bank_name', 'account_number', 'id_type', 
            'id_number', 'id_document', 'status', 'submitted_at', 
            'updated_at', 'rejection_reason'
        ]
        read_only_fields = ['id', 'status', 'submitted_at', 'updated_at', 'rejection_reason']
    
    def validate_user_id(self, value):
        try:
            User.objects.get(id=value)
        except User.DoesNotExist:
            raise serializers.ValidationError("User with this ID does not exist")
        return value
    
    def create(self, validated_data):
        # Get the admin/agent creating the application
        admin = self.context['request'].user
        
        # Get the user for whom the application is being created
        user_id = validated_data.pop('user_id')
        user = User.objects.get(id=user_id)
        
        # Set the user and created_by fields
        validated_data['user'] = user
        validated_data['created_by'] = admin
        
        # Create the application
        application = AgentApplication.objects.create(**validated_data)
        return application

class AgentApplicationResponseSerializer(serializers.ModelSerializer):
    """
    Serializer for admins to approve or reject agent applications
    """
    status = serializers.ChoiceField(choices=['APPROVED', 'REJECTED'])
    rejection_reason = serializers.CharField(required=False, allow_blank=True)
    
    class Meta:
        model = AgentApplication
        fields = ['status', 'rejection_reason']
    
    def validate(self, attrs):
        # If status is REJECTED, rejection_reason is required
        if attrs.get('status') == 'REJECTED' and not attrs.get('rejection_reason'):
            raise serializers.ValidationError({"rejection_reason": "Rejection reason is required when rejecting an application"})
        return attrs
    
    def update(self, instance, validated_data):
        from django.utils import timezone
        
        # Get the admin processing the application
        admin = self.context['request'].user
        
        # Update the application status
        instance.status = validated_data.get('status', instance.status)
        
        # If rejecting, add the rejection reason
        if instance.status == 'REJECTED':
            instance.rejection_reason = validated_data.get('rejection_reason')
        
        # Mark as processed
        instance.processed_at = timezone.now()
        instance.processed_by = admin
        
        # Update the user's agent status if approved
        if instance.status == 'APPROVED':
            user = instance.user
            user.is_agent = True
            user.is_agent_active = True
            user.agent_approved_at = timezone.now()
            user.agent_approved_by = admin
            if instance.created_by and instance.created_by.is_agent and instance.created_by != user:
                user.agent_referred_by = instance.created_by
            user.save()
        
        instance.save()
        return instance

class AgentApplicationListSerializer(serializers.ModelSerializer):
    """
    Serializer for listing agent applications with user details
    """
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_full_name = serializers.CharField(source='user.full_name', read_only=True)
    created_by_email = serializers.EmailField(source='created_by.email', read_only=True)
    processed_by_email = serializers.EmailField(source='processed_by.email', read_only=True, allow_null=True)
    
    class Meta:
        model = AgentApplication
        fields = [
            'id', 'user_email', 'user_full_name', 'first_name', 'last_name',
            'phone_number', 'email', 'status', 'submitted_at', 'updated_at',
            'processed_at', 'created_by_email', 'processed_by_email'
        ]
        read_only_fields = fields 

class AdminUserSerializer(UserSerializer):
    """
    Extended User serializer for admin use that includes agent application information.
    """
    agent_application_status = serializers.SerializerMethodField()
    
    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ('agent_application_status',)
    
    def get_agent_application_status(self, obj):
        # Try to get the latest agent application for this user
        latest_application = obj.agent_applications.order_by('-submitted_at').first()
        if latest_application:
            return {
                'id': latest_application.id,
                'status': latest_application.status,
                'submitted_at': latest_application.submitted_at,
                'processed_at': latest_application.processed_at,
                'rejection_reason': latest_application.rejection_reason
            }
        return None 

class DetailedAgentSerializer(AdminUserSerializer):
    """
    Enhanced serializer for showing detailed agent information including all application details.
    This provides a complete view of an agent with their application history.
    """
    agent_application_details = serializers.SerializerMethodField()
    
    class Meta(AdminUserSerializer.Meta):
        fields = AdminUserSerializer.Meta.fields + ('agent_application_details',)
    
    def get_agent_application_details(self, obj):
        # Get the latest approved application for this agent
        latest_application = obj.agent_applications.filter(status='APPROVED').order_by('-processed_at').first()
        
        if latest_application:
            return {
                'id': latest_application.id,
                'first_name': latest_application.first_name,
                'last_name': latest_application.last_name,
                'phone_number': str(latest_application.phone_number),
                'email': latest_application.email,
                'address': latest_application.address,
                'bank_name': latest_application.bank_name,
                'account_number': latest_application.account_number,
                'id_type': latest_application.id_type,
                'id_number': latest_application.id_number,
                'id_document': latest_application.id_document.url if latest_application.id_document else None,
                'submitted_at': latest_application.submitted_at,
                'processed_at': latest_application.processed_at,
                'processed_by': latest_application.processed_by.email if latest_application.processed_by else None,
                'created_by': latest_application.created_by.email if latest_application.created_by else None
            }
        
        return None 