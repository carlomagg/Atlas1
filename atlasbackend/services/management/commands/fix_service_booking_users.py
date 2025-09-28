from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from services.models import ServiceBooking

User = get_user_model()


class Command(BaseCommand):
    help = 'Fix service bookings that have user=None but should be linked to users based on email'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be fixed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        # Find bookings with user=None but have email
        orphaned_bookings = ServiceBooking.objects.filter(
            user__isnull=True,
            email__isnull=False
        ).exclude(email='')
        
        self.stdout.write(f"Found {orphaned_bookings.count()} bookings with user=None but have email")
        
        fixed_count = 0
        
        for booking in orphaned_bookings:
            try:
                # Try to find user by email
                user = User.objects.get(email=booking.email)
                
                if dry_run:
                    self.stdout.write(
                        f"Would link booking {booking.id} ({booking.service_title}) to user {user.email}"
                    )
                else:
                    booking.user = user
                    booking.save()
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Linked booking {booking.id} ({booking.service_title}) to user {user.email}"
                        )
                    )
                
                fixed_count += 1
                
            except User.DoesNotExist:
                self.stdout.write(
                    self.style.WARNING(
                        f"No user found for email {booking.email} (booking {booking.id})"
                    )
                )
            except User.MultipleObjectsReturned:
                self.stdout.write(
                    self.style.WARNING(
                        f"Multiple users found for email {booking.email} (booking {booking.id})"
                    )
                )
        
        if dry_run:
            self.stdout.write(f"Dry run complete. Would fix {fixed_count} bookings.")
        else:
            self.stdout.write(
                self.style.SUCCESS(f"Successfully fixed {fixed_count} bookings.")
            )
