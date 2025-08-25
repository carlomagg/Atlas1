from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    MessageViewSet,
    ChatRoomViewSet,
    ChatMessageViewSet,
    ChatRoomMembershipViewSet,
    NotificationsCountView,
)

router = DefaultRouter()
router.register(r'messages', MessageViewSet, basename='message')
router.register(r'chat-rooms', ChatRoomViewSet, basename='chatroom')
router.register(r'chat-messages', ChatMessageViewSet, basename='chatmessage')
router.register(r'chat-memberships', ChatRoomMembershipViewSet, basename='chatmembership')

urlpatterns = [
    path('', include(router.urls)),
    path('notifications/counts/', NotificationsCountView.as_view(), name='notifications-counts'),
]