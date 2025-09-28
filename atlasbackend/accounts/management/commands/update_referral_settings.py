from django.core.management.base import BaseCommand
from accounts.models import ReferralSettings

class Command(BaseCommand):
    help = 'Create or update referral settings for the new free referral system'

    def handle(self, *args, **options):
        # Create or update referral settings
        settings_obj, created = ReferralSettings.objects.get_or_create(
            defaults={
                'super_agent_percentage': 10.00,
                'sub_agent_percentage': 5.00,
                'regular_referral_percentage': 8.00,
                'referral_system_active': True,
                'minimum_subscription_amount': 1000,
            }
        )
        
        if created:
            self.stdout.write(
                self.style.SUCCESS('Successfully created new referral settings')
            )
        else:
            # Update existing settings to new format
            settings_obj.super_agent_percentage = 10.00
            settings_obj.sub_agent_percentage = 5.00
            settings_obj.regular_referral_percentage = 8.00
            settings_obj.referral_system_active = True
            settings_obj.minimum_subscription_amount = 1000
            settings_obj.save()
            
            self.stdout.write(
                self.style.SUCCESS('Successfully updated existing referral settings')
            )
        
        self.stdout.write(
            self.style.SUCCESS(f'Referral Settings: Super Agent: {settings_obj.super_agent_percentage}%, Sub Agent: {settings_obj.sub_agent_percentage}%, Regular: {settings_obj.regular_referral_percentage}% on subscriptions above ₦{settings_obj.minimum_subscription_amount}')
        )
