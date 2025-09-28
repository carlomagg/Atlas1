# Atlas-WD Paystack Integration Guide

## Overview

This document outlines the complete Paystack integration for Atlas-WD backend, including subscription packages, wallet system, and payment processing for various platform services.

## Features Implemented

### 1. Subscription Packages System
- **Basic Subscription**: ₦5,000/month - Perfect for small businesses
- **Premium Subscription**: ₦15,000/month - For growing businesses
- **Enterprise Subscription**: ₦50,000/month - Complete enterprise solution
- **Starter Package**: ₦2,000/week - Trial package

### 2. Wallet System
- User wallet with balance management
- Deposit funds via Paystack
- Transaction history tracking
- Support for multiple transaction types:
  - Deposits
  - Withdrawals
  - Subscription payments
  - Product boost payments
  - Featured listing fees
  - Referral earnings/payments

### 3. Payment Methods
- **Paystack Integration**: Direct payment via Paystack UI
- **Wallet Payment**: Use wallet balance for platform services
- **Hybrid Payment**: Combine wallet + Paystack for insufficient balance

## API Endpoints

### Dashboard
```
GET /api/transactions/dashboard/
```
Returns user's subscription info, wallet balance, and recent transactions.

### Wallet Management
```
GET /api/transactions/wallet/balance/          # Get wallet balance
POST /api/transactions/wallet/deposit/         # Initialize deposit
POST /api/transactions/wallet/verify_deposit/  # Verify deposit
```

### Transaction History
```
GET /api/transactions/wallet-transactions/     # All transactions
GET /api/transactions/wallet-transactions/deposits/  # Deposits only
GET /api/transactions/wallet-transactions/summary/   # Transaction summary
```

### Subscription Management
```
GET /api/transactions/subscription-packages/   # Available packages
GET /api/transactions/subscriptions/active/    # User's active subscription
POST /api/transactions/payments/purchase_subscription/  # Purchase subscription
```

### Webhooks
```
POST /api/transactions/webhooks/paystack/      # Paystack webhook handler
```

## Environment Variables Required

Add these to your `.env` file:

```env
# Paystack Configuration
PAYSTACK_SECRET_KEY=sk_test_your_secret_key_here
PAYSTACK_PUBLIC_KEY=pk_test_your_public_key_here
```

## Database Models

### UserWallet
- Stores user's wallet balance and totals
- Links to Paystack customer code
- Tracks deposits, withdrawals, and available balance

### WalletTransaction
- Individual transaction records
- Supports multiple transaction types
- Links to Paystack references for reconciliation

### PaystackTransaction
- Stores Paystack transaction details
- Used for webhook processing and verification
- Maintains transaction status and metadata

### SubscriptionPackage (Enhanced)
- Added `paystack_plan_code` for recurring subscriptions
- JSON features field for flexible package configuration

### Subscription (Enhanced)
- Added `next_payment_date` for dashboard display
- Paystack integration fields for recurring billing
- Auto-renewal support

## Usage Examples

### 1. Dashboard Data
```json
{
  "subscription": {
    "package_name": "Basic Subscription",
    "amount": "₦5,000.00",
    "next_payment_date": "09 MAR 2024",
    "status": "active",
    "days_remaining": 15,
    "can_change": true
  },
  "wallet": {
    "available_balance": "₦2,000.00",
    "total_deposits": "₦10,000.00",
    "total_withdrawals": "₦0.00",
    "currency": "NGN"
  },
  "recent_transactions": [
    {
      "type": "deposit",
      "amount": "₦5,000.00",
      "date": "2024-02-15",
      "status": "completed",
      "description": "Wallet deposit via Paystack"
    }
  ]
}
```

### 2. Wallet Deposit
```json
POST /api/transactions/wallet/deposit/
{
  "amount": 5000.00,
  "callback_url": "https://yourapp.com/payment/callback"
}

Response:
{
  "status": "success",
  "message": "Transaction initialized successfully",
  "data": {
    "reference": "ATWDPAY_ABC123_1234567890",
    "authorization_url": "https://checkout.paystack.com/abc123",
    "access_code": "abc123def456",
    "amount": "5000.00"
  }
}
```

### 3. Subscription Purchase (Wallet)
```json
POST /api/transactions/payments/purchase_subscription/
{
  "package_id": 1,
  "payment_method": "wallet"
}

Response:
{
  "status": "success",
  "message": "Subscription purchased successfully",
  "data": {
    "subscription_id": 123,
    "payment_method": "wallet",
    "amount": "5000.00"
  }
}
```

### 4. Subscription Purchase (Paystack)
```json
POST /api/transactions/payments/purchase_subscription/
{
  "package_id": 1,
  "payment_method": "paystack",
  "callback_url": "https://yourapp.com/subscription/callback"
}

Response:
{
  "status": "success",
  "message": "Payment initialized successfully",
  "data": {
    "reference": "ATWDPAY_DEF456_1234567890",
    "authorization_url": "https://checkout.paystack.com/def456",
    "access_code": "def456ghi789",
    "amount": "5000.00"
  }
}
```

## Webhook Processing

The system automatically processes Paystack webhooks for:

- **charge.success**: Credits wallet for deposits, activates subscriptions
- **charge.failed**: Marks transactions as failed
- **subscription.create**: Handles recurring subscription setup
- **subscription.charge**: Processes recurring payments

## Agent Referral System (Future)

The wallet system is designed to support:

1. **Referral Earnings**: Automatic credit when referred users make purchases
2. **Agent Payouts**: Withdraw earnings to bank accounts via Paystack transfers
3. **Commission Tracking**: Detailed transaction history for all referral activities

## Security Features

1. **Webhook Signature Verification**: All webhooks are verified using HMAC
2. **Transaction Reconciliation**: Local records matched with Paystack data
3. **Idempotency**: Prevents duplicate processing of transactions
4. **User Authentication**: All endpoints require authentication
5. **Amount Validation**: Min/max limits on deposits and payments

## Installation & Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run Migrations**:
   ```bash
   python manage.py makemigrations transactions
   python manage.py migrate
   ```

3. **Create Sample Packages**:
   ```bash
   python manage.py create_sample_packages
   ```

4. **Configure Paystack**:
   - Add your Paystack keys to `.env`
   - Set up webhook URL: `https://yourdomain.com/api/transactions/webhooks/paystack/`

5. **Test Integration**:
   - Use Paystack test keys for development
   - Test deposit and subscription flows
   - Verify webhook processing

## Admin Interface

The Django admin provides comprehensive management for:

- **Subscription Packages**: Create/edit packages and features
- **User Wallets**: View balances and transaction history
- **Paystack Transactions**: Monitor payment status and webhook verification
- **Subscriptions**: Manage user subscriptions and renewals

## Error Handling

The system includes robust error handling for:

- Network failures during API calls
- Invalid webhook signatures
- Insufficient wallet balance
- Duplicate transaction processing
- Paystack API errors

## Monitoring & Logging

All transactions are logged with:

- Transaction references for tracking
- User identification for support
- Error details for debugging
- Webhook processing status
- Payment verification results

## Next Steps

1. **Agent Referral System**: Implement referral tracking and payouts
2. **Recurring Subscriptions**: Set up automatic renewals via Paystack
3. **Product Boost Payments**: Integrate with product promotion system
4. **Withdrawal System**: Add bank account verification and payouts
5. **Mobile Money**: Add support for mobile money payments

## Support

For issues or questions:
1. Check Django logs for error details
2. Verify Paystack webhook delivery in dashboard
3. Use Paystack test mode for debugging
4. Contact Paystack support for API issues
