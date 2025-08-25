from rest_framework import serializers
from django_countries.serializer_fields import CountryField as CountrySerializerField
from django.contrib.auth import get_user_model
from .models import (
    Message,
    ChatRoom,
    ChatMessage,
    ChatRoomMembership,
    ChatTopic,
    ChatTopicMembership,
)
from django.core.files.base import ContentFile
from urllib.parse import urlparse
from urllib.request import urlopen, Request
import mimetypes
import base64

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

    # Relax validation for text/file fields
    body = StringCoerceField(allow_blank=True, allow_null=True, required=False)
    attachment = serializers.FileField(required=False, allow_empty_file=False)
    attachment_name = StringCoerceField(allow_blank=True, allow_null=True, required=False)
    # New: allow URL-based attachments
    attachment_link = serializers.URLField(required=False, allow_blank=True, allow_null=True, write_only=True)
    # New: allow base64 attachments (similar to products flow)
    attachment_base64 = serializers.CharField(required=False, allow_blank=True, allow_null=True, write_only=True)
    attachment_filename = StringCoerceField(required=False, allow_blank=True, allow_null=True, write_only=True)
    # Make recipient optional to allow alternative identifiers
    recipient = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)

    class Meta:
        model = Message
        fields = (
            'id', 'sender', 'sender_details', 'recipient', 'recipient_details',
            'recipient_email', 'recipient_atlas_id', 'recipient_name',
            'subject', 'body', 'attachment', 'attachment_name', 'attachment_url', 'attachment_link',
            'attachment_base64', 'attachment_filename',
            'created_at', 'updated_at', 'status', 'is_spam',
            'related_product', 'parent_message', 'replies_count'
        )
        read_only_fields = ('sender', 'created_at', 'updated_at', 'status', 'is_spam')

    def get_attachment_url(self, obj):
        # With Cloudinary storage and secure=True, this is already an absolute HTTPS URL
        if not obj.attachment:
            return None
        # Be defensive: if storage is misconfigured or URL building fails, avoid 500s
        try:
            return obj.attachment.url
        except Exception:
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
        # Treat empty strings or explicit nulls as no attachment
        if 'attachment' in data and (data.get('attachment') == '' or data.get('attachment') is None):
            data.pop('attachment', None)
        if 'attachment' in data and data.get('attachment') is not None:
            from django.core.files.uploadedfile import UploadedFile
            if not isinstance(data.get('attachment'), UploadedFile):
                raise serializers.ValidationError({
                    'attachment': 'Attachment must be uploaded as a file using Content-Type: multipart/form-data.'
                })
        # Enforce file-only messages when requested by context (Chat Room forum UI)
        if self.context.get('file_only'):
            # Allow admin broadcasts to send text (handled in view), otherwise require attachment
            # Since is_admin_broadcast is read-only, we infer by view context
            if not data.get('attachment') and not self.context.get('allow_text'):
                raise serializers.ValidationError({'attachment': 'File attachment is required in chat room messages.'})
            # If content provided and not allowed, blank it out
            if data.get('content') and not self.context.get('allow_text'):
                data['content'] = ''
        return data

    def _contentfile_from_base64(self, b64_data: str, filename: str | None) -> ContentFile:
        """Accepts either pure base64 or data URL; returns ContentFile with inferred name."""
        if not b64_data:
            raise serializers.ValidationError({'attachment_base64': 'No data provided'})

        content_type = None
        # data URL format: data:<mime>;base64,<payload>
        if ';base64,' in b64_data and b64_data.strip().startswith('data:'):
            header, payload = b64_data.split(',', 1)
            try:
                content_type = header.split(':', 1)[1].split(';', 1)[0]
            except Exception:
                content_type = None
        else:
            payload = b64_data

        try:
            binary = base64.b64decode(payload)
        except Exception:
            raise serializers.ValidationError({'attachment_base64': 'Invalid base64 data'})

        name = (filename or 'attachment').strip() or 'attachment'
        if '.' not in name and content_type:
            ext = mimetypes.guess_extension((content_type or '').split(';')[0].strip()) or ''
            name = f"{name}{ext}"
        return ContentFile(binary, name=name)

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

        parsed = urlparse(url)
        name = parsed.path.rsplit('/', 1)[-1] or 'downloaded'
        if '.' not in name:
            ext = mimetypes.guess_extension(content_type.split(';')[0].strip()) or ''
            name = f"{name}{ext}"
        return ContentFile(data, name=name)

    def _contentfile_from_base64(self, b64_data: str, filename: str | None) -> ContentFile:
        """Accepts either pure base64 or data URL; returns ContentFile with inferred name."""
        if not b64_data:
            raise serializers.ValidationError({'attachment_base64': 'No data provided'})

        content_type = None
        # data URL format: data:<mime>;base64,<payload>
        if ';base64,' in b64_data and b64_data.strip().startswith('data:'):
            header, payload = b64_data.split(',', 1)
            try:
                content_type = header.split(':', 1)[1].split(';', 1)[0]
            except Exception:
                content_type = None
        else:
            payload = b64_data

        try:
            binary = base64.b64decode(payload)
        except Exception:
            raise serializers.ValidationError({'attachment_base64': 'Invalid base64 data'})

        name = (filename or 'attachment').strip() or 'attachment'
        if '.' not in name and content_type:
            ext = mimetypes.guess_extension((content_type or '').split(';')[0].strip()) or ''
            name = f"{name}{ext}"
        return ContentFile(binary, name=name)

    def _contentfile_from_base64(self, b64_data: str, filename: str | None) -> ContentFile:
        """Accepts either pure base64 or data URL; returns ContentFile with inferred name."""
        if not b64_data:
            raise serializers.ValidationError({'attachment_base64': 'No data provided'})

        content_type = None
        # data URL format: data:<mime>;base64,<payload>
        if ';base64,' in b64_data and b64_data.strip().startswith('data:'):
            header, payload = b64_data.split(',', 1)
            try:
                content_type = header.split(':', 1)[1].split(';', 1)[0]
            except Exception:
                content_type = None
        else:
            payload = b64_data

        try:
            binary = base64.b64decode(payload)
        except Exception:
            raise serializers.ValidationError({'attachment_base64': 'Invalid base64 data'})

        name = (filename or 'attachment').strip() or 'attachment'
        if '.' not in name and content_type:
            ext = mimetypes.guess_extension((content_type or '').split(';')[0].strip()) or ''
            name = f"{name}{ext}"
        return ContentFile(binary, name=name)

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
        # URL attachment handling
        attachment_link = validated_data.pop('attachment_link', None)
        if attachment_link and not validated_data.get('attachment'):
            file_obj = self._download_from_url(attachment_link)
            validated_data['attachment'] = file_obj
            if not validated_data.get('attachment_name'):
                validated_data['attachment_name'] = file_obj.name

        # Base64 attachment handling (if no file or link provided)
        if not validated_data.get('attachment'):
            b64 = validated_data.pop('attachment_base64', None)
            fname = validated_data.pop('attachment_filename', None)
            if b64:
                file_obj = self._contentfile_from_base64(b64, fname)
                validated_data['attachment'] = file_obj
                if not validated_data.get('attachment_name'):
                    validated_data['attachment_name'] = file_obj.name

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

    # Helpers (scoped to ForumPostSerializer)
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

        parsed = urlparse(url)
        name = parsed.path.rsplit('/', 1)[-1] or 'downloaded'
        if '.' not in name:
            ext = mimetypes.guess_extension(content_type.split(';')[0].strip()) or ''
            name = f"{name}{ext}"
        return ContentFile(data, name=name)

    def _contentfile_from_base64(self, b64_data: str, filename: str | None) -> ContentFile:
        if not b64_data:
            raise serializers.ValidationError({'attachment_base64': 'No data provided'})

        content_type = None
        if ';base64,' in b64_data and b64_data.strip().startswith('data:'):
            header, payload = b64_data.split(',', 1)
            try:
                content_type = header.split(':', 1)[1].split(';', 1)[0]
            except Exception:
                content_type = None
        else:
            payload = b64_data

        try:
            binary = base64.b64decode(payload)
        except Exception:
            raise serializers.ValidationError({'attachment_base64': 'Invalid base64 data'})

        name = (filename or 'attachment').strip() or 'attachment'
        if '.' not in name and content_type:
            ext = mimetypes.guess_extension((content_type or '').split(';')[0].strip()) or ''
            name = f"{name}{ext}"
        return ContentFile(binary, name=name)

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
    # Ensure country serializes to a JSON-safe value (e.g., ISO code)
    country = CountrySerializerField(required=False, allow_null=True)

    class Meta:
        model = ChatRoom
        fields = ['id', 'name', 'country', 'state', 'description', 'created_at', 'updated_at', 'is_active', 'member_count']
        read_only_fields = ['created_at', 'updated_at']

    def get_member_count(self, obj):
        return obj.memberships.count()

class ChatMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    sender_avatar = serializers.SerializerMethodField()
    attachment_url = serializers.SerializerMethodField()
    attachment_is_image = serializers.SerializerMethodField()
    attachment_mime = serializers.SerializerMethodField()
    # Convenience input for clients that send `room_id` instead of nested FK
    room_id = serializers.IntegerField(write_only=True, required=False)
    # Topic association support
    topic = serializers.PrimaryKeyRelatedField(queryset=ChatTopic.objects.all(), required=False, allow_null=True)
    topic_id = serializers.IntegerField(write_only=True, required=False)

    # Relax validation
    content = StringCoerceField(allow_blank=True, allow_null=True, required=False)
    attachment = serializers.FileField(required=False, allow_empty_file=False)
    attachment_name = StringCoerceField(allow_blank=True, allow_null=True, required=False)
    # New: allow URL-based attachments
    attachment_link = serializers.URLField(required=False, allow_blank=True, allow_null=True, write_only=True)
    # New: allow base64 attachments similar to MessageSerializer
    attachment_base64 = serializers.CharField(required=False, allow_blank=True, allow_null=True, write_only=True)
    attachment_filename = StringCoerceField(required=False, allow_blank=True, allow_null=True, write_only=True)

    class Meta:
        model = ChatMessage
        fields = ['id', 'room', 'room_id', 'topic', 'topic_id', 'sender', 'sender_name', 'sender_avatar', 'content', 
                 'attachment', 'attachment_name', 'attachment_url', 'attachment_is_image', 'attachment_mime', 'attachment_link', 'attachment_base64', 'attachment_filename', 'created_at', 'is_admin_broadcast', 'is_pinned']
        read_only_fields = ['sender', 'created_at']

    def get_sender_name(self, obj):
        return obj.sender.full_name

    def get_sender_avatar(self, obj):
        # Be defensive: URL generation may fail if storage/env is misconfigured
        try:
            if obj.sender.profile_image:
                return obj.sender.profile_image.url
        except Exception:
            return None
        return None

    def validate(self, data):
        # Map roomId (camelCase) to room_id if frontend sends it
        if not data.get('room_id') and hasattr(self, 'initial_data') and isinstance(self.initial_data, dict):
            camel = self.initial_data.get('roomId')
            if camel is not None and not data.get('room'):
                data['room_id'] = camel

        # Map room_id -> room if provided
        if not data.get('room') and data.get('room_id'):
            try:
                room_obj = ChatRoom.objects.get(id=data['room_id'])
            except ChatRoom.DoesNotExist:
                raise serializers.ValidationError({'room_id': 'Chat room not found'})
            data['room'] = room_obj

        # Map topicId (camelCase) to topic_id
        if not data.get('topic_id') and hasattr(self, 'initial_data') and isinstance(self.initial_data, dict):
            camel_topic = self.initial_data.get('topicId')
            if camel_topic is not None and not data.get('topic'):
                data['topic_id'] = camel_topic
        # Map topic_id -> topic if provided
        if not data.get('topic') and data.get('topic_id'):
            try:
                topic_obj = ChatTopic.objects.get(id=data['topic_id'])
            except ChatTopic.DoesNotExist:
                raise serializers.ValidationError({'topic_id': 'Chat topic not found'})
            data['topic'] = topic_obj

        # Coerce non-string content/name (StringCoerceField handles this, but keep backward safety)
        if 'content' in data and data.get('content') is not None and not isinstance(data.get('content'), str):
            data['content'] = str(data.get('content'))
        if 'attachment_name' in data and data.get('attachment_name') is not None and not isinstance(data.get('attachment_name'), str):
            data['attachment_name'] = str(data.get('attachment_name'))

        # Treat empty string/null as no attachment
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
            if not validated_data.get('attachment_name'):
                validated_data['attachment_name'] = file_obj.name
        # Base64 handling
        if not validated_data.get('attachment'):
            b64 = validated_data.pop('attachment_base64', None)
            fname = validated_data.pop('attachment_filename', None)
            if b64:
                file_obj = self._contentfile_from_base64(b64, fname)
                validated_data['attachment'] = file_obj
                if not validated_data.get('attachment_name'):
                    validated_data['attachment_name'] = file_obj.name
        return super().create(validated_data)

    def get_attachment_url(self, obj):
        # Always return the storage-provided absolute URL (Cloudinary, secure)
        if not obj.attachment:
            return None
        # Be defensive: avoid API 500s when URL building raises
        try:
            return obj.attachment.url
        except Exception:
            return None

    def get_attachment_mime(self, obj):
        if not obj.attachment:
            return None
        # Do NOT access obj.attachment.file; some storages may attempt a remote open and fail.
        try:
            name = None
            # Prefer explicit attachment_name if provided
            if getattr(obj, 'attachment_name', None):
                name = obj.attachment_name
            # Fallback to stored file name
            if not name:
                name = getattr(obj.attachment, 'name', '')
            mime, _ = mimetypes.guess_type(name or '')
            return mime
        except Exception:
            return None

    def get_attachment_is_image(self, obj):
        mime = self.get_attachment_mime(obj)
        return bool(mime and mime.startswith('image/'))

