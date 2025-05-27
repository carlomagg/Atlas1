from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='customer_feedback',
            field=models.TextField(blank=True, null=True, verbose_name='Customer Feedback'),
        ),
    ] 