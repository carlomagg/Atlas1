from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from phonenumber_field.serializerfields import PhoneNumberField
from django_countries.serializers import CountryFieldMixin
from .models import PreRegistration, AgentApplication, BusinessVerification, BusinessOwner
from .utils import generate_unique_atlas_id
import phonenumbers

User = get_user_model()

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
            raise serializers.ValidationError({
                "password": "The passwords you entered don't match. Please try again."
            })
        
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
                        "phone_number": f"The phone number's country code ({phone_country}) doesn't match your selected country ({selected_country}). Please use a phone number from your selected country."
                    })
        except phonenumbers.NumberParseException:
            raise serializers.ValidationError({
                "phone_number": "Please enter a valid phone number with country code (e.g., +1234567890)."
            })
        except Exception as e:
            raise serializers.ValidationError({
                "phone_number": "Please enter a valid phone number for your selected country."
            })
        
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
    
    class Meta:
        model = User
        fields = ('id', 'email', 'atlas_id', 'title', 'full_name', 'company_name', 
                  'country', 'phone_number', 'business_type', 'is_email_verified',
                  'is_active', 'date_joined', 'last_login', 'is_agent', 'is_agent_active',
                  'agent_approved_at', 'business_verification_status', 'business_verified_at',
                  'profile_image', 'profile_image_url', 'website', 'member_status', 'backup_email', 
                  'alternative_email', 'department', 'social_media_contact', 'position')
        read_only_fields = ('id', 'email', 'atlas_id', 'date_joined', 'last_login',
                           'is_agent', 'is_agent_active', 'agent_approved_at',
                           'business_verification_status', 'business_verified_at',
                           'profile_image_url')
    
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
    
    class Meta:
        model = User
        fields = ('id', 'atlas_id', 'full_name', 'company_name', 'country', 
                 'business_type', 'is_agent', 'is_agent_active', 
                 'business_verification_status', 'profile_image_url',
                 'phone_number', 'email', 'address', 'website')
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

class UpdateUserSerializer(UserSerializer):
    """
    Serializer for updating user profile information.
    """
    class Meta(UserSerializer.Meta):
        fields = ('title', 'full_name', 'company_name', 'country', 'phone_number', 
                 'business_type', 'profile_image', 'website', 'backup_email', 'alternative_email',
                 'department', 'social_media_contact', 'position')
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
    class Meta:
        model = BusinessOwner
        fields = [
            'ownership_percentage', 'phone_number', 'date_of_birth', 
            'country_of_citizenship', 'national_id_number', 'country_of_residence',
            'home_address', 'state', 'relationship_to_company', 'local_government',
            'city', 'photo_id'
        ]

class BusinessVerificationSerializer(serializers.ModelSerializer):
    """
    Serializer for submitting a business verification application
    """
    owners = BusinessOwnerSerializer(many=True, required=False)
    certificate_of_incorporation = serializers.FileField(required=True)
    photo_id = serializers.FileField(required=True)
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
    ])
    
    # Define choices to match frontend radio button values
    ownership_status = serializers.ChoiceField(choices=[
        ('YES_25_OR_MORE', 'Yes, at least one person owns 25% or more of this company'),
        ('NO_25_OR_MORE', 'No, no one owns 25% or more of the company'),
    ])
    
    # Define choices for applicant ownership dropdown
    are_you_an_owner_of_this_business = serializers.ChoiceField(choices=[
        ('OWN_25_OR_MORE', 'Yes, I own 25% or more'),
        ('OWN_LESS_THAN_25', 'Yes, I own less than 25%'),
        ('NOT_OWNER', 'No, I am not the owner'),
    ])
    
    class Meta:
        model = BusinessVerification
        fields = [
            # Business Details
            'company_legal_name', 'industry',
            # Business Address
            'company_address', 'state', 'local_government', 'city',
            # Organization Details
            'products_description',
            # Incorporation Details
            'company_registration_number', 'incorporation_type', 'certificate_of_incorporation',
            # Applicant Details
            'are_you_an_owner_of_this_business', 'relationship_to_company', 'date_of_birth',
            'country_of_citizenship', 'national_id_number', 'country_of_residence',
            'home_address', 'applicant_state', 'applicant_local_government', 'applicant_city',
            'photo_id',
            # Ownership
            'has_ownership_25_percent', 'ownership_status',
            # Owner details
            'owners'
        ]
    
    def create(self, validated_data):
        # Extract owners data if present
        owners_data = validated_data.pop('owners', [])
        
        # Set user from context
        user = self.context['request'].user
        validated_data['user'] = user
        
        # Update user's verification status to PENDING
        user.business_verification_status = 'PENDING'
        user.save()
        
        # Set has_ownership_25_percent based on ownership_status
        if validated_data.get('ownership_status') == 'YES_25_OR_MORE':
            validated_data['has_ownership_25_percent'] = True
        else:
            validated_data['has_ownership_25_percent'] = False
        
        # Create the verification record
        verification = BusinessVerification.objects.create(**validated_data)
        
        # Create the business owners
        for owner_data in owners_data:
            BusinessOwner.objects.create(
                business_verification=verification,
                **owner_data
            )
        
        return verification
    
    def to_representation(self, instance):
        """Add certificate and photo URLs to the response"""
        representation = super().to_representation(instance)
        
        # Add URLs for file fields if they exist
        if instance.certificate_of_incorporation:
            representation['certificate_of_incorporation_url'] = instance.certificate_of_incorporation.url
        
        if instance.photo_id:
            representation['photo_id_url'] = instance.photo_id.url
        
        # Include owner details with photo URLs
        owners_data = []
        for owner in instance.owners.all():
            owner_data = BusinessOwnerSerializer(owner).data
            if owner.photo_id:
                owner_data['photo_id_url'] = owner.photo_id.url
            owners_data.append(owner_data)
        
        representation['owners'] = owners_data
        
        return representation

class BusinessOwnerDetailSerializer(serializers.ModelSerializer):
    """
    Serializer for displaying additional business owners details
    """
    photo_id = serializers.SerializerMethodField()
    
    class Meta:
        model = BusinessOwner
        fields = '__all__'
    
    def get_photo_id(self, obj):
        if obj.photo_id:
            return obj.photo_id.url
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
            return obj.certificate_of_incorporation.url
        return None
    
    def get_photo_id_url(self, obj):
        if obj.photo_id:
            return obj.photo_id.url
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
    
    class Meta:
        model = User
        fields = [
            'email', 'username', 'password', 'confirm_password', 'full_name',
            'title', 'company_name', 'country', 'phone_number', 'business_type'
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
                        "phone_number": f"The phone number's country code ({phone_country}) doesn't match your selected country ({selected_country}). Please use a phone number from your selected country."
                    })
        except phonenumbers.NumberParseException:
            raise serializers.ValidationError({
                "phone_number": "Please enter a valid phone number with country code (e.g., +1234567890)."
            })
        except Exception as e:
            raise serializers.ValidationError({
                "phone_number": "Please enter a valid phone number for your selected country."
            })
        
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