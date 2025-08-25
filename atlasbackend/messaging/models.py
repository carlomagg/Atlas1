from django.db import models
from django.conf import settings
from django.utils import timezone
from django_countries.fields import CountryField
from cloudinary_storage.storage import RawMediaCloudinaryStorage

class Message(models.Model):
    MESSAGE_STATUS = (
        ('unread', 'Unread'),
        ('read', 'Read'),
        ('spam', 'Spam'),
        ('deleted', 'Deleted'),
        ('flagged', 'Flagged'),  # Added for Flag Message feature
        ('reported', 'Reported'),  # Added for Report Message feature
        ('not_replied', 'Not Yet Replied')  # Added for Not yet replied status
    )

    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_messages')
    recipient_email = models.EmailField(blank=True, null=True)  # For non-registered users
    recipient_atlas_id = models.CharField(max_length=100, blank=True, null=True)  # For Atlas ID lookup
    recipient_name = models.CharField(max_length=255, blank=True, null=True)  # For name lookup
    
    subject = models.CharField(max_length=255)
    body = models.TextField()  # Will store HTML content from rich text editor
    
    # File attachments (store all types on Cloudinary as raw files)
    attachment = models.FileField(upload_to='message_attachments/', storage=RawMediaCloudinaryStorage(), blank=True, null=True)
    attachment_name = models.CharField(max_length=255, blank=True, null=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=20, choices=MESSAGE_STATUS, default='unread')
    is_spam = models.BooleanField(default=False)
    is_flagged = models.BooleanField(default=False)  # Added for Flag Message feature
    is_reported = models.BooleanField(default=False)  # Added for Report Message feature
    has_reply = models.BooleanField(default=False)  # To track if message has been replied to
    
    # For product-related messages
    related_product = models.ForeignKey('products.Product', on_delete=models.SET_NULL, null=True, blank=True)
    
    # For message threading
    parent_message = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"{self.subject} - From: {self.sender} To: {self.recipient}"
        
    def mark_as_read(self):
        if self.status == 'unread':
            self.status = 'read'
            self.save()
            
    def mark_as_unread(self):
        if self.status == 'read':
            self.status = 'unread'
            self.save()
            
    def mark_as_spam(self):
        self.status = 'spam'
        self.is_spam = True
        self.save()
        
    def mark_as_flagged(self):
        self.status = 'flagged'
        self.is_flagged = True
        self.save()
        
    def mark_as_reported(self):
        self.status = 'reported'
        self.is_reported = True
        self.save()
        
    def soft_delete(self):
        self.status = 'deleted'
        self.save()
        
    def set_reply_status(self):
        self.has_reply = True
        self.save()

class ChatRoom(models.Model):
    """
    Represents a chat room for agents from the same state
    """
    name = models.CharField(max_length=255)  # e.g. "Lagos Agents Chat Room"
    country = CountryField(blank=True, null=True)
    state = models.CharField(max_length=100)  # e.g. "Lagos"
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    # New: allow a global/public room independent of country/state
    is_public = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.state} Agents Chat Room"

    class Meta:
        ordering = ['state']
        unique_together = ('country', 'state')

class ChatTopic(models.Model):
    """
    Forum-like topic within a chat room. Public room can have many topics.
    """
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='topics')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_chat_topics')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_locked = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.room.name})"

class ChatMessage(models.Model):
    """
    Represents a message in a chat room
    """
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chat_messages')
    # Optional text; forum messages will be file-only via API validation
    content = models.TextField(blank=True, null=True)
    # Optional topic association for forum-like conversations
    topic = models.ForeignKey('ChatTopic', on_delete=models.CASCADE, related_name='messages', null=True, blank=True)
    attachment = models.FileField(upload_to='chat_attachments/', storage=RawMediaCloudinaryStorage(), blank=True, null=True)
    attachment_name = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_admin_broadcast = models.BooleanField(default=False)
    is_pinned = models.BooleanField(default=False)
    
    def __str__(self):
        return f"Message from {self.sender} in {self.room}"

    class Meta:
        ordering = ['created_at']

class ChatRoomMembership(models.Model):
    """
    Tracks which agents are members of which chat rooms
    """
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chat_room_memberships')
    joined_at = models.DateTimeField(auto_now_add=True)
    last_read_at = models.DateTimeField(default=timezone.now)
    is_muted = models.BooleanField(default=False)

    class Meta:
        unique_together = ('room', 'user')
        ordering = ['joined_at']

    def __str__(self):
        return f"{self.user} in {self.room}"

class ChatTopicMembership(models.Model):
    """
    Tracks which users have joined which topics (for notifications/visibility)
    """
    topic = models.ForeignKey(ChatTopic, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chat_topic_memberships')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('topic', 'user')
        ordering = ['joined_at']

    def __str__(self):
        return f"{self.user} in topic {self.topic}"