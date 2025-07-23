# Dockerfile

FROM python:3.9

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Set work directory
WORKDIR /app

# Install dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy project
COPY . /app/

# Install nginx
RUN apt-get update && apt-get install -y nginx

# Copy nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Collect static files
RUN python manage.py collectstatic --noinput

# Start Nginx and Gunicorn
CMD service nginx start && gunicorn atlasbackend.wsgi:application --bind 0.0.0.0:8000
