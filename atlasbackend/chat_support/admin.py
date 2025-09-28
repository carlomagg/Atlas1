from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse, path
from django.utils.safestring import mark_safe
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.contrib.admin.views.decorators import staff_member_required
from .models import ChatConversation, ChatMessage, ChatAgent, ChatSession


@admin.register(ChatAgent)
class ChatAgentAdmin(admin.ModelAdmin):
    """Admin interface for Chat Agents"""
    list_display = [
        'agent_name', 'agent_email', 'department', 'status', 
        'current_active_chats', 'max_concurrent_chats', 'is_active', 
        'last_seen_at', 'created_at'
    ]
    list_filter = ['status', 'department', 'is_active', 'created_at']
    search_fields = ['agent_name', 'agent_email', 'user__email', 'user__company_name']
    readonly_fields = ['current_active_chats', 'last_seen_at', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Agent Information', {
            'fields': ('user', 'agent_name', 'agent_email', 'avatar_url')
        }),
        ('Status & Availability', {
            'fields': ('status', 'department', 'is_active', 'last_seen_at')
        }),
        ('Chat Management', {
            'fields': ('max_concurrent_chats', 'current_active_chats')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user')


class ChatMessageInline(admin.TabularInline):
    """Inline for displaying messages in conversation admin"""
    model = ChatMessage
    extra = 0
    readonly_fields = ['sender_name', 'sender_avatar_url', 'created_at']
    fields = [
        'sender_type', 'sender_name', 'message_text', 'message_type', 
        'is_read', 'created_at'
    ]
    
    def has_add_permission(self, request, obj=None):
        return False


class ChatConversationAdmin(admin.ModelAdmin):
    """Admin interface for Chat Conversations"""
    list_display = [
        'id', 'get_user_display', 'agent', 'status', 'priority', 
        'department', 'subject', 'message_count', 'last_message_at', 'reply_link'
    ]
    list_filter = ['status', 'priority', 'department', 'created_at', 'agent']
    search_fields = [
        'user__email', 'user__company_name', 'user_email', 'user_name', 
        'subject', 'agent__agent_name'
    ]
    readonly_fields = [
        'session_id', 'last_message_at', 'created_at', 'updated_at', 
        'closed_at', 'message_count', 'user_avatar_display'
    ]
    
    fieldsets = (
        ('Conversation Details', {
            'fields': ('user', 'session_id', 'subject', 'status', 'priority', 'department')
        }),
        ('Anonymous User Info', {
            'fields': ('user_email', 'user_name', 'user_avatar_url', 'user_avatar_display'),
            'classes': ('collapse',)
        }),
        ('Agent Assignment', {
            'fields': ('agent',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'last_message_at', 'closed_at'),
            'classes': ('collapse',)
        }),
    )
    
    inlines = [ChatMessageInline]
    
    def get_user_display(self, obj):
        """Display user information"""
        if obj.user:
            return f"{obj.user.company_name or obj.user.email}"
        return f"{obj.user_name} ({obj.user_email})"
    get_user_display.short_description = 'User'
    
    def message_count(self, obj):
        """Count of messages in conversation"""
        return obj.messages.count()
    message_count.short_description = 'Messages'
    
    def user_avatar_display(self, obj):
        """Display user avatar"""
        avatar_url = obj.get_user_avatar_url()
        if avatar_url:
            return format_html(
                '<img src="{}" width="50" height="50" style="border-radius: 50%;" />',
                avatar_url
            )
        return "No avatar"
    user_avatar_display.short_description = 'Avatar'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user', 'agent').prefetch_related('messages')

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'agent-dashboard/',
                self.admin_site.admin_view(self.agent_dashboard_view),
                name='chat_support_agent_dashboard',
            ),
            path(
                '<int:conversation_id>/reply/',
                self.admin_site.admin_view(self.reply_view),
                name='chat_support_chatconversation_reply',
            ),
            path(
                '<int:conversation_id>/quick_reply/',
                self.admin_site.admin_view(self.quick_reply_ajax),
                name='chat_support_chatconversation_quick_reply',
            ),
        ]
        return custom_urls + urls

    def agent_dashboard_view(self, request):
        """Agent dashboard showing their active conversations"""
        # Get or create agent profile for current user
        from django.utils import timezone
        try:
            agent = ChatAgent.objects.get(user=request.user)
            # Only update status if agent was recently active (within 5 minutes)
            time_diff = timezone.now() - (agent.last_seen_at or agent.created_at)
            if time_diff.total_seconds() > 300:  # 5 minutes
                agent.status = 'online'
            agent.last_seen_at = timezone.now()
            agent.save()
        except ChatAgent.DoesNotExist:
            # Create agent profile if it doesn't exist
            agent = ChatAgent.objects.create(
                user=request.user,
                agent_name=request.user.get_full_name() or request.user.email,
                agent_email=request.user.email,
                department='general',
                status='online',
                last_seen_at=timezone.now()
            )
        
        # Get conversations assigned to this agent
        active_conversations = ChatConversation.objects.filter(
            agent=agent,
            status__in=['active', 'waiting']
        ).select_related('user').prefetch_related('messages').order_by('-last_message_at')
        
        # Get unassigned conversations in agent's department
        waiting_conversations = ChatConversation.objects.filter(
            agent__isnull=True,
            status='waiting',
            department=agent.department
        ).select_related('user').prefetch_related('messages').order_by('-created_at')[:5]
        
        context = {
            'agent': agent,
            'active_conversations': active_conversations,
            'waiting_conversations': waiting_conversations,
            'title': 'Agent Dashboard',
        }
        
        return render(request, 'admin/chat_support/agent_dashboard.html', context)

    def reply_view(self, request, conversation_id):
        """Custom view for replying to conversations"""
        conversation = get_object_or_404(ChatConversation, id=conversation_id)
        
        if request.method == 'POST':
            message_text = request.POST.get('message_text', '').strip()
            if message_text:
                # Get or create agent profile for current user
                agent, created = ChatAgent.objects.get_or_create(
                    user=request.user,
                    defaults={
                        'agent_name': request.user.get_full_name() or request.user.email,
                        'agent_email': request.user.email,
                        'department': 'general',
                        'status': 'online'
                    }
                )
                
                # Update agent status to online and last seen
                from django.utils import timezone
                agent.status = 'online'
                agent.last_seen_at = timezone.now()
                agent.save()
                
                # Broadcast agent status update
                self.broadcast_agent_status_update(agent)
                
                # Create the reply message
                message = ChatMessage.objects.create(
                    conversation=conversation,
                    sender_type='agent',
                    sender_id=agent.id,
                    message_text=message_text,
                    message_type='text'
                )
                
                # Assign agent to conversation if not already assigned
                if not conversation.agent:
                    conversation.agent = agent
                    conversation.status = 'active'
                    conversation.save()
                
                messages.success(request, 'Reply sent successfully!')
                return redirect('admin:chat_support_chatconversation_reply', conversation_id=conversation_id)
        
        # Get all messages for the conversation
        conversation_messages = conversation.messages.all().order_by('created_at')
        
        context = {
            'conversation': conversation,
            'messages': conversation_messages,
            'title': f'Reply to Conversation #{conversation.id}',
        }
        
        return render(request, 'admin/chat_support/conversation_reply.html', context)

    @csrf_exempt
    def quick_reply_ajax(self, request, conversation_id):
        """AJAX endpoint for quick replies"""
        if request.method != 'POST':
            return JsonResponse({'error': 'POST method required'}, status=405)
        
        conversation = get_object_or_404(ChatConversation, id=conversation_id)
        message_text = request.POST.get('message_text', '').strip()
        
        if not message_text:
            return JsonResponse({'error': 'Message text is required'}, status=400)
        
        try:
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
            
            # Update agent status to online and last seen
            from django.utils import timezone
            agent.status = 'online'
            agent.last_seen_at = timezone.now()
            agent.save()
            
            # Create reply message
            message = ChatMessage.objects.create(
                conversation=conversation,
                sender_type='agent',
                sender_id=agent.id,
                message_text=message_text,
                message_type='text'
            )
            
            # Assign agent if needed
            if not conversation.agent:
                conversation.agent = agent
                conversation.status = 'active'
                conversation.save()
            
            return JsonResponse({
                'success': True,
                'message': {
                    'id': message.id,
                    'sender_name': message.sender_name,
                    'message_text': message.message_text,
                    'created_at': message.created_at.strftime('%Y-%m-%d %H:%M:%S')
                }
            })
            
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

    def broadcast_agent_status_update(self, agent):
        """Broadcast agent status update via WebSocket"""
        try:
            from channels.layers import get_channel_layer
            from asgiref.sync import async_to_sync
            
            channel_layer = get_channel_layer()
            if channel_layer:
                # Broadcast to all conversations this agent is in
                conversations = ChatConversation.objects.filter(agent=agent)
                for conversation in conversations:
                    async_to_sync(channel_layer.group_send)(
                        f"chat_{conversation.id}",
                        {
                            'type': 'agent_status_update',
                            'agent_id': agent.id,
                            'agent_name': agent.agent_name,
                            'status': agent.status
                        }
                    )
        except Exception as e:
            # Silently fail if WebSocket not available
            pass

    def reply_link(self, obj):
        """Add reply link to conversation list"""
        url = reverse('admin:chat_support_chatconversation_reply', args=[obj.id])
        return format_html(
            '<a href="{}" class="button" style="background: #417690; color: white; padding: 5px 10px; text-decoration: none; border-radius: 3px;">Reply</a>',
            url
        )
    reply_link.short_description = 'Actions'


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    """Admin interface for Chat Messages"""
    list_display = [
        'id', 'conversation_link', 'sender_type', 'sender_name', 
        'message_preview', 'message_type', 'is_read', 'created_at'
    ]
    list_filter = ['sender_type', 'message_type', 'is_read', 'created_at']
    search_fields = [
        'message_text', 'sender_name', 'conversation__user__email',
        'conversation__user_name', 'conversation__subject'
    ]
    readonly_fields = [
        'conversation', 'sender_name', 'sender_avatar_url', 'created_at', 
        'updated_at', 'sender_avatar_display'
    ]
    
    fieldsets = (
        ('Message Details', {
            'fields': ('conversation', 'sender_type', 'sender_id', 'message_text', 'message_type')
        }),
        ('Sender Information', {
            'fields': ('sender_name', 'sender_avatar_url', 'sender_avatar_display')
        }),
        ('File Attachment', {
            'fields': ('file_url', 'file_name', 'file_size'),
            'classes': ('collapse',)
        }),
        ('Status & Timestamps', {
            'fields': ('is_read', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def conversation_link(self, obj):
        """Link to conversation admin"""
        url = reverse('admin:chat_support_chatconversation_change', args=[obj.conversation.id])
        return format_html('<a href="{}">{}</a>', url, str(obj.conversation))
    conversation_link.short_description = 'Conversation'
    
    def message_preview(self, obj):
        """Preview of message text"""
        if len(obj.message_text) > 50:
            return obj.message_text[:50] + '...'
        return obj.message_text
    message_preview.short_description = 'Message'
    
    def sender_avatar_display(self, obj):
        """Display sender avatar"""
        if obj.sender_avatar_url:
            return format_html(
                '<img src="{}" width="30" height="30" style="border-radius: 50%;" />',
                obj.sender_avatar_url
            )
        return "No avatar"
    sender_avatar_display.short_description = 'Avatar'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('conversation', 'conversation__user', 'conversation__agent')


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    """Admin interface for Chat Sessions"""
    list_display = [
        'session_id_short', 'ip_address', 'page_url', 'conversation_count',
        'created_at', 'last_activity_at'
    ]
    list_filter = ['created_at', 'last_activity_at']
    search_fields = ['session_id', 'ip_address', 'page_url']
    readonly_fields = ['session_id', 'created_at', 'last_activity_at', 'conversation_count']
    
    fieldsets = (
        ('Session Information', {
            'fields': ('session_id', 'ip_address', 'user_agent', 'page_url')
        }),
        ('Activity Tracking', {
            'fields': ('created_at', 'last_activity_at', 'conversation_count')
        }),
    )
    
    def session_id_short(self, obj):
        """Display shortened session ID"""
        return f"{obj.session_id[:8]}..."
    session_id_short.short_description = 'Session ID'
    
    def conversation_count(self, obj):
        """Count of conversations for this session"""
        return ChatConversation.objects.filter(session_id=obj.session_id).count()
    conversation_count.short_description = 'Conversations'


# Register the admin classes
admin.site.register(ChatConversation, ChatConversationAdmin)

# Admin site customization
admin.site.site_header = "Atlas Chat Support Administration"
admin.site.site_title = "Chat Support Admin"
admin.site.index_title = "Welcome to Chat Support Administration"
