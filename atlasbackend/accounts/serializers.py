from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from phonenumber_field.serializerfields import PhoneNumberField
from django_countries.serializers import CountryFieldMixin
from django_countries.serializer_fields import CountryField
from .models import PreRegistration, AgentApplication, BusinessVerification, BusinessOwner, ReferralEarning
from .utils import generate_unique_atlas_id
import phonenumbers
from django.db import models
from django.utils import timezone
from companies.serializers import CompanySerializer, CompanyAddressSerializer
from companies.models import Company, CompanyAddress
import requests
from django.core.files.base import ContentFile
from urllib.parse import urlparse
from decimal import Decimal
from .models import ReferralEarning, ReferralSettings

User = get_user_model()


def _download_file_from_url(file_url: str) -> ContentFile:
    """Download a file from a URL and return a Django ContentFile with a best-effort filename.
    Raises serializers.ValidationError on failure.
    """
    try:
        resp = requests.get(file_url, timeout=15)
    except requests.RequestException as e:
        raise serializers.ValidationError({
            'id_document_url': f'Failed to fetch file from URL: {e}'
        })
    if resp.status_code != 200:
        raise serializers.ValidationError({
            'id_document_url': f'Failed to fetch file from URL (status {resp.status_code})'
        })
    # Derive filename
    parsed = urlparse(file_url)
    filename = parsed.path.split('/')[-1] or 'document'
    content = ContentFile(resp.content, name=filename)
    return content

class InitialRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = PreRegistration
        fields = ('email',)
        extra_kwargs = {
            'email': {
                'validators': []  # Remove unique validator
            }
        }

class OTPVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=4)

class CompleteRegistrationSerializer(CountryFieldMixin, serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True, required=True)
    phone_number = PhoneNumberField()
    email = serializers.EmailField(read_only=True)  # Email will be taken from verified PreRegistration
    referral_code = serializers.CharField(required=False, write_only=True)

    class Meta:
        model = User
        fields = ('email', 'password', 'confirm_password', 'title', 'full_name', 
                 'company_name', 'country', 'state', 'phone_number', 'business_type', 'referral_code')
        extra_kwargs = {
            'title': {'required': True},
            'full_name': {'required': True},
            'company_name': {'required': True},
            'country': {'required': True},
            'state': {'required': False, 'allow_blank': True, 'allow_null': True},
            'business_type': {'required': True},
        }

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({
                "password": "The passwords you entered don't match. Please try again."
            })

        # Relax phone validation: accept numbers with or without country code
        # Parsing and normalization will be handled by PhoneNumberField using default region settings
        return attrs

    def create(self, validated_data):
        validated_data.pop('confirm_password')
        referral_code = validated_data.pop('referral_code', None)
        
        # Generate a unique Atlas ID
        atlas_id = generate_unique_atlas_id(User)
        
        # Email will be added in the view from the verified PreRegistration
        user = User.objects.create_user(
            username=self.context['email'],
            email=self.context['email'],
            atlas_id=atlas_id,  # Add the Atlas ID
            **validated_data
        )
        
        # Optionally link to referring agent by code
        if referral_code:
            try:
                referring_agent = User.objects.get(
                    referral_code=referral_code
                )
                # Referral codes are now free and never expire
                user.agent_referred_by = referring_agent
                user.referred_by_code = referral_code
                user.save()
                # No earnings created on signup - only on subscription purchase
            except User.DoesNotExist:
                raise serializers.ValidationError({"referral_code": "Invalid or inactive referral code"})
        
        return user

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(required=True, write_only=True)

class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()

class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

class ForgotPasswordOTPVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=4)

class ResetPasswordSerializer(serializers.Serializer):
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
    profile_image_url = serializers.SerializerMethodField(read_only=True)
    company = CompanySerializer(read_only=True)
    
    class Meta:
        model = User
        fields = ('id', 'email', 'atlas_id', 'title', 'full_name', 'company_name', 
                  'country', 'state', 'phone_number', 'business_type', 'is_email_verified',
                  'is_active', 'date_joined', 'last_login', 'is_agent', 'is_agent_active',
                  'agent_approved_at', 'business_verification_status', 'business_verified_at',
                  'profile_image', 'profile_image_url', 'website', 'member_status', 'backup_email', 
                  'alternative_email', 'department', 'social_media_contact', 'position', 'company', 'privacy_setting')
        read_only_fields = ('id', 'email', 'atlas_id', 'date_joined', 'last_login', 'is_active',
                           'is_agent', 'is_agent_active', 'agent_approved_at',
                           'business_verification_status', 'business_verified_at',
                           'profile_image_url', 'company', 'privacy_setting')
    
    def validate(self, attrs):
        # Relax phone validation; accept numbers with or without country code.
        # The phone number field will handle normalization.
        return attrs
        
    def update(self, instance, validated_data):
        # Extract potential company addresses payload before updating user fields
        addresses_payload = validated_data.pop('company_addresses', None)

        # Update and return the instance, including profile fields
        # Core profile fields
        instance.title = validated_data.get('title', instance.title)
        instance.full_name = validated_data.get('full_name', instance.full_name)
        instance.company_name = validated_data.get('company_name', instance.company_name)
        instance.country = validated_data.get('country', instance.country)
        instance.state = validated_data.get('state', instance.state)
        instance.phone_number = validated_data.get('phone_number', instance.phone_number)
        instance.business_type = validated_data.get('business_type', instance.business_type)
        instance.is_email_verified = validated_data.get('is_email_verified', instance.is_email_verified)
        # Do not modify is_active from user profile updates

        # Extended profile fields (used by UpdateUserSerializer)
        if 'profile_image' in validated_data:
            instance.profile_image = validated_data.get('profile_image')
        if 'website' in validated_data:
            instance.website = validated_data.get('website')
        if 'backup_email' in validated_data:
            instance.backup_email = validated_data.get('backup_email')
        if 'alternative_email' in validated_data:
            instance.alternative_email = validated_data.get('alternative_email')
        if 'department' in validated_data:
            instance.department = validated_data.get('department')
        if 'social_media_contact' in validated_data:
            instance.social_media_contact = validated_data.get('social_media_contact')
        if 'position' in validated_data:
            instance.position = validated_data.get('position')

        instance.save()

        # Handle company addresses upsert if provided
        if addresses_payload is not None:
            # Ensure company exists for this user
            company = getattr(instance, 'company', None)
            if company is None:
                # Create a bare-minimum company if missing
                company = Company.objects.create(user=instance, company_name=instance.company_name or instance.full_name or instance.email)

            # Validate each address dict using CompanyAddressSerializer
            valid_items = []
            for item in addresses_payload:
                # Allow id in payload for updates
                address_id = item.get('id')
                if address_id:
                    try:
                        addr_obj = CompanyAddress.objects.get(id=address_id, company=company)
                    except CompanyAddress.DoesNotExist:
                        # Ignore unknown ids to prevent cross-company updates
                        addr_obj = None
                else:
                    addr_obj = None

                serializer = CompanyAddressSerializer(instance=addr_obj, data=item, partial=bool(addr_obj))
                serializer.is_valid(raise_exception=True)
                valid_items.append((addr_obj, serializer))

            # Apply changes: create/update provided items, then delete removed ones (replace-all semantics)
            kept_ids = []
            for addr_obj, serializer in valid_items:
                if addr_obj is None:
                    new_addr = serializer.save(company=company)
                    kept_ids.append(new_addr.id)
                else:
                    updated_addr = serializer.save()
                    kept_ids.append(updated_addr.id)

            # Delete addresses not present in the new list
            if kept_ids:
                CompanyAddress.objects.filter(company=company).exclude(id__in=kept_ids).delete()
            else:
                # If an empty list was provided, remove all addresses
                CompanyAddress.objects.filter(company=company).delete()

        return instance 

    def get_profile_image_url(self, obj):
        if obj.profile_image:
            return obj.profile_image.url
        return None

