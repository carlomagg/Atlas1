from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from .models import Permission, Role, UserRole, ContactAdmin, QuickGuide
from accounts.serializers import UserSerializer
from django.db import transaction
from accounts.models import PreRegistration
from django.utils import timezone
from accounts.utils import generate_unique_atlas_id
from transactions.models import SubscriptionPackage, DailyBoosterPackage
from products.models import Product
import random
import string

User = get_user_model()

def generate_otp():
    return ''.join(random.choices(string.digits, k=4))

class PermissionSerializer(serializers.ModelSerializer):
    """
    Serializer for the Permission model (read-only).
    Permissions can only be created by developers via code/migrations.
    """
    
    class Meta:
        model = Permission
        fields = ['id', 'name', 'codename', 'description', 'category', 'created_at', 'updated_at']
        read_only_fields = ['id', 'name', 'codename', 'description', 'category', 'created_at', 'updated_at']


class PermissionListSerializer(serializers.ModelSerializer):
    """Simplified serializer for listing permissions."""
    
    class Meta:
        model = Permission
        fields = ['id', 'name', 'codename', 'category']


class RoleSerializer(serializers.ModelSerializer):
    """Serializer for the Role model."""
    permissions = PermissionSerializer(many=True, read_only=True)
    permission_ids = serializers.PrimaryKeyRelatedField(
        source='permissions',
        queryset=Permission.objects.all(),
        many=True,
        write_only=True,
        required=False
    )
    
    class Meta:
        model = Role
        fields = ['id', 'name', 'description', 'is_system_role', 'permissions', 'permission_ids']
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_name(self, value):
        """Prevent modification of system role names."""
        if self.instance and self.instance.is_system_role and self.instance.name != value:
            raise serializers.ValidationError("Cannot change the name of a system role.")
        return value
        
    def create(self, validated_data):
        permissions = validated_data.pop('permissions', [])
        role = Role.objects.create(**validated_data)
        if permissions:
            role.permissions.set(permissions)
        return role
        
    def update(self, instance, validated_data):
        permissions = validated_data.pop('permissions', None)
        # Update standard fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        # Update permissions if provided
        if permissions is not None:
            instance.permissions.set(permissions)
        
        return instance


class RoleListSerializer(serializers.ModelSerializer):
    """Simplified serializer for listing roles."""
    permission_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Role
        fields = ['id', 'name', 'description', 'permission_count', 'is_system_role']
    
    def get_permission_count(self, obj):
        return obj.permissions.count()


class UserRoleSerializer(serializers.ModelSerializer):
    """Serializer for assigning roles to users."""
    user_email = serializers.EmailField(write_only=True)
    role_id = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),
        write_only=True
    )
    user = UserSerializer(read_only=True)
    role = RoleListSerializer(read_only=True)
    assigned_by = UserSerializer(read_only=True)
    
    class Meta:
        model = UserRole
        fields = ['id', 'user', 'user_email', 'role', 'role_id', 'assigned_by', 
                 'effective_from', 'effective_until', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'user', 'role', 'assigned_by', 'created_at', 'updated_at']
    
    def validate_user_email(self, value):
        try:
            User.objects.get(email=value)
            return value
        except User.DoesNotExist:
            raise serializers.ValidationError(f"No user found with email: {value}")
    
    def create(self, validated_data):
        user_email = validated_data.pop('user_email')
        role = validated_data.pop('role_id')
        user = User.objects.get(email=user_email)
        
        # Get the user who is assigning the role
        assigned_by = self.context['request'].user
        
        # Check if this role-user combination already exists
        if UserRole.objects.filter(user=user, role=role).exists():
            raise serializers.ValidationError(f"User already has this role assigned.")
        
        user_role = UserRole.objects.create(
            user=user,
            role=role,
            assigned_by=assigned_by,
            **validated_data
        )
        
        return user_role


class AdminUserCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating admin users."""
    password = serializers.CharField(write_only=True, required=True)
    confirm_password = serializers.CharField(write_only=True, required=True)
    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),
        many=True,
        write_only=True,
        required=False
    )
    
    class Meta:
        model = User
        fields = ['email', 'username', 'password', 'confirm_password', 'full_name', 
                 'title', 'company_name', 'country', 'phone_number', 'business_type', 'role_ids']
    
    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        # Relax phone validation; rely on model/field normalization
        return attrs
    
    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop('confirm_password')
        roles = validated_data.pop('role_ids', [])
        
        # Set is_admin flag
        validated_data['is_admin'] = True
        
        # Generate a unique Atlas ID
        atlas_id = generate_unique_atlas_id(User)
        
        # Create the user
        user = User.objects.create_user(
            atlas_id=atlas_id,
            **validated_data
        )
        
        # Assign roles to the user
        assigned_by = self.context['request'].user
        for role in roles:
            UserRole.objects.create(
                user=user,
                role=role,
                assigned_by=assigned_by,
                is_active=True
            )
        
        return user


class UserCreatedByAdminSerializer(serializers.ModelSerializer):
    """Serializer for users created by admin."""
    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),
        many=True,
        write_only=True,
        required=False
    )
    
    class Meta:
        model = User
        fields = ['email', 'username', 'full_name', 'title', 'company_name', 
                 'country', 'phone_number', 'business_type', 'role_ids']
    
    @transaction.atomic
    def create(self, validated_data):
        roles = validated_data.pop('role_ids', [])
        email = validated_data.get('email')
        
        # Generate temporary password
        temp_password = ''.join(random.choices(string.ascii_letters + string.digits, k=12))
        
        # Generate a unique Atlas ID
        atlas_id = generate_unique_atlas_id(User)
        
        # Create user with temporary password
        user = User.objects.create_user(
            **validated_data,
            password=temp_password,
            is_email_verified=False,  # User will need to verify email
            atlas_id=atlas_id
        )
        
        # Create pre-registration record for email verification
        otp = generate_otp()
        PreRegistration.objects.create(
            email=email,
            otp=otp,
            otp_created_at=timezone.now(),
            is_verified=False
        )
        
        # Assign any roles if specified
        assigned_by = self.context['request'].user
        for role in roles:
            UserRole.objects.create(
                user=user,
                role=role,
                assigned_by=assigned_by,
                is_active=True
            )
        
        # Return both user and temporary info for email sending
        user.temp_password = temp_password
        user.otp = otp
        
        return user


class UserToAdminSerializer(serializers.Serializer):
    """Serializer for converting regular users to admin users."""
    user_email = serializers.EmailField()
    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),
        many=True,
        required=True
    )
    
    def validate_user_email(self, value):
        try:
            user = User.objects.get(email=value)
            if user.is_admin:
                raise serializers.ValidationError("User is already an admin")
            return value
        except User.DoesNotExist:
            raise serializers.ValidationError(f"No user found with email: {value}")
    
    @transaction.atomic
    def save(self):
        user_email = self.validated_data['user_email']
        roles = self.validated_data['role_ids']
        assigned_by = self.context['request'].user
        
        # Get the user and update is_admin flag
        user = User.objects.get(email=user_email)
        user.is_admin = True
        user.save()
        
        # Assign roles to the user
        for role in roles:
            UserRole.objects.create(
                user=user,
                role=role,
                assigned_by=assigned_by,
                is_active=True
            )
        
        return user


class UserPermissionsSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    permissions = serializers.ListField(
        child=serializers.CharField(),
        read_only=True
    )
    roles = serializers.ListField(
        child=serializers.CharField(),
        read_only=True
    )


class ContactAdminSerializer(serializers.ModelSerializer):
    """Serializer for ContactAdmin model - handles contact form submissions"""
    business_purposes_display = serializers.ReadOnlyField()
    
    class Meta:
        model = ContactAdmin
        fields = [
            'id', 'business_purposes', 'business_purposes_display',
            'full_name', 'company_name', 'email_address', 'country_region',
            'comments', 'status', 'admin_response', 'admin_responder',
            'responded_at', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'status', 'admin_response', 'admin_responder', 
            'responded_at', 'created_at', 'updated_at'
        ]
    
    def validate_business_purposes(self, value):
        """Validate that business purposes are from the allowed choices"""
        if not value:
            raise serializers.ValidationError("At least one business purpose must be selected.")
        
        valid_choices = [choice[0] for choice in ContactAdmin.BUSINESS_PURPOSE_CHOICES]
        for purpose in value:
            if purpose not in valid_choices:
                raise serializers.ValidationError(f"'{purpose}' is not a valid business purpose.")
        
        return value
    
    def validate_email_address(self, value):
        """Validate email format"""
        if not value:
            raise serializers.ValidationError("Email address is required.")
        return value.lower()


class ContactAdminResponseSerializer(serializers.ModelSerializer):
    """Serializer for admin responses to contact submissions"""
    admin_responder_name = serializers.CharField(source='admin_responder.get_full_name', read_only=True)
    
    class Meta:
        model = ContactAdmin
        fields = [
            'id', 'status', 'admin_response', 'admin_responder', 
            'admin_responder_name', 'responded_at'
        ]
        read_only_fields = ['id', 'admin_responder', 'admin_responder_name', 'responded_at']
    
    def update(self, instance, validated_data):
        """Update contact submission with admin response"""
        if 'admin_response' in validated_data:
            instance.admin_response = validated_data['admin_response']
            instance.admin_responder = self.context['request'].user
            instance.responded_at = timezone.now()
        
        if 'status' in validated_data:
            instance.status = validated_data['status']
        
        instance.save()
        return instance


class QuickGuideSerializer(serializers.ModelSerializer):
    """Serializer for Quick Guide model with full details."""
    
    created_by_name = serializers.CharField(source='created_by.company_name', read_only=True)
    updated_by_name = serializers.CharField(source='updated_by.company_name', read_only=True)
    file_url = serializers.ReadOnlyField()
    file_extension = serializers.ReadOnlyField()
    formatted_file_size = serializers.ReadOnlyField()
    guide_type_display = serializers.CharField(source='get_guide_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    file_type_display = serializers.CharField(source='get_file_type_display', read_only=True)
    tags_list = serializers.ReadOnlyField()
    
    class Meta:
        model = QuickGuide
        fields = [
            'id', 'title', 'description', 'guide_type', 'guide_type_display',
            'file', 'file_url', 'file_type', 'file_type_display', 'file_size', 
            'formatted_file_size', 'original_filename', 'file_extension',
            'order', 'tags', 'tags_list', 'status', 'status_display', 'is_featured', 
            'is_beginner_friendly', 'view_count', 'download_count',
            'created_by', 'created_by_name', 'updated_by', 'updated_by_name',
            'created_at', 'updated_at', 'published_at'
        ]
        read_only_fields = [
            'id', 'view_count', 'download_count', 'created_by', 'updated_by',
            'created_at', 'updated_at', 'file_size', 'original_filename'
        ]
    
    def create(self, validated_data):
        """Create a new quick guide with admin tracking."""
        validated_data['created_by'] = self.context['request'].user
        
        # Set published_at if status is published
        if validated_data.get('status') == 'published':
            validated_data['published_at'] = timezone.now()
        
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        """Update quick guide with admin tracking."""
        validated_data['updated_by'] = self.context['request'].user
        
        # Set published_at if status is being changed to published
        if (validated_data.get('status') == 'published' and 
            instance.status != 'published'):
            validated_data['published_at'] = timezone.now()
        
        return super().update(instance, validated_data)


class QuickGuideListSerializer(serializers.ModelSerializer):
    """Simplified serializer for listing quick guides."""
    
    created_by_name = serializers.CharField(source='created_by.company_name', read_only=True)
    file_url = serializers.ReadOnlyField()
    formatted_file_size = serializers.ReadOnlyField()
    guide_type_display = serializers.CharField(source='get_guide_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    file_type_display = serializers.CharField(source='get_file_type_display', read_only=True)
    tags_list = serializers.ReadOnlyField()
    
    class Meta:
        model = QuickGuide
        fields = [
            'id', 'title', 'description', 'guide_type', 'guide_type_display',
            'file_url', 'file_type', 'file_type_display', 'formatted_file_size',
            'order', 'tags_list', 'status', 'status_display', 'is_featured', 'is_beginner_friendly',
            'view_count', 'download_count', 'created_by_name', 'created_at', 'updated_at'
        ]


class QuickGuidePublicSerializer(serializers.ModelSerializer):
    """Public serializer for quick guides (for non-admin users)."""
    
    file_url = serializers.ReadOnlyField()
    formatted_file_size = serializers.ReadOnlyField()
    guide_type_display = serializers.CharField(source='get_guide_type_display', read_only=True)
    file_type_display = serializers.CharField(source='get_file_type_display', read_only=True)
    tags_list = serializers.ReadOnlyField()
    
    class Meta:
        model = QuickGuide
        fields = [
            'id', 'title', 'description', 'guide_type', 'guide_type_display',
            'file_url', 'file_type', 'file_type_display', 'formatted_file_size',
            'order', 'tags_list', 'is_featured', 'is_beginner_friendly',
            'view_count', 'created_at'
        ]


class QuickGuideCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating quick guides with file upload."""
    
    class Meta:
        model = QuickGuide
        fields = [
            'title', 'description', 'guide_type', 'file', 'file_type',
            'order', 'tags', 'status', 'is_featured', 'is_beginner_friendly'
        ]
    
    def create(self, validated_data):
        """Create quick guide with file metadata extraction."""
        validated_data['created_by'] = self.context['request'].user
        
        # Set published_at if status is published
        if validated_data.get('status') == 'published':
            validated_data['published_at'] = timezone.now()
        
        # Extract file metadata if file is provided
        file_field = validated_data.get('file')
        if file_field and hasattr(file_field, 'name'):
            validated_data['original_filename'] = file_field.name
            if hasattr(file_field, 'size'):
                validated_data['file_size'] = file_field.size
        
        return super().create(validated_data)


