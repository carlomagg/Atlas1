"""
Quick test script to verify chat endpoints work correctly
"""

# Example requests that should work:

# 1. AUTHENTICATED USER CONVERSATION
authenticated_user_request = {
    "subject": "Need help with product",
    "department": "support",
    "priority": "medium",
    "initial_message": "I have a question about my order"
}
# Headers: Authorization: Bearer <jwt_token>
# POST /api/chat/conversations/

# 2. ANONYMOUS USER CONVERSATION
anonymous_user_request = {
    "session_id": "12345-67890-abcdef",
    "user_email": "guest@example.com",
    "user_name": "Guest User",
    "subject": "Product inquiry",
    "department": "support",
    "priority": "medium",
    "initial_message": "I need help with this product"
}
# No Authorization header
# POST /api/chat/conversations/

# 3. CREATE SESSION FIRST (for anonymous users)
create_session_request = {
    "page_url": "https://example.com/products/123"
}
# POST /api/chat/sessions/create/

print("Test requests defined. Use these formats in your frontend.")
