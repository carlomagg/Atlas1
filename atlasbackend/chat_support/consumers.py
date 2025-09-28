import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from .models import ChatConversation, ChatMessage, ChatAgent

User = get_user_model()


class ChatConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for real-time chat functionality"""
    
    async def connect(self):
        """Handle WebSocket connection"""
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f"chat_{self.conversation_id}"
        
        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Send connection confirmation
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'conversation_id': self.conversation_id
        }))

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        """Handle messages from WebSocket"""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type')
            
            if message_type == 'chat_message':
                await self.handle_chat_message(text_data_json)
            elif message_type == 'typing':
                await self.handle_typing_indicator(text_data_json)
            elif message_type == 'mark_read':
                await self.handle_mark_read(text_data_json)
                
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON format'
            }))

    async def handle_chat_message(self, data):
        """Handle new chat message"""
        message_text = data.get('message_text', '').strip()
        sender_type = data.get('sender_type', 'user')
        sender_id = data.get('sender_id')
        message_type = data.get('message_type', 'text')
        
        if message_text:
            # Create message in database
            message = await self.create_message(
                conversation_id=self.conversation_id,
                sender_type=sender_type,
                sender_id=sender_id,
                message_text=message_text,
                message_type=message_type
            )
            
            if message:
                # Broadcast message to all clients in the room
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'chat_message_broadcast',
                        'message': {
                            'id': message['id'],
                            'conversation_id': message['conversation_id'],
                            'sender_type': message['sender_type'],
                            'sender_id': message['sender_id'],
                            'sender_name': message['sender_name'],
                            'sender_avatar_url': message['sender_avatar_url'],
                            'message_text': message['message_text'],
                            'message_type': message['message_type'],
                            'created_at': message['created_at']
                        }
                    }
                )

    async def handle_typing_indicator(self, data):
        """Handle typing indicator"""
        sender_type = data.get('sender_type', 'user')
        sender_name = data.get('sender_name', 'User')
        is_typing = data.get('is_typing', True)
        
        # Broadcast typing indicator to room group
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'typing_indicator',
                'sender_type': sender_type,
                'sender_name': sender_name,
                'is_typing': is_typing
            }
        )

    async def handle_mark_read(self, data):
        """Handle mark message as read"""
        message_id = data.get('message_id')
        if message_id:
            await self.mark_message_read(message_id)

    # Handler methods for different message types
    async def new_message(self, event):
        """Send new message to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'new_message',
            'data': event['message']
        }))
    
    async def chat_message_broadcast(self, event):
        """Broadcast chat message to WebSocket clients"""
        await self.send(text_data=json.dumps({
            'type': 'new_message',
            'data': event['message']
        }))
    
    async def notification_count_update(self, event):
        """Send notification count update to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'notification_count_update',
            'data': event['counts']
        }))
    
    async def agent_status_update(self, event):
        """Send agent status update to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'agent_status_update',
            'data': {
                'agent_id': event['agent_id'],
                'agent_name': event['agent_name'],
                'status': event['status']
            }
        }))

    async def typing_indicator(self, event):
        """Send typing indicator to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'typing',
            'data': {
                'sender_type': event['sender_type'],
                'sender_name': event['sender_name'],
                'is_typing': event['is_typing']
            }
        }))

    async def agent_status_update(self, event):
        """Send agent status update to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'agent_status',
            'data': {
                'agent_id': event['agent_id'],
                'agent_name': event['agent_name'],
                'status': event['status']
            }
        }))

    # Database operations
    @database_sync_to_async
    def save_message(self, conversation_id, sender_type, sender_id, message_text, message_type):
        """Save message to database"""
        try:
            conversation = ChatConversation.objects.get(id=conversation_id)
            
            message = ChatMessage(
                conversation=conversation,
                sender_type=sender_type,
                sender_id=sender_id,
                message_text=message_text,
                message_type=message_type
            )
            message.populate_sender_details()
            message.save()
            
            return {
                'id': message.id,
                'conversation_id': message.conversation.id,
                'sender_type': message.sender_type,
                'sender_id': message.sender_id,
                'sender_name': message.sender_name,
                'sender_avatar_url': message.sender_avatar_url,
                'message_text': message.message_text,
                'message_type': message.message_type,
                'created_at': message.created_at.isoformat()
            }
        except ChatConversation.DoesNotExist:
            return None

    @database_sync_to_async
    def mark_message_read(self, message_id):
        """Mark message as read"""
        try:
            message = ChatMessage.objects.get(id=message_id)
            message.is_read = True
            message.save()
            return True
        except ChatMessage.DoesNotExist:
            return False


class AgentConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for agents to receive notifications"""
    
    async def connect(self):
        """Handle agent WebSocket connection"""
        self.user = self.scope.get('user')
        
        if not self.user or not self.user.is_authenticated:
            await self.close()
            return
        
        # Get agent profile
        agent = await self.get_agent_profile(self.user.id)
        if not agent:
            await self.close()
            return
        
        self.agent_id = agent['id']
        self.department = agent['department']
        self.room_group_name = f"agents_{self.department}"
        
        # Join agents group for the department
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Update agent status to online
        await self.update_agent_status('online')
        
        # Send connection confirmation
        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'agent_id': self.agent_id,
            'department': self.department
        }))

    async def disconnect(self, close_code):
        """Handle agent WebSocket disconnection"""
        # Leave room group
        if hasattr(self, 'room_group_name'):
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name
            )
        
        # Update agent status to offline
        if hasattr(self, 'agent_id'):
            await self.update_agent_status('offline')

    async def receive(self, text_data):
        """Handle messages from agent WebSocket"""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type')
            
            if message_type == 'status_update':
                status = text_data_json.get('status', 'online')
                await self.update_agent_status(status)
                
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': 'Invalid JSON format'
            }))

    # Message handlers for agent notifications
    async def new_conversation_notification(self, event):
        """Send new conversation notification to agent"""
        await self.send(text_data=json.dumps({
            'type': 'new_conversation',
            'data': {
                'conversation_id': event['conversation_id'],
                'user_name': event['user_name'],
                'subject': event['subject'],
                'created_at': event['created_at']
            }
        }))
    
    async def new_conversation(self, event):
        """Send new conversation notification to agent (legacy support)"""
        await self.send(text_data=json.dumps({
            'type': 'new_conversation',
            'data': {
                'conversation_id': event['conversation_id'],
                'user_name': event['user_name'],
                'subject': event['subject'],
                'created_at': event['created_at']
            }
        }))

    async def agent_status_update(self, event):
        """Send agent status update notification"""
        await self.send(text_data=json.dumps({
            'type': 'agent_status_update',
            'data': {
                'agent_id': event['agent_id'],
                'agent_name': event['agent_name'],
                'status': event['status']
            }
        }))

    # Database operations
    @database_sync_to_async
    def get_agent_profile(self, user_id):
        """Get agent profile from database"""
        try:
            agent = ChatAgent.objects.get(user_id=user_id)
            return {
                'id': agent.id,
                'department': agent.department,
                'agent_name': agent.agent_name
            }
        except ChatAgent.DoesNotExist:
            return None

    @database_sync_to_async
    def update_agent_status(self, status):
        """Update agent status in database"""
        try:
            agent = ChatAgent.objects.get(id=self.agent_id)
            agent.status = status
            agent.save()
            
            # Broadcast status change to other agents
            return {
                'agent_id': agent.id,
                'agent_name': agent.agent_name,
                'status': status
            }
        except ChatAgent.DoesNotExist:
            return None
