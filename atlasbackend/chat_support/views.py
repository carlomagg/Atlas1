from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Prefetch
from django.utils import timezone
from django.contrib.auth import get_user_model
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import uuid

from .models import ChatConversation, ChatMessage, ChatAgent, ChatSession
from .serializers import (
    ChatConversationListSerializer,
    ChatConversationDetailSerializer,
    ChatConversationCreateSerializer,
    ChatConversationUpdateSerializer,
    ChatMessageSerializer,
    ChatMessageCreateSerializer,
    ChatAgentSerializer,
    ChatSessionSerializer
)

User = get_user_model()


class ChatConversationViewSet(ModelViewSet):
    """ViewSet for managing chat conversations"""
    
    def get_serializer_class(self):
        if self.action == 'create':
            return ChatConversationCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return ChatConversationUpdateSerializer
        elif self.action == 'retrieve':
            return ChatConversationDetailSerializer
        return ChatConversationListSerializer

    def get_permissions(self):
        """Allow anonymous users to create conversations"""
        if self.action == 'create':
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        """Get conversations based on user authentication"""
        if self.request.user.is_authenticated:
            # For authenticated users, show their conversations
            return ChatConversation.objects.filter(
                user=self.request.user
            ).select_related('agent', 'user').prefetch_related(
                Prefetch('messages', queryset=ChatMessage.objects.order_by('created_at'))
            ).order_by('-created_at')
        return ChatConversation.objects.none()

    def create(self, request, *args, **kwargs):
        """Create a new conversation"""
        # Prepare data with user if authenticated
        data = request.data.copy()
        if request.user.is_authenticated:
            data['user'] = request.user.id
        
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        
        conversation = serializer.save()
        
        # Try to assign an available agent
        self.assign_agent_to_conversation(conversation)
        
        # Broadcast new conversation to agents
        self.broadcast_new_conversation(conversation)
        
        response_serializer = ChatConversationDetailSerializer(conversation)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

    def assign_agent_to_conversation(self, conversation):
        """Assign an available agent to the conversation"""
        # First, try to find regular agents (non-superusers)
        available_agent = ChatAgent.objects.filter(
            is_active=True,
            status='online',
            department=conversation.department,
            current_active_chats__lt=models.F('max_concurrent_chats'),
            user__is_superuser=False  # Prefer regular agents
        ).order_by('current_active_chats').first()
        
        # If no regular agents available, try superuser agents as fallback
        if not available_agent:
            available_agent = ChatAgent.objects.filter(
                is_active=True,
                status='online',
                department=conversation.department,
                current_active_chats__lt=models.F('max_concurrent_chats'),
                user__is_superuser=True  # Fallback to superusers
            ).order_by('current_active_chats').first()
        
        if available_agent:
            conversation.agent = available_agent
            conversation.status = 'active'
            conversation.save()
            
            # Update agent's active chat count
            available_agent.current_active_chats = models.F('current_active_chats') + 1
            available_agent.save()
            
            # Create system message
            ChatMessage.objects.create(
                conversation=conversation,
                sender_type='system',
                message_text=f"Agent {available_agent.agent_name} has joined the conversation",
                message_type='system_notification'
            )
        else:
            # No agents available, keep status as 'waiting'
            conversation.status = 'waiting'
            conversation.save()

    def broadcast_new_conversation(self, conversation):
        """Broadcast new conversation to agents via WebSocket"""
        try:
            from asgiref.sync import async_to_sync
            
            channel_layer = get_channel_layer()
            if channel_layer:
                # Broadcast to agents group
                async_to_sync(channel_layer.group_send)(
                    "agents",
                    {
                        'type': 'new_conversation_notification',
                        'conversation_id': conversation.id,
                        'user_name': conversation.get_user_display_name(),
                        'subject': conversation.subject,
                        'created_at': conversation.created_at.isoformat()
                    }
                )
        except Exception as e:
            print(f"WebSocket broadcast error: {e}")
            pass

    @action(detail=True, methods=['patch'])
    def update_status(self, request, pk=None):
        """Update conversation status"""
        conversation = self.get_object()
        serializer = ChatConversationUpdateSerializer(
            conversation, 
            data=request.data, 
            partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        response_serializer = ChatConversationDetailSerializer(conversation)
        return Response(response_serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_conversations_by_session(request, session_id):
    """Get conversations for anonymous user by session ID"""
    conversations = ChatConversation.objects.filter(
        session_id=session_id
    ).select_related('agent').prefetch_related(
        Prefetch('messages', queryset=ChatMessage.objects.order_by('created_at'))
    ).order_by('-created_at')
    
    serializer = ChatConversationListSerializer(conversations, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_conversations(request, user_id):
    """Get all conversations for a specific user"""
    if request.user.id != int(user_id) and not request.user.is_staff:
        return Response(
            {'error': 'Permission denied'}, 
            status=status.HTTP_403_FORBIDDEN
        )
    
    conversations = ChatConversation.objects.filter(
        user_id=user_id
    ).select_related('agent').prefetch_related(
        Prefetch('messages', queryset=ChatMessage.objects.order_by('created_at'))
    ).order_by('-created_at')
    
    serializer = ChatConversationListSerializer(conversations, many=True)
    return Response(serializer.data)


class ChatMessageViewSet(ModelViewSet):
    """ViewSet for managing chat messages"""
    serializer_class = ChatMessageSerializer
    permission_classes = [AllowAny]  # Allow anonymous users to send messages

    def get_queryset(self):
        conversation_id = self.kwargs.get('conversation_id')
        if conversation_id:
            return ChatMessage.objects.filter(
                conversation_id=conversation_id
            ).order_by('created_at')
        return ChatMessage.objects.none()

    def get_serializer_class(self):
        if self.action == 'create':
            return ChatMessageCreateSerializer
        return ChatMessageSerializer

    def create(self, request, *args, **kwargs):
        """Create a new message in a conversation"""
        conversation_id = self.kwargs.get('conversation_id')
        conversation = get_object_or_404(ChatConversation, id=conversation_id)
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        # Create message
        message_data = serializer.validated_data
        message_data['conversation'] = conversation
        
        # Set sender_id if authenticated
        if request.user.is_authenticated and message_data['sender_type'] == 'user':
            message_data['sender_id'] = request.user.id
        
        message = ChatMessage(**message_data)
        message.populate_sender_details()
        message.save()
        
        # Broadcast message via WebSocket
        self.broadcast_message(message)
        
        # Broadcast notification count update
        self.broadcast_notification_update(message)
        
        response_serializer = ChatMessageSerializer(message)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

    def broadcast_message(self, message):
        """Broadcast new message via WebSocket"""
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            
            channel_layer = get_channel_layer()
            if channel_layer:
                async_to_sync(channel_layer.group_send)(
                    f"chat_{message.conversation.id}",
                    {
                        'type': 'chat_message_broadcast',
                        'message': {
                            'id': message.id,
                            'conversation_id': message.conversation.id,
                            'sender_type': message.sender_type,
                            'sender_id': message.sender_id,
                            'sender_name': message.sender_name,
                            'sender_avatar_url': message.sender_avatar_url,
                            'message_text': message.message_text,
                            'message_type': message.message_type,
                            'created_at': message.created_at.isoformat()
                        }
                    }
                )
        except Exception as e:
            print(f"WebSocket broadcast error: {e}")
            pass

    def broadcast_notification_update(self, message):
        """Broadcast notification count updates"""
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            
            channel_layer = get_channel_layer()
            if not channel_layer:
                return
            
            conversation = message.conversation
            
            # Broadcast to the conversation channel for real-time updates
            async_to_sync(channel_layer.group_send)(
                f"chat_{conversation.id}",
                {
                    'type': 'notification_count_update',
                    'counts': {
                        'conversation_id': conversation.id,
                        'new_message_sender': message.sender_type,
                        'timestamp': message.created_at.isoformat()
                    }
                }
            )
            
        except Exception as e:
            print(f"Notification broadcast error: {e}")
            pass

    @action(detail=True, methods=['patch'])
    def mark_read(self, request, pk=None, conversation_id=None):
        """Mark message as read"""
        message = self.get_object()
        message.is_read = True
        message.save()
        
        serializer = ChatMessageSerializer(message)
        return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_conversation_messages(request, conversation_id):
    """Get all messages for a conversation with pagination"""
    conversation = get_object_or_404(ChatConversation, id=conversation_id)
    
    messages = ChatMessage.objects.filter(
        conversation=conversation
    ).order_by('created_at')
    
    # Simple pagination
    page_size = int(request.GET.get('page_size', 50))
    page = int(request.GET.get('page', 1))
    start = (page - 1) * page_size
    end = start + page_size
    
    paginated_messages = messages[start:end]
    serializer = ChatMessageSerializer(paginated_messages, many=True)
    
    return Response({
        'messages': serializer.data,
        'total_count': messages.count(),
        'page': page,
        'page_size': page_size,
        'has_next': end < messages.count()
    })


class ChatAgentViewSet(ModelViewSet):
    """ViewSet for managing chat agents"""
    serializer_class = ChatAgentSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return ChatAgent.objects.all().select_related('user')

    @action(detail=False, methods=['get'])
    def available(self, request):
        """Get available agents"""
        department = request.GET.get('department', 'general')
        
        available_agents = ChatAgent.objects.filter(
            is_active=True,
            status='online',
            department=department,
            current_active_chats__lt=models.F('max_concurrent_chats')
        ).order_by('current_active_chats')
        
        serializer = self.get_serializer(available_agents, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def update_status(self, request, pk=None):
        """Update agent status"""
        agent = self.get_object()
        new_status = request.data.get('status')
        
        if new_status not in ['online', 'offline', 'busy', 'away']:
            return Response(
                {'error': 'Invalid status'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        agent.status = new_status
        agent.last_seen_at = timezone.now()
        agent.save()
        
        # Broadcast status change
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f"agents_{agent.department}",
                {
                    'type': 'agent_status_update',
                    'agent_id': agent.id,
                    'agent_name': agent.agent_name,
                    'status': agent.status
                }
            )
        
        serializer = self.get_serializer(agent)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def conversations(self, request, pk=None):
        """Get agent's active conversations"""
        agent = self.get_object()
        
        conversations = ChatConversation.objects.filter(
            agent=agent,
            status__in=['active', 'waiting']
        ).select_related('user').prefetch_related(
            Prefetch('messages', queryset=ChatMessage.objects.order_by('-created_at')[:1])
        ).order_by('-last_message_at')
        
        serializer = ChatConversationListSerializer(conversations, many=True)
        return Response(serializer.data)


@api_view(['POST'])
@permission_classes([AllowAny])
def create_chat_session(request):
    """Create a new chat session for anonymous users"""
    session_id = str(uuid.uuid4())
    
    session_data = {
        'session_id': session_id,
        'ip_address': request.META.get('REMOTE_ADDR'),
        'user_agent': request.META.get('HTTP_USER_AGENT'),
        'page_url': request.data.get('page_url')
    }
    
    serializer = ChatSessionSerializer(data=session_data)
    serializer.is_valid(raise_exception=True)
    session = serializer.save()
    
    return Response({
        'session_id': session.session_id,
        'created_at': session.created_at
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([AllowAny])
def send_typing_indicator(request, conversation_id):
    """Send typing indicator for a conversation"""
    try:
        conversation = get_object_or_404(ChatConversation, id=conversation_id)
        
        sender_type = request.data.get('sender_type', 'user')
        is_typing = request.data.get('is_typing', True)
        
        # Get sender name
        if sender_type == 'user' and request.user.is_authenticated:
            sender_name = request.user.get_full_name() or request.user.email
        elif sender_type == 'agent':
            # Get agent name if available
            try:
                agent = ChatAgent.objects.get(user=request.user)
                sender_name = agent.agent_name
            except ChatAgent.DoesNotExist:
                sender_name = request.user.get_full_name() or request.user.email
        else:
            sender_name = "Anonymous User"
        
        # Broadcast typing indicator
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        
        channel_layer = get_channel_layer()
        if channel_layer:
            async_to_sync(channel_layer.group_send)(
                f"chat_{conversation_id}",
                {
                    'type': 'typing_indicator',
                    'sender_type': sender_type,
                    'sender_name': sender_name,
                    'is_typing': is_typing
                }
            )
        
        return Response({'status': 'typing indicator sent'})
        
    except Exception as e:
        return Response(
            {'error': str(e)}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([AllowAny])
def test_websocket_broadcast(request, conversation_id):
    """Test WebSocket broadcasting functionality"""
    try:
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        from django.utils import timezone
        
        channel_layer = get_channel_layer()
        if not channel_layer:
            return Response({'error': 'Channel layer not configured'}, status=500)
        
        # Send test message
        test_message = {
            'type': 'new_message',
            'message': {
                'id': 999,
                'conversation_id': conversation_id,
                'sender_type': 'system',
                'sender_name': 'System Test',
                'message_text': 'WebSocket test message - if you see this, WebSocket is working!',
                'message_type': 'system_notification',
                'created_at': timezone.now().isoformat()
            }
        }
        
        async_to_sync(channel_layer.group_send)(
            f"chat_{conversation_id}",
            test_message
        )
        
        return Response({
            'status': 'Test message sent via WebSocket',
            'channel_layer': str(type(channel_layer).__name__),
            'group_name': f"chat_{conversation_id}"
        })
        
    except Exception as e:
        return Response(
            {'error': f'WebSocket test failed: {str(e)}'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def agent_heartbeat(request):
    """Update agent status and last seen timestamp"""
    try:
        from django.utils import timezone
        
        # Get or create agent profile
        agent, created = ChatAgent.objects.get_or_create(
            user=request.user,
            defaults={
                'agent_name': request.user.get_full_name() or request.user.email,
                'agent_email': request.user.email,
                'department': 'general',
                'status': 'online'
            }
        )
        
        # Update agent status and timestamp
        agent.status = 'online'
        agent.last_seen_at = timezone.now()
        agent.save()
        
        return Response({
            'status': 'heartbeat received',
            'agent_status': agent.status,
            'last_seen_at': agent.last_seen_at.isoformat()
        })
        
    except Exception as e:
        return Response(
            {'error': f'Heartbeat failed: {str(e)}'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def get_notification_counts(request):
    """Get notification counts for users and agents"""
    try:
        if request.user.is_authenticated:
            # For authenticated users
            user_conversations = ChatConversation.objects.filter(user=request.user)
            
            # Count unread messages in user's conversations
            unread_messages = ChatMessage.objects.filter(
                conversation__in=user_conversations,
                sender_type='agent',  # Only count agent messages as unread for users
                is_read=False
            ).count()
            
            # Count active conversations
            active_conversations = user_conversations.filter(
                status__in=['active', 'waiting']
            ).count()
            
            return Response({
                'unread_messages': unread_messages,
                'active_conversations': active_conversations,
                'total_conversations': user_conversations.count(),
                'user_type': 'authenticated'
            })
        else:
            # For anonymous users, use session_id if provided
            session_id = request.GET.get('session_id')
            if session_id:
                session_conversations = ChatConversation.objects.filter(session_id=session_id)
                
                unread_messages = ChatMessage.objects.filter(
                    conversation__in=session_conversations,
                    sender_type='agent',
                    is_read=False
                ).count()
                
                active_conversations = session_conversations.filter(
                    status__in=['active', 'waiting']
                ).count()
                
                return Response({
                    'unread_messages': unread_messages,
                    'active_conversations': active_conversations,
                    'total_conversations': session_conversations.count(),
                    'user_type': 'anonymous',
                    'session_id': session_id
                })
            else:
                return Response({
                    'unread_messages': 0,
                    'active_conversations': 0,
                    'total_conversations': 0,
                    'user_type': 'anonymous',
                    'message': 'No session_id provided'
                })
                
    except Exception as e:
        return Response(
            {'error': f'Failed to get notification counts: {str(e)}'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def get_unread_count(request, conversation_id):
    """Get unread message count for a specific conversation"""
    try:
        conversation = get_object_or_404(ChatConversation, id=conversation_id)
        
        # Determine who the "other party" is (whose messages we count as unread)
        if request.user.is_authenticated:
            # For authenticated users, count agent messages as unread
            unread_count = ChatMessage.objects.filter(
                conversation=conversation,
                sender_type='agent',
                is_read=False
            ).count()
        else:
            # For anonymous users, also count agent messages as unread
            unread_count = ChatMessage.objects.filter(
                conversation=conversation,
                sender_type='agent',
                is_read=False
            ).count()
        
        return Response({
            'conversation_id': conversation_id,
            'unread_count': unread_count,
            'conversation_status': conversation.status
        })
        
    except Exception as e:
        return Response(
            {'error': f'Failed to get unread count: {str(e)}'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_agent_notification_summary(request):
    """Get notification summary for agents"""
    try:
        # Check if user is an agent
        try:
            agent = ChatAgent.objects.get(user=request.user)
        except ChatAgent.DoesNotExist:
            return Response({
                'error': 'User is not a chat agent'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Get conversations assigned to this agent
        agent_conversations = ChatConversation.objects.filter(agent=agent)
        
        # Count unread user messages in agent's conversations
        unread_messages = ChatMessage.objects.filter(
            conversation__in=agent_conversations,
            sender_type='user',  # Count user messages as unread for agents
            is_read=False
        ).count()
        
        # Count waiting conversations (unassigned in agent's department)
        waiting_conversations = ChatConversation.objects.filter(
            agent__isnull=True,
            status='waiting',
            department=agent.department
        ).count()
        
        # Count active conversations assigned to agent
        active_conversations = agent_conversations.filter(
            status='active'
        ).count()
        
        # Get recent conversations with unread counts
        recent_conversations = []
        for conv in agent_conversations.filter(status__in=['active', 'waiting'])[:5]:
            unread_in_conv = ChatMessage.objects.filter(
                conversation=conv,
                sender_type='user',
                is_read=False
            ).count()
            
            recent_conversations.append({
                'id': conv.id,
                'user_name': conv.get_user_display_name(),
                'subject': conv.subject,
                'unread_count': unread_in_conv,
                'status': conv.status,
                'last_message_at': conv.last_message_at.isoformat() if conv.last_message_at else None
            })
        
        return Response({
            'agent_id': agent.id,
            'agent_name': agent.agent_name,
            'unread_messages': unread_messages,
            'waiting_conversations': waiting_conversations,
            'active_conversations': active_conversations,
            'total_assigned_conversations': agent_conversations.count(),
            'recent_conversations': recent_conversations,
            'agent_status': agent.status,
            'current_load': f"{agent.current_active_chats}/{agent.max_concurrent_chats}"
        })
        
    except Exception as e:
        return Response(
            {'error': f'Failed to get agent notifications: {str(e)}'}, 
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# Import models at the end to avoid circular imports
from django.db import models
