from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import ChatConversation, ChatMessage, ChatAgent, ChatSession

User = get_user_model()


class ChatAgentSerializer(serializers.ModelSerializer):
    """Serializer for chat agents"""
    
    class Meta:
        model = ChatAgent
        fields = [
            'id', 'agent_name', 'agent_email', 'avatar_url', 'status', 
            'department', 'is_active', 'current_active_chats', 
            'max_concurrent_chats', 'last_seen_at'
        ]
        read_only_fields = ['id', 'current_active_chats', 'last_seen_at']


class ChatAgentBasicSerializer(serializers.ModelSerializer):
    """Basic serializer for agent info in conversations"""
    
    class Meta:
        model = ChatAgent
        fields = ['id', 'agent_name', 'avatar_url', 'status', 'last_seen_at']


class ChatMessageSerializer(serializers.ModelSerializer):
    """Serializer for chat messages with auto-populated sender details"""
    
    class Meta:
        model = ChatMessage
        fields = [
            'id', 'conversation', 'sender_type', 'sender_id', 'message_text',
            'message_type', 'file_url', 'file_name', 'file_size', 'is_read',
            'sender_name', 'sender_avatar_url', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'sender_name', 'sender_avatar_url', 'created_at', 'updated_at']

    def create(self, validated_data):
        """Create message with auto-populated sender details"""
        message = ChatMessage(**validated_data)
        message.populate_sender_details()
        message.save()
        return message


class ChatMessageCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating new messages"""
    
    class Meta:
        model = ChatMessage
        fields = [
            'message_text', 'sender_type', 'sender_id', 'message_type',
            'file_url', 'file_name', 'file_size'
        ]

    def validate(self, data):
        """Validate message creation data"""
        if not data.get('message_text') and not data.get('file_url'):
            raise serializers.ValidationError("Either message_text or file_url is required")
        return data


class ChatConversationListSerializer(serializers.ModelSerializer):
    """Serializer for listing conversations"""
    agent = ChatAgentBasicSerializer(read_only=True)
    user_display_name = serializers.SerializerMethodField()
    user_avatar_url_computed = serializers.SerializerMethodField()
    last_message_preview = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = ChatConversation
        fields = [
            'id', 'user', 'session_id', 'agent', 'status', 'priority', 'subject',
            'department', 'user_email', 'user_name', 'user_display_name',
            'user_avatar_url_computed', 'last_message_at', 'created_at',
            'last_message_preview', 'unread_count'
        ]

    def get_user_display_name(self, obj):
        return obj.get_user_display_name()

    def get_user_avatar_url_computed(self, obj):
        return obj.get_user_avatar_url()

    def get_last_message_preview(self, obj):
        """Get preview of the last message"""
        last_message = obj.messages.last()
        if last_message:
            return {
                'text': last_message.message_text[:100] + '...' if len(last_message.message_text) > 100 else last_message.message_text,
                'sender_type': last_message.sender_type,
                'created_at': last_message.created_at
            }
        return None

    def get_unread_count(self, obj):
        """Get count of unread messages for the conversation"""
        return obj.messages.filter(is_read=False).count()


class ChatConversationDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for conversation with messages"""
    agent = ChatAgentBasicSerializer(read_only=True)
    messages = ChatMessageSerializer(many=True, read_only=True)
    user_display_name = serializers.SerializerMethodField()
    user_avatar_url_computed = serializers.SerializerMethodField()

    class Meta:
        model = ChatConversation
        fields = [
            'id', 'user', 'session_id', 'agent', 'status', 'priority', 'subject',
            'department', 'user_email', 'user_name', 'user_display_name',
            'user_avatar_url_computed', 'last_message_at', 'created_at',
            'updated_at', 'closed_at', 'messages'
        ]

    def get_user_display_name(self, obj):
        return obj.get_user_display_name()

    def get_user_avatar_url_computed(self, obj):
        return obj.get_user_avatar_url()


class ChatConversationCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating new conversations"""
    initial_message = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = ChatConversation
        fields = [
            'user', 'session_id', 'subject', 'department', 'priority',
            'user_email', 'user_name', 'user_avatar_url', 'initial_message'
        ]

    def validate(self, data):
        """Validate conversation creation data"""
        user = data.get('user')
        session_id = data.get('session_id')
        
        # Either user or session_id is required
        if not user and not session_id:
            raise serializers.ValidationError("Either user or session_id is required")
        
        # For anonymous users (no user but has session_id), require email and name
        if not user and session_id:
            if not data.get('user_email'):
                raise serializers.ValidationError("user_email is required for anonymous users")
            if not data.get('user_name'):
                raise serializers.ValidationError("user_name is required for anonymous users")
        
        # For authenticated users, ensure we don't require anonymous fields
        if user:
            # Remove anonymous user fields if user is authenticated
            data.pop('user_email', None)
            data.pop('user_name', None)
            data.pop('user_avatar_url', None)
        
        return data

    def create(self, validated_data):
        """Create conversation and initial message if provided"""
        initial_message = validated_data.pop('initial_message', None)
        
        # Create conversation
        conversation = ChatConversation.objects.create(**validated_data)
        
        # Create initial message if provided
        if initial_message:
            message_data = {
                'conversation': conversation,
                'sender_type': 'user',
                'message_text': initial_message,
                'message_type': 'text'
            }
            
            if conversation.user:
                message_data['sender_id'] = conversation.user.id
            
            message = ChatMessage(**message_data)
            message.populate_sender_details()
            message.save()
        
        return conversation


class ChatConversationUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating conversation status and agent assignment"""
    
    class Meta:
        model = ChatConversation
        fields = ['status', 'agent', 'priority']

    def update(self, instance, validated_data):
        """Update conversation and handle agent assignment"""
        old_status = instance.status
        new_status = validated_data.get('status', old_status)
        new_agent = validated_data.get('agent')
        
        # Handle agent assignment
        if new_agent and new_agent != instance.agent:
            # Remove from old agent's count
            if instance.agent:
                instance.agent.current_active_chats = max(0, instance.agent.current_active_chats - 1)
                instance.agent.save()
            
            # Add to new agent's count
            new_agent.current_active_chats += 1
            new_agent.save()
            
            # Create system message about agent assignment
            ChatMessage.objects.create(
                conversation=instance,
                sender_type='system',
                message_text=f"Agent {new_agent.agent_name} has joined the conversation",
                message_type='system_notification'
            )
        
        # Handle status changes
        if new_status != old_status:
            if new_status in ['closed', 'resolved']:
                instance.close_conversation()
                return instance  # close_conversation already saves
            elif new_status == 'active' and old_status == 'waiting':
                # Create system message about conversation start
                ChatMessage.objects.create(
                    conversation=instance,
                    sender_type='system',
                    message_text="Conversation started. How can we help you today?",
                    message_type='system_notification'
                )
        
        # Update other fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        instance.save()
        return instance


class ChatSessionSerializer(serializers.ModelSerializer):
    """Serializer for chat sessions"""
    
    class Meta:
        model = ChatSession
        fields = [
            'id', 'session_id', 'ip_address', 'user_agent', 'page_url',
            'created_at', 'last_activity_at'
        ]
        read_only_fields = ['id', 'created_at', 'last_activity_at']
