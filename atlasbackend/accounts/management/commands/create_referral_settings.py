from django.core.management.base import BaseCommand
from accounts.models import ReferralSettings


class Command(BaseCommand):
    help = 'Create initial ReferralSettings record with default values'

    def handle(self, *args, **options):
        if ReferralSettings.objects.exists():
            self.stdout.write(
                self.style.WARNING('ReferralSettings already exists')
            )
            return

        settings = ReferralSettings.objects.create(
            monthly_rate=5000,
            extension_discount_percent=10,
            user_signup_super=1000,
            user_signup_sub=500,
            agent_signup_super=2000,
            agent_signup_sub=1000,
            direct_registration_earning=0
        )
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully created ReferralSettings with ID: {settings.id}')
        )
