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

def generate_referral_code():
    """Generate a unique referral code"""
    from django.contrib.auth import get_user_model
    User = get_user_model()
    
    while True:
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        if not User.objects.filter(referral_code=code).exists():
            return code 

def create_subscription_referral_earning(subscription, referred_user):
    """
    Create referral earning when a referred user purchases a subscription
    
    Args:
        subscription: The subscription object that was purchased
        referred_user: The user who purchased the subscription
    
    Returns:
        dict: Summary of earnings created
    """
    from django.contrib.auth import get_user_model
    from decimal import Decimal
    from .models import ReferralEarning, ReferralSettings
    from transactions.models import UserWallet
    
    User = get_user_model()
    
    try:
        # Check if referral system is active
        settings_obj = ReferralSettings.get_solo()
        if not settings_obj.referral_system_active:
            return {'error': 'Referral system is not active'}
        
        # Check if user was referred
        if not referred_user.referred_by_code:
            return {'message': 'User was not referred, no earnings to create'}
        
        # Find the referrer by code
        referrer = User.objects.filter(
            referral_code=referred_user.referred_by_code
        ).first()
        
        if not referrer:
            return {'error': 'Referrer not found'}
        
        # Check minimum subscription amount
        if subscription.amount_paid < settings_obj.minimum_subscription_amount:
            return {'message': f'Subscription amount below minimum threshold of ₦{settings_obj.minimum_subscription_amount}'}
        
        # Determine earning percentage based on referrer type
        if hasattr(referrer, 'is_super_agent') and referrer.is_super_agent:
            earning_percentage = settings_obj.super_agent_percentage
            referrer_type = 'Super Agent'
        elif hasattr(referrer, 'super_agent') and referrer.super_agent:
            earning_percentage = settings_obj.sub_agent_percentage
            referrer_type = 'Sub Agent'
        else:
            earning_percentage = settings_obj.regular_referral_percentage
            referrer_type = 'Regular User'
        
        # Calculate earning amount based on percentage
        earning_amount = (subscription.amount_paid * earning_percentage / Decimal('100')).quantize(Decimal('0.01'))
        
        # Check if earning already exists for this subscription
        existing_earning = ReferralEarning.objects.filter(
            subscription_reference=subscription.payment_reference
        ).first()
        
        if existing_earning:
            return {'message': 'Earning already exists for this subscription'}
        
        # Create referral earning
        earning = ReferralEarning.objects.create(
            agent=referrer,
            referred_user=referred_user,
            earning_type='SUBSCRIPTION_PURCHASE',
            amount=earning_amount,
            description=f"{referrer_type} commission for {referred_user.email}'s subscription purchase: {subscription.package.name}",
            referral_code_used=referred_user.referred_by_code,
            subscription_reference=subscription.payment_reference,
            subscription_amount=subscription.amount_paid,
            earning_percentage=earning_percentage,
            payment_status='PAID'  # Auto-pay to wallet
        )
        
        # Credit referrer's wallet
        referrer_wallet, _ = UserWallet.objects.get_or_create(user=referrer)
        referrer_wallet.credit(
            amount=earning_amount,
            transaction_type='referral_earning',
            description=f"{referrer_type} commission for {referred_user.email}'s subscription"
        )
        
        return {
            'success': True,
            'earning_created': {
                'referrer': referrer.email,
                'referrer_type': referrer_type,
                'amount': earning_amount,
                'percentage': earning_percentage,
                'subscription_amount': subscription.amount_paid,
                'subscription_package': subscription.package.name
            }
        }
        
    except Exception as e:
        return {'error': f'Error creating subscription referral earning: {str(e)}'}

# Removed promote_to_super_agent function as referral codes are now free