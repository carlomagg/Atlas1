from django.contrib import admin
from .models import (
    Message,
    ChatRoom,
    ChatMessage,
    ChatRoomMembership,
    ChatTopic,
    ChatTopicMembership,
)

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'sender', 'recipient', 'created_at', 'status')
    list_filter = ('status', 'is_spam', 'is_flagged', 'is_reported', 'created_at')
    search_fields = ('subject', 'body', 'sender__email', 'recipient__email')
    date_hierarchy = 'created_at'

@admin.register(ChatRoom)
class ChatRoomAdmin(admin.ModelAdmin):
    list_display = ('name', 'state', 'is_active', 'created_at', 'get_member_count')
    list_filter = ('is_active', 'state', 'created_at')
    search_fields = ('name', 'state', 'description')
    date_hierarchy = 'created_at'
    
    def get_member_count(self, obj):
        return obj.memberships.count()
    get_member_count.short_description = 'Members'

@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'room', 'created_at', 'is_admin_broadcast', 'is_pinned')
    # Make boolean fields editable inline so they render as checkboxes instead of icons
    list_editable = ('is_admin_broadcast', 'is_pinned')
    # Ensure list_display_links does not include editable fields
    list_display_links = ('sender', 'room', 'created_at')
    list_filter = ('room__state', 'is_admin_broadcast', 'is_pinned', 'created_at')
    search_fields = ('content', 'sender__email', 'room__name', 'room__state')
    date_hierarchy = 'created_at'
    actions = ['pin_messages', 'unpin_messages']

    def pin_messages(self, request, queryset):
        queryset.update(is_pinned=True)
    pin_messages.short_description = "Pin selected messages"

    def unpin_messages(self, request, queryset):
        queryset.update(is_pinned=False)
    unpin_messages.short_description = "Unpin selected messages"

@admin.register(ChatRoomMembership)
class ChatRoomMembershipAdmin(admin.ModelAdmin):
    list_display = ('user', 'room', 'joined_at', 'is_muted', 'get_state')
    list_filter = ('room__state', 'is_muted', 'joined_at')
    search_fields = ('user__email', 'user__full_name', 'room__name', 'room__state')
    date_hierarchy = 'joined_at'
    actions = ['mute_members', 'unmute_members']

    def get_state(self, obj):
        return obj.room.state
    get_state.short_description = 'State'
    get_state.admin_order_field = 'room__state'

    def mute_members(self, request, queryset):
        queryset.update(is_muted=True)
    mute_members.short_description = "Mute selected members"

    def unmute_members(self, request, queryset):
        queryset.update(is_muted=False)
    unmute_members.short_description = "Unmute selected members" 

@admin.register(ChatTopicMembership)
class ChatTopicMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "topic", "joined_at")
    list_filter = ("joined_at",)
    search_fields = ("user__email", "topic__title")
    date_hierarchy = "joined_at"