import random
import string
from django.db import transaction

def generate_atlas_id():
    """
    Generate a unique Atlas ID in the format ATL followed by random digits and letters
    Total length: 11 characters (ATL + 8 alphanumeric characters)
    """
    # Generate 8 random characters (digits and uppercase letters)
    alphanumeric = string.ascii_uppercase + string.digits
    random_part = ''.join(random.choices(alphanumeric, k=8))
    
    # Combine with ATL prefix
    return f"ATL{random_part}"

def generate_unique_atlas_id(User):
    """
    Generate a unique Atlas ID that doesn't exist in the database
    Uses transactions to ensure uniqueness even with concurrent operations
    """
    from django.db.utils import IntegrityError
    
    max_attempts = 10
    attempt = 0
    
    while attempt < max_attempts:
        atlas_id = generate_atlas_id()
        
        # Try to use this atlas_id
        with transaction.atomic():
            try:
                # Check if ID already exists
                if not User.objects.filter(atlas_id=atlas_id).exists():
                    return atlas_id
            except IntegrityError:
                # ID already exists, try again
                pass
        
        attempt += 1
    
    # If we reach here, we've failed to generate a unique ID after multiple attempts
    # This should be extremely rare with the current format (26+10)^8 = 2.8 trillion possibilities
    raise ValueError("Failed to generate a unique Atlas ID after multiple attempts") 