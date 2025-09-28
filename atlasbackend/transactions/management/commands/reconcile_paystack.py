"""
Reconcile pending Paystack transactions by verifying their status via the Paystack API.
Use this as a safety-net in case webhooks fail or are delayed.

Usage:
    python manage.py reconcile_paystack [--hours 48] [--limit 200] [--dry-run]
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
from transactions.models import PaystackTransaction
from transactions.paystack_utils import PaystackAPI, PaystackWebhookHandler


class Command(BaseCommand):
    help = 'Reconcile pending Paystack transactions using Paystack verify API'

    def add_arguments(self, parser):
        parser.add_argument('--hours', type=int, default=72, help='Look back window in hours for pending transactions')
        parser.add_argument('--limit', type=int, default=200, help='Maximum number of transactions to process')
        parser.add_argument('--dry-run', action='store_true', help='Do not mutate, just report intended actions')

    def handle(self, *args, **options):
        hours = options['hours']
        limit = options['limit']
        dry_run = options['dry_run']

        since = timezone.now() - timedelta(hours=hours)
        qs = PaystackTransaction.objects.filter(status='pending', created_at__gte=since).order_by('-created_at')[:limit]

        if not qs.exists():
            self.stdout.write(self.style.SUCCESS('No pending transactions found in the given window.'))
            return

        self.stdout.write(f"Found {qs.count()} pending transactions to verify (last {hours}h)")

        api = PaystackAPI()
        webhook = PaystackWebhookHandler()

        processed = 0
        succeeded = 0
        failed = 0
        still_pending = 0

        for tx in qs:
            processed += 1
            self.stdout.write(f"Verifying {tx.reference} (user={tx.user.email}, amount=₦{tx.amount}, type={tx.transaction_type}) ...")

            try:
                resp = api.verify_transaction(tx.reference)
                if not resp.get('status'):
                    self.stdout.write(self.style.WARNING(f"Paystack verify returned status=false for {tx.reference}: {resp.get('message')}"))
                    still_pending += 1
                    continue

                data = resp.get('data', {})
                paystack_status = data.get('status')  # 'success' | 'failed' | 'abandoned' | 'ongoing'

                if paystack_status == 'success':
                    mock_event = {
                        'reference': data.get('reference', tx.reference),
                        'amount': int(Decimal(str(data.get('amount', tx.amount * 100)))),
                        'id': str(data.get('id')),
                        'status': 'success',
                        'gateway_response': data.get('gateway_response', ''),
                        'channel': data.get('channel', ''),
                        'fees': data.get('fees', 0),
                        'metadata': data.get('metadata') or {},
                    }
                    if dry_run:
                        self.stdout.write(self.style.WARNING(f"[DRY-RUN] Would process success for {tx.reference}"))
                    else:
                        if webhook.handle_charge_success(mock_event):
                            succeeded += 1
                            self.stdout.write(self.style.SUCCESS(f"Processed success for {tx.reference}"))
                        else:
                            self.stdout.write(self.style.ERROR(f"Webhook handler failed for {tx.reference}"))
                            failed += 1
                elif paystack_status == 'failed':
                    mock_event = {
                        'reference': data.get('reference', tx.reference),
                        'status': 'failed',
                        'gateway_response': data.get('gateway_response', ''),
                    }
                    if dry_run:
                        self.stdout.write(self.style.WARNING(f"[DRY-RUN] Would mark failed for {tx.reference}"))
                    else:
                        if webhook.handle_charge_failed(mock_event):
                            failed += 1
                            self.stdout.write(self.style.WARNING(f"Marked failed for {tx.reference}"))
                        else:
                            self.stdout.write(self.style.ERROR(f"Failed to mark as failed via webhook for {tx.reference}"))
                            failed += 1
                else:
                    self.stdout.write(f"Still pending/abandoned for {tx.reference} (status={paystack_status})")
                    still_pending += 1

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Error verifying {tx.reference}: {e}"))
                failed += 1

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS(f"Reconciliation complete. Processed={processed}, Success={succeeded}, Failed={failed}, StillPending={still_pending}"))
