"""
Management command to fix missing subscriptions from successful Paystack payments
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from transactions.models import PaystackTransaction, Subscription
from transactions.paystack_utils import PaystackWebhookHandler


class Command(BaseCommand):
    help = 'Fix missing subscriptions from successful Paystack payments'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=30,
            help='Number of days to look back for transactions (default: 30)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be processed without making changes'
        )

    def handle(self, *args, **options):
        days = options['days']
        dry_run = options['dry_run']
        
        self.stdout.write(f"Looking for successful subscription payments in the last {days} days...")
        
        # Find successful Paystack transactions for subscriptions that don't have corresponding Subscription records
        cutoff_date = timezone.now() - timedelta(days=days)
        
        successful_transactions = PaystackTransaction.objects.filter(
            transaction_type='subscription',
            status='success',
            webhook_verified=True,
            created_at__gte=cutoff_date
        )
        
        self.stdout.write(f"Found {successful_transactions.count()} successful subscription transactions")
        
        missing_subscriptions = []
        
        for transaction in successful_transactions:
            # Check if subscription exists for this transaction
            subscription_exists = Subscription.objects.filter(
                payment_reference=transaction.reference
            ).exists()
            
            if not subscription_exists:
                missing_subscriptions.append(transaction)
                self.stdout.write(
                    self.style.WARNING(
                        f"Missing subscription for transaction: {transaction.reference} "
                        f"(User: {transaction.user.email}, Amount: ₦{transaction.amount})"
                    )
                )
        
        if not missing_subscriptions:
            self.stdout.write(self.style.SUCCESS("No missing subscriptions found!"))
            return
        
        self.stdout.write(f"\nFound {len(missing_subscriptions)} missing subscriptions")
        
        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN - No changes will be made"))
            return
        
        # Process missing subscriptions
        webhook_handler = PaystackWebhookHandler()
        processed = 0
        errors = 0
        
        for transaction in missing_subscriptions:
            try:
                self.stdout.write(f"Processing transaction: {transaction.reference}")
                
                # Simulate webhook event data
                event_data = {
                    'reference': transaction.reference,
                    'amount': int(transaction.amount * 100),  # Convert to kobo
                    'status': 'success',
                    'id': transaction.paystack_transaction_id,
                    'gateway_response': transaction.gateway_response or 'Successful',
                    'channel': transaction.channel or 'card',
                    'fees': int((transaction.fees or 0) * 100),
                    'metadata': transaction.metadata or {}
                }
                
                # Process the subscription payment
                success = webhook_handler._process_subscription_payment(transaction)
                
                if success:
                    processed += 1
                    self.stdout.write(
                        self.style.SUCCESS(f"✓ Created subscription for {transaction.user.email}")
                    )
                else:
                    errors += 1
                    self.stdout.write(
                        self.style.ERROR(f"✗ Failed to create subscription for {transaction.user.email}")
                    )
                    
            except Exception as e:
                errors += 1
                self.stdout.write(
                    self.style.ERROR(f"✗ Error processing {transaction.reference}: {str(e)}")
                )
        
        self.stdout.write(f"\nProcessing complete:")
        self.stdout.write(f"  Processed: {processed}")
        self.stdout.write(f"  Errors: {errors}")
        
        if processed > 0:
            self.stdout.write(
                self.style.SUCCESS(f"Successfully created {processed} missing subscriptions!")
            )
