"""
Paystack integration utilities for Atlas-WD backend
"""
import os
import uuid
import hashlib
import hmac
import json
from decimal import Decimal
from typing import Dict, Optional, Tuple
from datetime import datetime

import requests
from django.conf import settings
from django.utils import timezone
from django.contrib.auth import get_user_model

from .models import PaystackTransaction, UserWallet, WalletTransaction

User = get_user_model()


class PaystackAPI:
    """Paystack API integration class"""
    
    def __init__(self):
        self.secret_key = os.getenv('PAYSTACK_SECRET_KEY')
        self.public_key = os.getenv('PAYSTACK_PUBLIC_KEY')
        self.base_url = 'https://api.paystack.co'
        
        if not self.secret_key:
            raise ValueError("PAYSTACK_SECRET_KEY environment variable is required")
    
    def _get_headers(self) -> Dict[str, str]:
        """Get headers for Paystack API requests"""
        return {
            'Authorization': f'Bearer {self.secret_key}',
            'Content-Type': 'application/json',
        }
    
    def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None) -> Dict:
        """Make HTTP request to Paystack API"""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        headers = self._get_headers()
        
        try:
            if method.upper() == 'GET':
                response = requests.get(url, headers=headers, params=data)
            elif method.upper() == 'POST':
                response = requests.post(url, headers=headers, json=data)
            elif method.upper() == 'PUT':
                response = requests.put(url, headers=headers, json=data)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            response.raise_for_status()
            return response.json()
        
        except requests.exceptions.RequestException as e:
            raise Exception(f"Paystack API request failed: {str(e)}")
    
    def create_customer(self, user: User) -> Dict:
        """Create a customer on Paystack"""
        data = {
            'email': user.email,
            'first_name': user.first_name or user.full_name.split()[0] if user.full_name else '',
            'last_name': user.last_name or user.full_name.split()[-1] if user.full_name else '',
            'phone': str(user.phone_number) if user.phone_number else '',
        }
        
        return self._make_request('POST', '/customer', data)
    
    def initialize_transaction(self, user: User, amount: Decimal, transaction_type: str = 'deposit', 
                             callback_url: str = None, metadata: Dict = None) -> Tuple[PaystackTransaction, Dict]:
        """Initialize a transaction with Paystack"""
        
        # Generate unique reference
        reference = f"ATWDPAY_{uuid.uuid4().hex[:12].upper()}_{int(timezone.now().timestamp())}"
        
        # Convert amount to kobo (Paystack uses kobo for NGN)
        amount_in_kobo = int(amount * 100)
        
        # Prepare transaction data
        data = {
            'email': user.email,
            'amount': amount_in_kobo,
            'reference': reference,
            'currency': 'NGN',
            'callback_url': callback_url,
            'metadata': metadata or {},
        }
        
        # Make API request
        response = self._make_request('POST', '/transaction/initialize', data)
        
        # Create local transaction record
        paystack_transaction = PaystackTransaction.objects.create(
            user=user,
            reference=reference,
            transaction_type=transaction_type,
            amount=amount,
            status='pending',
            authorization_url=response['data']['authorization_url'],
            access_code=response['data']['access_code'],
            metadata=metadata or {}
        )
        
        return paystack_transaction, response
    
    def verify_transaction(self, reference: str) -> Dict:
        """Verify a transaction with Paystack"""
        return self._make_request('GET', f'/transaction/verify/{reference}')
    
    def list_transactions(self, customer_code: str = None, status: str = None, 
                         from_date: str = None, to_date: str = None, page: int = 1, per_page: int = 50) -> Dict:
        """List transactions from Paystack"""
        params = {
            'page': page,
            'perPage': per_page,
        }
        
        if customer_code:
            params['customer'] = customer_code
        if status:
            params['status'] = status
        if from_date:
            params['from'] = from_date
        if to_date:
            params['to'] = to_date
        
        return self._make_request('GET', '/transaction', params)
    
    def create_plan(self, name: str, amount: Decimal, interval: str = 'monthly') -> Dict:
        """Create a subscription plan on Paystack"""
        # Convert amount to kobo
        amount_in_kobo = int(amount * 100)
        
        data = {
            'name': name,
            'amount': amount_in_kobo,
            'interval': interval,
            'currency': 'NGN',
        }
        
        return self._make_request('POST', '/plan', data)
    
    def create_subscription(self, customer_code: str, plan_code: str, start_date: str = None) -> Dict:
        """Create a subscription on Paystack"""
        data = {
            'customer': customer_code,
            'plan': plan_code,
        }
        
        if start_date:
            data['start_date'] = start_date
        
        return self._make_request('POST', '/subscription', data)
    
    def list_subscriptions(self, customer_code: str = None, plan_code: str = None) -> Dict:
        """List subscriptions from Paystack"""
        params = {}
        
        if customer_code:
            params['customer'] = customer_code
        if plan_code:
            params['plan'] = plan_code
        
        return self._make_request('GET', '/subscription', params)
    
    def disable_subscription(self, subscription_code: str, token: str) -> Dict:
        """Disable a subscription on Paystack"""
        data = {
            'code': subscription_code,
            'token': token,
        }
        
        return self._make_request('POST', '/subscription/disable', data)
    
    def create_transfer_recipient(self, name: str, account_number: str, bank_code: str) -> Dict:
        """Create a transfer recipient for payouts"""
        data = {
            'type': 'nuban',
            'name': name,
            'account_number': account_number,
            'bank_code': bank_code,
            'currency': 'NGN',
        }
        
        return self._make_request('POST', '/transferrecipient', data)
    
    def initiate_transfer(self, recipient_code: str, amount: Decimal, reason: str = None) -> Dict:
        """Initiate a transfer (payout) to a recipient"""
        # Convert amount to kobo
        amount_in_kobo = int(amount * 100)
        
        data = {
            'source': 'balance',
            'amount': amount_in_kobo,
            'recipient': recipient_code,
            'reason': reason or 'Wallet withdrawal',
        }
        
        return self._make_request('POST', '/transfer', data)
    
    def list_banks(self) -> Dict:
        """Get list of supported banks"""
        return self._make_request('GET', '/bank')
    
    def resolve_account(self, account_number: str, bank_code: str) -> Dict:
        """Resolve and verify bank account details"""
        params = {
            'account_number': account_number,
            'bank_code': bank_code,
        }
        
        return self._make_request('GET', '/bank/resolve', params)


