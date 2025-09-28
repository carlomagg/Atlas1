"""
Management command to create sample daily booster packages
"""
from django.core.management.base import BaseCommand
from transactions.models import DailyBoosterPackage


class Command(BaseCommand):
    help = 'Create sample daily booster packages for Atlas-WD'

    def handle(self, *args, **options):
        packages = [
            {
                'name': 'Basic Daily Booster',
                'description': 'Basic daily product boost - Perfect for entry-level visibility',
                'price': 500.00,  # ₦500 per day
                'duration_days': 1,
                'features': {
                    'boost_priority': {'value': 1, 'description': 'Basic boost priority'},
                    'search_ranking': {'value': 'improved', 'description': 'Improved search ranking for 24 hours'},
                    'featured_placement': {'value': False, 'description': 'No featured placement'},
                    'homepage_visibility': {'value': False, 'description': 'No homepage visibility'},
                    'category_highlight': {'value': True, 'description': 'Category page highlight'},
                    'analytics': {'value': 'basic', 'description': 'Basic analytics (views, clicks)'},
                    'badge_display': {'value': 'boosted', 'description': 'Boosted product badge'},
                    'social_sharing': {'value': False, 'description': 'No social media sharing'},
                    'email_alerts': {'value': False, 'description': 'No email alerts'},
                    'support': {'value': 'standard', 'description': 'Standard support'},
                }
            },
            {
                'name': 'Silver Daily Booster',
                'description': 'Enhanced daily product boost - Better visibility and features',
                'price': 1000.00,  # ₦1,000 per day
                'duration_days': 1,
                'features': {
                    'boost_priority': {'value': 2, 'description': 'Enhanced boost priority'},
                    'search_ranking': {'value': 'high', 'description': 'High search ranking for 24 hours'},
                    'featured_placement': {'value': 'category', 'description': 'Featured in category pages'},
                    'homepage_visibility': {'value': False, 'description': 'No homepage visibility'},
                    'category_highlight': {'value': True, 'description': 'Category page highlight'},
                    'analytics': {'value': 'detailed', 'description': 'Detailed analytics (views, clicks, conversions)'},
                    'badge_display': {'value': 'silver_boosted', 'description': 'Silver boosted product badge'},
                    'social_sharing': {'value': True, 'description': 'Automatic social media sharing'},
                    'email_alerts': {'value': 'basic', 'description': 'Basic email alerts'},
                    'support': {'value': 'priority', 'description': 'Priority support'},
                }
            },
            {
                'name': 'Gold Daily Booster',
                'description': 'Premium daily product boost - Maximum visibility and engagement',
                'price': 2000.00,  # ₦2,000 per day
                'duration_days': 1,
                'features': {
                    'boost_priority': {'value': 3, 'description': 'Premium boost priority'},
                    'search_ranking': {'value': 'premium', 'description': 'Premium search ranking for 24 hours'},
                    'featured_placement': {'value': 'homepage', 'description': 'Featured on homepage and category pages'},
                    'homepage_visibility': {'value': True, 'description': 'Homepage banner visibility'},
                    'category_highlight': {'value': True, 'description': 'Category page highlight'},
                    'analytics': {'value': 'advanced', 'description': 'Advanced analytics with insights'},
                    'badge_display': {'value': 'gold_boosted', 'description': 'Gold boosted product badge'},
                    'social_sharing': {'value': True, 'description': 'Enhanced social media promotion'},
                    'email_alerts': {'value': 'detailed', 'description': 'Detailed email alerts and reports'},
                    'support': {'value': 'premium', 'description': 'Premium support with dedicated manager'},
                }
            },
            {
                'name': 'Platinum Daily Booster',
                'description': 'Ultimate daily product boost - Maximum exposure and premium features',
                'price': 5000.00,  # ₦5,000 per day
                'duration_days': 1,
                'features': {
                    'boost_priority': {'value': 4, 'description': 'Ultimate boost priority'},
                    'search_ranking': {'value': 'ultimate', 'description': 'Ultimate search ranking for 24 hours'},
                    'featured_placement': {'value': 'everywhere', 'description': 'Featured everywhere (homepage, categories, search)'},
                    'homepage_visibility': {'value': True, 'description': 'Premium homepage banner visibility'},
                    'category_highlight': {'value': True, 'description': 'Top category page placement'},
                    'analytics': {'value': 'comprehensive', 'description': 'Comprehensive analytics with AI insights'},
                    'badge_display': {'value': 'platinum_boosted', 'description': 'Platinum boosted product badge'},
                    'social_sharing': {'value': True, 'description': 'Premium social media campaign'},
                    'email_alerts': {'value': 'comprehensive', 'description': 'Comprehensive email marketing'},
                    'support': {'value': 'white_glove', 'description': 'White-glove support with account manager'},
                    'custom_promotion': {'value': True, 'description': 'Custom promotional campaigns'},
                    'influencer_reach': {'value': True, 'description': 'Influencer network promotion'},
                }
            }
        ]

        created_count = 0
        updated_count = 0

        for package_data in packages:
            package, created = DailyBoosterPackage.objects.get_or_create(
                name=package_data['name'],
                defaults={
                    'description': package_data['description'],
                    'price': package_data['price'],
                    'duration_days': package_data['duration_days'],
                    'features': package_data['features'],
                    'is_active': True,
                }
            )

            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f'Created daily booster package: {package.name}')
                )
            else:
                # Update existing package
                package.description = package_data['description']
                package.price = package_data['price']
                package.duration_days = package_data['duration_days']
                package.features = package_data['features']
                package.is_active = True
                package.save()
                updated_count += 1
                self.stdout.write(
                    self.style.WARNING(f'Updated daily booster package: {package.name}')
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'\nDaily Booster Package creation completed!'
                f'\nCreated: {created_count} packages'
                f'\nUpdated: {updated_count} packages'
                f'\nTotal packages: {DailyBoosterPackage.objects.count()}'
            )
        )

        # Display all packages
        self.stdout.write('\n' + '='*60)
        self.stdout.write('DAILY BOOSTER PACKAGES SUMMARY:')
        self.stdout.write('='*60)
        
        for package in DailyBoosterPackage.objects.all().order_by('price'):
            self.stdout.write(f'\n{package.name}:')
            self.stdout.write(f'  Price: ₦{package.price}/day')
            self.stdout.write(f'  Description: {package.description}')
            self.stdout.write(f'  Features: {len(package.features)} features')
            self.stdout.write(f'  Status: {"Active" if package.is_active else "Inactive"}')
            
        self.stdout.write('\n' + '='*60)
        self.stdout.write('Daily booster packages are ready for use!')
        self.stdout.write('Users can now purchase daily boosts for their products.')
        self.stdout.write('='*60)
