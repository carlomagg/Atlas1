from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.utils import generate_referral_code

User = get_user_model()

class Command(BaseCommand):
    help = 'Generate referral codes for existing users who don\'t have one'

    def handle(self, *args, **options):
        users_without_codes = User.objects.filter(referral_code__isnull=True)
        count = 0
        
        for user in users_without_codes:
            user.referral_code = generate_referral_code()
            user.save()
            count += 1
            
        self.stdout.write(
            self.style.SUCCESS(f'Successfully generated referral codes for {count} users')
        )
        
        total_users = User.objects.count()
        users_with_codes = User.objects.filter(referral_code__isnull=False).count()
        
        self.stdout.write(
            self.style.SUCCESS(f'Total users: {total_users}, Users with referral codes: {users_with_codes}')
        )
