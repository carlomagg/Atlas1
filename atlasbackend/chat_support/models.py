from django.db import models
from django.conf import settings
from django.utils import timezone
import uuid


class ChatSession(models.Model):
    """For tracking anonymous user sessions"""
    session_id = models.CharField(max_length=255, unique=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    page_url = models.URLField(max_length=500, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    last_activity_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'chat_sessions'
        ordering = ['-created_at']

    def __str__(self):
        return f"Session {self.session_id[:8]}..."


class ChatAgent(models.Model):
    """Support agents who handle chat conversations"""
    STATUS_CHOICES = [
        ('online', 'Online'),
        ('offline', 'Offline'),
        ('busy', 'Busy'),
        ('away', 'Away'),
    ]
    
    DEPARTMENT_CHOICES = [
        ('general', 'General Support'),
        ('technical', 'Technical Support'),
        ('billing', 'Billing Support'),
        ('sales', 'Sales Support'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chat_agent_profile'
    )
    agent_name = models.CharField(max_length=255)
    agent_email = models.EmailField()
    avatar_url = models.URLField(max_length=500, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='offline', db_index=True)
    department = models.CharField(max_length=100, choices=DEPARTMENT_CHOICES, default='general', db_index=True)
    max_concurrent_chats = models.PositiveIntegerField(default=5)
    current_active_chats = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'chat_agents'
        ordering = ['agent_name']

    def __str__(self):
        return f"{self.agent_name} ({self.department})"

    def is_available(self):
        """Check if agent is available to take new chats"""
        return (
            self.is_active and 
            self.status == 'online' and 
            self.current_active_chats < self.max_concurrent_chats
        )


class ChatConversation(models.Model):
    """Chat conversation between user and support agent"""
    STATUS_CHOICES = [
        ('waiting', 'Waiting for Agent'),
        ('active', 'Active'),
        ('closed', 'Closed'),
        ('resolved', 'Resolved'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]
    
    DEPARTMENT_CHOICES = [
        ('general', 'General Support'),
        ('technical', 'Technical Support'),
        ('billing', 'Billing Support'),
        ('sales', 'Sales Support'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='chat_conversations',
        db_index=True
    )
    session_id = models.CharField(max_length=255, db_index=True)  # For anonymous users
    agent = models.ForeignKey(
        ChatAgent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_conversations',
        db_index=True
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='waiting', db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    subject = models.CharField(max_length=255, null=True, blank=True)
    department = models.CharField(max_length=100, choices=DEPARTMENT_CHOICES, default='general')
    
    # For anonymous users
    user_email = models.EmailField(null=True, blank=True)
    user_name = models.CharField(max_length=255, null=True, blank=True)
    user_avatar_url = models.URLField(max_length=500, null=True, blank=True)
    
    last_message_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'chat_conversations'
        ordering = ['-created_at']

    def __str__(self):
        if self.user:
            return f"Chat with {self.user.company_name or self.user.email} - {self.status}"
        return f"Anonymous chat ({self.user_name or 'Unknown'}) - {self.status}"

    def get_user_display_name(self):
        """Get display name for the user"""
        if self.user:
            return self.user.company_name or self.user.first_name or self.user.email
        return self.user_name or 'Anonymous User'

    def get_user_avatar_url(self):
        """Get avatar URL for the user with fallback"""
        if self.user and hasattr(self.user, 'avatar_url') and self.user.avatar_url:
            return self.user.avatar_url
        elif self.user_avatar_url:
            return self.user_avatar_url
        else:
            # Generate fallback avatar
            name = self.get_user_display_name()
            return f"https://ui-avatars.com/api/?name={name.replace(' ', '+')}&background=3B82F6&color=fff"

    def close_conversation(self):
        """Close the conversation and update agent's active chat count"""
        self.status = 'closed'
        self.closed_at = timezone.now()
        self.save()
        
        if self.agent:
            self.agent.current_active_chats = max(0, self.agent.current_active_chats - 1)
            self.agent.save()


class ChatMessage(models.Model):
    """Individual messages in a chat conversation"""
    SENDER_TYPE_CHOICES = [
        ('user', 'User'),
        ('agent', 'Agent'),
        ('system', 'System'),
    ]
    
    MESSAGE_TYPE_CHOICES = [
        ('text', 'Text'),
        ('image', 'Image'),
        ('file', 'File'),
        ('system_notification', 'System Notification'),
    ]

    conversation = models.ForeignKey(
        ChatConversation,
        on_delete=models.CASCADE,
        related_name='messages',
        db_index=True
    )
    sender_type = models.CharField(max_length=20, choices=SENDER_TYPE_CHOICES, db_index=True)
    sender_id = models.BigIntegerField(null=True, blank=True)  # user_id or agent_id
    message_text = models.TextField()
    message_type = models.CharField(max_length=30, choices=MESSAGE_TYPE_CHOICES, default='text')
    
    # File attachments
    file_url = models.URLField(max_length=500, null=True, blank=True)
    file_name = models.CharField(max_length=255, null=True, blank=True)
    file_size = models.PositiveIntegerField(null=True, blank=True)
    
    # Message metadata
    is_read = models.BooleanField(default=False, db_index=True)
    sender_name = models.CharField(max_length=255, null=True, blank=True)
    sender_avatar_url = models.URLField(max_length=500, null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'chat_messages'
        ordering = ['created_at']

    def __str__(self):
        return f"{self.sender_type} message in {self.conversation}"

    def save(self, *args, **kwargs):
        # Auto-populate sender details based on sender_type and sender_id
        if not self.sender_name or not self.sender_avatar_url:
            self.populate_sender_details()
        
        # Update conversation's last_message_at
        if not self.pk:  # Only for new messages
            self.conversation.last_message_at = timezone.now()
            self.conversation.save(update_fields=['last_message_at'])
        
        super().save(*args, **kwargs)

    def populate_sender_details(self):
        """Auto-populate sender name and avatar based on sender type"""
        if self.sender_type == 'user':
            if self.conversation.user and self.sender_id == self.conversation.user.id:
                # Authenticated user
                user = self.conversation.user
                self.sender_name = user.company_name or user.first_name or user.email
                if hasattr(user, 'avatar_url') and user.avatar_url:
                    self.sender_avatar_url = user.avatar_url
                else:
                    self.sender_avatar_url = f"https://ui-avatars.com/api/?name={self.sender_name.replace(' ', '+')}&background=3B82F6&color=fff"
            else:
                # Anonymous user
                self.sender_name = self.conversation.user_name or 'Anonymous User'
                self.sender_avatar_url = self.conversation.user_avatar_url or f"https://ui-avatars.com/api/?name={self.sender_name.replace(' ', '+')}&background=3B82F6&color=fff"
        
        elif self.sender_type == 'agent' and self.sender_id:
            try:
                agent = ChatAgent.objects.get(id=self.sender_id)
                self.sender_name = agent.agent_name
                self.sender_avatar_url = agent.avatar_url or f"https://ui-avatars.com/api/?name={agent.agent_name.replace(' ', '+')}&background=10B981&color=fff"
            except ChatAgent.DoesNotExist:
                self.sender_name = 'Support Agent'
                self.sender_avatar_url = "https://ui-avatars.com/api/?name=Support+Agent&background=10B981&color=fff"
        
        elif self.sender_type == 'system':
            self.sender_name = 'System'
            self.sender_avatar_url = "https://ui-avatars.com/api/?name=System&background=6B7280&color=fff"
