"""
Management command to check subscription and payment status
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from transactions.models import PaystackTransaction, Subscription, SubscriptionPackage
from accounts.models import User


class Command(BaseCommand):
    help = 'Check subscription and payment status for debugging'

    def add_arguments(self, parser):
        parser.add_argument(
            '--user-email',
            type=str,
            help='Check specific user by email'
        )
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Number of days to look back (default: 7)'
        )

    def handle(self, *args, **options):
        user_email = options.get('user_email')
        days = options['days']
        
        cutoff_date = timezone.now() - timedelta(days=days)
        
        self.stdout.write(self.style.SUCCESS("=== SUBSCRIPTION STATUS CHECK ===\n"))
        
        # Check subscription packages
        packages = SubscriptionPackage.objects.filter(is_active=True)
        self.stdout.write(f"Active Subscription Packages: {packages.count()}")
        for package in packages:
            self.stdout.write(f"  - {package.name}: ₦{package.price} ({package.duration_days} days)")
        
        self.stdout.write("")
        
        # Check recent Paystack transactions
        paystack_filter = {'created_at__gte': cutoff_date}
        if user_email:
            try:
                user = User.objects.get(email=user_email)
                paystack_filter['user'] = user
                self.stdout.write(f"Checking for user: {user.email} ({user.company_name or 'No company name'})")
            except User.DoesNotExist:
                self.stdout.write(self.style.ERROR(f"User not found: {user_email}"))
                return
        
        paystack_transactions = PaystackTransaction.objects.filter(**paystack_filter).order_by('-created_at')
        
        self.stdout.write(f"Recent Paystack Transactions (last {days} days): {paystack_transactions.count()}")
        
        for transaction in paystack_transactions:
            status_color = self.style.SUCCESS if transaction.status == 'success' else self.style.WARNING
            self.stdout.write(
                status_color(
                    f"  {transaction.created_at.strftime('%Y-%m-%d %H:%M')} | "
                    f"{transaction.user.email} | "
                    f"{transaction.transaction_type} | "
                    f"₦{transaction.amount} | "
                    f"{transaction.status} | "
                    f"Webhook: {'✓' if transaction.webhook_verified else '✗'} | "
                    f"Ref: {transaction.reference}"
                )
            )
            
            # Check if this transaction has a corresponding subscription
            if transaction.transaction_type == 'subscription' and transaction.status == 'success':
                subscription = Subscription.objects.filter(payment_reference=transaction.reference).first()
                if subscription:
                    self.stdout.write(f"    → Subscription: {subscription.id} ({subscription.status})")
                else:
                    self.stdout.write(self.style.ERROR("    → NO SUBSCRIPTION FOUND!"))
        
        self.stdout.write("")
        
        # Check recent subscriptions
        subscription_filter = {'created_at__gte': cutoff_date}
        if user_email:
            subscription_filter['user'] = user
        
        subscriptions = Subscription.objects.filter(**subscription_filter).order_by('-created_at')
        
        self.stdout.write(f"Recent Subscriptions (last {days} days): {subscriptions.count()}")
        
        for subscription in subscriptions:
            status_color = self.style.SUCCESS if subscription.status == 'ACTIVE' else self.style.WARNING
            self.stdout.write(
                status_color(
                    f"  {subscription.created_at.strftime('%Y-%m-%d %H:%M')} | "
                    f"{subscription.user.email} | "
                    f"{subscription.package.name} | "
                    f"₦{subscription.amount_paid} | "
                    f"{subscription.status} | "
                    f"Ref: {subscription.payment_reference}"
                )
            )
            
            if subscription.start_date and subscription.end_date:
                self.stdout.write(
                    f"    → Active: {subscription.start_date.strftime('%Y-%m-%d')} to "
                    f"{subscription.end_date.strftime('%Y-%m-%d')} "
                    f"({subscription.days_remaining()} days remaining)"
                )
        
        # Summary for specific user
        if user_email:
            self.stdout.write(f"\n=== SUMMARY FOR {user.email} ===")
            
            # Active subscription
            active_subscription = Subscription.objects.filter(
                user=user,
                status='ACTIVE'
            ).first()
            
            if active_subscription:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Active Subscription: {active_subscription.package.name} "
                        f"(expires {active_subscription.end_date.strftime('%Y-%m-%d')})"
                    )
                )
            else:
                self.stdout.write(self.style.WARNING("No active subscription"))
            
            # Recent payments
            recent_payments = PaystackTransaction.objects.filter(
                user=user,
                transaction_type='subscription',
                status='success',
                created_at__gte=cutoff_date
            ).count()
            
            self.stdout.write(f"Recent successful subscription payments: {recent_payments}")
            
            # Check for orphaned payments
            orphaned = PaystackTransaction.objects.filter(
                user=user,
                transaction_type='subscription',
                status='success',
                webhook_verified=True
            ).exclude(
                reference__in=Subscription.objects.filter(user=user).values_list('payment_reference', flat=True)
            ).count()
            
            if orphaned > 0:
                self.stdout.write(
                    self.style.ERROR(f"Orphaned payments (no subscription created): {orphaned}")
                )
                self.stdout.write("Run: python manage.py fix_missing_subscriptions --user-email=" + user.email)
        
        self.stdout.write(f"\n=== END CHECK ===")
