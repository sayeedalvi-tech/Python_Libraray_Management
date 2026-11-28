# Deployment & Production Guide

This guide details deploying the Library Management System to production environments.

---

## 1. Production Architecture

- **Backend**: Flask REST API served by **Gunicorn** behind **Nginx** reverse proxy.
- **Web Frontend**: **Streamlit** served as a web application.
- **Desktop Frontend**: Distributed to librarian desktop workstations.
- **Database**: Managed **MySQL 8.4+ / 9.1** cluster with regular backups.

---

## 2. Environment Variables (.env)

Ensure the following variables are securely set in production:
```ini
FLASK_ENV=production
SECRET_KEY=<generate-strong-random-key>
JWT_SECRET_KEY=<generate-strong-random-key>
JWT_ACCESS_TOKEN_EXPIRES_MINUTES=60
JWT_REFRESH_TOKEN_EXPIRES_DAYS=30

DB_HOST=<managed-mysql-host>
DB_PORT=3306
DB_NAME=library_analytics_db
DB_USER=<db-user>
DB_PASSWORD=<secure-db-password>

FINE_PER_DAY=1.00
DEFAULT_LOAN_DAYS=14
```

---

## 3. Web Hosting Configurations

### A. Gunicorn Production WSGI (Backend)
Run the backend with multiple worker processes:
```bash
gunicorn --chdir backend run:app --workers 4 --bind 0.0.0.0:5000 --timeout 60
```

### B. Streamlit Web Portal
Run Streamlit configured for web traffic:
```bash
streamlit run frontend_streamlit/app.py --server.port 8501 --server.address 0.0.0.0 --server.headless true
```

### C. Procfile (PaaS Deployment — Heroku / Render / Railway)
The project includes a `Procfile` configured for containerized or PaaS deployment:
```
web: gunicorn --chdir backend run:app --bind 0.0.0.0:$PORT
streamlit: streamlit run frontend_streamlit/app.py --server.port $PORT --server.address 0.0.0.0
```

---

## 4. Running Tkinter on Client Workstations

Librarians install and run the desktop client locally pointing to the deployed Flask API URL:
```powershell
# Set API URL pointing to the deployed server
$env:LIBRARY_API_URL="https://api.library.yourdomain.com/api/v1"

# Launch Tkinter client
python -m frontend_tkinter.app
```
Alternatively, package into a standalone Windows executable using PyInstaller:
```powershell
pyinstaller --noconsole --name "LibraryProDesktop" frontend_tkinter/app.py
```
