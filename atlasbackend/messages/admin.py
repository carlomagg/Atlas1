from django.contrib import admin
from .models import Message

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'sender', 'recipient', 'status', 'created_at')
    list_filter = ('status', 'is_spam', 'created_at')
    search_fields = ('subject', 'body', 'sender__email', 'recipient__email', 'recipient_email', 'recipient_atlas_id')
    readonly_fields = ('created_at', 'updated_at')
    raw_id_fields = ('sender', 'recipient', 'related_product', 'parent_message')
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
