from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from transactions.models import Subscription
from .utils import create_subscription_referral_earning
import logging

User = get_user_model()
logger = logging.getLogger(__name__)

@receiver(post_save, sender=Subscription)
def handle_subscription_referral_earning(sender, instance, created, **kwargs):
    """
    Create referral earning when a subscription is activated
    """
    # Only process when subscription becomes active
    if instance.status == 'ACTIVE' and instance.user.referred_by_code:
        try:
            result = create_subscription_referral_earning(instance, instance.user)
            if result.get('success'):
                logger.info(f"Referral earning created for subscription {instance.payment_reference}: {result}")
            elif result.get('error'):
                logger.error(f"Error creating referral earning for subscription {instance.payment_reference}: {result['error']}")
            else:
                logger.info(f"No referral earning created for subscription {instance.payment_reference}: {result.get('message', 'Unknown reason')}")
        except Exception as e:
            logger.error(f"Exception while creating referral earning for subscription {instance.payment_reference}: {str(e)}")
