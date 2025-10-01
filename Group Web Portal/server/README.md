# Department Dashboard Portal Server

This is the server component of the Department Dashboard Portal, which hosts department-specific dashboards created with the Metrology Plot Sharing Tool.

## Features

- User authentication and authorization
- Department-specific dashboards
- Secure content storage and serving
- API for dashboard publishing from the Metrology Plot Sharing Tool
- Responsive web interface

## Setup

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

### Installation

1. Clone the repository:
   ```
   git clone <repository-url>
   cd group-web-portal/server
   ```

2. Create a virtual environment:
   ```
   python -m venv venv
   ```

3. Activate the virtual environment:
   - Windows:
     ```
     venv\Scripts\activate
     ```
   - macOS/Linux:
     ```
     source venv/bin/activate
     ```

4. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

5. Set environment variables (optional):
   - `SECRET_KEY`: Secret key for session management and token generation
   - `DATABASE_URI`: Database connection URI (default: SQLite)
   - `CONTENT_DIR`: Directory to store dashboard content

### Running the Server

For development:
```
python app.py
```

For production, use a WSGI server like Gunicorn:
```
gunicorn app:app
```

## API Endpoints

### Authentication

- `POST /api/auth`: Authenticate a user and get a token
  - Accepts Basic Authentication
  - Returns a JWT token for subsequent requests

### Dashboard Publishing

- `POST /api/publish`: Publish a dashboard for a department
  - Requires JWT token authentication
  - Accepts JSON payload with dashboard content

## User Management

The server automatically creates an admin user on first run:
- Username: `admin`
- Password: `admin` (change this in production!)

Use the admin user to create departments and additional users.

## Security Considerations

For production deployment:
1. Change the default admin password
2. Set a strong SECRET_KEY
3. Use HTTPS
4. Configure proper database credentials
5. Set up proper file permissions for content storage

## Integration with Metrology Plot Sharing Tool

The Metrology Plot Sharing Tool has been enhanced to publish dashboards directly to this server. Supervisors can:
1. Create dashboards using the tool
2. Click "Publish to Server"
3. Enter their credentials
4. The dashboard will be published to their department's portal 