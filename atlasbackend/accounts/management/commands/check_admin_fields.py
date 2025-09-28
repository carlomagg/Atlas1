from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.models import ReferralSettings

User = get_user_model()

class Command(BaseCommand):
    help = 'Check admin fields and referral system status'

    def handle(self, *args, **options):
        # Check users and their referral codes
        self.stdout.write("=== USER REFERRAL CODES ===")
        users = User.objects.all()[:10]  # First 10 users
        
        for user in users:
            referral_code = getattr(user, 'referral_code', 'NOT_SET')
            total_earnings = getattr(user, 'total_referral_earnings', 'NOT_SET')
            is_agent = getattr(user, 'is_agent', False)
            
            self.stdout.write(f"User: {user.email}")
            self.stdout.write(f"  - Referral Code: {referral_code}")
            self.stdout.write(f"  - Total Earnings: {total_earnings}")
            self.stdout.write(f"  - Is Agent: {is_agent}")
            self.stdout.write("---")
        
        # Check referral settings
        self.stdout.write("=== REFERRAL SETTINGS ===")
        try:
            settings = ReferralSettings.get_solo()
            self.stdout.write(f"Super Agent %: {settings.super_agent_percentage}")
            self.stdout.write(f"Sub Agent %: {settings.sub_agent_percentage}")
            self.stdout.write(f"Regular %: {settings.regular_referral_percentage}")
            self.stdout.write(f"System Active: {settings.referral_system_active}")
            self.stdout.write(f"Min Amount: ₦{settings.minimum_subscription_amount}")
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Settings Error: {e}"))
        
        # Check model fields
        self.stdout.write("=== MODEL FIELD CHECK ===")
        test_user = User.objects.first()
        if test_user:
            try:
                # Check if new fields exist
                fields_to_check = [
                    'referral_code', 
                    'total_referral_earnings',
                    'referred_by_code'
                ]
                
                for field in fields_to_check:
                    try:
                        value = getattr(test_user, field, 'FIELD_NOT_EXISTS')
                        self.stdout.write(f"✅ {field}: {value}")
                    except Exception as e:
                        self.stdout.write(self.style.ERROR(f"❌ {field}: {e}"))
                        
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Model error: {e}"))
        
        self.stdout.write(self.style.SUCCESS("Check completed!"))
