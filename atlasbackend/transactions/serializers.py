from rest_framework import serializers
from .models import (
    Invoice, InvoiceItem, InvoiceDocument, Statement, 
    SubscriptionPackage, Subscription, UserWallet, 
    WalletTransaction, PaystackTransaction, DailyBoosterPackage, DailyBooster
)
from accounts.serializers import UserSerializer
import uuid
from django.utils import timezone


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ['id', 'product_name', 'quantity', 'rate', 'total']
        read_only_fields = ['total']


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True)
    company_details = UserSerializer(source='company', read_only=True)
    created_by_details = UserSerializer(source='created_by', read_only=True)
    recipient_details = UserSerializer(source='recipient', read_only=True)

    class Meta:
        model = Invoice
        fields = [
            'id', 'company', 'company_details', 'atlas_wd_id', 'reference_number',
            'created_by', 'created_by_details', 'recipient', 'recipient_details',
            'status', 'created_at', 'updated_at', 'transaction_date',
            'payment_mode', 'total_amount', 'additional_charges', 'final_total',
            'driver_name', 'driver_contact', 'vehicle_number',
            'supporting_document', 'notes', 'rejection_reason', 'items'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'atlas_wd_id', 'reference_number', 
            'status', 'created_by', 'company', 'total_amount', 'final_total'
        ]

    def validate(self, data):
        """Validate invoice data"""
        items = data.get('items', [])
        if not items:
            raise serializers.ValidationError("At least one invoice item is required.")
        return data

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        
        # Auto-set company to the logged-in user (invoice issuer)
        # The logged-in user's company is issuing this invoice
        validated_data['company'] = self.context['request'].user
        
        # Generate atlas_wd_id using user's actual atlas_id and reference_number
        user_atlas_id = self.context['request'].user.atlas_id or f"ATL{uuid.uuid4().hex[:6].upper()}"
        validated_data['atlas_wd_id'] = f"ATWDINV{timezone.now().strftime('%Y%m%d')}{user_atlas_id}"
        validated_data['reference_number'] = f"INV-{uuid.uuid4().hex[:8].upper()}-{timezone.now().strftime('%Y%m%d')}"
        
        # Set default values for calculated fields and additional_charges
        validated_data['total_amount'] = 0
        validated_data['final_total'] = 0
        if 'additional_charges' not in validated_data:
            validated_data['additional_charges'] = 0
        
        invoice = Invoice.objects.create(**validated_data)
        
        for item_data in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item_data)
        
        # Calculate and update totals
        total_amount = sum(item.total for item in invoice.items.all())
        invoice.total_amount = total_amount
        invoice.final_total = total_amount + (invoice.additional_charges or 0)
        invoice.save()
        
        return invoice

    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)
        
        # Update invoice fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        if items_data is not None:
            # Remove existing items
            instance.items.all().delete()
            
            # Create new items
            for item_data in items_data:
                InvoiceItem.objects.create(invoice=instance, **item_data)
            
            # Recalculate totals
            total_amount = sum(item.total for item in instance.items.all())
            instance.total_amount = total_amount
            instance.final_total = total_amount + (instance.additional_charges or 0)
        
        instance.save()
        return instance


