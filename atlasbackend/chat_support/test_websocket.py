"""
Simple WebSocket test script to verify chat functionality
Run this to test if WebSocket connections are working
"""

import asyncio
import websockets
import json

async def test_chat_websocket():
    """Test chat WebSocket connection"""
    try:
        # Replace with your actual server URL and conversation ID
        uri = "ws://localhost:8000/ws/chat/1/"
        
        async with websockets.connect(uri) as websocket:
            print("✅ Connected to chat WebSocket")
            
            # Send a test message
            test_message = {
                "type": "chat_message",
                "message_text": "Hello from test script!",
                "sender_type": "user",
                "message_type": "text"
            }
            
            await websocket.send(json.dumps(test_message))
            print("📤 Sent test message")
            
            # Listen for responses
            try:
                response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                print(f"📥 Received: {response}")
            except asyncio.TimeoutError:
                print("⏰ No response received within 5 seconds")
                
    except Exception as e:
        print(f"❌ WebSocket connection failed: {e}")

async def test_agent_websocket():
    """Test agent WebSocket connection"""
    try:
        # Replace with your actual server URL
        uri = "ws://localhost:8000/ws/agents/"
        
        async with websockets.connect(uri) as websocket:
            print("✅ Connected to agent WebSocket")
            
            # Listen for notifications
            try:
                response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                print(f"📥 Received: {response}")
            except asyncio.TimeoutError:
                print("⏰ No notifications received within 5 seconds")
                
    except Exception as e:
        print(f"❌ Agent WebSocket connection failed: {e}")

if __name__ == "__main__":
    print("🧪 Testing WebSocket connections...")
    print("\n1. Testing Chat WebSocket:")
    asyncio.run(test_chat_websocket())
    
    print("\n2. Testing Agent WebSocket:")
    asyncio.run(test_agent_websocket())
    
    print("\n💡 If connections fail, check:")
    print("- Django server is running with ASGI (python manage.py runserver)")
    print("- Channels is properly installed")
    print("- WebSocket URLs are correct")
    print("- No firewall blocking WebSocket connections")
