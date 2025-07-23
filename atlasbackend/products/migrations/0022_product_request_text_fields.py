from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0013_productadditionalfile'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='productrequest',
            name='country',
        ),
        migrations.RemoveField(
            model_name='productrequest',
            name='state',
        ),
        migrations.RemoveField(
            model_name='productrequest',
            name='local_government',
        ),
        migrations.AddField(
            model_name='productrequest',
            name='country_text',
            field=models.CharField(max_length=100, null=True, blank=True),
        ),
        migrations.AddField(
            model_name='productrequest',
            name='state_text',
            field=models.CharField(max_length=100, null=True, blank=True),
        ),
        migrations.AddField(
            model_name='productrequest',
            name='local_government_text',
            field=models.CharField(max_length=100, null=True, blank=True),
        ),
    ] 