from rest_framework import serializers
from .models import Company, CompanyCertificate, CompanyBlogAward, ProductionSite, StorageSite, Exhibition, AboutUsMedia, CompanyAddress, CompanySubsidiary


class CompanyCertificateSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = CompanyCertificate
        fields = ['id', 'file', 'url', 'title', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class CompanyBlogAwardSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = CompanyBlogAward
        fields = ['id', 'file', 'url', 'title', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class ProductionSiteSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = ProductionSite
        fields = ['id', 'file', 'url', 'name', 'description', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class StorageSiteSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = StorageSite
        fields = ['id', 'file', 'url', 'name', 'description', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class ExhibitionSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    class Meta:
        model = Exhibition
        fields = ['id', 'file', 'url', 'name', 'description', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None


class AboutUsMediaSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField(read_only=True)
    file_type = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    
    class Meta:
        model = AboutUsMedia
        fields = ['id', 'file', 'url', 'file_type', 'title', 'description', 'order', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

    def get_url(self, obj):
        try:
            return obj.file.url if obj.file else None
        except Exception:
            return None
    
    def validate(self, data):
        """
        Ensure file is provided and file_type will be auto-detected if not provided
        """
        if not data.get('file'):
            raise serializers.ValidationError({"file": "This field is required."})
        
        # file_type will be auto-detected in the model's save method if not provided
        return data


class CompanyAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyAddress
        fields = [
            'id', 'country', 'state_region', 'city', 'street_address', 'postal_code',
            'phone_number', 'email', 'latitude', 'longitude', 'is_head_office',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate(self, attrs):
        # Ensure at least one of street/city/state/country is present for meaningful address
        if not any([
            attrs.get('street_address'), attrs.get('city'), attrs.get('state_region'), attrs.get('country')
        ]):
            raise serializers.ValidationError("Provide at least one of street_address, city, state_region, or country")
        return attrs


class CompanySerializer(serializers.ModelSerializer):
    certificates = CompanyCertificateSerializer(many=True, read_only=True)
    blog_awards = CompanyBlogAwardSerializer(many=True, read_only=True)
    production_sites = ProductionSiteSerializer(many=True, read_only=True)
    storage_sites = StorageSiteSerializer(many=True, read_only=True)
    exhibitions = ExhibitionSerializer(many=True, read_only=True)
    about_us_media = AboutUsMediaSerializer(many=True, read_only=True)
    company_image_url = serializers.SerializerMethodField(read_only=True)
    company_cover_photo_url = serializers.SerializerMethodField(read_only=True)
    company_logo_url = serializers.SerializerMethodField(read_only=True)

    addresses = CompanyAddressSerializer(many=True, read_only=True)
    head_office = serializers.SerializerMethodField(read_only=True)
    subsidiaries = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            'id', 'user',
            'company_name', 'company_image', 'company_cover_photo', 'company_logo',
            'company_image_url', 'company_cover_photo_url', 'company_logo_url',
            'about_us', 'about_us_media', 'why_choose_us', 'year_of_establishment', 'number_of_employees',
            'annual_turnover', 'brand_name', 'website', 'company_capacity', 'certificates',
            'blog_awards', 'additional_info', 'questions_and_answers', 'others',
            'address_country', 'address_state', 'address_city', 'street', 'addresses', 'head_office',
            'production_sites', 'storage_sites', 'exhibitions', 'subsidiaries', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']

    def get_company_image_url(self, obj):
        try:
            return obj.company_image.url if obj.company_image else None
        except Exception:
            return None

    def get_company_cover_photo_url(self, obj):
        try:
            return obj.company_cover_photo.url if obj.company_cover_photo else None
        except Exception:
            return None

    def get_company_logo_url(self, obj):
        try:
            return obj.company_logo.url if obj.company_logo else None
        except Exception:
            return None

    def get_head_office(self, obj):
        addr = obj.addresses.filter(is_head_office=True).first()
        if not addr:
            addr = obj.addresses.first()
        return CompanyAddressSerializer(addr).data if addr else None

    def get_subsidiaries(self, obj):
        """Get active subsidiaries for this company"""
        subsidiaries = obj.subsidiaries.filter(is_active=True).order_by('-is_featured', '-created_at')
        return CompanySubsidiaryListSerializer(subsidiaries, many=True, context=self.context).data


class CompanyCreateUpdateSerializer(serializers.ModelSerializer):
    addresses = serializers.ListField(
        child=serializers.DictField(), write_only=True, required=False,
        help_text="Optional: full list of company addresses to upsert (replace-all)."
    )
    
    class Meta:
        model = Company
        fields = [
            'company_name', 'company_image', 'company_cover_photo', 'company_logo',
            'about_us', 'why_choose_us', 'year_of_establishment', 'number_of_employees',
            'annual_turnover', 'brand_name', 'website', 'company_capacity',
            'additional_info', 'questions_and_answers', 'others',
            'address_country', 'address_state', 'address_city', 'street', 'addresses'
        ]

    def create(self, validated_data):
        addresses_payload = validated_data.pop('addresses', None)
        user = self.context['request'].user
        company, _ = Company.objects.update_or_create(user=user, defaults=validated_data)
        
        # Handle addresses if provided
        if addresses_payload is not None:
            self._upsert_addresses(company, addresses_payload)
        
        return company

    def update(self, instance, validated_data):
        addresses_payload = validated_data.pop('addresses', None)
        
        # Debug logging
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"CompanyCreateUpdateSerializer.update called with addresses_payload: {addresses_payload}")
        
        try:
            # Update company fields
            for attr, value in validated_data.items():
                setattr(instance, attr, value)
            instance.save()
            
            # Handle addresses if provided
            if addresses_payload is not None:
                logger.info(f"Processing {len(addresses_payload)} addresses")
                self._upsert_addresses(instance, addresses_payload)
            else:
                logger.info("No addresses payload provided")
            
            return instance
            
        except Exception as e:
            logger.error(f"Error updating company {instance.id}: {str(e)}")
            # Re-raise with more context
            if "unique_head_office_per_company" in str(e):
                raise serializers.ValidationError({
                    "addresses": ["Only one address can be marked as head office per company."]
                })
            elif "addresses" in str(e).lower():
                raise serializers.ValidationError({
                    "addresses": [f"Address validation error: {str(e)}"]
                })
            else:
                raise serializers.ValidationError({
                    "non_field_errors": [f"Database integrity error occurred: {str(e)}"]
                })
    
    def _upsert_addresses(self, company, addresses_payload):
        """Handle address upsert logic with proper head office constraint handling"""
        import logging
        from django.db import transaction
        logger = logging.getLogger(__name__)
        logger.info(f"_upsert_addresses called with {len(addresses_payload)} addresses for company {company.id}")
        
        # Pre-process addresses to handle head office constraint
        head_office_count = sum(1 for item in addresses_payload if item.get('is_head_office', False))
        logger.info(f"Found {head_office_count} addresses marked as head office")
        
        # Ensure exactly one head office
        if head_office_count == 0 and addresses_payload:
            # No head office specified, make the first one head office
            addresses_payload[0]['is_head_office'] = True
            logger.info("No head office specified, setting first address as head office")
        elif head_office_count > 1:
            # Multiple head offices specified, keep only the first one
            head_office_found = False
            for item in addresses_payload:
                if item.get('is_head_office', False):
                    if head_office_found:
                        item['is_head_office'] = False
                        logger.info("Removed duplicate head office flag")
                    else:
                        head_office_found = True
        
        # Validate each address dict using CompanyAddressSerializer
        valid_items = []
        for i, item in enumerate(addresses_payload):
            logger.info(f"Processing address {i}: {item}")
            # Allow id in payload for updates
            address_id = item.get('id')
            if address_id:
                try:
                    addr_obj = CompanyAddress.objects.get(id=address_id, company=company)
                    logger.info(f"Found existing address {address_id}")
                except CompanyAddress.DoesNotExist:
                    # Ignore unknown ids to prevent cross-company updates
                    addr_obj = None
                    logger.info(f"Address {address_id} not found, creating new")
            else:
                addr_obj = None
                logger.info("Creating new address (no id provided)")

            serializer = CompanyAddressSerializer(instance=addr_obj, data=item, partial=bool(addr_obj))
            if serializer.is_valid():
                valid_items.append((addr_obj, serializer))
                logger.info(f"Address {i} validated successfully")
            else:
                logger.error(f"Address {i} validation failed: {serializer.errors}")
                raise serializers.ValidationError(serializer.errors)

        # Use transaction to ensure atomicity and handle constraint properly
        with transaction.atomic():
            # First, temporarily unset all head offices for this company to avoid constraint violations
            CompanyAddress.objects.filter(company=company, is_head_office=True).update(is_head_office=False)
            logger.info("Temporarily unset all existing head offices")
            
            # Apply changes: create/update provided items, then delete removed ones (replace-all semantics)
            kept_ids = []
            head_office_set = False
            
            for addr_obj, serializer in valid_items:
                # Save the address
                if addr_obj is None:
                    new_addr = serializer.save(company=company)
                    kept_ids.append(new_addr.id)
                    logger.info(f"Created new address {new_addr.id}")
                    
                    # Handle head office setting
                    if serializer.validated_data.get('is_head_office', False) and not head_office_set:
                        new_addr.is_head_office = True
                        new_addr.save()
                        head_office_set = True
                        logger.info(f"Set address {new_addr.id} as head office")
                else:
                    updated_addr = serializer.save()
                    kept_ids.append(updated_addr.id)
                    logger.info(f"Updated address {updated_addr.id}")
                    
                    # Handle head office setting
                    if serializer.validated_data.get('is_head_office', False) and not head_office_set:
                        updated_addr.is_head_office = True
                        updated_addr.save()
                        head_office_set = True
                        logger.info(f"Set address {updated_addr.id} as head office")

            # Delete addresses not present in the new list
            if kept_ids:
                deleted_count = CompanyAddress.objects.filter(company=company).exclude(id__in=kept_ids).count()
                CompanyAddress.objects.filter(company=company).exclude(id__in=kept_ids).delete()
                logger.info(f"Deleted {deleted_count} old addresses, kept {len(kept_ids)} addresses")
            else:
                # If an empty list was provided, remove all addresses
                deleted_count = CompanyAddress.objects.filter(company=company).count()
                CompanyAddress.objects.filter(company=company).delete()
                logger.info(f"Deleted all {deleted_count} addresses (empty list provided)")
            
            # Ensure at least one address is head office if any addresses exist
            if kept_ids and not head_office_set:
                first_addr = CompanyAddress.objects.filter(company=company, id__in=kept_ids).first()
                if first_addr:
                    first_addr.is_head_office = True
                    first_addr.save()
                    logger.info(f"Set first remaining address {first_addr.id} as head office")


class CompanySubsidiaryListSerializer(serializers.ModelSerializer):
    """Serializer for listing subsidiaries with basic information"""
    logo_url = serializers.SerializerMethodField(read_only=True)
    cover_image_url = serializers.SerializerMethodField(read_only=True)
    parent_company_name = serializers.CharField(source='parent_company.company_name', read_only=True)
    
    class Meta:
        model = CompanySubsidiary
        fields = [
            'id', 'name', 'slug', 'description', 'tagline', 'logo_url', 'cover_image_url',
            'parent_company_name', 'is_active', 'is_featured', 'product_count', 
            'view_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'slug', 'product_count', 'view_count', 'created_at', 'updated_at']
    
    def get_logo_url(self, obj):
        try:
            return obj.logo.url if obj.logo else None
        except Exception:
            return None
    
    def get_cover_image_url(self, obj):
        try:
            return obj.cover_image.url if obj.cover_image else None
        except Exception:
            return None


class CompanySubsidiaryDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for subsidiary with all information"""
    logo_url = serializers.SerializerMethodField(read_only=True)
    cover_image_url = serializers.SerializerMethodField(read_only=True)
    brand_image_url = serializers.SerializerMethodField(read_only=True)
    parent_company_name = serializers.CharField(source='parent_company.company_name', read_only=True)
    parent_company_id = serializers.IntegerField(source='parent_company.id', read_only=True)
    
    class Meta:
        model = CompanySubsidiary
        fields = [
            'id', 'name', 'slug', 'description', 'tagline', 
            'logo', 'logo_url', 'cover_image', 'cover_image_url', 
            'brand_image', 'brand_image_url',
            'website', 'email', 'phone', 'brand_story', 'target_market', 'brand_values',
            'address_country', 'address_state', 'address_city', 'street_address', 'postal_code',
            'parent_company_name', 'parent_company_id', 'is_active', 'is_featured', 
            'product_count', 'view_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'slug', 'product_count', 'view_count', 'created_at', 'updated_at']
    
    def get_logo_url(self, obj):
        try:
            return obj.logo.url if obj.logo else None
        except Exception:
            return None
    
    def get_cover_image_url(self, obj):
        try:
            return obj.cover_image.url if obj.cover_image else None
        except Exception:
            return None
    
    def get_brand_image_url(self, obj):
        try:
            return obj.brand_image.url if obj.brand_image else None
        except Exception:
            return None


class CompanySubsidiaryCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating subsidiaries"""
    
    # Make is_active optional with default True
    is_active = serializers.BooleanField(default=True, required=False)
    is_featured = serializers.BooleanField(default=False, required=False)
    
    class Meta:
        model = CompanySubsidiary
        fields = [
            'name', 'description', 'tagline', 'logo', 'cover_image', 'brand_image',
            'website', 'email', 'phone', 'brand_story', 'target_market', 'brand_values',
            'address_country', 'address_state', 'address_city', 'street_address', 'postal_code',
            'is_active', 'is_featured'
        ]
    
    def validate_name(self, value):
        """Ensure subsidiary name is unique within the parent company"""
        request = self.context.get('request')
        if not request or not hasattr(request.user, 'company'):
            raise serializers.ValidationError("User must have a company to create subsidiaries.")
        
        parent_company = request.user.company
        
        # Check for uniqueness within the parent company
        queryset = CompanySubsidiary.objects.filter(parent_company=parent_company, name=value)
        
        # Exclude current instance if updating
        if self.instance:
            queryset = queryset.exclude(id=self.instance.id)
        
        if queryset.exists():
            raise serializers.ValidationError("A subsidiary with this name already exists for your company.")
        
        return value
    
    def create(self, validated_data):
        """Create subsidiary for the current user's company"""
        request = self.context.get('request')
        if not request or not hasattr(request.user, 'company'):
            raise serializers.ValidationError("User must have a company to create subsidiaries.")
        
        validated_data['parent_company'] = request.user.company
        return super().create(validated_data)


class CompanySubsidiaryPublicSerializer(serializers.ModelSerializer):
    """Public serializer for subsidiaries (for marketplace viewing)"""
    logo_url = serializers.SerializerMethodField(read_only=True)
    cover_image_url = serializers.SerializerMethodField(read_only=True)
    brand_image_url = serializers.SerializerMethodField(read_only=True)
    parent_company_name = serializers.CharField(source='parent_company.company_name', read_only=True)
    
    class Meta:
        model = CompanySubsidiary
        fields = [
            'id', 'name', 'slug', 'description', 'tagline', 
            'logo_url', 'cover_image_url', 'brand_image_url',
            'website', 'email', 'phone', 'brand_story', 'target_market', 'brand_values',
            'address_country', 'address_state', 'address_city', 'street_address', 'postal_code',
            'parent_company_name', 'product_count', 'view_count', 'created_at'
        ]
    
    def get_logo_url(self, obj):
        try:
            return obj.logo.url if obj.logo else None
        except Exception:
            return None
    
    def get_cover_image_url(self, obj):
        try:
            return obj.cover_image.url if obj.cover_image else None
        except Exception:
            return None
    
    def get_brand_image_url(self, obj):
        try:
            return obj.brand_image.url if obj.brand_image else None
        except Exception:
            return None