class QuickGuideStatsSerializer(serializers.Serializer):
    """Serializer for Quick Guide statistics."""
    
    total_guides = serializers.IntegerField()
    published_guides = serializers.IntegerField()
    draft_guides = serializers.IntegerField()
    archived_guides = serializers.IntegerField()
    featured_guides = serializers.IntegerField()
    total_views = serializers.IntegerField()
    total_downloads = serializers.IntegerField()
    guides_by_type = serializers.DictField()
    recent_guides = QuickGuideListSerializer(many=True)


class AdminRegistrationSerializer(serializers.Serializer):
    """
    Serializer for registering new admin users.
    Super admins or admins with permission can create new admins with email and role assignment.
    """
    email = serializers.EmailField(required=True)
    full_name = serializers.CharField(required=True, max_length=255)
    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),
        many=True,
        required=True,
        help_text="List of role IDs to assign to the new admin"
    )
    
    # Optional fields with defaults
    title = serializers.ChoiceField(
        choices=User.TITLE_CHOICES,
        default='MR',
        required=False
    )
    company_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    country = serializers.CharField(default='NG', required=False)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    business_type = serializers.ChoiceField(
        choices=User.BUSINESS_TYPES,
        default='SERVICE_PROVIDER',
        required=False
    )
    
    def validate_email(self, value):
        """Validate that email doesn't already exist"""
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value.lower()
    
    def validate_role_ids(self, value):
        """Validate that at least one role is provided"""
        if not value:
            raise serializers.ValidationError("At least one role must be assigned to the admin.")
        return value
    
    @transaction.atomic
    def create(self, validated_data):
        """Create new admin user with assigned roles"""
        roles = validated_data.pop('role_ids')
        email = validated_data.get('email')
        
        # Generate temporary password (12 characters)
        temp_password = ''.join(random.choices(string.ascii_letters + string.digits + string.punctuation, k=12))
        
        # Generate unique Atlas ID
        atlas_id = generate_unique_atlas_id(User)
        
        # Set username to email
        validated_data['username'] = email
        
        # Create admin user
        user = User.objects.create_user(
            **validated_data,
            password=temp_password,
            atlas_id=atlas_id,
            is_admin=True,
            is_staff=True,
            is_email_verified=True  # Admin accounts are pre-verified
        )
        
        # Assign roles to the admin
        assigned_by = self.context['request'].user
        for role in roles:
            UserRole.objects.create(
                user=user,
                role=role,
                assigned_by=assigned_by,
                is_active=True
            )
        
        # Store temporary password for email sending
        user.temp_password = temp_password
        user.assigned_roles = roles
        
        return user