class PublicUserSerializer(CountryFieldMixin, serializers.ModelSerializer):
    """
    Serializer for public-facing user information.
    Used for user-to-user lookups and displaying limited user information.
    Only exposes non-sensitive fields that are appropriate for other users to see.
    """
    profile_image_url = serializers.SerializerMethodField(read_only=True)
    phone_number = PhoneNumberField(read_only=True)
    email = serializers.EmailField(read_only=True)
    address = serializers.SerializerMethodField(read_only=True)
    company = CompanySerializer(read_only=True)
    
    class Meta:
        model = User
        fields = ('id', 'atlas_id', 'full_name', 'company_name', 'country', 
                 'business_type', 'is_agent', 'is_agent_active', 
                 'business_verification_status', 'profile_image_url',
                 'phone_number', 'email', 'address', 'website', 'company')
        read_only_fields = fields  # All fields are read-only for public access
    
    def get_profile_image_url(self, obj):
        if obj.profile_image:
            return obj.profile_image.url
        return None
    
    def get_address(self, obj):
        """
        Get address from business verification if available, or from agent application.
        Returns the most relevant address for the user.
        """
        # First try to get address from business verification
        latest_verification = obj.business_verifications.order_by('-submitted_at').first()
        if latest_verification:
            # Format: Company Address, City, State, Local Government
            company_address = latest_verification.company_address
            city = latest_verification.city
            state = latest_verification.state
            local_govt = latest_verification.local_government
            return f"{company_address}, {city}, {state}, {local_govt}"
        
        # If no business verification, try agent application
        if obj.is_agent:
            latest_agent_app = obj.agent_applications.filter(status='APPROVED').order_by('-processed_at').first()
            if latest_agent_app:
                return latest_agent_app.address
        
        # If nothing available, return empty string
        return ""

    def to_representation(self, instance):
        """
        Mask contact details based on the user's privacy_setting.
        - ALL_MEMBERS: show everything
        - PREMIUM_ONLY: only show contact details to PREMIUM or VIP members
        - PRIVATE: hide email, phone_number and address from other users
        The requesting user is available via serializer context.
        """
        data = super().to_representation(instance)
        requester = self.context.get('request').user if self.context.get('request') else None

        setting = getattr(instance, 'privacy_setting', 'ALL_MEMBERS')

        def mask_contact():
            data['phone_number'] = None
            data['email'] = None
            data['address'] = ''

        if setting == 'ALL_MEMBERS':
            return data
        elif setting == 'PREMIUM_ONLY':
            if not requester or requester.member_status not in ('PREMIUM', 'VIP'):
                mask_contact()
        elif setting == 'PRIVATE':
            # Everyone except the owner cannot see contact details
            if not requester or requester.id != instance.id:
                mask_contact()

        return data

class PrivacySettingSerializer(serializers.ModelSerializer):
    """Serializer limited to updating a user's privacy_setting."""
    class Meta:
        model = User
        fields = ('privacy_setting',)

class UpdateUserSerializer(UserSerializer):
    """
    Serializer for updating user profile information.
    """
    company_addresses = serializers.ListField(
        child=serializers.DictField(), write_only=True, required=False,
        help_text="Optional: full list of company addresses to upsert (replace-all)."
    )
    
    class Meta(UserSerializer.Meta):
        fields = ('title', 'full_name', 'company_name', 'country', 'state', 'phone_number', 
                 'business_type', 'profile_image', 'website', 'backup_email', 'alternative_email',
                 'department', 'social_media_contact', 'position', 'company_addresses')
        read_only_fields = ()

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
    id_document_url = serializers.URLField(required=False)
    referral_code = serializers.CharField(required=False, write_only=True)
    
    class Meta:
        model = AgentApplication
        fields = [
            'id', 'first_name', 'last_name', 'phone_number', 'email', 
            'address', 'state', 'bank_name', 'account_number', 'id_type', 
            'id_number', 'id_document', 'id_document_url', 'status', 'submitted_at', 
            'updated_at', 'rejection_reason', 'referral_code'
        ]
        read_only_fields = ['id', 'status', 'submitted_at', 'updated_at', 'rejection_reason']
    
    def validate_id_type(self, value):
        """Normalize common aliases and validate against model choices.
        Accept NATIONAL_ID as NIN, DRIVER_LICENSE as DRIVERS_LICENSE, etc.
        """
        aliases = {
            'NATIONAL_ID': 'NIN',
            'NATIONAL_ID_CARD': 'NIN',
            'DRIVER_LICENSE': 'DRIVERS_LICENSE',
            'DRIVERS LICENCE': 'DRIVERS_LICENSE',
            'INTERNATIONAL PASSPORT': 'INTERNATIONAL_PASSPORT',
            'VOTERS CARD': 'VOTERS_CARD',
        }
        normalized = aliases.get(str(value).upper(), str(value).upper())
        valid = [c[0] for c in AgentApplication.ID_CHOICES]
        if normalized not in valid:
            allowed = " | ".join(valid)
            raise serializers.ValidationError(f"Invalid id_type. Allowed: {allowed}")
        return normalized
    
    def validate_referral_code(self, value):
        if value:
            try:
                referring_agent = User.objects.get(
                    referral_code=value
                )
                # Referral codes are now free and never expire
                return value
            except User.DoesNotExist:
                raise serializers.ValidationError("Invalid or inactive referral code")
        return value
    
    def create(self, validated_data):
        user = self.context['request'].user
        referral_code = validated_data.pop('referral_code', None)
        # Support URL-based id_document
        id_document_url = validated_data.pop('id_document_url', None)
        if id_document_url and not validated_data.get('id_document'):
            validated_data['id_document'] = _download_file_from_url(id_document_url)
        
        validated_data['user'] = user
        validated_data['created_by'] = user
        
        application = AgentApplication.objects.create(**validated_data)
        
        # Optionally link the current user to the referring agent
        if referral_code and not user.agent_referred_by:
            try:
                referring_agent = User.objects.get(
                    referral_code=referral_code
                )
                # Referral codes are now free and never expire
                user.agent_referred_by = referring_agent
                user.referred_by_code = referral_code
                user.save()
                # No earnings created on signup - only on subscription purchase
            except User.DoesNotExist:
                raise serializers.ValidationError({"referral_code": "Invalid or inactive referral code"})
        
        return application

