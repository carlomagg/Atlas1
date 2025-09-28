import time
from django.utils import timezone
from django.core.cache import cache
from django.db import transaction
from .models import Subscription, DailyBooster
import logging

logger = logging.getLogger(__name__)

class AutoExpireMiddleware:
    """
    Middleware that automatically updates expired subscriptions and boosters
    Runs periodically to avoid performance impact
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        # Cache key for tracking last cleanup time
        self.cache_key = 'last_expire_cleanup'
        # Run cleanup every 30 minutes (1800 seconds)
        self.cleanup_interval = 1800

    def __call__(self, request):
        # Check if we need to run cleanup
        self.maybe_run_cleanup()
        
        response = self.get_response(request)
        return response

    def maybe_run_cleanup(self):
        """Run cleanup if enough time has passed since last run"""
        now = time.time()
        last_cleanup = cache.get(self.cache_key, 0)
        
        # If enough time has passed, run cleanup
        if now - last_cleanup > self.cleanup_interval:
            try:
                self.run_cleanup()
                # Update cache with current time
                cache.set(self.cache_key, now, timeout=None)
            except Exception as e:
                logger.error(f"Auto-expire cleanup failed: {e}")

    def run_cleanup(self):
        """Update expired subscriptions and boosters to EXPIRED status"""
        now = timezone.now()
        
        # Update expired subscriptions
        expired_subscriptions = Subscription.objects.filter(
            status='ACTIVE',
            end_date__lt=now,
            end_date__isnull=False
        )
        
        sub_count = expired_subscriptions.count()
        if sub_count > 0:
            with transaction.atomic():
                expired_subscriptions.update(status='EXPIRED')
                logger.info(f"Auto-expired {sub_count} subscriptions")
        
        # Update expired boosters
        expired_boosters = DailyBooster.objects.filter(
            status='ACTIVE',
            end_date__lt=now,
            end_date__isnull=False
        )
        
        booster_count = expired_boosters.count()
        if booster_count > 0:
            with transaction.atomic():
                expired_boosters.update(status='EXPIRED')
                logger.info(f"Auto-expired {booster_count} boosters")
        
        total = sub_count + booster_count
        if total > 0:
            logger.info(f"Auto-expire cleanup completed: {total} items updated")
