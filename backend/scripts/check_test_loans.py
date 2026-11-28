"""Check what loans are in the test database."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from app import create_app
from app.extensions import db
from sqlalchemy import text

app = create_app('testing')
with app.app_context():
    with db.engine.connect() as conn:
        rows = conn.execute(text(
            'SELECT loan_id, book_id, member_id, status FROM loans'
        )).fetchall()
        print('Loans in test DB:')
        for r in rows:
            print(f'  loan_id={r[0]} book_id={r[1]} member_id={r[2]} status={r[3]}')
        print(f'Total: {len(rows)}')