class AdminAgentApplicationSerializer(serializers.ModelSerializer):
    """
    Serializer for admins/agents to create agent applications on behalf of users
    """
    user_id = serializers.IntegerField(write_only=True, required=False)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_full_name = serializers.CharField(source='user.full_name', read_only=True)
    
    # New fields for user registration
    email = serializers.EmailField(write_only=True, required=False)
    password = serializers.CharField(write_only=True, required=False)
    full_name = serializers.CharField(write_only=True, required=False)
    phone_number = PhoneNumberField(write_only=True, required=False)
    title = serializers.ChoiceField(choices=User.TITLE_CHOICES, write_only=True, required=False)
    company_name = serializers.CharField(write_only=True, required=False)
    country = CountryField(write_only=True, required=False, allow_blank=True)
    business_type = serializers.ChoiceField(choices=User.BUSINESS_TYPES, write_only=True, required=False)
    referral_code = serializers.CharField(write_only=True, required=False)
    id_document_url = serializers.URLField(required=False)
    
    class Meta:
        model = AgentApplication
        fields = [
            'id', 'user_id', 'user_email', 'user_full_name',
            'first_name', 'last_name', 'phone_number', 'email', 
            'address', 'bank_name', 'account_number', 'id_type', 
            'id_number', 'id_document', 'id_document_url', 'status', 'submitted_at', 
            'updated_at', 'rejection_reason',
            # New user registration fields
            'password', 'full_name', 'title', 'company_name',
            'country', 'business_type', 'referral_code'
        ]
        read_only_fields = ['id', 'status', 'submitted_at', 'updated_at', 'rejection_reason']
    
    def validate_id_type(self, value):
        """Normalize common aliases and validate against model choices.
        Accept NATIONAL_ID as NIN, DRIVER_LICENSE as DRIVERS_LICENSE, etc.
        """
        aliases = {
            'NATIONAL_ID': 'NIN',
            'NATIONAL_ID_CARD': 'NIN',
            'DRIVER_LICENSE': 'DRIVERS_LICENSE',
            'DRIVERS LICENCE': 'DRIVERS_LICENSE',
            'INTERNATIONAL PASSPORT': 'INTERNATIONAL_PASSPORT',
            'VOTERS CARD': 'VOTERS_CARD',
        }
        normalized = aliases.get(str(value).upper(), str(value).upper())
        valid = [c[0] for c in AgentApplication.ID_CHOICES]
        if normalized not in valid:
            allowed = " | ".join(valid)
            raise serializers.ValidationError(f"Invalid id_type. Allowed: {allowed}")
        return normalized
    
    def validate(self, attrs):
        # Check if either user_id or all registration fields are provided
        if 'user_id' not in attrs:
            required_fields = ['email', 'password', 'full_name', 'title', 
                             'company_name', 'country', 'business_type']
            for field in required_fields:
                if field not in attrs:
                    raise serializers.ValidationError(f"{field} is required when creating a new user")
        return attrs
    
    def validate_user_id(self, value):
        if value:
            try:
                user = User.objects.get(id=value)
                # Check if user already has a pending or approved application
                existing_application = AgentApplication.objects.filter(
                    user=user,
                    status__in=['PENDING', 'APPROVED']
                ).first()
                if existing_application:
                    raise serializers.ValidationError(
                        "This user already has a pending or approved agent application"
                    )
            except User.DoesNotExist:
                raise serializers.ValidationError("User with this ID does not exist")
        return value
    
    def create(self, validated_data):
        creator = self.context['request'].user
        referral_code = validated_data.pop('referral_code', None)
        # Convert id_document_url to file if provided and file not included
        id_document_url = validated_data.pop('id_document_url', None)
        
        if 'user_id' not in validated_data:
            email_value = validated_data.get('email')
            user_fields = {
                'email': validated_data.pop('email'),
                'password': validated_data.pop('password'),
                'full_name': validated_data.pop('full_name'),
                'title': validated_data.pop('title'),
                'company_name': validated_data.pop('company_name'),
                'country': validated_data.pop('country'),
                'business_type': validated_data.pop('business_type'),
                'username': email_value
            }
            user = User.objects.create_user(**user_fields)
            
            if creator.is_agent and creator.is_agent_active:
                user.agent_referred_by = creator
                user.save()
                ReferralEarning.objects.create(
                    agent=creator,
                    referred_user=user,
                    earning_type='SIGNUP',
                    amount=1000,
                    description=f"Signup bonus for registering user {user.email}"
                )
        else:
            user = User.objects.get(id=validated_data.pop('user_id'))
        
        if referral_code and not user.agent_referred_by:
            try:
                referring_agent = User.objects.get(
                    referral_code=referral_code
                )
                # Referral codes are now free and never expire
                user.agent_referred_by = referring_agent
                user.referred_by_code = referral_code
                user.save()
                # No earnings created on signup - only on subscription purchase
            except User.DoesNotExist:
                raise serializers.ValidationError({"referral_code": "Invalid or inactive referral code"})
        
        validated_data['user'] = user
        validated_data['created_by'] = creator

        # Apply id_document_url if present
        if id_document_url and not validated_data.get('id_document'):
            validated_data['id_document'] = _download_file_from_url(id_document_url)
        
        if creator.is_admin:
            validated_data['status'] = 'APPROVED'
            validated_data['processed_at'] = timezone.now()
            validated_data['processed_by'] = creator
            user.is_agent = True
            user.is_agent_active = True
            user.agent_approved_at = timezone.now()
            user.agent_approved_by = creator
            user.save()
        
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
            # Copy state from agent application to user profile for chat room registration
            if instance.state:
                user.state = instance.state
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
    business_verification_details = serializers.SerializerMethodField()
    
    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ('agent_application_status', 'business_verification_details')
    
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
    
    def get_business_verification_details(self, obj):
        # Try to get the latest business verification for this user
        latest_verification = obj.business_verifications.order_by('-submitted_at').first()
        if latest_verification:
            return {
                'id': latest_verification.id,
                'company_legal_name': latest_verification.company_legal_name,
                'status': latest_verification.status,
                'submitted_at': latest_verification.submitted_at,
                'processed_at': latest_verification.processed_at,
                'rejection_reason': latest_verification.rejection_reason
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

class BusinessOwnerSerializer(serializers.ModelSerializer):
    """
    Serializer for additional business owners in a business verification application
    """
    photo_id = serializers.FileField(required=False)
    photo_id_url = serializers.URLField(required=False)
    firstname = serializers.CharField(write_only=True, required=False)
    lastname = serializers.CharField(write_only=True, required=False)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)
    relationship_to_company = serializers.ChoiceField(choices=[
        ('FOUNDER', 'Founder'),
        ('CO_FOUNDER', 'Co-Founder'),
        ('EXECUTIVE', 'Executive'),
        ('SENIOR_LEADERSHIP', 'Senior Leadership'),
        ('OTHERS', 'Others'),
    ], error_messages={
        'invalid_choice': 'Invalid relationship_to_company. Allowed: FOUNDER | CO_FOUNDER | EXECUTIVE | SENIOR_LEADERSHIP | OTHERS.'
    })
    
    class Meta:
        model = BusinessOwner
        fields = [
            'firstname', 'lastname', 'first_name', 'last_name', 'name', 
            'ownership_percentage', 'phone_number', 'date_of_birth', 
            'country_of_citizenship', 'national_id_number', 'country_of_residence',
            'home_address', 'state', 'relationship_to_company', 'local_government',
            'city', 'photo_id', 'photo_id_url'
        ]
        
    def validate(self, data):
        if not (data.get('photo_id') or data.get('photo_id_url')):
            raise serializers.ValidationError({
                'photo_id': 'Please provide either a file upload or URL for photo ID'
            })
            
        # Handle both firstname/lastname and first_name/last_name formats
        firstname = data.get('firstname') or data.get('first_name')
        lastname = data.get('lastname') or data.get('last_name')
        
        if not firstname:
            raise serializers.ValidationError({
                'firstname': 'Either firstname or first_name is required.'
            })
            
        if not lastname:
            raise serializers.ValidationError({
                'lastname': 'Either lastname or last_name is required.'
            })
            
        # Combine into name field and remove individual fields
        data['name'] = f"{firstname} {lastname}"
        
        # Remove all variations of the name fields
        data.pop('firstname', None)
        data.pop('lastname', None)
        data.pop('first_name', None)
        data.pop('last_name', None)
            
        return data

