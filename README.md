# Atlas Backend 1

A Django REST API backend for the Atlas project.

## Setup Instructions

### 1. Environment Setup

1. Clone the repository:
   ```
   git clone <repository-url>
   cd Atlas-Backend
   ```

2. Create a virtual environment and activate it:
   ```
   python -m venv venv
   # On Windows
   venv\Scripts\activate
   # On macOS/Linux
   source venv/bin/activate
   ```

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
   
   This will install all necessary packages, including database connectors for MySQL and PostgreSQL.

4. Copy the `.env.example` file (if provided) or create a new `.env` file in the root directory with your environment variables.

### 2. Database Configuration

The project supports multiple database backends: SQLite (default), MySQL, and PostgreSQL. To switch between databases, edit the `.env` file.

#### Using SQLite (Default)
```
DB_ENGINE=django.db.backends.sqlite3
DB_NAME=db.sqlite3
DB_USER=
DB_PASSWORD=
DB_HOST=
DB_PORT=
```

#### Using MySQL
```
DB_ENGINE=django.db.backends.mysql
DB_NAME=atlas_db
DB_USER=your_mysql_user
DB_PASSWORD=your_mysql_password
DB_HOST=localhost
DB_PORT=3306
```

#### Using PostgreSQL
```
DB_ENGINE=django.db.backends.postgresql
DB_NAME=atlas_db
DB_USER=your_postgres_user
DB_PASSWORD=your_postgres_password
DB_HOST=localhost
DB_PORT=5432
```

### 3. Cloudinary Configuration

The project is configured to use Cloudinary for media file storage. To set up Cloudinary:

1. Create a Cloudinary account at [https://cloudinary.com/](https://cloudinary.com/)
2. Get your Cloudinary credentials from your dashboard
3. Update the `.env` file with your Cloudinary credentials:

```
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret
CLOUDINARY_URL=cloudinary://<api_key>:<api_secret>@<cloud_name>
```

The application will automatically use Cloudinary for media storage when these credentials are provided.

### 4. Running the Application

1. Run migrations:
   ```
   python atlasbackend/manage.py migrate
   ```

2. Create a superuser (admin):
   ```
   python atlasbackend/manage.py createsuperuser
   ```

3. Set up initial admin permissions and roles:
   ```
   python atlasbackend/manage.py setup_admin_permissions
   ```

4. Start the development server:
   ```
   python atlasbackend/manage.py runserver
   ```

5. Access the API at `http://localhost:8000/`

## Additional Configuration

### CORS Settings

CORS settings are configured in the `.env` file. By default, CORS is enabled for localhost development. 
For production, update the `CORS_ALLOWED_ORIGINS` list in `settings.py` with your frontend domain(s).

### Email Configuration

Email settings are also managed through the `.env` file. Update the email settings with your SMTP server details.

## Project Structure

- `accounts/`: User authentication and profile management
- `admin_portal/`: Admin user management, permissions, and roles
- `products/`: Product management and unified media handling system
- `atlasbackend/`: Main project settings and configuration

### Media Upload System

The application uses a unified media upload system through the `ProductMedia` model, which handles both images and videos for products. This approach replaces the older separate models for different media types.

When uploading media for products, use the following endpoints:
- `/api/products/{product_id}/media/` - For uploading media (images or videos) to a specific product
- `/api/media/` - For global media operations

The older endpoints for separate image and video uploads are deprecated and will be removed in a future release.

## API Documentation

- General API endpoints: See `atlasbackend/API_DOCUMENTATION.txt`
- Admin portal API endpoints: See `atlasbackend/ADMIN_API_DOCUMENTATION.txt` 