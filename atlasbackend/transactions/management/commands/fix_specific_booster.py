"""
Fix specific booster by manually processing the payment
"""
from django.core.management.base import BaseCommand
from transactions.models import DailyBooster, PaystackTransaction, UserWallet, WalletTransaction
from decimal import Decimal


class Command(BaseCommand):
    help = 'Fix specific booster by manually processing the payment'

    def add_arguments(self, parser):
        parser.add_argument('--booster-id', type=int, required=True)
        parser.add_argument('--paystack-id', type=int, required=True)
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        booster_id = options['booster_id']
        paystack_id = options['paystack_id']
        dry_run = options.get('dry_run', False)
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))
        
        try:
            # Get the booster and paystack transaction
            booster = DailyBooster.objects.get(id=booster_id)
            paystack_transaction = PaystackTransaction.objects.get(id=paystack_id)
            
            self.stdout.write(f'=== FIXING BOOSTER ===')
            self.stdout.write(f'Booster ID: {booster.id}')
            self.stdout.write(f'Product: {booster.product.title}')
            self.stdout.write(f'Current Status: {booster.status}')
            self.stdout.write(f'PaystackTransaction ID: {paystack_transaction.id}')
            self.stdout.write(f'PaystackTransaction Reference: {paystack_transaction.reference}')
            self.stdout.write(f'PaystackTransaction Status: {paystack_transaction.status}')
            self.stdout.write(f'PaystackTransaction Type: {paystack_transaction.transaction_type}')
            
            if paystack_transaction.status != 'success':
                self.stdout.write(self.style.ERROR('PaystackTransaction is not successful. Cannot process.'))
                return
            
            if not dry_run:
                # Step 1: Update PaystackTransaction type to 'boost'
                self.stdout.write('Step 1: Updating PaystackTransaction type to "boost"')
                paystack_transaction.transaction_type = 'boost'
                paystack_transaction.metadata = {
                    'transaction_type': 'daily_booster_purchase',
                    'booster_id': booster.id,
                    'product_id': booster.product.id,
                    'package_id': booster.package.id,
                    'user_id': booster.user.id
                }
                paystack_transaction.save()
                
                # Step 2: Get or create user wallet
                self.stdout.write('Step 2: Getting user wallet')
                wallet, created = UserWallet.objects.get_or_create(
                    user=booster.user,
                    defaults={'available_balance': Decimal('0.00')}
                )
                if created:
                    self.stdout.write(f'Created new wallet for user: {booster.user.email}')
                
                # Step 3: Create wallet transaction record
                self.stdout.write('Step 3: Creating wallet transaction record')
                wallet_transaction = WalletTransaction.objects.create(
                    wallet=wallet,
                    transaction_type='boost',
                    amount=-paystack_transaction.amount,  # Negative for payment
                    balance_after=wallet.available_balance,  # Balance doesn't change for direct payments
                    description=f'Daily booster payment for {booster.product.title} via Paystack',
                    paystack_reference=paystack_transaction.reference,
                    status='completed'
                )
                
                # Step 4: Link wallet transaction to booster
                self.stdout.write('Step 4: Linking wallet transaction to booster')
                booster.wallet_transaction = wallet_transaction
                booster.save()
                
                # Step 5: Activate the booster
                self.stdout.write('Step 5: Activating booster')
                booster.activate_booster()
                
                # Refresh and check status
                booster.refresh_from_db()
                self.stdout.write(f'Final booster status: {booster.status}')
                
                if booster.status == 'ACTIVE':
                    self.stdout.write(self.style.SUCCESS(f'✓ Successfully activated booster {booster.id}'))
                    self.stdout.write(f'Start Date: {booster.start_date}')
                    self.stdout.write(f'End Date: {booster.end_date}')
                    self.stdout.write(f'Hours Remaining: {booster.hours_remaining():.1f}')
                else:
                    self.stdout.write(self.style.ERROR(f'✗ Booster activation failed. Status: {booster.status}'))
            else:
                self.stdout.write('DRY RUN: Would perform the following steps:')
                self.stdout.write('1. Update PaystackTransaction type to "boost"')
                self.stdout.write('2. Add booster metadata to PaystackTransaction')
                self.stdout.write('3. Create WalletTransaction record')
                self.stdout.write('4. Link WalletTransaction to booster')
                self.stdout.write('5. Activate booster')
                
        except DailyBooster.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'Booster with ID {booster_id} not found'))
        except PaystackTransaction.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'PaystackTransaction with ID {paystack_id} not found'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error: {str(e)}'))
            import traceback
            self.stdout.write(traceback.format_exc())
