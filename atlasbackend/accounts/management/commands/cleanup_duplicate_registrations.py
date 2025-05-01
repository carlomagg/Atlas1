from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.models import PreRegistration

User = get_user_model()

class Command(BaseCommand):
    help = 'Clean up duplicate or orphaned PreRegistration records'

    def handle(self, *args, **options):
        # 1. Clean up PreRegistration records for emails that already have full user accounts
        user_emails = set(User.objects.values_list('email', flat=True))
        pre_regs_to_delete = PreRegistration.objects.filter(email__in=user_emails)
        count_deleted = pre_regs_to_delete.count()
        
        if count_deleted > 0:
            pre_regs_to_delete.delete()
            self.stdout.write(self.style.SUCCESS(f'Deleted {count_deleted} PreRegistration records for emails that already have full user accounts'))
        else:
            self.stdout.write('No PreRegistration records found for emails that already have full user accounts')
        
        # 2. Keep only the most recent PreRegistration for each email address
        all_pre_reg_emails = PreRegistration.objects.values_list('email', flat=True).distinct()
        duplicates_count = 0
        
        for email in all_pre_reg_emails:
            pre_regs = PreRegistration.objects.filter(email=email).order_by('-otp_created_at')
            if pre_regs.count() > 1:
                # Keep the most recent one, delete the rest
                most_recent = pre_regs.first()
                duplicates_count += PreRegistration.objects.filter(email=email).exclude(id=most_recent.id).count()
                PreRegistration.objects.filter(email=email).exclude(id=most_recent.id).delete()
        
        if duplicates_count > 0:
            self.stdout.write(self.style.SUCCESS(f'Deleted {duplicates_count} duplicate PreRegistration records'))
        else:
            self.stdout.write('No duplicate PreRegistration records found')
            
        self.stdout.write(self.style.SUCCESS('Cleanup completed successfully')) 