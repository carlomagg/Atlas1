#!/bin/sh

set -e

echo "Collecting static files..."
python manage.py collectstatic --noinput

# Run migrations
if [ "$DJANGO_ENV" != "production" ]; then
  echo "Running makemigrations (non-production)..."
  python manage.py makemigrations --noinput
  python manage.py migrate --noinput
else
  echo "Skipping makemigrations in production."
  python manage.py migrate
fi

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
