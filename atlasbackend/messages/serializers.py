from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Message
from django.core.files.base import ContentFile
from urllib.parse import urlparse
from urllib.request import urlopen, Request
import mimetypes

User = get_user_model()

class StringCoerceField(serializers.CharField):
    """CharField that coerces any non-string input to string before validation."""
    def to_internal_value(self, data):
        if data is None:
            return None
        if not isinstance(data, str):
            data = str(data)
        return super().to_internal_value(data)

class UserBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'email', 'atlas_id', 'first_name', 'last_name')

class MessageSerializer(serializers.ModelSerializer):
    sender_details = UserBasicSerializer(source='sender', read_only=True)
    recipient_details = UserBasicSerializer(source='recipient', read_only=True)
    attachment_url = serializers.SerializerMethodField()
    replies_count = serializers.SerializerMethodField()
    body = StringCoerceField(allow_blank=True, allow_null=True, required=False)
    attachment = serializers.FileField(required=False, allow_empty_file=False)
    attachment_name = StringCoerceField(allow_blank=True, allow_null=True, required=False)
    # New: allow clients to provide a URL to fetch and save as attachment
    attachment_link = serializers.URLField(required=False, allow_blank=True, allow_null=True, write_only=True)

    class Meta:
        model = Message
        fields = (
            'id', 'sender', 'sender_details', 'recipient', 'recipient_details',
            'recipient_email', 'recipient_atlas_id', 'recipient_name',
            'subject', 'body', 'attachment', 'attachment_name', 'attachment_url', 'attachment_link',
            'created_at', 'updated_at', 'status', 'is_spam',
            'related_product', 'parent_message', 'replies_count'
        )
        read_only_fields = ('sender', 'created_at', 'updated_at', 'status', 'is_spam')

    def get_attachment_url(self, obj):
        if obj.attachment:
            return self.context['request'].build_absolute_uri(obj.attachment.url)
        return None

    def get_replies_count(self, obj):
        return obj.replies.count()

    def validate(self, data):
        # Ensure at least one recipient identifier is provided
        if not any([
            data.get('recipient'),
            data.get('recipient_email'),
            data.get('recipient_atlas_id'),
            data.get('recipient_name')
        ]):
            raise serializers.ValidationError(
                "At least one recipient identifier (user, email, atlas_id, or name) must be provided."
            )

        # Already coerced by StringCoerceField

        # Provide clearer message if attachment is not a file upload
        # Treat empty string or explicit nulls as no attachment
        if 'attachment' in data and (data.get('attachment') == '' or data.get('attachment') is None):
            data.pop('attachment', None)
        if 'attachment' in data and data.get('attachment') is not None:
            from django.core.files.uploadedfile import UploadedFile
            if not isinstance(data.get('attachment'), UploadedFile):
                raise serializers.ValidationError({
                    'attachment': 'Attachment must be uploaded as a file using Content-Type: multipart/form-data.'
                })
        return data

    def _download_from_url(self, url: str) -> ContentFile:
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=20) as resp:
                data = resp.read()
                content_type = resp.headers.get("Content-Type", "")
        except Exception:
            raise serializers.ValidationError({
                'attachment_link': 'Could not download file from URL. Please provide a valid, publicly accessible URL.'
            })

        # Derive filename
        parsed = urlparse(url)
        name = parsed.path.rsplit('/', 1)[-1] or 'downloaded'
        if '.' not in name:
            ext = mimetypes.guess_extension(content_type.split(';')[0].strip()) or ''
            name = f"{name}{ext}"
        return ContentFile(data, name=name)

    def create(self, validated_data):
        attachment_link = validated_data.pop('attachment_link', None)
        if attachment_link and not validated_data.get('attachment'):
            file_obj = self._download_from_url(attachment_link)
            validated_data['attachment'] = file_obj
            # If no attachment_name provided, derive from filename
            if not validated_data.get('attachment_name'):
                validated_data['attachment_name'] = file_obj.name
        return super().create(validated_data)

class MessageListSerializer(serializers.ModelSerializer):
    sender_details = UserBasicSerializer(source='sender', read_only=True)
    recipient_details = UserBasicSerializer(source='recipient', read_only=True)
    has_attachment = serializers.SerializerMethodField()
    replies_count = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = (
            'id', 'sender_details', 'recipient_details', 'subject',
            'created_at', 'status', 'is_spam', 'has_attachment',
            'replies_count'
        )

    def get_has_attachment(self, obj):
        return bool(obj.attachment)

    def get_replies_count(self, obj):
        return obj.replies.count()


class ProductMessageSerializer(serializers.ModelSerializer):
    """
    Serializer for product-related messages (contact seller messages)
    Includes additional product details for easier management in user profiles
    """
    sender_details = UserBasicSerializer(source='sender', read_only=True)
    recipient_details = UserBasicSerializer(source='recipient', read_only=True)
    attachment_url = serializers.SerializerMethodField()
    replies_count = serializers.SerializerMethodField()
    product_details = serializers.SerializerMethodField()
    body = serializers.CharField(allow_blank=True, allow_null=True, required=False)

    class Meta:
        model = Message
        fields = (
            'id', 'sender_details', 'recipient_details',
            'subject', 'body', 'attachment_url',
            'created_at', 'updated_at', 'status',
            'related_product', 'product_details', 'replies_count'
        )

    def get_attachment_url(self, obj):
        if obj.attachment:
            return self.context['request'].build_absolute_uri(obj.attachment.url)
        return None

    def get_replies_count(self, obj):
        return obj.replies.count()

    def get_product_details(self, obj):
        """
        Get basic details about the related product
        """
        if obj.related_product:
            return {
                'id': obj.related_product.id,
                'title': obj.related_product.title,
                'slug': obj.related_product.slug,
                'thumbnail': self.context['request'].build_absolute_uri(obj.related_product.get_thumbnail_url()) if hasattr(obj.related_product, 'get_thumbnail_url') else None
            }
        return None