# Atlas Backend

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

3. Install dependencies based on your database choice:
   
   **For SQLite (default):**
   ```
   pip install -r requirements.txt
   ```
   
   **For MySQL:**
   ```
   pip install -r requirements-mysql.txt
   ```
   
   **For PostgreSQL:**
   ```
   pip install -r requirements-postgresql.txt
   ```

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

For MySQL, you'll need to install the MySQL client:
```
pip install mysqlclient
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

For PostgreSQL, you'll need to install the PostgreSQL client:
```
pip install psycopg2-binary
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

3. Start the development server:
   ```
   python atlasbackend/manage.py runserver
   ```

4. Access the API at `http://localhost:8000/`

## Additional Configuration

### CORS Settings

CORS settings are configured in the `.env` file. By default, CORS is enabled for localhost development. 
For production, update the `CORS_ALLOWED_ORIGINS` list in `settings.py` with your frontend domain(s).

### Email Configuration

Email settings are also managed through the `.env` file. Update the email settings with your SMTP server details.

## Project Structure

- `accounts/`: User authentication and profile management
- `atlasbackend/`: Main project settings and configuration 