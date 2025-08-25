from django.shortcuts import render
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from django.contrib.auth import get_user_model
from django.db.models import Q, Count, Case, When, IntegerField
from .models import Message
from .serializers import MessageSerializer, MessageListSerializer, ProductMessageSerializer

User = get_user_model()

class MessageViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    parser_classes = (MultiPartParser, FormParser, JSONParser)
    filterset_fields = ['status', 'is_spam']
    search_fields = ['subject', 'body', 'recipient_name', 'recipient_email', 'recipient_atlas_id']
    ordering_fields = ['created_at', 'updated_at']
    ordering = ['-created_at']

    def get_queryset(self):
        user = self.request.user
        return Message.objects.filter(
            Q(recipient=user) | Q(sender=user)
        ).select_related('sender', 'recipient', 'related_product')

    def get_serializer_class(self):
        if self.action == 'list':
            return MessageListSerializer
        return MessageSerializer

    def perform_create(self, serializer):
        # Set the sender as the current user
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
    def spam(self, request):
        messages = self.get_queryset().filter(
            recipient=request.user,
            is_spam=True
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
                Case(
                    When(status='unread', then=1),
                    output_field=IntegerField(),
                )
            ),
            spam_count=Count(
                Case(
                    When(is_spam=True, then=1),
                    output_field=IntegerField(),
                )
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

    def destroy(self, request, *args, **kwargs):
        message = self.get_object()
        # Perform a hard delete so the message is removed from the database
        # and does not appear in Django admin.
        message.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
        
    @action(detail=False, methods=['get'])
    def product_messages(self, request):
        """
        Retrieve all product-related messages (contact seller messages) for the current user.
        This separates product inquiries from regular messages for easier management.
        """
        # Get messages where the user is either sender or recipient AND related_product is not null
        messages = self.get_queryset().filter(
            Q(recipient=request.user) | Q(sender=request.user),
            related_product__isnull=False
        ).select_related('related_product')
        
        # Optional filtering by product ID if provided
        product_id = request.query_params.get('product_id')
        if product_id:
            messages = messages.filter(related_product_id=product_id)
            
        # Optional filtering by role (as sender or recipient)
        role = request.query_params.get('role')
        if role == 'sender':
            messages = messages.filter(sender=request.user)
        elif role == 'recipient':
            messages = messages.filter(recipient=request.user)
            
        page = self.paginate_queryset(messages)
        serializer = ProductMessageSerializer(page, many=True, context={'request': request})
        return self.get_paginated_response(serializer.data)