class BusinessVerificationSerializer(serializers.ModelSerializer):
    """
    Serializer for submitting a business verification application
    """
    owners = BusinessOwnerSerializer(many=True, required=False)
    certificate_of_incorporation = serializers.FileField(required=False)
    certificate_of_incorporation_url = serializers.URLField(required=False)
    photo_id = serializers.FileField(required=False)
    photo_id_url = serializers.URLField(required=False)
    industry = serializers.ChoiceField(choices=[
        ('Electronics and Gadget', 'Electronics and Gadget'),
        ('Home & Living', 'Home & Living'),
        ('Fashion Apparel', 'Fashion Apparel'),
        ('Computer Product', 'Computer Product'),
        ('Construction & Decoration', 'Construction & Decoration'),
        ('Lights & Lightening', 'Lights & Lightening'),
        ('Arts & Crafts', 'Arts & Crafts'),
        ('Jewelry & Accessories', 'Jewelry & Accessories'),
        ('Others', 'Others')
    ], error_messages={
        'invalid_choice': 'Invalid industry. Allowed: Electronics and Gadget | Home & Living | Fashion Apparel | Computer Product | Construction & Decoration | Lights & Lightening | Arts & Crafts | Jewelry & Accessories | Others.'
    })
    custom_industry = serializers.CharField(required=False, allow_blank=True, max_length=255, help_text='Specify your industry when "Others" is selected')
    # Explicit choices for incorporation_type to surface clearer errors
    incorporation_type = serializers.ChoiceField(choices=[
        ('SOLE_PROPRIETORSHIP', 'Sole Proprietorship'),
        ('PRIVATE_LIMITED_COMPANY', 'Private Limited Company'),
        ('PUBLIC_LIMITED_COMPANY', 'Public Limited Company'),
        ('PUBLIC_COMPANY_LIMITED_BY_GUARANTEE', 'Public Company Limited by Guarantee'),
        ('PRIVATE_UNLIMITED_COMPANY', 'Private Unlimited Company'),
    ], error_messages={
        'invalid_choice': 'Invalid incorporation_type. Allowed: SOLE_PROPRIETORSHIP | PRIVATE_LIMITED_COMPANY | PUBLIC_LIMITED_COMPANY | PUBLIC_COMPANY_LIMITED_BY_GUARANTEE | PRIVATE_UNLIMITED_COMPANY.'
    })
    
    # Define choices for applicant ownership dropdown
    are_you_an_owner_of_this_business = serializers.ChoiceField(choices=[
        ('OWN_25_OR_MORE', 'Yes, I own 25% or more'),
        ('OWN_LESS_THAN_25', 'Yes, I own less than 25%'),
        ('NOT_OWNER', 'No, I am not the owner'),
    ], error_messages={
        'invalid_choice': 'Invalid are_you_an_owner_of_this_business. Allowed: OWN_25_OR_MORE | OWN_LESS_THAN_25 | NOT_OWNER.'
    })
    # Explicit choices for relationship_to_company for clearer error messages
    relationship_to_company = serializers.ChoiceField(choices=[
        ('FOUNDER', 'Founder'),
        ('CO_FOUNDER', 'Co-Founder'),
        ('EXECUTIVE', 'Executive'),
        ('SENIOR_LEADERSHIP', 'Senior Leadership'),
        ('OTHERS', 'Others'),
    ], error_messages={
        'invalid_choice': 'Invalid relationship_to_company. Allowed: FOUNDER | CO_FOUNDER | EXECUTIVE | SENIOR_LEADERSHIP | OTHERS.'
    })
    
    class Meta:
        model = BusinessVerification
        fields = [
            # Business Details
            'company_legal_name', 'industry', 'custom_industry',
            # Business Address
            'company_address', 'state', 'local_government', 'city',
            # Organization Details
            'products_description',
            # Incorporation Details
            'company_registration_number', 'incorporation_type', 'certificate_of_incorporation',
            'certificate_of_incorporation_url',
            # Applicant Details
            'are_you_an_owner_of_this_business', 'relationship_to_company', 'date_of_birth',
            'country_of_citizenship', 'national_id_number', 'country_of_residence',
            'home_address', 'applicant_state', 'applicant_local_government', 'applicant_city',
            'photo_id', 'photo_id_url',
            # Ownership
            'has_ownership_25_percent',
            # Owner details
            'owners'
        ]
        extra_kwargs = {
            'company_legal_name': {'required': True},
            'industry': {'required': True},
            'company_address': {'required': True},
            'state': {'required': True},
            'local_government': {'required': True},
            'city': {'required': True},
            'products_description': {'required': True},
            'company_registration_number': {'required': True},
            'incorporation_type': {'required': True},
            'are_you_an_owner_of_this_business': {'required': True},
            'relationship_to_company': {'required': True},
            'date_of_birth': {'required': True},
            'country_of_citizenship': {'required': True},
            'national_id_number': {'required': True},
            'country_of_residence': {'required': True},
            'home_address': {'required': True},
            'applicant_state': {'required': True},
            'applicant_local_government': {'required': True},
            'applicant_city': {'required': True}
        }
    
    def validate(self, data):
        errors = {}
        
        # Validate custom industry when "Others" is selected
        if data.get('industry') == 'Others':
            custom_industry = data.get('custom_industry', '').strip()
            if not custom_industry:
                errors['custom_industry'] = 'Please specify your industry when "Others" is selected'
            elif len(custom_industry) < 2:
                errors['custom_industry'] = 'Custom industry must be at least 2 characters long'
        
        # Validate certificate of incorporation
        if not (data.get('certificate_of_incorporation') or data.get('certificate_of_incorporation_url')):
            errors['certificate_of_incorporation'] = 'Please provide either a file upload or URL for certificate of incorporation'
        
        # Validate photo ID
        if not (data.get('photo_id') or data.get('photo_id_url')):
            errors['photo_id'] = 'Please provide either a file upload or URL for photo ID'
        
        # Validate date format
        try:
            if data.get('date_of_birth'):
                from datetime import datetime
                datetime.strptime(str(data['date_of_birth']), '%Y-%m-%d')
        except ValueError:
            errors['date_of_birth'] = 'Date must be in YYYY-MM-DD format'
        except TypeError:
            errors['date_of_birth'] = 'Invalid date format'
            
        if errors:
            raise serializers.ValidationError(errors)
        
        return data
    
    def create(self, validated_data):
        # Extract owners data if present
        owners_data = validated_data.pop('owners', [])
        
        # Set user from context
        user = self.context['request'].user
        validated_data['user'] = user
        
        # Update user's verification status to PENDING
        user.business_verification_status = 'PENDING'
        user.save()
        
        # Set has_ownership_25_percent based on applicant ownership choice
        if validated_data.get('are_you_an_owner_of_this_business') == 'OWN_25_OR_MORE':
            validated_data['has_ownership_25_percent'] = True
        else:
            validated_data['has_ownership_25_percent'] = False
            
        # Handle file uploads by converting them to Cloudinary resources
        from cloudinary.uploader import upload
        
        # Handle certificate of incorporation file upload
        if validated_data.get('certificate_of_incorporation'):
            try:
                result = upload(
                    validated_data['certificate_of_incorporation'],
                    folder='business_verification/certificates/',
                    resource_type='raw',
                    use_filename=True
                )
                # Store just the public_id
                validated_data['certificate_of_incorporation'] = result['public_id']
            except Exception as e:
                raise serializers.ValidationError({
                    'certificate_of_incorporation': f'Error uploading certificate: {str(e)}'
                })
                
        # Handle certificate URL if provided instead of file
        elif validated_data.get('certificate_of_incorporation_url'):
            result = upload(
                validated_data['certificate_of_incorporation_url'],
                folder='business_verification/certificates/',
                resource_type='raw',
                use_filename=True
            )
            # Store just the public_id
            validated_data['certificate_of_incorporation'] = result['public_id']
            del validated_data['certificate_of_incorporation_url']
            
        # Handle photo ID file upload
        if validated_data.get('photo_id'):
            try:
                result = upload(
                    validated_data['photo_id'],
                    folder='business_verification/photo_ids/',
                    resource_type='image',
                    use_filename=True
                )
                # Store just the public_id
                validated_data['photo_id'] = result['public_id']
            except Exception as e:
                raise serializers.ValidationError({
                    'photo_id': f'Error uploading photo ID: {str(e)}'
                })
                
        # Handle photo ID URL if provided
        elif validated_data.get('photo_id_url'):
            try:
                result = upload(
                    validated_data['photo_id_url'],
                    folder='business_verification/photo_ids/',
                    resource_type='image',
                    use_filename=True
                )
                # Store just the public_id
                validated_data['photo_id'] = result['public_id']
                del validated_data['photo_id_url']
            except Exception as e:
                raise serializers.ValidationError({
                    'photo_id': f'Error uploading photo ID: {str(e)}'
                })
        
        # Create the verification record
        verification = BusinessVerification.objects.create(**validated_data)
        
        # Create the business owners
        for owner_data in owners_data:
            # Handle owner photo ID if URL is provided
            if owner_data.get('photo_id_url'):
                result = upload(
                    owner_data['photo_id_url'],
                    folder='business_verification/owner_photo_ids/',
                    resource_type='image',
                    use_filename=True
                )
                # Store just the public_id
                owner_data['photo_id'] = result['public_id']
                del owner_data['photo_id_url']
            # Handle direct file upload for owner photo ID
            elif owner_data.get('photo_id'):
                try:
                    result = upload(
                        owner_data['photo_id'],
                        folder='business_verification/owner_photo_ids/',
                        resource_type='image',
                        use_filename=True
                    )
                    # Store just the public_id
                    owner_data['photo_id'] = result['public_id']
                except Exception as e:
                    raise serializers.ValidationError({
                        'owners': f'Error uploading owner photo ID: {str(e)}'
                    })
                
            BusinessOwner.objects.create(
                business_verification=verification,
                **owner_data
            )
        
        return verification
    
    def to_representation(self, instance):
        """Add certificate and photo URLs to the response"""
        representation = super().to_representation(instance)
        
        # Import cloudinary url helper
        from cloudinary.utils import cloudinary_url
        
        # Add URLs for file fields if they exist
        if instance.certificate_of_incorporation:
            url, options = cloudinary_url(str(instance.certificate_of_incorporation))
            representation['certificate_of_incorporation_url'] = url
        
        if instance.photo_id:
            url, options = cloudinary_url(str(instance.photo_id))
            representation['photo_id_url'] = url
        
        # Include owner details with photo URLs
        owners_data = []
        for owner in instance.owners.all():
            owner_data = BusinessOwnerSerializer(owner).data
            if owner.photo_id:
                url, options = cloudinary_url(str(owner.photo_id))
                owner_data['photo_id_url'] = url
            owners_data.append(owner_data)
        
        representation['owners'] = owners_data
        
        return representation

