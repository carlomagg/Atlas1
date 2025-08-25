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
    actions = ['purge_deleted_messages', 'delete_selected_hard']

    def purge_deleted_messages(self, request, queryset):
        # Permanently remove all messages currently marked as deleted
        deleted_qs = Message.objects.filter(status='deleted')
        count = deleted_qs.count()
        deleted_qs.delete()
        self.message_user(request, f"Permanently removed {count} soft-deleted messages.")
    purge_deleted_messages.short_description = "Permanently purge all soft-deleted messages"

    def delete_selected_hard(self, request, queryset):
        # Permanently delete the selected messages
        count = queryset.count()
        queryset.delete()
        self.message_user(request, f"Permanently deleted {count} selected messages.")
    delete_selected_hard.short_description = "Permanently delete selected messages"
