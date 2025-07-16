from django.db import migrations, models

def forwards_func(apps, schema_editor):
    # Get the model
    BusinessVerification = apps.get_model('accounts', 'BusinessVerification')
    db_alias = schema_editor.connection.alias
    
    # Use raw SQL to check if the column exists
    with schema_editor.connection.cursor() as cursor:
        table_name = BusinessVerification._meta.db_table
        cursor.execute("""
            SELECT COUNT(*)
            FROM information_schema.columns
            WHERE table_name = %s
            AND column_name = 'ownership_status';
        """, [table_name])
        column_exists = cursor.fetchone()[0] > 0
        
        if column_exists:
            # If the column exists, drop it
            cursor.execute(f"""
                ALTER TABLE {table_name}
                DROP COLUMN IF EXISTS ownership_status;
            """)

class Migration(migrations.Migration):
    dependencies = [
        ('accounts', '0020_remove_businessverification_ownership_status'),
    ]

    operations = [
        migrations.RunPython(
            forwards_func,
            reverse_code=migrations.RunPython.noop
        ),
    ] 