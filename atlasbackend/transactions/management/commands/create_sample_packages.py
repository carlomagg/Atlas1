"""
Management command to create sample subscription packages
"""
from django.core.management.base import BaseCommand
from transactions.models import SubscriptionPackage


class Command(BaseCommand):
    help = 'Create sample subscription packages for Atlas-WD'

    def handle(self, *args, **options):
        packages = [
            {
                'name': 'Basic Subscription',
                'description': 'Get Listed & Found - Perfect for entry-level businesses',
                'price': 12500.00,  # Average of ₦5,000 - ₦20,000
                'duration_days': 30,
                'features': {
                    'product_listings': {'value': 10, 'description': '10 product listings'},
                    'categories': {'value': 1, 'description': '1 category'},
                    'search_ranking': {'value': 'standard', 'description': 'Standard search ranking'},
                    'featured_ads': {'value': False, 'description': 'No featured ads'},
                    'homepage_banner': {'value': False, 'description': 'No homepage banner'},
                    'view_buyer_contacts': {'value': '3/day', 'description': '3 buyer contacts per day'},
                    'message_buyers': {'value': '3/day', 'description': '3 messages to buyers per day'},
                    'buyers_guarantee': {'value': False, 'description': 'No buyers guarantee'},
                    'account_support': {'value': 'email', 'description': 'Email support'},
                    'verification_badge': {'value': False, 'description': 'No verification badge'},
                    'video_brochure': {'value': 0, 'description': 'No video/brochure'},
                    'sub_accounts': {'value': 0, 'description': 'No sub-accounts'},
                    'email_marketing': {'value': 0, 'description': 'No email marketing'},
                    'basic_seo': {'value': False, 'description': 'No SEO'},
                    'social_media_promo': {'value': False, 'description': 'No social media promotion'},
                    'performance_reports': {'value': False, 'description': 'No performance reports'},
                }
            },
            {
                'name': 'Silver Subscription',
                'description': 'Generate More Leads - Enhanced growth features',
                'price': 27500.00,  # Average of ₦5,000 - ₦50,000
                'duration_days': 30,
                'features': {
                    'product_listings': {'value': 50, 'description': '50 product listings'},
                    'categories': {'value': 3, 'description': '3 categories'},
                    'search_ranking': {'value': 'improved', 'description': 'Improved search ranking'},
                    'featured_ads': {'value': '1 week/year', 'description': '1 week featured ads per year'},
                    'homepage_banner': {'value': False, 'description': 'No homepage banner'},
                    'view_buyer_contacts': {'value': '10/day', 'description': '10 buyer contacts per day'},
                    'message_buyers': {'value': '10/day', 'description': '10 messages to buyers per day'},
                    'buyers_guarantee': {'value': False, 'description': 'No buyers guarantee'},
                    'account_support': {'value': 'priority', 'description': 'Priority support'},
                    'verification_badge': {'value': True, 'description': 'Verification badge included'},
                    'video_brochure': {'value': 1, 'description': '1 video/brochure'},
                    'sub_accounts': {'value': 0, 'description': 'No sub-accounts'},
                    'email_marketing': {'value': 500, 'description': '500 email marketing contacts'},
                    'basic_seo': {'value': False, 'description': 'No SEO'},
                    'social_media_promo': {'value': False, 'description': 'No social media promotion'},
                    'performance_reports': {'value': False, 'description': 'No performance reports'},
                }
            },
            {
                'name': 'Gold Subscription',
                'description': 'Build Trust & Efficiency - Professional business solution',
                'price': 70000.00,  # Average of ₦40,000 - ₦100,000
                'duration_days': 30,
                'features': {
                    'product_listings': {'value': 'unlimited', 'description': 'Unlimited product listings'},
                    'categories': {'value': 'unlimited', 'description': 'Unlimited categories'},
                    'search_ranking': {'value': 'priority', 'description': 'Priority search ranking'},
                    'featured_ads': {'value': '4 weeks/year', 'description': '4 weeks featured ads per year'},
                    'homepage_banner': {'value': True, 'description': 'Homepage banner included'},
                    'view_buyer_contacts': {'value': '25/day', 'description': '25 buyer contacts per day'},
                    'message_buyers': {'value': '25/day', 'description': '25 messages to buyers per day'},
                    'buyers_guarantee': {'value': 'supported', 'description': 'Supported connections guarantee'},
                    'account_support': {'value': 'dedicated', 'description': 'Dedicated account manager'},
                    'verification_badge': {'value': True, 'description': 'Verification badge included'},
                    'video_brochure': {'value': 3, 'description': '3 videos/brochures'},
                    'sub_accounts': {'value': 2, 'description': '2 sub-accounts'},
                    'email_marketing': {'value': 2000, 'description': '2,000 email marketing contacts'},
                    'basic_seo': {'value': '5 keywords', 'description': 'Basic SEO with 5 keywords'},
                    'social_media_promo': {'value': True, 'description': 'Social media promotion'},
                    'performance_reports': {'value': 'quarterly', 'description': 'Quarterly performance reports'},
                }
            },
            {
                'name': 'Platinum Subscription',
                'description': 'Guaranteed Growth & Full Service - Complete enterprise solution',
                'price': 160000.00,  # Average of ₦70,000 - ₦250,000
                'duration_days': 30,
                'features': {
                    'product_listings': {'value': 'unlimited', 'description': 'Unlimited product listings'},
                    'categories': {'value': 'unlimited', 'description': 'Unlimited categories'},
                    'search_ranking': {'value': 'top_priority', 'description': 'Top priority search ranking'},
                    'featured_ads': {'value': '12 weeks/year', 'description': '12 weeks featured ads per year'},
                    'homepage_banner': {'value': True, 'description': 'Homepage banner included'},
                    'view_buyer_contacts': {'value': 'unlimited', 'description': 'Unlimited buyer contacts'},
                    'message_buyers': {'value': 'unlimited', 'description': 'Unlimited messages to buyers'},
                    'buyers_guarantee': {'value': 'guarantor', 'description': 'Guarantor connection'},
                    'account_support': {'value': 'full_support', 'description': 'Buyers consultant & full support'},
                    'verification_badge': {'value': True, 'description': 'Verification badge included'},
                    'video_brochure': {'value': 'unlimited', 'description': 'Unlimited videos/brochures'},
                    'sub_accounts': {'value': 5, 'description': '5 sub-accounts'},
                    'email_marketing': {'value': 10000, 'description': '10,000 email marketing contacts'},
                    'basic_seo': {'value': '10 keywords', 'description': 'Advanced SEO with 10 keywords'},
                    'social_media_promo': {'value': True, 'description': 'Social media promotion'},
                    'performance_reports': {'value': 'monthly', 'description': 'Monthly performance reports'},
                }
            }
        ]

        created_count = 0
        updated_count = 0

        for package_data in packages:
            package, created = SubscriptionPackage.objects.get_or_create(
                name=package_data['name'],
                defaults={
                    'description': package_data['description'],
                    'price': package_data['price'],
                    'duration_days': package_data['duration_days'],
                    'features': package_data['features'],
                    'is_active': True
                }
            )
            
            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f'Created package: {package.name}')
                )
            else:
                # Update existing package
                package.description = package_data['description']
                package.price = package_data['price']
                package.duration_days = package_data['duration_days']
                package.features = package_data['features']
                package.save()
                updated_count += 1
                self.stdout.write(
                    self.style.WARNING(f'Updated package: {package.name}')
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'\nSummary: {created_count} packages created, {updated_count} packages updated'
            )
        )
        
        # Display all packages
        self.stdout.write('\nAll subscription packages:')
        for package in SubscriptionPackage.objects.all():
            self.stdout.write(
                f'- {package.name}: ₦{package.price:,.2f} ({package.duration_days} days)'
            )