class BusinessOwnerDetailSerializer(serializers.ModelSerializer):
    """
    Serializer for displaying additional business owners details
    """
    photo_id_url = serializers.SerializerMethodField()
    
    class Meta:
        model = BusinessOwner
        fields = '__all__'
    
    def get_photo_id_url(self, obj):
        if obj.photo_id:
            from cloudinary.utils import cloudinary_url
            url, options = cloudinary_url(str(obj.photo_id))
            return url
        return None

class BusinessVerificationDetailSerializer(serializers.ModelSerializer):
    """
    Serializer for retrieving detailed business verification data
    """
    owners = BusinessOwnerDetailSerializer(many=True, read_only=True)
    user_email = serializers.SerializerMethodField()
    user_full_name = serializers.SerializerMethodField()
    certificate_of_incorporation_url = serializers.SerializerMethodField()
    photo_id_url = serializers.SerializerMethodField()
    processed_by_email = serializers.SerializerMethodField()
    
    class Meta:
        model = BusinessVerification
        fields = '__all__'
    
    def get_user_email(self, obj):
        return obj.user.email if obj.user else None
    
    def get_user_full_name(self, obj):
        return obj.user.full_name if obj.user else None
    
    def get_certificate_of_incorporation_url(self, obj):
        if obj.certificate_of_incorporation:
            from cloudinary.utils import cloudinary_url
            url, options = cloudinary_url(str(obj.certificate_of_incorporation))
            return url
        return None
    
    def get_photo_id_url(self, obj):
        if obj.photo_id:
            from cloudinary.utils import cloudinary_url
            url, options = cloudinary_url(str(obj.photo_id))
            return url
        return None
    
    def get_processed_by_email(self, obj):
        return obj.processed_by.email if obj.processed_by else None

