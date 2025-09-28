from django.core.management.base import BaseCommand
from companies.models import CompanySubsidiary
from products.models import Product


class Command(BaseCommand):
    help = 'Update product counts for all subsidiaries and check for data issues'

    def handle(self, *args, **options):
        self.stdout.write('Starting subsidiary product count update...')
        
        # Update all subsidiary product counts
        subsidiaries = CompanySubsidiary.objects.all()
        updated_count = 0
        
        for subsidiary in subsidiaries:
            old_count = subsidiary.product_count
            subsidiary.update_product_count()
            subsidiary.refresh_from_db()
            new_count = subsidiary.product_count
            
            if old_count != new_count:
                self.stdout.write(
                    f'Updated {subsidiary.name}: {old_count} → {new_count} products'
                )
                updated_count += 1
            else:
                self.stdout.write(f'{subsidiary.name}: {new_count} products (no change)')
        
        self.stdout.write(
            self.style.SUCCESS(f'Updated {updated_count} subsidiaries')
        )
        
        # Check for products with missing categories
        self.stdout.write('\nChecking for data issues...')
        
        products_without_category = Product.objects.filter(category__isnull=True)
        if products_without_category.exists():
            self.stdout.write(
                self.style.WARNING(
                    f'Found {products_without_category.count()} products without categories:'
                )
            )
            for product in products_without_category[:10]:  # Show first 10
                self.stdout.write(f'  - Product ID {product.id}: "{product.title}"')
        else:
            self.stdout.write(self.style.SUCCESS('All products have categories'))
        
        # Check subsidiary products
        subsidiary_products = Product.objects.filter(subsidiary__isnull=False)
        self.stdout.write(f'\nFound {subsidiary_products.count()} products assigned to subsidiaries')
        
        for subsidiary in subsidiaries:
            product_count = Product.objects.filter(subsidiary=subsidiary).count()
            if product_count > 0:
                self.stdout.write(f'  - {subsidiary.name}: {product_count} products')
        
        self.stdout.write(self.style.SUCCESS('Analysis complete!'))
