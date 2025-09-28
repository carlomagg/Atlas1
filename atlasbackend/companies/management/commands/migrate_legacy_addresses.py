from django.core.management.base import BaseCommand
from django.db import transaction
from companies.models import Company, CompanyAddress


class Command(BaseCommand):
    help = 'Migrate legacy address fields to new CompanyAddress model'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be migrated without actually doing it',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force migration even if addresses already exist',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        force = options['force']
        
        self.stdout.write(self.style.SUCCESS('Starting legacy address migration...'))
        
        companies_with_legacy = Company.objects.filter(
            address_country__isnull=False
        ).exclude(address_country='')
        
        if not companies_with_legacy.exists():
            self.stdout.write(self.style.WARNING('No companies with legacy addresses found.'))
            return
        
        migrated_count = 0
        skipped_count = 0
        
        for company in companies_with_legacy:
            # Check if company already has addresses
            existing_addresses = company.addresses.count()
            
            if existing_addresses > 0 and not force:
                self.stdout.write(
                    self.style.WARNING(
                        f'Skipping {company.company_name} - already has {existing_addresses} addresses. Use --force to override.'
                    )
                )
                skipped_count += 1
                continue
            
            # Prepare address data from legacy fields
            address_data = {
                'company': company,
                'country': company.address_country or '',
                'state_region': company.address_state or '',
                'city': company.address_city or '',
                'street_address': company.street or '',
                'is_head_office': True  # Legacy address becomes head office
            }
            
            # Skip if no meaningful address data
            if not any([
                address_data['country'],
                address_data['state_region'], 
                address_data['city'],
                address_data['street_address']
            ]):
                self.stdout.write(
                    self.style.WARNING(f'Skipping {company.company_name} - no meaningful address data')
                )
                skipped_count += 1
                continue
            
            if dry_run:
                self.stdout.write(
                    f'Would migrate: {company.company_name} -> '
                    f'{address_data["street_address"]}, {address_data["city"]}, '
                    f'{address_data["state_region"]}, {address_data["country"]}'
                )
                migrated_count += 1
            else:
                try:
                    with transaction.atomic():
                        # If force and addresses exist, clear them first
                        if force and existing_addresses > 0:
                            company.addresses.all().delete()
                            self.stdout.write(
                                self.style.WARNING(f'Cleared {existing_addresses} existing addresses for {company.company_name}')
                            )
                        
                        # Create new address
                        new_address = CompanyAddress.objects.create(**address_data)
                        
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'Migrated: {company.company_name} -> {new_address}'
                            )
                        )
                        migrated_count += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error migrating {company.company_name}: {str(e)}')
                    )
        
        # Summary
        if dry_run:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\nDRY RUN COMPLETE:\n'
                    f'Would migrate: {migrated_count} companies\n'
                    f'Would skip: {skipped_count} companies\n'
                    f'Run without --dry-run to perform actual migration.'
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\nMIGRATION COMPLETE:\n'
                    f'Migrated: {migrated_count} companies\n'
                    f'Skipped: {skipped_count} companies'
                )
            )
            
            if migrated_count > 0:
                self.stdout.write(
                    self.style.SUCCESS(
                        '\nNext steps:\n'
                        '1. Review migrated addresses in Django admin\n'
                        '2. Consider clearing legacy address fields after verification\n'
                        '3. Update frontend to use new address endpoints'
                    )
                )
