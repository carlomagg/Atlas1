from django.db import models
from django.conf import settings
from django.utils import timezone

class Message(models.Model):
    MESSAGE_STATUS = (
        ('unread', 'Unread'),
        ('read', 'Read'),
        ('spam', 'Spam'),
        ('deleted', 'Deleted'),
    )

    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_messages')
    recipient_email = models.EmailField(blank=True, null=True)  # For non-registered users
    recipient_atlas_id = models.CharField(max_length=100, blank=True, null=True)  # For Atlas ID lookup
    recipient_name = models.CharField(max_length=255, blank=True, null=True)  # For name lookup
    
    subject = models.CharField(max_length=255)
    body = models.TextField()  # Will store HTML content from rich text editor
    
    # File attachments
    attachment = models.FileField(upload_to='message_attachments/', blank=True, null=True)
    attachment_name = models.CharField(max_length=255, blank=True, null=True)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=20, choices=MESSAGE_STATUS, default='unread')
    is_spam = models.BooleanField(default=False)
    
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
        
    def soft_delete(self):
        self.status = 'deleted'
        self.save()
