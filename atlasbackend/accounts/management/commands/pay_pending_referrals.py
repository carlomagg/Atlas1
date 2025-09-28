from django.core.management.base import BaseCommand
from accounts.models import ReferralEarning
from transactions.models import UserWallet
from decimal import Decimal


class Command(BaseCommand):
    help = 'Pay all pending referral earnings and credit agent wallets'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without actually doing it',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Find all PENDING referral earnings
        pending_earnings = ReferralEarning.objects.filter(payment_status='PENDING')
        
        if not pending_earnings.exists():
            self.stdout.write(
                self.style.SUCCESS('No pending referral earnings found.')
            )
            return
        
        self.stdout.write(f'Found {pending_earnings.count()} pending earnings')
        
        total_amount = 0
        
        for earning in pending_earnings:
            amount = earning.amount
            total_amount += amount
            
            if dry_run:
                self.stdout.write(
                    f'Would pay ₦{amount} to {earning.agent.email} for: {earning.description}'
                )
            else:
                # Update to PAID status
                earning.payment_status = 'PAID'
                earning.save()
                
                # Credit the agent's wallet
                wallet, created = UserWallet.objects.get_or_create(user=earning.agent)
                wallet.credit(
                    amount=amount,
                    transaction_type='referral_earning',
                    description=f'Referral earning payment: {earning.description}'
                )
                
                self.stdout.write(
                    self.style.SUCCESS(f'✓ Paid ₦{amount} to {earning.agent.email}')
                )
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(f'DRY RUN: Would pay total of ₦{total_amount} to {pending_earnings.count()} agents')
            )
            self.stdout.write('Run without --dry-run to actually process payments')
        else:
            self.stdout.write(
                self.style.SUCCESS(f'Successfully paid ₦{total_amount} to {pending_earnings.count()} agents!')
            )
