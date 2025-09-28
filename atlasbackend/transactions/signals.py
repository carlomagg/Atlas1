from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone
from .models import Subscription, DailyBooster
import logging

logger = logging.getLogger(__name__)

@receiver(pre_save, sender=Subscription)
def check_subscription_expiry_on_save(sender, instance, **kwargs):
    """
    Check if subscription should be expired when it's being saved/accessed
    """
    if instance.status == 'ACTIVE' and instance.end_date:
        if instance.end_date <= timezone.now():
            instance.status = 'EXPIRED'
            logger.info(f"Auto-expired subscription for {instance.user.email}")

@receiver(pre_save, sender=DailyBooster)
def check_booster_expiry_on_save(sender, instance, **kwargs):
    """
    Check if booster should be expired when it's being saved/accessed
    """
    if instance.status == 'ACTIVE' and instance.end_date:
        if instance.end_date <= timezone.now():
            instance.status = 'EXPIRED'
            logger.info(f"Auto-expired booster for {instance.user.email} - {instance.product.title}")

# Alternative: Check expiry when models are accessed (more aggressive)
def auto_expire_on_access():
    """
    Function to auto-expire items when they're accessed
    Can be called from model methods or views
    """
    now = timezone.now()
    
    # Update expired subscriptions
    expired_subs = Subscription.objects.filter(
        status='ACTIVE',
        end_date__lt=now,
        end_date__isnull=False
    ).update(status='EXPIRED')
    
    # Update expired boosters  
    expired_boosters = DailyBooster.objects.filter(
        status='ACTIVE',
        end_date__lt=now,
        end_date__isnull=False
    ).update(status='EXPIRED')
    
    if expired_subs > 0 or expired_boosters > 0:
        logger.info(f"Auto-expired {expired_subs} subscriptions and {expired_boosters} boosters")
    
    return expired_subs + expired_boosters
