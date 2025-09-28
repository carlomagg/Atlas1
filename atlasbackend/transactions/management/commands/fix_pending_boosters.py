"""
Management command to fix pending daily boosters that should be activated
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from transactions.models import DailyBooster, PaystackTransaction
from transactions.paystack_utils import PaystackWebhookHandler


class Command(BaseCommand):
    help = 'Fix pending daily boosters by checking their payment status and activating if paid'

    def add_arguments(self, parser):
        parser.add_argument(
            '--booster-id',
            type=int,
            help='Specific booster ID to fix',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        booster_id = options.get('booster_id')
        dry_run = options.get('dry_run', False)
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))
        
        # Get pending boosters
        if booster_id:
            boosters = DailyBooster.objects.filter(id=booster_id, status='PENDING')
            if not boosters.exists():
                self.stdout.write(self.style.ERROR(f'No pending booster found with ID: {booster_id}'))
                return
        else:
            boosters = DailyBooster.objects.filter(status='PENDING', payment_method='paystack')
        
        self.stdout.write(f'Found {boosters.count()} pending Paystack boosters to check')
        
        fixed = 0
        errors = 0
        
        for booster in boosters:
            try:
                self.stdout.write(f'\nChecking booster ID: {booster.id}')
                self.stdout.write(f'  Product: {booster.product.title}')
                self.stdout.write(f'  Payment Reference: {booster.payment_reference}')
                self.stdout.write(f'  User: {booster.user.email}')
                
                # Find corresponding PaystackTransaction
                paystack_transactions = PaystackTransaction.objects.filter(
                    user=booster.user,
                    transaction_type='boost',
                    status='success',
                    metadata__booster_id=booster.id
                )
                
                if not paystack_transactions.exists():
                    # Try alternative search by reference pattern
                    paystack_transactions = PaystackTransaction.objects.filter(
                        user=booster.user,
                        transaction_type='boost',
                        status='success',
                        amount=booster.amount_paid
                    ).order_by('-created_at')
                
                if paystack_transactions.exists():
                    paystack_transaction = paystack_transactions.first()
                    self.stdout.write(f'  ✓ Found successful PaystackTransaction: {paystack_transaction.reference}')
                    
                    if not dry_run:
                        # Process the webhook manually
                        webhook_handler = PaystackWebhookHandler()
                        
                        # Create mock event data
                        mock_event_data = {
                            'reference': paystack_transaction.reference,
                            'amount': int(paystack_transaction.amount * 100),  # Convert to kobo
                            'status': 'success',
                            'id': paystack_transaction.paystack_transaction_id or 'manual_fix',
                            'gateway_response': paystack_transaction.gateway_response or 'Successful',
                            'channel': paystack_transaction.channel or 'card',
                            'fees': int(paystack_transaction.fees * 100) if paystack_transaction.fees else 0,
                            'metadata': {
                                'booster_id': booster.id,
                                'transaction_type': 'daily_booster_purchase',
                                'product_id': booster.product.id,
                                'package_id': booster.package.id,
                                'user_id': booster.user.id
                            }
                        }
                        
                        # Process the webhook
                        success = webhook_handler._process_daily_booster_payment(paystack_transaction, mock_event_data)
                        
                        if success is not False:  # None or True means success
                            # Refresh booster from database
                            booster.refresh_from_db()
                            if booster.status == 'ACTIVE':
                                self.stdout.write(self.style.SUCCESS(f'  ✓ Successfully activated booster {booster.id}'))
                                fixed += 1
                            else:
                                self.stdout.write(self.style.WARNING(f'  ⚠ Booster {booster.id} processed but still pending'))
                        else:
                            self.stdout.write(self.style.ERROR(f'  ✗ Failed to process booster {booster.id}'))
                            errors += 1
                    else:
                        self.stdout.write(f'  → Would activate booster {booster.id}')
                        fixed += 1
                else:
                    self.stdout.write(f'  ✗ No successful PaystackTransaction found for booster {booster.id}')
                    errors += 1
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'  ✗ Error processing booster {booster.id}: {str(e)}'))
                errors += 1
        
        self.stdout.write(f'\n' + '='*50)
        if dry_run:
            self.stdout.write(self.style.SUCCESS(f'DRY RUN COMPLETE:'))
            self.stdout.write(f'  Would fix: {fixed} boosters')
            self.stdout.write(f'  Errors found: {errors} boosters')
            self.stdout.write(f'\nRun without --dry-run to apply changes')
        else:
            self.stdout.write(self.style.SUCCESS(f'PROCESSING COMPLETE:'))
            self.stdout.write(f'  Fixed: {fixed} boosters')
            self.stdout.write(f'  Errors: {errors} boosters')