class AdminSubscriptionPurchaseSerializer(serializers.Serializer):
    """Serializer for admin to purchase subscription for users"""
    user_id = serializers.IntegerField()
    package_id = serializers.IntegerField()
    payment_method = serializers.ChoiceField(choices=['wallet', 'paystack'], default='wallet')
    callback_url = serializers.URLField(required=False)

    def validate_user_id(self, value):
        try:
            user = User.objects.get(id=value)
            return value
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid user ID")

    def validate_package_id(self, value):
        try:
            package = SubscriptionPackage.objects.get(id=value, is_active=True)
            return value
        except SubscriptionPackage.DoesNotExist:
            raise serializers.ValidationError("Invalid or inactive subscription package")


class AdminDailyBoosterPurchaseSerializer(serializers.Serializer):
    """Serializer for admin to purchase daily booster for users"""
    user_id = serializers.IntegerField()
    product_id = serializers.IntegerField()
    package_id = serializers.IntegerField()
    payment_method = serializers.ChoiceField(choices=['wallet', 'paystack'], default='wallet')
    callback_url = serializers.URLField(required=False)

    def validate_user_id(self, value):
        try:
            user = User.objects.get(id=value)
            return value
        except User.DoesNotExist:
            raise serializers.ValidationError("Invalid user ID")

    def validate_product_id(self, value):
        try:
            product = Product.objects.get(id=value)
            return value
        except Product.DoesNotExist:
            raise serializers.ValidationError("Invalid product ID")

    def validate_package_id(self, value):
        try:
            package = DailyBoosterPackage.objects.get(id=value, is_active=True)
            return value
        except DailyBoosterPackage.DoesNotExist:
            raise serializers.ValidationError("Invalid or inactive daily booster package")

    def validate(self, data):
        """Validate that the product belongs to the user"""
        try:
            user = User.objects.get(id=data['user_id'])
            product = Product.objects.get(id=data['product_id'])
            
            if product.created_by != user:
                raise serializers.ValidationError("Product does not belong to the specified user")
        except (User.DoesNotExist, Product.DoesNotExist):
            pass  # Individual field validation will catch these
        
        return data