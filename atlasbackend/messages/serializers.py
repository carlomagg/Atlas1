from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Message

User = get_user_model()

class UserBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'email', 'atlas_id', 'first_name', 'last_name')

class MessageSerializer(serializers.ModelSerializer):
    sender_details = UserBasicSerializer(source='sender', read_only=True)
    recipient_details = UserBasicSerializer(source='recipient', read_only=True)
    attachment_url = serializers.SerializerMethodField()
    replies_count = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = (
            'id', 'sender', 'sender_details', 'recipient', 'recipient_details',
            'recipient_email', 'recipient_atlas_id', 'recipient_name',
            'subject', 'body', 'attachment', 'attachment_name', 'attachment_url',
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
        return data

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