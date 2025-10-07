# Generated migration for enhanced subscription packages
from django.db import migrations, models


def migrate_existing_packages(apps, schema_editor):
    """
    Migrate existing packages to new structure with business types and tiers
    """
    SubscriptionPackage = apps.get_model('transactions', 'SubscriptionPackage')
    
    # Map existing package names to new structure
    package_mapping = {
        'Basic Subscription': {'business_type': 'MANUFACTURER', 'tier': 'BASIC'},
        'Silver Subscription': {'business_type': 'MANUFACTURER', 'tier': 'GOLD'},  # Silver becomes Gold
        'Gold Subscription': {'business_type': 'MANUFACTURER', 'tier': 'DIAMOND'},  # Gold becomes Diamond
        'Platinum Subscription': {'business_type': 'MANUFACTURER', 'tier': 'PLATINUM'},
    }
    
    # Update existing packages
    for package in SubscriptionPackage.objects.all():
        if package.name in package_mapping:
            mapping = package_mapping[package.name]
            package.business_type = mapping['business_type']
            package.tier = mapping['tier']
            package.duration_days = 365  # Change to yearly
            package.save()
        else:
            # For any unknown packages, set default values
            package.business_type = 'MANUFACTURER'
            package.tier = 'BASIC'
            package.duration_days = 365
            package.save()


def reverse_migrate_packages(apps, schema_editor):
    """
    Reverse migration - set back to monthly
    """
    SubscriptionPackage = apps.get_model('transactions', 'SubscriptionPackage')
    
    for package in SubscriptionPackage.objects.all():
        package.duration_days = 30  # Back to monthly
        package.save()


class Migration(migrations.Migration):

    dependencies = [
        ('transactions', '0015_add_missing_transaction_types'),
    ]

    operations = [
        # Add new fields with default values
        migrations.AddField(
            model_name='subscriptionpackage',
            name='business_type',
            field=models.CharField(
                choices=[
                    ('MANUFACTURER', 'Manufacturer'),
                    ('SERVICE_PROVIDER', 'Service Provider'),
                    ('RETAILER', 'Retailer'),
                    ('DISTRIBUTOR', 'Distributor'),
                ],
                default='MANUFACTURER',
                help_text='Target business type for this package',
                max_length=20
            ),
        ),
        migrations.AddField(
            model_name='subscriptionpackage',
            name='tier',
            field=models.CharField(
                choices=[
                    ('BASIC', 'Basic'),
                    ('GOLD', 'Gold'),
                    ('DIAMOND', 'Diamond'),
                    ('PLATINUM', 'Platinum'),
                ],
                default='BASIC',
                help_text='Package tier level',
                max_length=20
            ),
        ),
        
        # Change duration_days default to yearly
        migrations.AlterField(
            model_name='subscriptionpackage',
            name='duration_days',
            field=models.IntegerField(default=365, help_text='Duration of subscription in days (yearly = 365)'),
        ),
        
        # Run data migration to populate new fields
        migrations.RunPython(migrate_existing_packages, reverse_migrate_packages),
        
        # Add unique constraint after data migration
        migrations.AlterUniqueTogether(
            name='subscriptionpackage',
            unique_together={('business_type', 'tier')},
        ),
        
        # Update model ordering
        migrations.AlterModelOptions(
            name='subscriptionpackage',
            options={'ordering': ['business_type', 'price']},
        ),
        
        # Remove default values to make fields required
        migrations.AlterField(
            model_name='subscriptionpackage',
            name='business_type',
            field=models.CharField(
                choices=[
                    ('MANUFACTURER', 'Manufacturer'),
                    ('SERVICE_PROVIDER', 'Service Provider'),
                    ('RETAILER', 'Retailer'),
                    ('DISTRIBUTOR', 'Distributor'),
                ],
                help_text='Target business type for this package',
                max_length=20
            ),
        ),
        migrations.AlterField(
            model_name='subscriptionpackage',
            name='tier',
            field=models.CharField(
                choices=[
                    ('BASIC', 'Basic'),
                    ('GOLD', 'Gold'),
                    ('DIAMOND', 'Diamond'),
                    ('PLATINUM', 'Platinum'),
                ],
                help_text='Package tier level',
                max_length=20
            ),
        ),
    ]
