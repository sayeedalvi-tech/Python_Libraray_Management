"""
Secure admin bootstrap script.

Creates the initial Administrator account in the employees table.
Run ONCE after the first migration, before importing data.

Usage:
    cd backend
    python scripts/bootstrap_admin.py

The script will:
  1. Prompt for the branch to assign (must exist — run after branch import, or
     pass --branch to override).
  2. Prompt for credentials interactively (never from command-line args).
  3. Set role='admin' on the new record.
  4. Refuse to create a duplicate username or email.
  5. Never print the password in any log or output.

Requirements: branches table must have at least one row, or use --branch B001
              with the value that will be imported.
"""
import sys
import os
import argparse
import getpass
import re
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import bcrypt
from app import create_app
from app.extensions import db
from app.models.employee import Employee
from app.models.branch import Branch


def _validate_email(email: str) -> bool:
    return bool(re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email))


def _next_emp_id(session) -> str:
    """Generate the next emp_id (e.g. E112) based on max existing id."""
    from sqlalchemy import func
    max_id = session.query(func.max(Employee.emp_id)).scalar()
    if max_id is None:
        return 'E101'
    num = int(max_id[1:]) + 1
    return f'E{num}'


def main():
    parser = argparse.ArgumentParser(description='Bootstrap initial admin account')
    parser.add_argument('--branch', default=None,
                        help='Branch ID to assign (default: first available)')
    args = parser.parse_args()

    app = create_app('development')

    with app.app_context():
        # ── Check branch ──────────────────────────────────────
        if args.branch:
            branch = Branch.query.get(args.branch)
            if not branch:
                print(f"[ERROR] Branch '{args.branch}' not found in the database.")
                print("        Run the branch import first, or use an existing branch_id.")
                sys.exit(1)
            branch_id = args.branch
        else:
            branch = Branch.query.first()
            if not branch:
                print("[ERROR] No branches found. Import branches.csv first, or pass --branch.")
                sys.exit(1)
            branch_id = branch.branch_id
            print(f"[INFO] Assigning to first available branch: {branch_id}")

        print("\n=== Library Admin Bootstrap ===")
        print("Creating the initial administrator account.")
        print("This script should be run only once.\n")

        # ── Gather credentials interactively ──────────────────
        emp_name = input("Full name: ").strip()
        if not emp_name:
            print("[ERROR] Name cannot be empty.")
            sys.exit(1)

        username = input("Username: ").strip().lower()
        if not username or ' ' in username:
            print("[ERROR] Username must be non-empty and contain no spaces.")
            sys.exit(1)
        if Employee.query.filter_by(username=username).first():
            print(f"[ERROR] Username '{username}' already exists.")
            sys.exit(1)

        email = input("Email: ").strip().lower()
        if not _validate_email(email):
            print("[ERROR] Invalid email address.")
            sys.exit(1)
        if Employee.query.filter_by(email=email).first():
            print(f"[ERROR] Email '{email}' already exists.")
            sys.exit(1)

        password = getpass.getpass("Password (input hidden): ")
        confirm  = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("[ERROR] Passwords do not match.")
            sys.exit(1)
        if len(password) < 10:
            print("[ERROR] Password must be at least 10 characters.")
            sys.exit(1)

        # ── Hash the password ─────────────────────────────────
        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt(rounds=12))
        password_hash = hashed.decode('utf-8')

        # ── Assign next emp_id ────────────────────────────────
        emp_id = _next_emp_id(db.session)

        # ── Create the employee record ────────────────────────
        admin = Employee(
            emp_id=emp_id,
            emp_name=emp_name,
            position='Administrator',
            role='admin',
            salary=None,
            branch_id=branch_id,
            username=username,
            email=email,
            password_hash=password_hash,
            status='Active',
            created_at=datetime.utcnow(),
        )
        db.session.add(admin)
        db.session.commit()

        print(f"\n[SUCCESS] Admin account created.")
        print(f"  emp_id  : {emp_id}")
        print(f"  username: {username}")
        print(f"  branch  : {branch_id}")
        print(f"  role    : admin")
        print("\nYou can now log in through the API.")


if __name__ == '__main__':
    main()
