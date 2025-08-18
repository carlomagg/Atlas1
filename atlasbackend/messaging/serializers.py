from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Message, ChatRoom, ChatMessage, ChatRoomMembership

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

    def create(self, validated_data):
        """
        Maintain existing payload, but resolve recipient automatically when
        recipient_atlas_id or recipient_email is provided.

        Priority:
        1) recipient (ID/FK) if already present
        2) recipient_atlas_id (unique)
        3) recipient_email (unique)
        4) recipient_name -> do NOT auto-resolve; ask client to provide ID/email/atlas_id
        """
        recipient = validated_data.get('recipient')
        recipient_atlas_id = validated_data.get('recipient_atlas_id')
        recipient_email = validated_data.get('recipient_email')
        recipient_name = validated_data.get('recipient_name')

        # If recipient FK not provided, try to resolve using atlas_id or email
        if not recipient:
            user = None
            if recipient_atlas_id:
                user = User.objects.filter(atlas_id=recipient_atlas_id).first()
                if not user:
                    raise serializers.ValidationError({
                        'recipient_atlas_id': f'No user found with atlas_id "{recipient_atlas_id}".'
                    })
            elif recipient_email:
                user = User.objects.filter(email__iexact=recipient_email).first()
                if not user:
                    raise serializers.ValidationError({
                        'recipient_email': f'No user found with email "{recipient_email}".'
                    })
            elif recipient_name:
                # Names are not guaranteed unique; avoid ambiguous auto-resolution
                raise serializers.ValidationError({
                    'recipient_name': 'Name is ambiguous. Please provide recipient (user id), recipient_atlas_id, or recipient_email.'
                })

            if user:
                validated_data['recipient'] = user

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

class ChatRoomSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = ChatRoom
        fields = ['id', 'name', 'state', 'description', 'created_at', 'updated_at', 'is_active', 'member_count']
        read_only_fields = ['created_at', 'updated_at']

    def get_member_count(self, obj):
        return obj.memberships.count()

class ChatMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    sender_avatar = serializers.SerializerMethodField()

    class Meta:
        model = ChatMessage
        fields = ['id', 'room', 'sender', 'sender_name', 'sender_avatar', 'content', 
                 'attachment', 'attachment_name', 'created_at', 'is_admin_broadcast', 'is_pinned']
        read_only_fields = ['sender', 'created_at']

    def get_sender_name(self, obj):
        return obj.sender.full_name

    def get_sender_avatar(self, obj):
        if obj.sender.profile_image:
            return obj.sender.profile_image.url
        return None

class ChatRoomMembershipSerializer(serializers.ModelSerializer):
    user_details = serializers.SerializerMethodField()

    class Meta:
        model = ChatRoomMembership
        fields = ['id', 'room', 'user', 'user_details', 'joined_at', 'last_read_at', 'is_muted']
        read_only_fields = ['joined_at']

    def get_user_details(self, obj):
        return {
            'full_name': obj.user.full_name,
            'email': obj.user.email,
            'profile_image': obj.user.profile_image.url if obj.user.profile_image else None
        } 