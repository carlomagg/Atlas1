from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.views import APIView

from django.contrib.auth import get_user_model
from django.db.models import Q, Count, Case, When, IntegerField
from django.utils import timezone

from .models import Message, ChatRoom, ChatMessage, ChatRoomMembership
from products.models import ContactSellerRequest, ProductRequestReply

from .serializers import MessageSerializer, MessageListSerializer, ChatRoomSerializer, ChatMessageSerializer, ChatRoomMembershipSerializer
from .pagination import MessagePagination
from rest_framework.exceptions import PermissionDenied

User = get_user_model()

class MessageViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    parser_classes = (MultiPartParser, FormParser)
    filterset_fields = ['status', 'is_spam', 'is_flagged', 'is_reported', 'has_reply']
    search_fields = ['subject', 'body', 'recipient_name', 'recipient_email', 'recipient_atlas_id']
    ordering_fields = ['created_at', 'updated_at']
    ordering = ['-created_at']
    pagination_class = MessagePagination

    def get_queryset(self):
        user = self.request.user
        queryset = Message.objects.filter(
            Q(recipient=user) | Q(sender=user)
        ).select_related('sender', 'recipient', 'related_product')
        
        # Filter by sent time if provided
        sent_time = self.request.query_params.get('sent_time', None)
        if sent_time:
            if sent_time == 'today':
                queryset = queryset.filter(created_at__date=timezone.now().date())
            elif sent_time == 'this_week':
                queryset = queryset.filter(created_at__week=timezone.now().week)
            elif sent_time == 'this_month':
                queryset = queryset.filter(created_at__month=timezone.now().month)

        # Filter by ID number
        id_number = self.request.query_params.get('id_number', None)
        if id_number:
            queryset = queryset.filter(id=id_number)

        # Filter by name or email
        name_email = self.request.query_params.get('name_email', None)
        if name_email:
            queryset = queryset.filter(
                Q(recipient_name__icontains=name_email) |
                Q(recipient_email__icontains=name_email) |
                Q(sender__email__icontains=name_email) |
                Q(sender__first_name__icontains=name_email) |
                Q(sender__last_name__icontains=name_email)
            )

        return queryset

    def get_serializer_class(self):
        if self.action == 'list':
            return MessageListSerializer
        return MessageSerializer

    def perform_create(self, serializer):
        serializer.save(sender=self.request.user)

    @action(detail=False, methods=['get'])
    def inbox(self, request):
        messages = self.get_queryset().filter(
            recipient=request.user,
            status__in=['read', 'unread']
        )
        page = self.paginate_queryset(messages)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=False, methods=['get'])
    def sent(self, request):
        messages = self.get_queryset().filter(sender=request.user)
        page = self.paginate_queryset(messages)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=False, methods=['get'])
    def flagged(self, request):
        messages = self.get_queryset().filter(
            recipient=request.user,
            is_flagged=True
        )
        page = self.paginate_queryset(messages)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=False, methods=['get'])
    def reported(self, request):
        messages = self.get_queryset().filter(
            recipient=request.user,
            is_reported=True
        )
        page = self.paginate_queryset(messages)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=False, methods=['get'])
    def not_replied(self, request):
        messages = self.get_queryset().filter(
            recipient=request.user,
            has_reply=False
        )
        page = self.paginate_queryset(messages)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        user = request.user
        stats = self.get_queryset().filter(recipient=user).aggregate(
            total_messages=Count('id'),
            unread_count=Count(
                Case(When(status='unread', then=1), output_field=IntegerField())
            ),
            not_replied_count=Count(
                Case(When(has_reply=False, then=1), output_field=IntegerField())
            ),
            spam_count=Count(
                Case(When(is_spam=True, then=1), output_field=IntegerField())
            ),
            flagged_count=Count(
                Case(When(is_flagged=True, then=1), output_field=IntegerField())
            ),
            reported_count=Count(
                Case(When(is_reported=True, then=1), output_field=IntegerField())
            )
        )
        return Response(stats)

    @action(detail=True, methods=['post'])
    def reply(self, request, pk=None):
        parent_message = self.get_object()
        serializer = self.get_serializer(data={
            **request.data,
            'recipient': parent_message.sender.id,
            'parent_message': parent_message.id,
            'subject': f"Re: {parent_message.subject}"
        })
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        # Update parent message reply status
        parent_message.set_reply_status()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def mark_as_read(self, request, pk=None):
        message = self.get_object()
        message.mark_as_read()
        return Response({'status': 'marked as read'})

    @action(detail=True, methods=['post'])
    def mark_as_unread(self, request, pk=None):
        message = self.get_object()
        message.mark_as_unread()
        return Response({'status': 'marked as unread'})

    @action(detail=True, methods=['post'])
    def mark_as_spam(self, request, pk=None):
        message = self.get_object()
        message.mark_as_spam()
        return Response({'status': 'marked as spam'})

    @action(detail=True, methods=['post'])
    def flag(self, request, pk=None):
        message = self.get_object()
        message.mark_as_flagged()
        return Response({'status': 'message flagged'})

    @action(detail=True, methods=['post'])
    def report(self, request, pk=None):
        message = self.get_object()
        message.mark_as_reported()
        return Response({'status': 'message reported'})

    def destroy(self, request, *args, **kwargs):
        message = self.get_object()
        message.soft_delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