class BusinessVerificationListSerializer(serializers.ModelSerializer):
    """
    Serializer for listing business verification applications
    """
    user_email = serializers.SerializerMethodField()
    user_full_name = serializers.SerializerMethodField()
    processed_by_email = serializers.SerializerMethodField()
    
    class Meta:
        model = BusinessVerification
        fields = [
            'id', 'user_email', 'user_full_name', 'company_legal_name', 
            'status', 'submitted_at', 'processed_at', 'processed_by_email'
        ]
    
    def get_user_email(self, obj):
        return obj.user.email if obj.user else None
    
    def get_user_full_name(self, obj):
        return obj.user.full_name if obj.user else None
    
    def get_processed_by_email(self, obj):
        return obj.processed_by.email if obj.processed_by else None

class BusinessVerificationResponseSerializer(serializers.ModelSerializer):
    """
    Serializer for admins to approve or reject business verification applications
    """
    status = serializers.ChoiceField(choices=['APPROVED', 'REJECTED'])
    rejection_reason = serializers.CharField(required=False, allow_blank=True)
    
    class Meta:
        model = BusinessVerification
        fields = ['status', 'rejection_reason']
    
    def validate(self, attrs):
        # If status is REJECTED, rejection_reason is required
        if attrs.get('status') == 'REJECTED' and not attrs.get('rejection_reason'):
            raise serializers.ValidationError({"rejection_reason": "Rejection reason is required when rejecting a verification"})
        return attrs
    
    def update(self, instance, validated_data):
        from django.utils import timezone
        
        # Get the admin processing the verification
        admin = self.context['request'].user
        
        # Update the verification status
        instance.status = validated_data.get('status', instance.status)
        
        # If rejecting, add the rejection reason
        if instance.status == 'REJECTED':
            instance.rejection_reason = validated_data.get('rejection_reason')
            instance.user.business_verification_status = 'REJECTED'
        
        # Mark as processed
        instance.processed_at = timezone.now()
        instance.processed_by = admin
        
        # Update the user's business verification status if approved
        if instance.status == 'APPROVED':
            user = instance.user
            user.business_verification_status = 'VERIFIED'
            user.business_verified_at = timezone.now()
            user.business_verified_by = admin
            user.save()
        elif instance.status == 'REJECTED':
            instance.user.save()
        
        instance.save()
        return instance

