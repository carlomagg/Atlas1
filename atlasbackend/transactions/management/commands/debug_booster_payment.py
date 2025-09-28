"""
Debug command to check booster payment status
"""
from django.core.management.base import BaseCommand
from transactions.models import DailyBooster, PaystackTransaction
from accounts.models import User


class Command(BaseCommand):
    help = 'Debug booster payment status'

    def add_arguments(self, parser):
        parser.add_argument('--booster-id', type=int, required=True)

    def handle(self, *args, **options):
        booster_id = options['booster_id']
        
        try:
            booster = DailyBooster.objects.get(id=booster_id)
            self.stdout.write(f'=== BOOSTER DEBUG INFO ===')
            self.stdout.write(f'Booster ID: {booster.id}')
            self.stdout.write(f'Product: {booster.product.title}')
            self.stdout.write(f'User: {booster.user.email}')
            self.stdout.write(f'Status: {booster.status}')
            self.stdout.write(f'Payment Method: {booster.payment_method}')
            self.stdout.write(f'Payment Reference: {booster.payment_reference}')
            self.stdout.write(f'Amount: ₦{booster.amount_paid}')
            self.stdout.write(f'Created: {booster.created_at}')
            
            self.stdout.write(f'\n=== PAYSTACK TRANSACTIONS FOR USER ===')
            paystack_transactions = PaystackTransaction.objects.filter(
                user=booster.user
            ).order_by('-created_at')
            
            if paystack_transactions.exists():
                for pt in paystack_transactions:
                    self.stdout.write(f'ID: {pt.id}')
                    self.stdout.write(f'  Reference: {pt.reference}')
                    self.stdout.write(f'  Type: {pt.transaction_type}')
                    self.stdout.write(f'  Amount: ₦{pt.amount}')
                    self.stdout.write(f'  Status: {pt.status}')
                    self.stdout.write(f'  Created: {pt.created_at}')
                    self.stdout.write(f'  Metadata: {pt.metadata}')
                    self.stdout.write(f'  Webhook Verified: {pt.webhook_verified}')
                    self.stdout.write('---')
            else:
                self.stdout.write('No PaystackTransactions found for this user')
            
            # Check for transactions with similar amount
            self.stdout.write(f'\n=== TRANSACTIONS WITH AMOUNT ₦{booster.amount_paid} ===')
            similar_amount = PaystackTransaction.objects.filter(
                amount=booster.amount_paid,
                status='success'
            ).order_by('-created_at')
            
            for pt in similar_amount:
                self.stdout.write(f'ID: {pt.id} | User: {pt.user.email} | Ref: {pt.reference} | Type: {pt.transaction_type}')
            
            # Check for transactions around the same time
            from datetime import timedelta
            time_window = timedelta(hours=1)
            start_time = booster.created_at - time_window
            end_time = booster.created_at + time_window
            
            self.stdout.write(f'\n=== TRANSACTIONS AROUND BOOSTER CREATION TIME ===')
            self.stdout.write(f'Time window: {start_time} to {end_time}')
            
            nearby_transactions = PaystackTransaction.objects.filter(
                user=booster.user,
                created_at__range=[start_time, end_time]
            ).order_by('-created_at')
            
            for pt in nearby_transactions:
                self.stdout.write(f'ID: {pt.id}')
                self.stdout.write(f'  Reference: {pt.reference}')
                self.stdout.write(f'  Type: {pt.transaction_type}')
                self.stdout.write(f'  Amount: ₦{pt.amount}')
                self.stdout.write(f'  Status: {pt.status}')
                self.stdout.write(f'  Created: {pt.created_at}')
                self.stdout.write('---')
                
        except DailyBooster.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'Booster with ID {booster_id} not found'))
