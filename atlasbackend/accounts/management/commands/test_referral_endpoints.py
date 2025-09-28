from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.models import ReferralSettings
from accounts.utils import generate_referral_code

User = get_user_model()

class Command(BaseCommand):
    help = 'Test and fix referral system endpoints'

    def handle(self, *args, **options):
        try:
            # Test 1: Check if ReferralSettings works
            self.stdout.write("Testing ReferralSettings...")
            try:
                settings = ReferralSettings.get_solo()
                self.stdout.write(self.style.SUCCESS("✅ ReferralSettings working"))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"❌ ReferralSettings error: {e}"))
                # Create basic settings
                try:
                    ReferralSettings.objects.create(
                        super_agent_percentage=10.00,
                        sub_agent_percentage=5.00,
                        regular_referral_percentage=8.00,
                        referral_system_active=True,
                        minimum_subscription_amount=1000
                    )
                    self.stdout.write(self.style.SUCCESS("✅ Created basic ReferralSettings"))
                except Exception as create_error:
                    self.stdout.write(self.style.ERROR(f"❌ Could not create settings: {create_error}"))

            # Test 2: Check user referral codes
            self.stdout.write("Testing user referral codes...")
            users_without_codes = User.objects.filter(referral_code__isnull=True)[:5]
            for user in users_without_codes:
                try:
                    user.referral_code = generate_referral_code()
                    user.save()
                    self.stdout.write(f"✅ Generated code for {user.email}: {user.referral_code}")
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f"❌ Error for {user.email}: {e}"))

            # Test 3: Check model fields
            self.stdout.write("Testing model fields...")
            test_user = User.objects.first()
            if test_user:
                try:
                    # Test accessing new fields
                    total_earnings = getattr(test_user, 'total_referral_earnings', 0)
                    referral_code = test_user.referral_code
                    self.stdout.write(f"✅ User fields working: earnings={total_earnings}, code={referral_code}")
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f"❌ User field error: {e}"))

            self.stdout.write(self.style.SUCCESS("Test completed!"))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"❌ General error: {e}"))
