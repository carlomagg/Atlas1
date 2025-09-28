from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.serializers import AgentReferralStatsSerializer

User = get_user_model()

class Command(BaseCommand):
    help = 'Test the AgentReferralStatsSerializer'

    def handle(self, *args, **options):
        # Get a test user
        user = User.objects.filter(is_agent=True).first()
        if not user:
            user = User.objects.first()
            
        if not user:
            self.stdout.write(self.style.ERROR("No users found"))
            return
            
        self.stdout.write(f"Testing stats for user: {user.email}")
        
        try:
            # Test the serializer
            serializer = AgentReferralStatsSerializer(user)
            data = serializer.data
            
            self.stdout.write(self.style.SUCCESS("✅ AgentReferralStatsSerializer working!"))
            self.stdout.write(f"Referral Code: {data.get('referral_code', 'N/A')}")
            self.stdout.write(f"Total Referrals: {data.get('total_referrals', 0)}")
            self.stdout.write(f"Total Earnings: {data.get('total_earnings', 0)}")
            self.stdout.write(f"Referral Link: {data.get('referral_link', 'N/A')}")
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"❌ Serializer error: {e}"))
            import traceback
            self.stdout.write(traceback.format_exc())
