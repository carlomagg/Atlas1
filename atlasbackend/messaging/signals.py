from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.db import transaction
from .models import ChatRoom, ChatRoomMembership

User = get_user_model()

@receiver(post_save, sender=User)
def handle_agent_state_chat_room(sender, instance, created, **kwargs):
    """
    Automatically manages chat room membership when:
    1. An agent is approved
    2. An agent's state is updated
    """
    if not instance.is_agent or not instance.is_agent_active or not instance.state:
        return

    # Get or create the chat room for the agent's state
    chat_room, _ = ChatRoom.objects.get_or_create(
        state=instance.state,
        defaults={
            'name': f"{instance.state} Agents Chat Room",
            'description': f"Chat room for agents in {instance.state}"
        }
    )

    # Add the agent to the chat room if not already a member
    ChatRoomMembership.objects.get_or_create(
        room=chat_room,
        user=instance
    )

    # Remove agent from other state chat rooms
    ChatRoomMembership.objects.filter(
        user=instance
    ).exclude(
        room=chat_room
    ).delete() 