"""
Management command to create business-specific subscription packages
"""
from django.core.management.base import BaseCommand
from transactions.models import SubscriptionPackage


class Command(BaseCommand):
    help = 'Create business-specific subscription packages for Atlas-WD (Yearly billing)'

    def handle(self, *args, **options):
        business_types = ['MANUFACTURER', 'SERVICE_PROVIDER', 'RETAILER', 'DISTRIBUTOR']
        
        # Package templates for each tier
        package_templates = {
            'BASIC': {
                'price': 60000.00,  # ₦60,000/year (₦5,000/month equivalent)
                'features': {
                    'max_listings': {'value': '50', 'description': 'Maximum product listings'},
                    'featured_listings': {'value': '2', 'description': 'Featured listings per month'},
                    'storage_gb': {'value': '1', 'description': 'Storage space in GB'},
                    'support_level': {'value': 'email', 'description': 'Email support'},
                }
            },
            'GOLD': {
                'price': 240000.00,  # ₦240,000/year (₦20,000/month equivalent)
                'features': {
                    'max_listings': {'value': '300', 'description': 'Maximum product listings'},
                    'featured_listings': {'value': '15', 'description': 'Featured listings per month'},
                    'storage_gb': {'value': '10', 'description': 'Storage space in GB'},
                    'support_level': {'value': 'priority', 'description': 'Priority support'},
                    'api_access': {'value': 'true', 'description': 'API access'},
                    'custom_branding': {'value': 'true', 'description': 'Custom branding options'},
                }
            },
            'DIAMOND': {
                'price': 480000.00,  # ₦480,000/year (₦40,000/month equivalent)
                'features': {
                    'max_listings': {'value': '1000', 'description': 'Maximum product listings'},
                    'featured_listings': {'value': '30', 'description': 'Featured listings per month'},
                    'storage_gb': {'value': '50', 'description': 'Storage space in GB'},
                    'support_level': {'value': 'priority', 'description': 'Priority support'},
                    'api_access': {'value': 'true', 'description': 'API access'},
                    'custom_branding': {'value': 'true', 'description': 'Custom branding options'},
                    'analytics_dashboard': {'value': 'true', 'description': 'Advanced analytics dashboard'},
                    'bulk_upload': {'value': 'true', 'description': 'Bulk upload capability'},
                    'priority_listing': {'value': 'true', 'description': 'Priority in search results'},
                }
            },
            'PLATINUM': {
                'price': 600000.00,  # ₦600,000/year (₦50,000/month equivalent)
                'features': {
                    'max_listings': {'value': 'unlimited', 'description': 'Unlimited product listings'},
                    'featured_listings': {'value': '50', 'description': 'Featured listings per month'},
                    'storage_gb': {'value': '100', 'description': 'Storage space in GB'},
                    'support_level': {'value': 'dedicated', 'description': 'Dedicated account manager'},
                    'api_access': {'value': 'true', 'description': 'API access'},
                    'custom_branding': {'value': 'true', 'description': 'Custom branding options'},
                    'white_label': {'value': 'true', 'description': 'White label solution'},
                    'custom_domain': {'value': 'true', 'description': 'Custom domain support'},
                    'sla_guarantee': {'value': 'true', 'description': 'SLA guarantee'},
                    'analytics_dashboard': {'value': 'true', 'description': 'Advanced analytics dashboard'},
                    'bulk_upload': {'value': 'true', 'description': 'Bulk upload capability'},
                    'priority_listing': {'value': 'true', 'description': 'Priority in search results'},
                    'export_data': {'value': 'true', 'description': 'Data export capabilities'},
                }
            }
        }

        created_count = 0
        updated_count = 0

        for business_type in business_types:
            for tier, template in package_templates.items():
                # Create business-specific package name
                business_display = dict(SubscriptionPackage.BUSINESS_TYPE_CHOICES)[business_type]
                tier_display = dict(SubscriptionPackage.TIER_CHOICES)[tier]
                
                package_name = f"{business_display} {tier_display} Package"
                description = f"{tier_display} subscription package for {business_display.lower()} businesses - Yearly billing"
                
                package, created = SubscriptionPackage.objects.get_or_create(
                    business_type=business_type,
                    tier=tier,
                    defaults={
                        'name': package_name,
                        'description': description,
                        'price': template['price'],
                        'duration_days': 365,  # Yearly
                        'features': template['features'],
                        'is_active': True
                    }
                )
                
                if created:
                    created_count += 1
                    self.stdout.write(
                        self.style.SUCCESS(f'Created: {package.name} - ₦{package.price:,.2f}/year')
                    )
                else:
                    # Update existing package
                    package.name = package_name
                    package.description = description
                    package.price = template['price']
                    package.duration_days = 365
                    package.features = template['features']
                    package.save()
                    updated_count += 1
                    self.stdout.write(
                        self.style.WARNING(f'Updated: {package.name} - ₦{package.price:,.2f}/year')
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f'\nSummary: {created_count} packages created, {updated_count} packages updated'
            )
        )
        
        # Display packages by business type
        self.stdout.write('\nAll subscription packages by business type:')
        for business_type in business_types:
            business_display = dict(SubscriptionPackage.BUSINESS_TYPE_CHOICES)[business_type]
            self.stdout.write(f'\n{business_display}:')
            packages = SubscriptionPackage.objects.filter(business_type=business_type).order_by('price')
            for package in packages:
                self.stdout.write(
                    f'  - {package.get_tier_display()}: ₦{package.price:,.2f}/year'
                )