class InvoiceDocumentSerializer(serializers.ModelSerializer):
    created_by_details = UserSerializer(source='created_by', read_only=True)
    recipient_details = UserSerializer(source='recipient', read_only=True)
    document_url = serializers.ReadOnlyField()

    class Meta:
        model = InvoiceDocument
        fields = [
            'id', 'created_by', 'created_by_details',
            'recipient', 'recipient_details', 'invoice_file', 'cloudinary_url',
            'upload_type', 'document_url', 'status', 'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'created_by', 'upload_type', 'document_url']

    def validate(self, data):
        """Validate that exactly one of invoice_file or cloudinary_url is provided"""
        invoice_file = data.get('invoice_file')
        cloudinary_url = data.get('cloudinary_url')
        
        if not invoice_file and not cloudinary_url:
            raise serializers.ValidationError("Either invoice_file or cloudinary_url must be provided.")
        
        if invoice_file and cloudinary_url:
            raise serializers.ValidationError("Please provide either a file upload OR a Cloudinary URL, not both.")
        
        return data

    def create(self, validated_data):
        # Set the creator automatically
        validated_data['created_by'] = self.context['request'].user
        
        # Set upload_type based on what's provided
        if validated_data.get('invoice_file'):
            validated_data['upload_type'] = 'FILE'
        elif validated_data.get('cloudinary_url'):
            validated_data['upload_type'] = 'URL'
        
        return super().create(validated_data)

    def update(self, instance, validated_data):
        # Set upload_type based on what's being updated
        if 'invoice_file' in validated_data and validated_data['invoice_file']:
            validated_data['upload_type'] = 'FILE'
            # Clear cloudinary_url if file is being uploaded
            validated_data['cloudinary_url'] = None
        elif 'cloudinary_url' in validated_data and validated_data['cloudinary_url']:
            validated_data['upload_type'] = 'URL'
            # Clear invoice_file if URL is being provided
            validated_data['invoice_file'] = None
        
        return super().update(instance, validated_data)


class StatementSerializer(serializers.ModelSerializer):
    company_details = UserSerializer(source='company', read_only=True)
    created_by_details = UserSerializer(source='created_by', read_only=True)
    recipient_details = UserSerializer(source='recipient', read_only=True)
    
    # Formatted currency fields
    formatted_total_amount = serializers.SerializerMethodField()
    formatted_invoice_total = serializers.SerializerMethodField()
    formatted_payment_total = serializers.SerializerMethodField()
    formatted_wallet_deposits = serializers.SerializerMethodField()
    formatted_wallet_withdrawals = serializers.SerializerMethodField()
    formatted_wallet_payments = serializers.SerializerMethodField()
    formatted_subscription_payments = serializers.SerializerMethodField()
    formatted_service_payments = serializers.SerializerMethodField()
    
    # Detailed transaction lists (like payment history)
    invoice_details = serializers.SerializerMethodField()
    wallet_transaction_details = serializers.SerializerMethodField()
    paystack_transaction_details = serializers.SerializerMethodField()
    subscription_details = serializers.SerializerMethodField()
    daily_booster_details = serializers.SerializerMethodField()
    all_transactions = serializers.SerializerMethodField()

    class Meta:
        model = Statement
        fields = [
            'id', 'company', 'company_details', 'atlas_wd_id', 'reference_number',
            'start_date', 'end_date', 'created_by', 'created_by_details',
            'recipient', 'recipient_details', 'created_at', 'updated_at',
            'total_amount', 'formatted_total_amount', 'transaction_count', 
            'statement_file',
            # Invoice summary
            'invoice_total', 'formatted_invoice_total', 'invoice_count',
            # Payment summary
            'payment_total', 'formatted_payment_total', 'payment_count',
            # Wallet activity summary
            'wallet_deposits', 'formatted_wallet_deposits',
            'wallet_withdrawals', 'formatted_wallet_withdrawals',
            'wallet_payments', 'formatted_wallet_payments',
            # Subscription & service summary
            'subscription_payments', 'formatted_subscription_payments',
            'service_payments', 'formatted_service_payments',
            # Detailed breakdown
            'activity_breakdown',
            # Individual transaction details (like payment history)
            'invoice_details', 'wallet_transaction_details', 'paystack_transaction_details',
            'subscription_details', 'daily_booster_details', 'all_transactions'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'atlas_wd_id', 'created_by', 
            'total_amount', 'transaction_count', 'invoice_total', 'invoice_count',
            'payment_total', 'payment_count', 'wallet_deposits', 'wallet_withdrawals',
            'wallet_payments', 'subscription_payments', 'service_payments', 'activity_breakdown',
            'invoice_details', 'wallet_transaction_details', 'paystack_transaction_details',
            'subscription_details', 'daily_booster_details', 'all_transactions'
        ]

    def get_formatted_total_amount(self, obj):
        return f"₦{obj.total_amount:,.2f}"

    def get_formatted_invoice_total(self, obj):
        return f"₦{obj.invoice_total:,.2f}"

    def get_formatted_payment_total(self, obj):
        return f"₦{obj.payment_total:,.2f}"

    def get_formatted_wallet_deposits(self, obj):
        return f"₦{obj.wallet_deposits:,.2f}"

    def get_formatted_wallet_withdrawals(self, obj):
        return f"₦{obj.wallet_withdrawals:,.2f}"

    def get_formatted_wallet_payments(self, obj):
        return f"₦{obj.wallet_payments:,.2f}"

    def get_formatted_subscription_payments(self, obj):
        return f"₦{obj.subscription_payments:,.2f}"

    def get_formatted_service_payments(self, obj):
        return f"₦{obj.service_payments:,.2f}"
    
    def get_invoice_details(self, obj):
        """Get detailed invoice transactions"""
        if obj.activity_breakdown and 'invoices' in obj.activity_breakdown:
            return obj.activity_breakdown['invoices'].get('details', [])
        return []
    
    def get_wallet_transaction_details(self, obj):
        """Get detailed wallet transactions"""
        if obj.activity_breakdown and 'wallet_activities' in obj.activity_breakdown:
            return obj.activity_breakdown['wallet_activities'].get('details', [])
        return []
    
    def get_paystack_transaction_details(self, obj):
        """Get detailed Paystack transactions"""
        if obj.activity_breakdown and 'paystack_payments' in obj.activity_breakdown:
            return obj.activity_breakdown['paystack_payments'].get('details', [])
        return []
    
    def get_subscription_details(self, obj):
        """Get detailed subscription transactions"""
        if obj.activity_breakdown and 'subscriptions' in obj.activity_breakdown:
            return obj.activity_breakdown['subscriptions'].get('details', [])
        return []
    
    def get_daily_booster_details(self, obj):
        """Get detailed daily booster transactions"""
        if obj.activity_breakdown and 'daily_boosters' in obj.activity_breakdown:
            return obj.activity_breakdown['daily_boosters'].get('details', [])
        return []
    
    def get_all_transactions(self, obj):
        """Get all transactions combined and sorted by date (like payment history)"""
        all_transactions = []
        
        # Combine all transaction types
        all_transactions.extend(self.get_invoice_details(obj))
        all_transactions.extend(self.get_wallet_transaction_details(obj))
        all_transactions.extend(self.get_paystack_transaction_details(obj))
        all_transactions.extend(self.get_subscription_details(obj))
        all_transactions.extend(self.get_daily_booster_details(obj))
        
        # Sort by created_at date (most recent first)
        all_transactions.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        
        return all_transactions


class SubscriptionPackageSerializer(serializers.ModelSerializer):
    business_type_display = serializers.CharField(source='get_business_type_display', read_only=True)
    tier_display = serializers.CharField(source='get_tier_display', read_only=True)
    formatted_price = serializers.SerializerMethodField()
    duration_days = serializers.IntegerField(
        min_value=1,
        help_text="Duration of subscription in days (365 for yearly)"
    )

    class Meta:
        model = SubscriptionPackage
        fields = [
            'id', 'name', 'description', 'business_type', 'business_type_display',
            'tier', 'tier_display', 'price', 'formatted_price', 'features', 
            'duration_days', 'is_active', 'created_at', 'updated_at'
        ]

    def get_formatted_price(self, obj):
        """Return formatted price with currency"""
        return f"₦{obj.price:,.2f}/year"

    def validate_duration_days(self, value):
        if value <= 0:
            raise serializers.ValidationError("Duration must be at least 1 day")
        return value


class SubscriptionSerializer(serializers.ModelSerializer):
    package_name = serializers.CharField(source='package.name', read_only=True)
    days_remaining = serializers.IntegerField(read_only=True)
    end_date = serializers.DateTimeField(read_only=True)

    class Meta:
        model = Subscription
        fields = [
            'id', 'package', 'package_name', 'status', 
            'start_date', 'end_date', 'amount_paid',
            'payment_reference', 'days_remaining'
        ]
        read_only_fields = ['user', 'status', 'start_date', 'end_date']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['days_remaining'] = instance.days_remaining()
        return data

    def create(self, validated_data):
        # Set amount_paid from package price
        validated_data['amount_paid'] = validated_data['package'].price
        return super().create(validated_data)


class UserWalletSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source='user.email', read_only=True)
    formatted_balance = serializers.SerializerMethodField()

    class Meta:
        model = UserWallet
        fields = [
            'id', 'user', 'user_email', 'available_balance', 
            'formatted_balance', 'total_deposits', 'total_withdrawals',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['user', 'created_at', 'updated_at']

    def get_formatted_balance(self, obj):
        return f"₦{obj.available_balance:,.2f}"


class WalletTransactionSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source='wallet.user.email', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    formatted_balance_after = serializers.SerializerMethodField()

    class Meta:
        model = WalletTransaction
        fields = [
            'id', 'wallet', 'user_email', 'transaction_type', 'amount',
            'formatted_amount', 'balance_after', 'formatted_balance_after',
            'description', 'paystack_reference', 'status', 'metadata',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['wallet', 'balance_after', 'created_at', 'updated_at']

    def get_formatted_amount(self, obj):
        return f"₦{abs(obj.amount):,.2f}"

    def get_formatted_balance_after(self, obj):
        return f"₦{obj.balance_after:,.2f}"


class PaystackTransactionSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source='user.email', read_only=True)
    formatted_amount = serializers.SerializerMethodField()

    class Meta:
        model = PaystackTransaction
        fields = [
            'id', 'user', 'user_email', 'reference', 'paystack_transaction_id',
            'transaction_type', 'amount', 'formatted_amount', 'currency',
            'status', 'paystack_status', 'authorization_url', 'access_code',
            'gateway_response', 'paid_at', 'channel', 'fees', 'metadata',
            'webhook_verified', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'user', 'paystack_transaction_id', 'authorization_url', 'access_code',
            'gateway_response', 'paid_at', 'channel', 'fees', 'webhook_verified',
            'created_at', 'updated_at'
        ]

    def get_formatted_amount(self, obj):
        return f"₦{obj.amount:,.2f}"


class WalletDepositSerializer(serializers.Serializer):
    """Serializer for wallet deposit requests"""
    amount = serializers.DecimalField(max_digits=15, decimal_places=2, min_value=100)
    callback_url = serializers.URLField(required=False)

    def validate_amount(self, value):
        if value < 100:
            raise serializers.ValidationError("Minimum deposit amount is ₦100")
        if value > 1000000:
            raise serializers.ValidationError("Maximum deposit amount is ₦1,000,000")
        return value


class SubscriptionPurchaseSerializer(serializers.Serializer):
    """Serializer for subscription purchase requests"""
    package_id = serializers.IntegerField()
    payment_method = serializers.ChoiceField(choices=['wallet', 'paystack'], default='paystack')
    callback_url = serializers.URLField(required=False)

    def validate_package_id(self, value):
        try:
            package = SubscriptionPackage.objects.get(id=value, is_active=True)
            return value
        except SubscriptionPackage.DoesNotExist:
            raise serializers.ValidationError("Invalid or inactive subscription package")


class DashboardDataSerializer(serializers.Serializer):
    """Serializer for dashboard data display"""
    subscription = serializers.SerializerMethodField()
    wallet = serializers.SerializerMethodField()
    recent_transactions = serializers.SerializerMethodField()

    def get_subscription(self, obj):
        user = obj
        try:
            subscription = Subscription.objects.filter(
                user=user,
                status='ACTIVE'
            ).first()
            
            if subscription:
                return {
                    'package_name': subscription.package.name,
                    'amount': f"₦{subscription.package.price:,.2f}",
                    'next_payment_date': subscription.next_payment_date.strftime('%d %b %Y') if subscription.next_payment_date else None,
                    'status': subscription.status,
                    'days_remaining': subscription.days_remaining(),
                    'can_change': True
                }
            return None
        except Exception:
            return None

    def get_wallet(self, obj):
        user = obj
        try:
            wallet = UserWallet.objects.get(user=user)
            return {
                'available_balance': f"₦{wallet.available_balance:,.2f}",
                'total_deposits': f"₦{wallet.total_deposits:,.2f}",
                'total_withdrawals': f"₦{wallet.total_withdrawals:,.2f}",
                'currency': 'NGN'
            }
        except UserWallet.DoesNotExist:
            return {
                'available_balance': '₦0.00',
                'total_deposits': '₦0.00',
                'total_withdrawals': '₦0.00',
                'currency': 'NGN'
            }

    def get_recent_transactions(self, obj):
        user = obj
        try:
            wallet = UserWallet.objects.get(user=user)
            transactions = wallet.transactions.filter(status='completed')[:5]
            
            return [
                {
                    'type': txn.transaction_type,
                    'amount': f"₦{abs(txn.amount):,.2f}",
                    'date': txn.created_at.strftime('%Y-%m-%d'),
                    'status': txn.status,
                    'description': txn.description
                }
                for txn in transactions
            ]
        except UserWallet.DoesNotExist:
            return []


class DailyBoosterPackageSerializer(serializers.ModelSerializer):
    """Serializer for Daily Booster packages"""
    class Meta:
        model = DailyBoosterPackage
        fields = [
            'id', 'name', 'description', 'price', 'features', 
            'is_active', 'duration_days', 'paystack_plan_code', 
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class DailyBoosterSerializer(serializers.ModelSerializer):
    """Serializer for Daily Booster instances"""
    package_details = DailyBoosterPackageSerializer(source='package', read_only=True)
    user_details = UserSerializer(source='user', read_only=True)
    product_details = serializers.SerializerMethodField()
    hours_remaining = serializers.ReadOnlyField()
    is_active = serializers.ReadOnlyField()
    
    class Meta:
        model = DailyBooster
        fields = [
            'id', 'user', 'user_details', 'product', 'product_details',
            'package', 'package_details', 'status', 'start_date', 'end_date',
            'amount_paid', 'payment_reference', 'payment_method',
            'boost_priority', 'views_generated', 'clicks_generated',
            'hours_remaining', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'user', 'payment_reference', 'status', 'start_date', 'end_date',
            'views_generated', 'clicks_generated', 'created_at', 'updated_at'
        ]

    def get_product_details(self, obj):
        """Get basic product details"""
        if obj.product:
            return {
                'id': obj.product.id,
                'title': obj.product.title,
                'slug': obj.product.slug,
                'status': obj.product.status,
                'seller': obj.product.seller.company_name or obj.product.seller.email
            }
        return None


class DailyBoosterPurchaseSerializer(serializers.Serializer):
    """Serializer for purchasing daily boosters"""
    product_id = serializers.IntegerField(required=False)
    product_title = serializers.CharField(required=False, max_length=255)
    package_id = serializers.IntegerField()
    payment_method = serializers.ChoiceField(
        choices=[('wallet', 'Wallet'), ('paystack', 'Paystack')],
        default='wallet'
    )
    callback_url = serializers.URLField(required=False)

    def validate(self, data):
        """Validate that either product_id or product_title is provided"""
        product_id = data.get('product_id')
        product_title = data.get('product_title')
        
        if not product_id and not product_title:
            raise serializers.ValidationError({
                'product': 'Either product_id or product_title must be provided.'
            })
        
        if product_id and product_title:
            raise serializers.ValidationError({
                'product': 'Provide either product_id OR product_title, not both.'
            })
        
        # Validate and get the product
        from products.models import Product
        user = self.context['request'].user
        
        try:
            if product_id:
                product = Product.objects.get(id=product_id)
            else:
                # Search by title for user's products
                product = Product.objects.filter(
                    seller=user,
                    title__iexact=product_title
                ).first()
                
                if not product:
                    raise serializers.ValidationError({
                        'product_title': f'No product found with title "{product_title}" in your products.'
                    })
            
            # Validate ownership and status
            if product.seller != user:
                raise serializers.ValidationError({
                    'product': 'You can only boost your own products.'
                })
            
            if product.status != 'APPROVED':
                raise serializers.ValidationError({
                    'product': 'Only approved products can be boosted.'
                })
            
            # Store the resolved product_id for use in the view
            data['resolved_product_id'] = product.id
            data['resolved_product'] = product
                
        except Product.DoesNotExist:
            if product_id:
                raise serializers.ValidationError({
                    'product_id': 'Product not found.'
                })
        
        # Package and wallet validation
        package_id = data.get('package_id')
        payment_method = data.get('payment_method')
        
        # Get package for pricing validation
        try:
            package = DailyBoosterPackage.objects.get(id=package_id, is_active=True)
            amount = package.price
            
            if payment_method == 'wallet':
                user = self.context['request'].user
                try:
                    wallet = UserWallet.objects.get(user=user)
                    if not wallet.has_sufficient_balance(amount):
                        raise serializers.ValidationError({
                            'payment_method': f"Insufficient wallet balance. Required: ₦{amount}, Available: ₦{wallet.available_balance}"
                        })
                except UserWallet.DoesNotExist:
                    raise serializers.ValidationError({
                        'payment_method': "Wallet not found. Please create a wallet first."
                    })
        except DailyBoosterPackage.DoesNotExist:
            raise serializers.ValidationError({
                'package_id': "Daily booster package not found or inactive."
            })
        
        return data

    def validate_product_id(self, value):
        """Basic validation for product_id when provided"""
        if value is not None and value <= 0:
            raise serializers.ValidationError("Product ID must be a positive integer.")
        return value

    def validate_package_id(self, value):
        """Validate that package exists and is active"""
        try:
            package = DailyBoosterPackage.objects.get(id=value, is_active=True)
            return value
        except DailyBoosterPackage.DoesNotExist:
            raise serializers.ValidationError("Daily booster package not found or inactive.") 