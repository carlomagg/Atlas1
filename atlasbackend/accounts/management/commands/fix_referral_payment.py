from django.core.management.base import BaseCommand
from transactions.models import PaystackTransaction
from accounts.utils import promote_to_super_agent
from django.utils import timezone
from datetime import timedelta


class Command(BaseCommand):
    help = 'Fix a specific referral payment that was not processed correctly'

    def add_arguments(self, parser):
        parser.add_argument(
            'reference',
            type=str,
            help='Paystack transaction reference to fix'
        )

    def handle(self, *args, **options):
        reference = options['reference']
        
        try:
            # Find the PaystackTransaction
            paystack_transaction = PaystackTransaction.objects.get(
                reference=reference,
                transaction_type='referral_payment'
            )
            
            user = paystack_transaction.user
            self.stdout.write(f'Found transaction for user: {user.email}')
            
            # Get metadata
            metadata = paystack_transaction.metadata or {}
            duration = int(metadata.get('duration', 1))
            is_extension = metadata.get('is_extension', False)
            
            self.stdout.write(f'Duration: {duration} months, Is extension: {is_extension}')
            
            # Process the referral link activation
            now = timezone.now()
            
            # Auto-promote to super agent if not already
            if not user.is_super_agent:
                self.stdout.write('Promoting user to super agent...')
                promotion_result = promote_to_super_agent(user)
                if 'error' not in promotion_result:
                    self.stdout.write(
                        self.style.SUCCESS(f'✓ User {user.email} promoted to super agent')
                    )
                else:
                    self.stdout.write(
                        self.style.ERROR(f'✗ Promotion failed: {promotion_result["error"]}')
                    )
            else:
                self.stdout.write('User is already a super agent, updating referral link...')
                # Just update existing super agent
                user.referral_link_active = True
                user.referral_link_payment_status = 'PAID'
                
                # For extensions, add to existing expiration date if still valid
                if is_extension and user.referral_link_expires_at and user.referral_link_expires_at > now:
                    user.referral_link_expires_at = user.referral_link_expires_at + timedelta(days=30 * duration)
                else:
                    user.referral_link_expires_at = now + timedelta(days=30 * duration)
                
                user.save()
                self.stdout.write(
                    self.style.SUCCESS(f'✓ Super agent {user.email} referral link activated')
                )
            
            # Refresh user data
            user.refresh_from_db()
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'✓ Referral payment processed successfully!\n'
                    f'  - User: {user.email}\n'
                    f'  - Is Super Agent: {user.is_super_agent}\n'
                    f'  - Referral Link Active: {user.referral_link_active}\n'
                    f'  - Payment Status: {user.referral_link_payment_status}\n'
                    f'  - Expires At: {user.referral_link_expires_at}\n'
                    f'  - Referral Code: {user.referral_code}'
                )
            )
            
        except PaystackTransaction.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(f'PaystackTransaction not found for reference: {reference}')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error processing referral payment: {str(e)}')
            )
