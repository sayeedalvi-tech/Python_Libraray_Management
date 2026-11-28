"""Inspect current test DB state for debugging."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from app import create_app
from app.extensions import db
from sqlalchemy import text

app = create_app('testing')
with app.app_context():
    with db.engine.connect() as conn:
        print("=== MEMBERS ===")
        for r in conn.execute(text("SELECT member_id, first_name, email, status FROM members")).fetchall():
            print(f"  {r}")
        print("=== LOANS ===")
        for r in conn.execute(text("SELECT loan_id, book_id, member_id, status FROM loans")).fetchall():
            print(f"  {r}")
        print("=== BOOKS ===")
        for r in conn.execute(text("SELECT book_id, isbn, title FROM books")).fetchall():
            print(f"  {r}")
