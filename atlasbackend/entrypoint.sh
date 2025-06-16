#!/bin/sh

echo "Collecting static files..."
python manage.py collectstatic --noinput

if [ "$DJANGO_ENV" != "production" ]; then
  echo "Running makemigrations (non-production)..."
  python manage.py makemigrations --noinput

  echo "Running migrations (non-production)..."
  python manage.py migrate --noinput
else
  echo "Skipping makemigrations in production."
  echo "Running safe migrate..."
  python manage.py migrate
fi

echo "Ensuring superuser exists..."
python manage.py shell <<EOF
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'adminpassword')
EOF

echo "Starting gunicorn..."
exec gunicorn atlasbackend.wsgi:application --bind 0.0.0.0:8000