class ChatRoomMembershipSerializer(serializers.ModelSerializer):
    user_details = serializers.SerializerMethodField()

    class Meta:
        model = ChatRoomMembership
        fields = ['id', 'room', 'user', 'user_details', 'joined_at', 'last_read_at', 'is_muted']
        read_only_fields = ['joined_at']

    def get_user_details(self, obj):
        # Avoid crashing if profile image URL cannot be built
        profile_url = None
        try:
            if obj.user.profile_image:
                profile_url = obj.user.profile_image.url
        except Exception:
            profile_url = None
        return {
            'full_name': obj.user.full_name,
            'email': obj.user.email,
            'profile_image': profile_url,
        } 

class ChatTopicSerializer(serializers.ModelSerializer):
    created_by_details = UserBasicSerializer(source='created_by', read_only=True)

    class Meta:
        model = ChatTopic
        fields = [
            'id', 'room', 'title', 'description', 'created_by', 'created_by_details',
            'created_at', 'updated_at', 'is_locked'
        ]
        read_only_fields = ['created_by', 'created_at', 'updated_at']

class ChatTopicMembershipSerializer(serializers.ModelSerializer):
    user_details = UserBasicSerializer(source='user', read_only=True)

    class Meta:
        model = ChatTopicMembership
        fields = ['id', 'topic', 'user', 'user_details', 'joined_at']
        read_only_fields = ['joined_at']
