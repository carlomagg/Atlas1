from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction
from transactions.models import Subscription, DailyBooster

class Command(BaseCommand):
    help = 'Update expired subscriptions and boosters to EXPIRED status'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        now = timezone.now()
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))
        
        # Find expired subscriptions that are still marked as ACTIVE
        expired_subscriptions = Subscription.objects.filter(
            status='ACTIVE',
            end_date__lt=now,
            end_date__isnull=False
        )
        
        subscription_count = expired_subscriptions.count()
        
        # Find expired boosters that are still marked as ACTIVE
        expired_boosters = DailyBooster.objects.filter(
            status='ACTIVE',
            end_date__lt=now,
            end_date__isnull=False
        )
        
        booster_count = expired_boosters.count()
        
        # Show what will be updated
        self.stdout.write(f'Found {subscription_count} expired subscriptions')
        self.stdout.write(f'Found {booster_count} expired boosters')
        
        if subscription_count > 0:
            self.stdout.write('Expired subscriptions:')
            for sub in expired_subscriptions[:5]:  # Show first 5
                self.stdout.write(f'  - {sub.user.email}: {sub.package.name} (expired: {sub.end_date})')
            if subscription_count > 5:
                self.stdout.write(f'  ... and {subscription_count - 5} more')
        
        if booster_count > 0:
            self.stdout.write('Expired boosters:')
            for booster in expired_boosters[:5]:  # Show first 5
                self.stdout.write(f'  - {booster.user.email}: {booster.product.title} (expired: {booster.end_date})')
            if booster_count > 5:
                self.stdout.write(f'  ... and {booster_count - 5} more')
        
        # Update statuses if not dry run
        if not dry_run:
            if subscription_count > 0:
                with transaction.atomic():
                    updated_subs = expired_subscriptions.update(status='EXPIRED')
                    self.stdout.write(
                        self.style.SUCCESS(f'✓ Updated {updated_subs} subscriptions to EXPIRED status')
                    )
            
            if booster_count > 0:
                with transaction.atomic():
                    updated_boosters = expired_boosters.update(status='EXPIRED')
                    self.stdout.write(
                        self.style.SUCCESS(f'✓ Updated {updated_boosters} boosters to EXPIRED status')
                    )
        
        # Summary
        total_expired = subscription_count + booster_count
        if total_expired == 0:
            self.stdout.write(self.style.SUCCESS('✓ No expired items found - all statuses are up to date!'))
        else:
            if dry_run:
                self.stdout.write(
                    self.style.WARNING(f'Would update {total_expired} expired items (run without --dry-run to apply)')
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS(f'✓ Successfully updated {total_expired} expired items to EXPIRED status')
                )
