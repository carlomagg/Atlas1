from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from products.models import ProductRequest

class Command(BaseCommand):
    help = 'Check and expire old product requests'

    def handle(self, *args, **options):
        now = timezone.now()
        
        # Expire active requests with no replies after 30 days
        thirty_days_ago = now - timedelta(days=30)
        expired_active = ProductRequest.objects.filter(
            status='ACTIVE',
            created_at__lt=thirty_days_ago
        )
        
        active_count = expired_active.count()
        expired_active.update(
            status='EXPIRED',
            closed_at=now
        )
        
        # Expire in-progress requests with no activity after 60 days
        sixty_days_ago = now - timedelta(days=60)
        expired_in_progress = ProductRequest.objects.filter(
            status='IN_PROGRESS',
            last_activity_at__lt=sixty_days_ago
        )
        
        in_progress_count = expired_in_progress.count()
        expired_in_progress.update(
            status='EXPIRED',
            closed_at=now
        )
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully expired {active_count} active requests and {in_progress_count} in-progress requests'
            )
        ) 