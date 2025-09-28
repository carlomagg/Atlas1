from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Create router for ViewSets
router = DefaultRouter()
router.register(r'conversations', views.ChatConversationViewSet, basename='conversation')
router.register(r'agents', views.ChatAgentViewSet, basename='agent')

# Define URL patterns
urlpatterns = [
    # Include router URLs
    path('', include(router.urls)),
    
    # Conversation management endpoints
    path('conversations/<int:conversation_id>/messages/', 
         views.get_conversation_messages, 
         name='conversation-messages'),
    
    path('conversations/<int:conversation_id>/messages/create/', 
         views.ChatMessageViewSet.as_view({'post': 'create'}), 
         name='create-message'),
    
    path('conversations/<int:conversation_id>/messages/<int:pk>/read/', 
         views.ChatMessageViewSet.as_view({'patch': 'mark_read'}), 
         name='mark-message-read'),
    
    # User-specific conversation endpoints
    path('conversations/user/<int:user_id>/', 
         views.get_user_conversations, 
         name='user-conversations'),
    
    path('conversations/session/<str:session_id>/', 
         views.get_conversations_by_session, 
         name='session-conversations'),
    
    # Chat session management
    path('sessions/create/', 
         views.create_chat_session, 
         name='create-session'),
    
    # Real-time features
    path('conversations/<int:conversation_id>/typing/', 
         views.send_typing_indicator, 
         name='typing-indicator'),
    
    # Debug endpoints
    path('debug/test-websocket/<int:conversation_id>/', 
         views.test_websocket_broadcast, 
         name='test-websocket'),
    
    # Agent status management
    path('agents/heartbeat/', 
         views.agent_heartbeat, 
         name='agent-heartbeat'),
    
    # Notification counts
    path('notifications/counts/', 
         views.get_notification_counts, 
         name='notification-counts'),
    path('conversations/<int:conversation_id>/unread-count/', 
         views.get_unread_count, 
         name='unread-count'),
    path('agents/notification-summary/', 
         views.get_agent_notification_summary, 
         name='agent-notifications'),
]

# WebSocket URL patterns (for routing.py)
from .consumers import ChatConsumer, AgentConsumer

websocket_urlpatterns = [
    path('ws/chat/<int:conversation_id>/', ChatConsumer.as_asgi()),
    path('ws/agents/', AgentConsumer.as_asgi()),
]