class PaystackWebhookHandler:
    """Handle Paystack webhook events"""
    
    def __init__(self):
        self.secret_key = os.getenv('PAYSTACK_SECRET_KEY')
    
    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        """Verify webhook signature from Paystack"""
        if not self.secret_key:
            return False
        
        computed_signature = hmac.new(
            self.secret_key.encode('utf-8'),
            payload,
            hashlib.sha512
        ).hexdigest()
        
        return hmac.compare_digest(computed_signature, signature)
    
    def handle_charge_success(self, event_data: Dict) -> bool:
        """Handle successful charge webhook"""
        try:
            reference = event_data['reference']
            amount = Decimal(str(event_data['amount'])) / 100  # Convert from kobo
            
            print(f"Processing charge.success webhook for reference: {reference}, amount: ₦{amount}")
            
            # Find the transaction
            try:
                paystack_transaction = PaystackTransaction.objects.get(reference=reference)
                print(f"Found PaystackTransaction: {paystack_transaction.id}, type: {paystack_transaction.transaction_type}")
            except PaystackTransaction.DoesNotExist:
                print(f"ERROR: PaystackTransaction not found for reference: {reference}")
                return False
            
            # Update transaction status
            paystack_transaction.status = 'success'
            paystack_transaction.paystack_transaction_id = str(event_data.get('id'))
            paystack_transaction.paystack_status = event_data.get('status')
            paystack_transaction.gateway_response = event_data.get('gateway_response', '')
            paystack_transaction.channel = event_data.get('channel', '')
            paystack_transaction.fees = Decimal(str(event_data.get('fees', 0))) / 100
            paystack_transaction.paid_at = timezone.now()
            paystack_transaction.webhook_verified = True
            paystack_transaction.save()
            
            print(f"Updated PaystackTransaction status to success for {reference}")
            
            # Process based on transaction type
            if paystack_transaction.transaction_type == 'deposit':
                print(f"Processing wallet deposit for {paystack_transaction.user.email}")
                self._process_wallet_deposit(paystack_transaction, amount)
            elif paystack_transaction.transaction_type == 'subscription':
                print(f"Processing subscription payment for {paystack_transaction.user.email}")
                self._process_subscription_payment(paystack_transaction)
            elif paystack_transaction.transaction_type == 'referral_payment':
                print(f"Processing referral payment for {paystack_transaction.user.email}")
                self._process_referral_payment(paystack_transaction, event_data)
            elif paystack_transaction.transaction_type == 'boost':
                print(f"Processing daily booster payment for {paystack_transaction.user.email}")
                self._process_daily_booster_payment(paystack_transaction, event_data)
            else:
                print(f"WARNING: Unknown transaction type: {paystack_transaction.transaction_type}")
            
            print(f"Successfully processed charge.success webhook for {reference}")
            return True
            
        except Exception as e:
            print(f"ERROR handling charge.success webhook: {str(e)}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return False
    
    def _process_wallet_deposit(self, paystack_transaction: PaystackTransaction, amount: Decimal):
        """Process wallet deposit after successful payment"""
        user = paystack_transaction.user
        
        print(f"Starting wallet deposit processing for user: {user.email}, amount: ₦{amount}")
        
        # Get or create user wallet
        wallet, created = UserWallet.objects.get_or_create(
            user=user,
            defaults={'available_balance': Decimal('0.00')}
        )
        
        if created:
            print(f"Created new wallet for user: {user.email}")
        else:
            print(f"Found existing wallet for user: {user.email}, current balance: ₦{wallet.available_balance}")
        
        # Credit the wallet
        try:
            wallet.credit(
                amount=amount,
                transaction_type='deposit',
                description=f'Wallet deposit via Paystack - {paystack_transaction.reference}'
            )
            
            # Refresh wallet to get updated balance
            wallet.refresh_from_db()
            print(f"SUCCESS: Wallet credited for {user.email} - ₦{amount}, new balance: ₦{wallet.available_balance}")
            
        except Exception as e:
            print(f"ERROR: Failed to credit wallet for {user.email}: {str(e)}")
            raise
    
    def _process_subscription_payment(self, paystack_transaction: PaystackTransaction):
        """Process subscription payment after successful payment"""
        from .models import Subscription, SubscriptionPackage
        from .utils import send_subscription_confirmation_email
        
        user = paystack_transaction.user
        
        try:
            print(f"Starting subscription payment processing for user: {user.email}")
            
            # Get package ID from metadata
            metadata = paystack_transaction.metadata or {}
            package_id = metadata.get('package_id')
            
            if not package_id:
                print(f"ERROR: No package_id found in metadata for {paystack_transaction.reference}")
                return False
            
            # Get the subscription package
            try:
                package = SubscriptionPackage.objects.get(id=package_id, is_active=True)
                print(f"Found subscription package: {package.name} - ₦{package.price}")
            except SubscriptionPackage.DoesNotExist:
                print(f"ERROR: SubscriptionPackage not found for ID: {package_id}")
                return False
            
            # Check if user already has an active subscription - handle upgrade
            existing_subscription = Subscription.objects.filter(
                user=user,
                status='ACTIVE'
            ).first()
            
            # Check if this is an upgrade (from metadata)
            is_upgrade = metadata.get('is_upgrade', False)
            existing_subscription_id = metadata.get('existing_subscription_id')
            
            if existing_subscription and is_upgrade:
                print(f"Processing subscription upgrade for user {user.email}")
                print(f"Upgrading from: {existing_subscription.package.name} to: {package.name}")
                
                # Disable the old subscription
                existing_subscription.status = 'CANCELLED'
                existing_subscription.save()
                print(f"Cancelled existing subscription: {existing_subscription.id}")
                
            elif existing_subscription and not is_upgrade:
                print(f"WARNING: User {user.email} already has active subscription: {existing_subscription.id}")
                print("This should not happen with the new upgrade logic")
                return False
            
            # Create the subscription
            subscription = Subscription.objects.create(
                user=user,
                package=package,
                amount_paid=paystack_transaction.amount,
                payment_reference=paystack_transaction.reference,
                paystack_subscription_code=paystack_transaction.paystack_transaction_id,
                paystack_customer_code=paystack_transaction.customer_code
            )
            
            # Activate the subscription
            subscription.activate_subscription()
            
            # Log success message
            action = "upgraded" if is_upgrade else "created"
            print(f"SUCCESS: {action.title()} and activated subscription {subscription.id} for {user.email}")
            
            # Create wallet transaction record for tracking (only if user has a wallet)
            try:
                if hasattr(user, 'wallet') and user.wallet:
                    wallet = user.wallet
                    # For Paystack payments, we don't change wallet balance, just record the transaction
                    WalletTransaction.objects.create(
                        wallet=wallet,
                        transaction_type='subscription',
                        amount=-paystack_transaction.amount,  # Negative because it's a payment
                        balance_after=wallet.available_balance,  # Wallet balance unchanged for Paystack payments
                        description=f'Subscription purchase - {package.name} via Paystack',
                        paystack_reference=paystack_transaction.reference,
                        paystack_transaction_id=paystack_transaction.paystack_transaction_id,
                        status='completed'
                    )
                    print(f"Created wallet transaction record for tracking")
                else:
                    # Create wallet if it doesn't exist
                    from decimal import Decimal
                    wallet, created = UserWallet.objects.get_or_create(
                        user=user,
                        defaults={'available_balance': Decimal('0.00')}
                    )
                    if created:
                        print(f"Created wallet for user: {user.email}")
                    
                    WalletTransaction.objects.create(
                        wallet=wallet,
                        transaction_type='subscription',
                        amount=-paystack_transaction.amount,
                        balance_after=wallet.available_balance,
                        description=f'Subscription purchase - {package.name} via Paystack',
                        paystack_reference=paystack_transaction.reference,
                        paystack_transaction_id=paystack_transaction.paystack_transaction_id,
                        status='completed'
                    )
                    print(f"Created wallet and transaction record for tracking")
            except Exception as wallet_error:
                print(f"WARNING: Failed to create wallet transaction record: {str(wallet_error)}")
                # Don't fail the whole process if wallet transaction creation fails
            
            # Send confirmation email
            try:
                send_subscription_confirmation_email(subscription)
                print(f"Confirmation email sent to {user.email}")
            except Exception as e:
                print(f"WARNING: Failed to send confirmation email: {str(e)}")
            
            return True
            
        except Exception as e:
            print(f"ERROR processing subscription payment for {user.email}: {str(e)}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return False
    
    def _process_referral_payment(self, paystack_transaction: PaystackTransaction, event_data: Dict):
        """Process referral link payment after successful payment"""
        from django.contrib.auth import get_user_model
        from datetime import timedelta
        
        User = get_user_model()
        user = paystack_transaction.user
        
        try:
            # Get metadata from the payment
            metadata = event_data.get('metadata', {})
            duration = int(metadata.get('duration', 1))
            is_extension = metadata.get('is_extension', False)
            
            # Create wallet transaction record
            from transactions.models import UserWallet
            wallet, _ = UserWallet.objects.get_or_create(user=user)
            WalletTransaction.objects.create(
                wallet=wallet,
                transaction_type='referral_payment',
                amount=-paystack_transaction.amount,  # Negative for payment
                balance_after=wallet.available_balance,  # Balance doesn't change for Paystack payments
                description=f'Referral link payment for {duration} month(s) via Paystack',
                paystack_reference=paystack_transaction.reference,
                status='completed'
            )
            
            # Process the referral link activation
            from accounts.utils import promote_to_super_agent
            
            now = timezone.now()
            
            # Auto-promote to super agent if not already
            if not user.is_super_agent:
                promotion_result = promote_to_super_agent(user)
                if 'error' not in promotion_result:
                    print(f"User {user.email} promoted to super agent via Paystack payment")
            else:
                # Just update existing super agent
                user.referral_link_active = True
                user.referral_link_payment_status = 'PAID'
                
                # For extensions, add to existing expiration date if still valid
                if is_extension and user.referral_link_expires_at and user.referral_link_expires_at > now:
                    user.referral_link_expires_at = user.referral_link_expires_at + timedelta(days=30 * duration)
                else:
                    user.referral_link_expires_at = now + timedelta(days=30 * duration)
                
                user.save()
                print(f"Super agent {user.email} referral link extended via Paystack payment")
            
        except Exception as e:
            print(f"Error processing referral payment webhook: {str(e)}")
            # Update payment status to failed
            user.referral_link_payment_status = 'UNPAID'
            user.save()
    
    def _process_daily_booster_payment(self, paystack_transaction: PaystackTransaction, event_data: Dict):
        """Process daily booster payment after successful payment"""
        from .models import DailyBooster
        
        try:
            # Get metadata from the payment
            metadata = event_data.get('metadata', {})
            booster_id = metadata.get('booster_id')
            
            if not booster_id:
                print(f"No booster_id found in metadata for transaction: {paystack_transaction.reference}")
                return
            
            # Find and activate the daily booster
            try:
                daily_booster = DailyBooster.objects.get(id=booster_id)
                
                # Get or create user wallet
                wallet, created = UserWallet.objects.get_or_create(
                    user=paystack_transaction.user,
                    defaults={'available_balance': Decimal('0.00')}
                )
                
                # Create wallet transaction record
                wallet_transaction = WalletTransaction.objects.create(
                    wallet=wallet,
                    transaction_type='boost',
                    amount=-paystack_transaction.amount,  # Negative for payment
                    balance_after=wallet.available_balance,  # Balance doesn't change for direct payments
                    description=f'Daily booster payment for {daily_booster.product.title} via Paystack',
                    paystack_reference=paystack_transaction.reference,
                    status='completed'
                )
                
                # Link wallet transaction to booster
                daily_booster.wallet_transaction = wallet_transaction
                
                # Activate the booster
                daily_booster.activate_booster()
                print(f"Daily booster activated: {daily_booster.id} for product {daily_booster.product.title}")
                
            except DailyBooster.DoesNotExist:
                print(f"DailyBooster not found with ID: {booster_id}")
                
        except Exception as e:
            print(f"Error processing daily booster payment webhook: {str(e)}")
    
    def handle_charge_failed(self, event_data: Dict) -> bool:
        """Handle failed charge webhook"""
        try:
            reference = event_data['reference']
            
            # Find and update the transaction
            try:
                paystack_transaction = PaystackTransaction.objects.get(reference=reference)
                paystack_transaction.status = 'failed'
                paystack_transaction.paystack_status = event_data.get('status')
                paystack_transaction.gateway_response = event_data.get('gateway_response', '')
                paystack_transaction.webhook_verified = True
                paystack_transaction.save()
                
                print(f"Transaction marked as failed: {reference}")
                return True
                
            except PaystackTransaction.DoesNotExist:
                print(f"PaystackTransaction not found for reference: {reference}")
                return False
                
        except Exception as e:
            print(f"Error handling charge.failed webhook: {str(e)}")
            return False


def get_or_create_paystack_customer(user: User) -> str:
    """Get or create Paystack customer for user"""
    # Check if user already has a wallet with customer code
    try:
        wallet = UserWallet.objects.get(user=user)
        if wallet.paystack_customer_code:
            return wallet.paystack_customer_code
    except UserWallet.DoesNotExist:
        wallet = UserWallet.objects.create(user=user)
    
    # Create customer on Paystack
    try:
        paystack_api = PaystackAPI()
        response = paystack_api.create_customer(user)
        
        if response.get('status'):
            customer_code = response['data']['customer_code']
            wallet.paystack_customer_code = customer_code
            wallet.save()
            return customer_code
        else:
            raise Exception(f"Failed to create Paystack customer: {response.get('message')}")
            
    except Exception as e:
        print(f"Error creating Paystack customer: {str(e)}")
        raise


def format_currency(amount: Decimal, currency: str = 'NGN') -> str:
    """Format currency amount for display"""
    if currency == 'NGN':
        return f"₦{amount:,.2f}"
    return f"{currency} {amount:,.2f}"
