# Installation & Setup Guide

This guide walks you through setting up the Library Circulation & Analytics Tracker from scratch on Windows, Linux, or macOS.

---

## 1. Environment Requirements

- **Python**: 3.11 or higher
- **Database Engine**: MySQL 8.4 or MySQL 9.1
- **Operating System**: Windows 10/11, Ubuntu 22.04+, or macOS Sonoma+

---

## 2. Virtual Environment Setup

From the root project directory:
```bash
python -m venv venv

# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# Linux / macOS
source venv/bin/activate
```

Install all dependencies:
```bash
pip install -r requirements.txt
```

---

## 3. Database Configuration

1. Make sure your MySQL service is running on port 3306:
```bash
# Windows
net start MySQL91

# Linux
sudo systemctl start mysql
```

2. Copy the example environment file:
```bash
cp backend/.env.example backend/.env
```

3. Update `backend/.env` with your database credentials and secret keys:
```ini
FLASK_APP=run.py
FLASK_ENV=development
SECRET_KEY=change-this-to-a-secure-random-string

DB_HOST=localhost
DB_PORT=3306
DB_NAME=library_analytics_db
DB_USER=root
DB_PASSWORD=your_actual_mysql_password

JWT_SECRET_KEY=change-this-to-a-secure-jwt-key
JWT_ACCESS_TOKEN_EXPIRES_MINUTES=60
JWT_REFRESH_TOKEN_EXPIRES_DAYS=30

DEFAULT_LOAN_DAYS=14
FINE_PER_DAY=1.00

DEFAULT_PAGE_SIZE=20
MAX_PAGE_SIZE=100
```

4. Create the MySQL database:
```bash
python backend/scripts/create_db.py
```

5. Apply all database migrations:
```bash
cd backend
flask db upgrade
cd ..
```

---

## 4. Initial Administrator Bootstrap

Create the initial admin account using the interactive bootstrap utility:
```bash
python backend/scripts/bootstrap_admin.py
```
Follow the interactive prompts to define the admin username, password, email, and branch assignment.

---

## 5. Dataset ETL & Import

Import the 2,173 source records from `data/raw/merged_library.zip` across all 9 tables in foreign-key dependency order:
```bash
python backend/scripts/import_dataset.py
```
This populates:
- 5 branches
- 11 employees
- 24 book categories
- 500 books (and generates individual book copy records)
- 1,000 members
- 195 circulation loans
- 90 fines
- 48 payments
- 300 audit logs

---

## 6. How to Launch Applications

### Step 1: Start Backend API (Required)
```bash
python -m flask --app backend/run run --port 5000
```

### Step 2: Launch Streamlit Web App
In a separate terminal:
```bash
streamlit run frontend_streamlit/app.py
```
Access at `http://localhost:8501`.

### Step 3: Launch Tkinter Desktop App
In a separate terminal:
```bash
python -m frontend_tkinter.app
```
Login with the admin credentials created during bootstrap.
