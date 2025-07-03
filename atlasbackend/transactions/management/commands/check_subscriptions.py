from django.core.management.base import BaseCommand
from transactions.utils import check_expiring_subscriptions, check_expired_subscriptions

class Command(BaseCommand):
    help = 'Check for expiring and expired subscriptions and send notifications'

    def handle(self, *args, **options):
        self.stdout.write('Checking expiring subscriptions...')
        check_expiring_subscriptions()
        
        self.stdout.write('Checking expired subscriptions...')
        check_expired_subscriptions()
        
        self.stdout.write(self.style.SUCCESS('Successfully checked all subscriptions')) 