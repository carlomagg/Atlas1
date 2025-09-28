"""
Management command to manually process a pending Paystack transaction
This is useful for testing webhook processing or fixing stuck transactions
"""
from django.core.management.base import BaseCommand
from transactions.models import PaystackTransaction
from transactions.paystack_utils import PaystackWebhookHandler


class Command(BaseCommand):
    help = 'Manually process a pending Paystack transaction by reference'

    def add_arguments(self, parser):
        parser.add_argument(
            'reference',
            type=str,
            help='The Paystack transaction reference to process'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force process even if already processed'
        )

    def handle(self, *args, **options):
        reference = options['reference']
        force = options.get('force', False)
        
        try:
            # Find the transaction
            transaction = PaystackTransaction.objects.get(reference=reference)
            self.stdout.write(f"Found transaction: {transaction}")
            self.stdout.write(f"Current status: {transaction.status}")
            self.stdout.write(f"Transaction type: {transaction.transaction_type}")
            self.stdout.write(f"Amount: ₦{transaction.amount}")
            self.stdout.write(f"User: {transaction.user.email}")
            
            # Check if already processed
            if transaction.status == 'success' and not force:
                self.stdout.write(
                    self.style.WARNING(
                        'Transaction already processed. Use --force to reprocess.'
                    )
                )
                return
            
            # Create mock event data for webhook processing
            mock_event_data = {
                'reference': transaction.reference,
                'amount': int(transaction.amount * 100),  # Convert to kobo
                'id': f'mock_{transaction.id}',
                'status': 'success',
                'gateway_response': 'Manually processed via management command',
                'channel': 'manual',
                'fees': 0,
            }
            
            # Process the webhook
            webhook_handler = PaystackWebhookHandler()
            success = webhook_handler.handle_charge_success(mock_event_data)
            
            if success:
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Successfully processed transaction {reference}'
                    )
                )
                
                # Refresh and show updated status
                transaction.refresh_from_db()
                self.stdout.write(f"Updated status: {transaction.status}")
                
                # Show wallet balance if it's a deposit
                if transaction.transaction_type == 'deposit':
                    wallet = transaction.user.wallet
                    self.stdout.write(f"User wallet balance: ₦{wallet.available_balance}")
                    
            else:
                self.stdout.write(
                    self.style.ERROR(
                        f'Failed to process transaction {reference}'
                    )
                )
                
        except PaystackTransaction.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(
                    f'Transaction with reference {reference} not found'
                )
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(
                    f'Error processing transaction: {str(e)}'
                )
            )
