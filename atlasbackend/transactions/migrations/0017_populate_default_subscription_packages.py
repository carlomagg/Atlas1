# Generated data migration to populate default subscription packages

from django.db import migrations
from decimal import Decimal

def create_default_packages(apps, schema_editor):
    """Create default subscription packages for all business types"""
    SubscriptionPackage = apps.get_model('transactions', 'SubscriptionPackage')
    
    # Manufacturer packages
    manufacturer_packages = [
        {
            'business_type': 'MANUFACTURER',
            'tier': 'BASIC',
            'name': 'Manufacturer Basic Package',
            'description': 'Essential package for small manufacturers starting their digital journey',
            'price': Decimal('60000.00'),
            'features': {
                'product_upload_limit': {'value': 20, 'description': 'Maximum products you can list'},
                'category_access': {'value': '2 Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 1, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': False, 'description': 'Verified business badge'},
                'product_video_upload': {'value': False, 'description': 'Video upload capability'},
                'custom_storefront_design': {'value': False, 'description': 'Custom storefront design'},
                'priority_search_listing': {'value': False, 'description': 'Priority in search results'},
                'buyer_leads_access': {'value': '10 leads/month', 'description': 'Monthly buyer leads'},
                'business_verification': {'value': 'Basic', 'description': 'Level of business verification'},
                'marketing_support': {'value': False, 'description': 'Marketing and promotional support'},
                'trade_consultant_access': {'value': False, 'description': 'Access to trade consultants'},
                'analytics_dashboard': {'value': 'Basic', 'description': 'Analytics and insights'},
                'customer_support': {'value': 'Email', 'description': 'Customer support level'}
            }
        },
        {
            'business_type': 'MANUFACTURER',
            'tier': 'GOLD',
            'name': 'Manufacturer Gold Package',
            'description': 'Advanced package for growing manufacturers with enhanced features',
            'price': Decimal('240000.00'),
            'features': {
                'product_upload_limit': {'value': 80, 'description': 'Maximum products you can list'},
                'category_access': {'value': '5 Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 2, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': True, 'description': 'Verified business badge'},
                'product_video_upload': {'value': '2 videos', 'description': 'Video upload capability'},
                'custom_storefront_design': {'value': 'Template', 'description': 'Custom storefront design'},
                'priority_search_listing': {'value': 'Medium', 'description': 'Priority in search results'},
                'buyer_leads_access': {'value': '30 leads/month', 'description': 'Monthly buyer leads'},
                'business_verification': {'value': 'Gold Verified', 'description': 'Level of business verification'},
                'marketing_support': {'value': '1 Banner Ad', 'description': 'Marketing and promotional support'},
                'trade_consultant_access': {'value': False, 'description': 'Access to trade consultants'},
                'analytics_dashboard': {'value': 'Standard', 'description': 'Analytics and insights'},
                'customer_support': {'value': 'Chat', 'description': 'Customer support level'}
            }
        },
        {
            'business_type': 'MANUFACTURER',
            'tier': 'DIAMOND',
            'name': 'Manufacturer Diamond Package',
            'description': 'Premium package for established manufacturers with comprehensive features',
            'price': Decimal('480000.00'),
            'features': {
                'product_upload_limit': {'value': 250, 'description': 'Maximum products you can list'},
                'category_access': {'value': 'All Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 5, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': True, 'description': 'Verified business badge'},
                'product_video_upload': {'value': '5 videos', 'description': 'Video upload capability'},
                'custom_storefront_design': {'value': 'Semi-Custom', 'description': 'Custom storefront design'},
                'priority_search_listing': {'value': 'High', 'description': 'Priority in search results'},
                'buyer_leads_access': {'value': '80 leads/month', 'description': 'Monthly buyer leads'},
                'business_verification': {'value': 'Diamond Verified', 'description': 'Level of business verification'},
                'marketing_support': {'value': '2 Homepage Ads', 'description': 'Marketing and promotional support'},
                'trade_consultant_access': {'value': '2 hrs/month', 'description': 'Access to trade consultants'},
                'analytics_dashboard': {'value': 'Advanced', 'description': 'Analytics and insights'},
                'customer_support': {'value': 'Dedicated Rep', 'description': 'Customer support level'}
            }
        },
        {
            'business_type': 'MANUFACTURER',
            'tier': 'PLATINUM',
            'name': 'Manufacturer Platinum Package',
            'description': 'Ultimate package for large manufacturers with all premium features',
            'price': Decimal('600000.00'),
            'features': {
                'product_upload_limit': {'value': 600, 'description': 'Maximum products you can list'},
                'category_access': {'value': 'All Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 10, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': True, 'description': 'Verified business badge'},
                'product_video_upload': {'value': '10 videos', 'description': 'Video upload capability'},
                'custom_storefront_design': {'value': 'Premium Design', 'description': 'Custom storefront design'},
                'priority_search_listing': {'value': 'Top Search', 'description': 'Priority in search results'},
                'buyer_leads_access': {'value': 'Unlimited', 'description': 'Monthly buyer leads'},
                'business_verification': {'value': 'Platinum Verified', 'description': 'Level of business verification'},
                'marketing_support': {'value': 'Homepage + Social Ads', 'description': 'Marketing and promotional support'},
                'trade_consultant_access': {'value': '5 hrs/month', 'description': 'Access to trade consultants'},
                'analytics_dashboard': {'value': 'Full Insights', 'description': 'Analytics and insights'},
                'customer_support': {'value': 'Account Manager', 'description': 'Customer support level'}
            }
        }
    ]
    
    # Distributor packages
    distributor_packages = [
        {
            'business_type': 'DISTRIBUTOR',
            'tier': 'BASIC',
            'name': 'Distributor Basic Package',
            'description': 'Essential package for small distributors starting their digital journey',
            'price': Decimal('60000.00'),
            'features': {
                'product_upload_limit': {'value': 50, 'description': 'Maximum products you can list'},
                'category_access': {'value': '3 Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 1, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': False, 'description': 'Verified business badge'},
                'branch_listing': {'value': 1, 'description': 'Number of branch locations'},
                'buyer_request_access': {'value': '10/month', 'description': 'Monthly buyer requests'},
                'market_zone_visibility': {'value': 'Local', 'description': 'Market visibility scope'},
                'order_management_tools': {'value': 'Basic', 'description': 'Order management capabilities'},
                'logistic_partner_listing': {'value': False, 'description': 'Logistics partner integration'},
                'marketing_promotion': {'value': False, 'description': 'Marketing and promotion tools'},
                'dedicated_support': {'value': False, 'description': 'Dedicated customer support'},
                'analytics_reports': {'value': False, 'description': 'Analytics and reporting'},
                'sales_leads': {'value': '10/month', 'description': 'Monthly sales leads'}
            }
        },
        {
            'business_type': 'DISTRIBUTOR',
            'tier': 'GOLD',
            'name': 'Distributor Gold Package',
            'description': 'Advanced package for growing distributors with enhanced features',
            'price': Decimal('240000.00'),
            'features': {
                'product_upload_limit': {'value': 150, 'description': 'Maximum products you can list'},
                'category_access': {'value': '6 Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 2, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': True, 'description': 'Verified business badge'},
                'branch_listing': {'value': 3, 'description': 'Number of branch locations'},
                'buyer_request_access': {'value': '30/month', 'description': 'Monthly buyer requests'},
                'market_zone_visibility': {'value': 'Regional', 'description': 'Market visibility scope'},
                'order_management_tools': {'value': 'Standard', 'description': 'Order management capabilities'},
                'logistic_partner_listing': {'value': True, 'description': 'Logistics partner integration'},
                'marketing_promotion': {'value': '1 Feature Slot', 'description': 'Marketing and promotion tools'},
                'dedicated_support': {'value': 'Chat', 'description': 'Dedicated customer support'},
                'analytics_reports': {'value': 'Monthly', 'description': 'Analytics and reporting'},
                'sales_leads': {'value': '40/month', 'description': 'Monthly sales leads'}
            }
        },
        {
            'business_type': 'DISTRIBUTOR',
            'tier': 'DIAMOND',
            'name': 'Distributor Diamond Package',
            'description': 'Premium package for established distributors with comprehensive features',
            'price': Decimal('480000.00'),
            'features': {
                'product_upload_limit': {'value': 300, 'description': 'Maximum products you can list'},
                'category_access': {'value': 'All Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 5, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': True, 'description': 'Verified business badge'},
                'branch_listing': {'value': 6, 'description': 'Number of branch locations'},
                'buyer_request_access': {'value': '70/month', 'description': 'Monthly buyer requests'},
                'market_zone_visibility': {'value': 'National', 'description': 'Market visibility scope'},
                'order_management_tools': {'value': 'Advanced', 'description': 'Order management capabilities'},
                'logistic_partner_listing': {'value': True, 'description': 'Logistics partner integration'},
                'marketing_promotion': {'value': '2 Homepage Slots', 'description': 'Marketing and promotion tools'},
                'dedicated_support': {'value': 'Support Agent', 'description': 'Dedicated customer support'},
                'analytics_reports': {'value': 'Weekly', 'description': 'Analytics and reporting'},
                'sales_leads': {'value': '100/month', 'description': 'Monthly sales leads'}
            }
        },
        {
            'business_type': 'DISTRIBUTOR',
            'tier': 'PLATINUM',
            'name': 'Distributor Platinum Package',
            'description': 'Ultimate package for large distributors with all premium features',
            'price': Decimal('600000.00'),
            'features': {
                'product_upload_limit': {'value': 800, 'description': 'Maximum products you can list'},
                'category_access': {'value': 'All Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 10, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': True, 'description': 'Verified business badge'},
                'branch_listing': {'value': 10, 'description': 'Number of branch locations'},
                'buyer_request_access': {'value': 'Unlimited', 'description': 'Monthly buyer requests'},
                'market_zone_visibility': {'value': 'International', 'description': 'Market visibility scope'},
                'order_management_tools': {'value': 'Full Integration', 'description': 'Order management capabilities'},
                'logistic_partner_listing': {'value': True, 'description': 'Logistics partner integration'},
                'marketing_promotion': {'value': 'Multi-Channel Promo', 'description': 'Marketing and promotion tools'},
                'dedicated_support': {'value': 'Account Manager', 'description': 'Dedicated customer support'},
                'analytics_reports': {'value': 'Real-Time', 'description': 'Analytics and reporting'},
                'sales_leads': {'value': 'Unlimited', 'description': 'Monthly sales leads'}
            }
        }
    ]
    
    # Service Provider packages
    service_provider_packages = [
        {
            'business_type': 'SERVICE_PROVIDER',
            'tier': 'BASIC',
            'name': 'Service Provider Basic Package',
            'description': 'Essential package for small service providers starting their digital journey',
            'price': Decimal('60000.00'),
            'features': {
                'service_listing_limit': {'value': 3, 'description': 'Maximum services you can list'},
                'category_access': {'value': '1 Category', 'description': 'Access to service categories'},
                'sub_accounts': {'value': 1, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': False, 'description': 'Verified business badge'},
                'portfolio_upload': {'value': '3 images', 'description': 'Portfolio image uploads'},
                'booking_form_integration': {'value': False, 'description': 'Booking form integration'},
                'review_rating_display': {'value': True, 'description': 'Review and rating display'},
                'featured_listing': {'value': False, 'description': 'Featured service listing'},
                'advertisement_slot': {'value': False, 'description': 'Advertisement placement'},
                'service_analytics': {'value': 'Basic', 'description': 'Service analytics'},
                'customer_support': {'value': 'Email', 'description': 'Customer support level'}
            }
        },
        {
            'business_type': 'SERVICE_PROVIDER',
            'tier': 'GOLD',
            'name': 'Service Provider Gold Package',
            'description': 'Advanced package for growing service providers with enhanced features',
            'price': Decimal('240000.00'),
            'features': {
                'service_listing_limit': {'value': 10, 'description': 'Maximum services you can list'},
                'category_access': {'value': '3 Categories', 'description': 'Access to service categories'},
                'sub_accounts': {'value': 2, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': True, 'description': 'Verified business badge'},
                'portfolio_upload': {'value': '10 images', 'description': 'Portfolio image uploads'},
                'booking_form_integration': {'value': True, 'description': 'Booking form integration'},
                'review_rating_display': {'value': True, 'description': 'Review and rating display'},
                'featured_listing': {'value': '1 Category Feature', 'description': 'Featured service listing'},
                'advertisement_slot': {'value': '1 Slot', 'description': 'Advertisement placement'},
                'service_analytics': {'value': 'Advanced', 'description': 'Service analytics'},
                'customer_support': {'value': 'Chat', 'description': 'Customer support level'}
            }
        }
    ]
    
    # Retailer packages
    retailer_packages = [
        {
            'business_type': 'RETAILER',
            'tier': 'BASIC',
            'name': 'Retailer Basic Package',
            'description': 'Essential package for small retailers starting their digital journey',
            'price': Decimal('60000.00'),
            'features': {
                'product_upload_limit': {'value': 20, 'description': 'Maximum products you can list'},
                'category_access': {'value': '2 Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 1, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': False, 'description': 'Verified business badge'},
                'storefront_page': {'value': 'Basic Template', 'description': 'Storefront page design'},
                'buyer_connection_access': {'value': '10/month', 'description': 'Monthly buyer connections'},
                'discount_campaign_tools': {'value': False, 'description': 'Discount campaign tools'},
                'advertisement_slot': {'value': False, 'description': 'Advertisement placement'},
                'sales_analytics': {'value': 'Basic', 'description': 'Sales analytics'},
                'customer_support': {'value': 'Email', 'description': 'Customer support level'}
            }
        },
        {
            'business_type': 'RETAILER',
            'tier': 'GOLD',
            'name': 'Retailer Gold Package',
            'description': 'Advanced package for growing retailers with enhanced features',
            'price': Decimal('240000.00'),
            'features': {
                'product_upload_limit': {'value': 80, 'description': 'Maximum products you can list'},
                'category_access': {'value': '5 Categories', 'description': 'Access to product categories'},
                'sub_accounts': {'value': 2, 'description': 'Number of sub-accounts allowed'},
                'verified_badge': {'value': True, 'description': 'Verified business badge'},
                'storefront_page': {'value': 'Custom Design', 'description': 'Storefront page design'},
                'buyer_connection_access': {'value': '50/month', 'description': 'Monthly buyer connections'},
                'discount_campaign_tools': {'value': True, 'description': 'Discount campaign tools'},
                'advertisement_slot': {'value': '1 Slot', 'description': 'Advertisement placement'},
                'sales_analytics': {'value': 'Advanced', 'description': 'Sales analytics'},
                'customer_support': {'value': 'Chat', 'description': 'Customer support level'}
            }
        }
    ]
    
    # Combine all packages
    all_packages = manufacturer_packages + distributor_packages + service_provider_packages + retailer_packages
    
    # Create packages using get_or_create to avoid duplicates
    created_count = 0
    for package_data in all_packages:
        package, created = SubscriptionPackage.objects.get_or_create(
            business_type=package_data['business_type'],
            tier=package_data['tier'],
            defaults={
                'name': package_data['name'],
                'description': package_data['description'],
                'price': package_data['price'],
                'features': package_data['features'],
                'is_active': True,
                'duration_days': 365  # Yearly subscription
            }
        )
        if created:
            created_count += 1
    
    print(f"Created {created_count} new subscription packages")

def reverse_create_default_packages(apps, schema_editor):
    """Remove default packages if needed (reverse migration)"""
    SubscriptionPackage = apps.get_model('transactions', 'SubscriptionPackage')
    
    # Define the exact packages we created
    package_identifiers = [
        # Manufacturers
        ('MANUFACTURER', 'BASIC'),
        ('MANUFACTURER', 'GOLD'),
        ('MANUFACTURER', 'DIAMOND'),
        ('MANUFACTURER', 'PLATINUM'),
        # Distributors
        ('DISTRIBUTOR', 'BASIC'),
        ('DISTRIBUTOR', 'GOLD'),
        ('DISTRIBUTOR', 'DIAMOND'),
        ('DISTRIBUTOR', 'PLATINUM'),
        # Service Providers
        ('SERVICE_PROVIDER', 'BASIC'),
        ('SERVICE_PROVIDER', 'GOLD'),
        # Retailers
        ('RETAILER', 'BASIC'),
        ('RETAILER', 'GOLD'),
    ]
    
    deleted_count = 0
    for business_type, tier in package_identifiers:
        deleted, _ = SubscriptionPackage.objects.filter(
            business_type=business_type,
            tier=tier
        ).delete()
        deleted_count += deleted
    
    print(f"Deleted {deleted_count} subscription packages")

class Migration(migrations.Migration):

    dependencies = [
        ('transactions', '0016_enhance_subscription_packages'),
    ]

    operations = [
        migrations.RunPython(
            create_default_packages,
            reverse_create_default_packages,
            elidable=True,
        ),
    ]
