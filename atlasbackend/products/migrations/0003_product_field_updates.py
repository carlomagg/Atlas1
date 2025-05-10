from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0002_product_customer_feedback'),
    ]

    operations = [
        # Update verbose names for existing fields
        migrations.AlterField(
            model_name='product',
            name='description',
            field=models.TextField(blank=True, null=True, verbose_name='Product Description'),
        ),
        migrations.AlterField(
            model_name='product',
            name='specification',
            field=models.TextField(blank=True, null=True, verbose_name='Product Specification'),
        ),
        migrations.AlterField(
            model_name='product',
            name='production_capacity',
            field=models.TextField(blank=True, null=True, verbose_name='Production Capacity'),
        ),
        migrations.AlterField(
            model_name='product',
            name='packaging_delivery',
            field=models.TextField(blank=True, null=True, verbose_name='Packaging & Delivery'),
        ),
        migrations.AlterField(
            model_name='product',
            name='benefits',
            field=models.TextField(blank=True, null=True, verbose_name='Benefits of Product'),
        ),
        migrations.AlterField(
            model_name='product',
            name='others',
            field=models.TextField(blank=True, null=True, verbose_name='Others'),
        ),
        migrations.AlterField(
            model_name='product',
            name='questions_answers',
            field=models.TextField(blank=True, null=True, verbose_name='Questions and Answers'),
        ),
    ] 