class UserRegistrationSerializer(serializers.ModelSerializer):
    confirm_password = serializers.CharField(write_only=True, required=True)
    phone_number = PhoneNumberField(required=True)
    referral_code = serializers.CharField(required=False, write_only=True)
    
    class Meta:
        model = User
        fields = [
            'email', 'username', 'password', 'confirm_password', 'full_name',
            'title', 'company_name', 'country', 'phone_number', 'business_type', 'referral_code'
        ]
        extra_kwargs = {
            'password': {
                'write_only': True,
                'error_messages': {
                    'required': 'Please enter a password.',
                    'blank': 'The password cannot be empty.',
                    'min_length': 'Your password must be at least {min_length} characters long.'
                }
            },
            'email': {
                'error_messages': {
                    'required': 'Please provide your email address.',
                    'blank': 'Email address cannot be empty.',
                    'invalid': 'Please enter a valid email address.',
                    'unique': 'This email address is already registered. Please use a different email or try logging in.'
                }
            },
            'full_name': {
                'error_messages': {
                    'required': 'Please provide your full name.',
                    'blank': 'Full name cannot be empty.'
                }
            },
            'company_name': {
                'error_messages': {
                    'required': 'Please provide your company name.',
                    'blank': 'Company name cannot be empty.'
                }
            },
            'title': {
                'error_messages': {
                    'required': 'Please select your title.',
                    'invalid_choice': 'Please select a valid title from the available options.'
                }
            },
            'country': {
                'error_messages': {
                    'required': 'Please select your country.',
                    'invalid_choice': 'Please select a valid country from the list.'
                }
            },
            'business_type': {
                'error_messages': {
                    'required': 'Please select your business type.',
                    'invalid_choice': 'Please select a valid business type from the available options.'
                }
            }
        }

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({
                "password": "The passwords you entered don't match. Please try again."
            })

        # Relax phone validation: accept numbers with or without country code
        # Parsing and normalization will be handled by PhoneNumberField using default region settings
        return attrs

    def create(self, validated_data):
        validated_data.pop('confirm_password')
        referral_code = validated_data.pop('referral_code', None)
        
        # Generate a unique Atlas ID
        atlas_id = generate_unique_atlas_id(User)
        
        # Email will be added in the view from the verified PreRegistration
        user = User.objects.create_user(
            username=self.context['email'],
            email=self.context['email'],
            atlas_id=atlas_id,  # Add the Atlas ID
            **validated_data
        )
        
        # Optionally link to referring agent by code
        if referral_code:
            try:
                referring_agent = User.objects.get(
                    referral_code=referral_code
                )
                # Referral codes are now free and never expire
                user.agent_referred_by = referring_agent
                user.referred_by_code = referral_code
                user.save()
                # No earnings created on signup - only on subscription purchase
            except User.DoesNotExist:
                raise serializers.ValidationError({"referral_code": "Invalid or inactive referral code"})
        
        return user

class ReferralEarningSerializer(serializers.ModelSerializer):
    agent_email = serializers.EmailField(source='agent.email', read_only=True)
    referred_user_email = serializers.EmailField(source='referred_user.email', read_only=True)
    
    class Meta:
        model = ReferralEarning
        fields = [
            'id', 'agent_email', 'referred_user_email', 'earning_type',
            'amount', 'description', 'created_at', 'payment_status',
            'paid_at', 'transaction_reference'
        ]
        read_only_fields = ['id', 'created_at', 'paid_at', 'transaction_reference']

class AgentReferralStatsSerializer(serializers.ModelSerializer):
    total_referrals = serializers.SerializerMethodField()
    active_referrals = serializers.SerializerMethodField()
    total_earnings = serializers.SerializerMethodField()
    pending_earnings = serializers.SerializerMethodField()
    referral_link = serializers.SerializerMethodField()
    monthly_stats = serializers.SerializerMethodField()
    earnings_by_type = serializers.SerializerMethodField()
    recent_referrals = serializers.SerializerMethodField()
    sub_agents_count = serializers.SerializerMethodField()
    super_agent_info = serializers.SerializerMethodField()
    multi_level_stats = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'referral_code', 'total_earnings', 'pending_earnings',
            'total_referrals', 'active_referrals', 'referral_link', 'monthly_stats',
            'earnings_by_type', 'recent_referrals', 'is_super_agent',
            'super_agent', 'can_use_super_agent_code', 'super_agent_joined_at',
            'promoted_to_super_at', 'sub_agents_count', 'super_agent_info', 'multi_level_stats'
        ]
        read_only_fields = fields
    
    def get_total_referrals(self, obj):
        return User.objects.filter(agent_referred_by=obj).count()
    
    def get_active_referrals(self, obj):
        # Count active referred users regardless of whether they are agents yet.
        # This better reflects “active signups” while still keeping total_referrals stable at 1
        # even if a user later becomes an agent.
        return User.objects.filter(
            agent_referred_by=obj,
            is_active=True
        ).count()
    
    def get_total_earnings(self, obj):
        # Calculate total earnings dynamically from PAID referral earnings
        return ReferralEarning.objects.filter(
            agent=obj,
            payment_status='PAID'
        ).aggregate(total=models.Sum('amount'))['total'] or 0
    
    def get_pending_earnings(self, obj):
        return ReferralEarning.objects.filter(
            agent=obj,
            payment_status='PENDING'
        ).aggregate(total=models.Sum('amount'))['total'] or 0
    
    def get_referral_link(self, obj):
        if obj.referral_code:
            from django.conf import settings
            try:
                return f"{settings.FRONTEND_URL}/auth/register?ref={obj.referral_code}"
            except AttributeError:
                # Fallback if FRONTEND_URL not set
                return f"/auth/register?ref={obj.referral_code}"
        return None
    
    def get_monthly_stats(self, obj):
        current_month = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        monthly_data = ReferralEarning.objects.filter(
            agent=obj,
            created_at__gte=current_month
        ).aggregate(
            total_earnings=models.Sum('amount'),
            total_count=models.Count('id')
        )
        
        return {
            'current_month_earnings': monthly_data['total_earnings'] or 0,
            'current_month_referrals': monthly_data['total_count'] or 0
        }
    
    def get_earnings_by_type(self, obj):
        earnings = ReferralEarning.objects.filter(agent=obj).values('earning_type').annotate(
            total=models.Sum('amount'),
            count=models.Count('id')
        )
        return {
            item['earning_type']: {
                'total': item['total'],
                'count': item['count']
            } for item in earnings
        }
    
    
    def get_recent_referrals(self, obj):
        recent = User.objects.filter(
            agent_referred_by=obj
        ).order_by('-date_joined')[:5].values(
            'id', 'email', 'full_name', 'date_joined', 'is_agent', 'is_agent_active'
        )
        
        return [{
            'id': user['id'],
            'email': user['email'],
            'full_name': user['full_name'],
            'joined_at': user['date_joined'],
            'is_agent': user['is_agent'],
            'is_agent_active': user['is_agent_active']
        } for user in recent]
    
    def get_sub_agents_count(self, obj):
        """Get count of sub-agents under this super agent"""
        if obj.is_super_agent:
            return User.objects.filter(super_agent=obj, is_agent=True).count()
        return 0
    
    def get_super_agent_info(self, obj):
        """Get super agent information if this agent belongs to one"""
        if obj.super_agent:
            return {
                'id': obj.super_agent.id,
                'email': obj.super_agent.email,
                'full_name': obj.super_agent.full_name,
                'referral_code': obj.super_agent.referral_code,
                'joined_at': obj.super_agent_joined_at
            }
        return None
    
    def get_multi_level_stats(self, obj):
        """Get referral statistics - simplified for subscription-based system"""
        from .models import ReferralEarning
        
        # Get all earnings for this agent
        all_earnings = ReferralEarning.objects.filter(agent=obj)
        subscription_earnings = all_earnings.filter(earning_type='SUBSCRIPTION_PURCHASE')
        
        # Determine user type for earning percentage
        user_type = 'Regular User'
        if hasattr(obj, 'is_super_agent') and obj.is_super_agent:
            user_type = 'Super Agent'
        elif hasattr(obj, 'super_agent') and obj.super_agent:
            user_type = 'Sub Agent'
        
        stats = {
            'user_type': user_type,
            'total_subscription_earnings': float(subscription_earnings.aggregate(
                total=models.Sum('amount'))['total'] or 0),
            'subscription_conversions': subscription_earnings.count(),
            'total_referred_users': User.objects.filter(agent_referred_by=obj).count(),
            'active_referred_users': User.objects.filter(
                agent_referred_by=obj, is_active=True).count(),
            'referred_users_with_subscriptions': subscription_earnings.values(
                'referred_user').distinct().count(),
            'conversion_rate': 0
        }
        
        # Calculate conversion rate
        if stats['total_referred_users'] > 0:
            stats['conversion_rate'] = round(
                (stats['referred_users_with_subscriptions'] / stats['total_referred_users']) * 100, 1)
        
        return stats

