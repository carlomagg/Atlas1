#!/bin/sh

set -e

echo "⚠️  DATABASE CONFIGURATION BEING USED:"
python manage.py shell -c "from django.conf import settings; print(settings.DATABASES['default'])"

echo "Collecting static files..."
python manage.py collectstatic --noinput

# Run migrations

echo "Making migrations..."
# python manage.py makemigrations --noinput


echo "Applying existing migrations..."
python manage.py migrate --noinput

echo "Setting up admin permissions..."
python manage.py setup_admin_permissions

echo "Ensuring superuser exists..."
python manage.py shell <<EOF
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'adminpassword')
EOF


echo "Loading countries..."
python manage.py load_countries || echo "load_countries failed or already loaded"

echo "Loading Nigeria data..."
python manage.py load_nigeria_data || echo "load_nigeria_data failed or already loaded"

echo "Starting gunicorn..."
exec gunicorn atlasbackend.wsgi:application --bind 0.0.0.0:8000