class ChatRoomViewSet(viewsets.ModelViewSet):
    serializer_class = ChatRoomSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_admin:
            return ChatRoom.objects.all()
        elif self.request.user.is_agent and self.request.user.is_agent_active:
            # Agents can only see their state's chat room
            return ChatRoom.objects.filter(state=self.request.user.state)
        raise PermissionDenied("Only active agents can access chat rooms")

    def perform_create(self, serializer):
        if not self.request.user.is_admin:
            raise PermissionDenied("Only admins can create chat rooms")
        serializer.save()

    @action(detail=True, methods=['post'])
    def broadcast_message(self, request, pk=None):
        if not request.user.is_admin:
            raise PermissionDenied("Only admins can broadcast messages")
        
        room = self.get_object()
        message = ChatMessage.objects.create(
            room=room,
            sender=request.user,
            content=request.data.get('content'),
            is_admin_broadcast=True
        )
        return Response(ChatMessageSerializer(message).data)

class ChatMessageViewSet(viewsets.ModelViewSet):
    serializer_class = ChatMessageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_admin:
            return ChatMessage.objects.all()
        elif self.request.user.is_agent and self.request.user.is_agent_active:
            # Agents can only see messages from their state's chat room
            return ChatMessage.objects.filter(room__state=self.request.user.state)
        raise PermissionDenied("Only active agents can access chat messages")

    def perform_create(self, serializer):
        if not self.request.user.is_agent and not self.request.user.is_admin:
            raise PermissionDenied("Only agents and admins can send messages")
        
        room = serializer.validated_data['room']
        if not self.request.user.is_admin and room.state != self.request.user.state:
            raise PermissionDenied("You can only send messages to your state's chat room")
        
        serializer.save(sender=self.request.user)

    @action(detail=True, methods=['post'])
    def pin_message(self, request, pk=None):
        if not request.user.is_admin:
            raise PermissionDenied("Only admins can pin messages")
        
        message = self.get_object()
        message.is_pinned = True
        message.save()
        return Response(ChatMessageSerializer(message).data)

class ChatRoomMembershipViewSet(viewsets.ModelViewSet):
    serializer_class = ChatRoomMembershipSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_admin:
            return ChatRoomMembership.objects.all()
        elif self.request.user.is_agent and self.request.user.is_agent_active:
            # Agents can only see memberships from their state's chat room
            return ChatRoomMembership.objects.filter(room__state=self.request.user.state)
        raise PermissionDenied("Only active agents can access chat room memberships")

    def perform_create(self, serializer):
        if not self.request.user.is_admin:
            raise PermissionDenied("Only admins can manage memberships")
        serializer.save()

    @action(detail=True, methods=['post'])
    def mute_room(self, request, pk=None):
        membership = self.get_object()
        if membership.user != request.user and not request.user.is_admin:
            raise PermissionDenied("You can only mute your own membership")
        
        membership.is_muted = True
        membership.save()
        return Response(ChatRoomMembershipSerializer(membership).data)

class NotificationsCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        last_login = user.last_login

        # Unread direct messages
        unread_messages = Message.objects.filter(
            recipient=user,
            status='unread'
        ).count()

        # Contact-seller requests for user's products since last login (if available)
        contact_requests_qs = ContactSellerRequest.objects.filter(
            product__seller=user
        )
        if last_login:
            contact_requests_qs = contact_requests_qs.filter(created_at__gte=last_login)
        contact_requests_new = contact_requests_qs.count()

        # Product request replies to requests created by the user since last login (if available)
        replies_qs = ProductRequestReply.objects.filter(
            product_request__created_by=user
        )
        if last_login:
            replies_qs = replies_qs.filter(created_at__gte=last_login)
        product_request_replies_new = replies_qs.count()

        total = unread_messages + contact_requests_new + product_request_replies_new

        return Response({
            'unread_messages': unread_messages,
            'new_contact_requests': contact_requests_new,
            'new_product_request_replies': product_request_replies_new,
            'total': total,
        })