class ReferralLinkPaymentSerializer(serializers.Serializer):
    payment_duration = serializers.IntegerField(min_value=1, help_text='Duration in months')
    payment_method = serializers.ChoiceField(
        choices=[('wallet', 'Wallet'), ('paystack', 'Paystack')],
        default='paystack'
    )
    callback_url = serializers.URLField(required=False, help_text='Callback URL for Paystack payment')
    payment_amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    def validate(self, attrs):
        try:
            # Calculate the payment amount based on duration and settings
            months = attrs['payment_duration']
            settings_obj = ReferralSettings.get_solo()
            monthly_rate = Decimal(settings_obj.monthly_rate)

            # Determine if this is an extension (eligible for discount)
            request = self.context.get('request') if hasattr(self, 'context') else None
            user = getattr(request, 'user', None)
            is_extension = False
            # Referral codes are now free - no extension discounts needed
            is_extension = False
            
            if False:  # Disabled - no extension discounts for free referral codes
                discount = Decimal(settings_obj.extension_discount_percent) / Decimal('100')
                effective_rate = (monthly_rate * (Decimal('1') - discount)).quantize(Decimal('1.00'))
            else:
                effective_rate = monthly_rate

            attrs['payment_amount'] = (effective_rate * Decimal(months)).quantize(Decimal('1.00'))
            
            # Require callback_url for Paystack payments
            if attrs.get('payment_method') == 'paystack' and not attrs.get('callback_url'):
                raise serializers.ValidationError({
                    'callback_url': 'Callback URL is required for Paystack payments.'
                })
            
            return attrs
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"ReferralLinkPaymentSerializer validation error: {str(e)}")
            raise serializers.ValidationError({
                'non_field_errors': [f'Validation error: {str(e)}']
            })

class RegistrationSerializer(CountryFieldMixin, serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    referral_code = serializers.CharField(required=False, write_only=True)
    country = CountryField(allow_blank=True)
    phone_number = PhoneNumberField()
    
    class Meta:
        model = User
        fields = ['email', 'password', 'username', 'full_name', 'title', 'company_name',
                 'country', 'phone_number', 'business_type', 'referral_code']
        extra_kwargs = {
            'password': {'write_only': True},
            'username': {'required': False},  # We'll use email as username
        }

    def validate_referral_code(self, value):
        if value:
            try:
                referring_agent = User.objects.get(
                    referral_code=value
                )
                # Referral codes are now free and never expire
                return value
            except User.DoesNotExist:
                raise serializers.ValidationError("Invalid or inactive referral code")
        return value

    def create(self, validated_data):
        referral_code = validated_data.pop('referral_code', None)
        username = validated_data.get('username', validated_data['email'])
        validated_data['username'] = username
        
        # Generate Atlas ID
        atlas_id = generate_unique_atlas_id(User)
        while User.objects.filter(atlas_id=atlas_id).exists():
            atlas_id = generate_unique_atlas_id(User)

        # Create user instance
        user = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            full_name=validated_data['full_name'],
            phone_number=validated_data['phone_number'],
            country=validated_data['country'],
            atlas_id=atlas_id,
            is_active=True
        )
        
        # Handle referral if code was provided
        if referral_code:
            referring_agent = User.objects.get(referral_code=referral_code)
            user.agent_referred_by = referring_agent
            user.save()
            
            # Create signup bonus earning for the agent
            ReferralEarning.objects.create(
                agent=referring_agent,
                referred_user=user,
                earning_type='SIGNUP',
                amount=1000,  # Adjust the signup bonus amount as needed
                description=f"Signup bonus for referring user {user.email}"
            )
        
        return user

class AgentUserRegistrationSerializer(serializers.ModelSerializer):
    """
    Serializer for registering users through agents.
    Similar to UserRegistrationSerializer but with additional validation for agent-based registration.
    """
    password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)
    atlas_id = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ['email', 'password', 'confirm_password', 'full_name', 'company_name', 'business_type', 'phone_number', 'country', 'state', 'atlas_id']
        extra_kwargs = {
            'phone_number': {'required': True},
            'country': {'required': True},
            'full_name': {'required': True},
            'company_name': {'required': True},
            'business_type': {'required': True},
            'state': {'required': False, 'allow_blank': True, 'allow_null': True}
        }

    def validate(self, data):
        # Password validation
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError({"password": "Passwords do not match"})
        
        # Email validation
        email = data.get('email')
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError({"email": "User with this email already exists"})
        
        # Remove confirm_password from the data as we don't need it for creation
        data.pop('confirm_password')
        return data

    def create(self, validated_data):
        # Generate Atlas ID
        atlas_id = generate_unique_atlas_id(User)
        while User.objects.filter(atlas_id=atlas_id).exists():
            atlas_id = generate_unique_atlas_id(User)

        # Create user instance
        user = User.objects.create_user(
            username=validated_data['email'],  # Use email as username
            email=validated_data['email'],
            password=validated_data['password'],
            full_name=validated_data['full_name'],
            company_name=validated_data['company_name'],
            business_type=validated_data['business_type'],
            phone_number=validated_data['phone_number'],
            country=validated_data['country'],
            atlas_id=atlas_id,
            is_active=True
        )
        
        # Set state separately if provided
        if validated_data.get('state'):
            user.state = validated_data['state']
            user.save()
        return user