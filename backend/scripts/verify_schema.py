"""Phase 2 verification: inspect all tables, columns, FKs and indexes in MySQL."""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.extensions import db
from sqlalchemy import inspect as sa_inspect

app = create_app('development')
with app.app_context():
    inspector = sa_inspect(db.engine)
    tables = sorted(t for t in inspector.get_table_names() if t != 'alembic_version')
    print(f"Total domain tables: {len(tables)}\n")

    expected = {
        'audit_logs', 'book_copies', 'books', 'branches', 'categories',
        'employees', 'fine_payments', 'fines', 'import_batches', 'loans', 'members'
    }
    missing = expected - set(tables)
    if missing:
        print(f"[MISSING] {missing}")
    else:
        print("[OK] All 11 expected tables present\n")

    for tbl in tables:
        cols = inspector.get_columns(tbl)
        fks  = inspector.get_foreign_keys(tbl)
        idxs = inspector.get_indexes(tbl)
        pk   = inspector.get_pk_constraint(tbl)

        print(f"{'='*60}")
        print(f"  TABLE: {tbl}")
        print(f"{'='*60}")
        print(f"  PK: {pk['constrained_columns']}")
        print(f"  Columns ({len(cols)}):")
        for c in cols:
            nn = '' if c['nullable'] else ' NOT NULL'
            dfl = f" [default={c['default']}]" if c.get('default') else ''
            print(f"    {c['name']:<30} {str(c['type']):<30}{nn}{dfl}")
        if fks:
            print(f"  Foreign Keys:")
            for fk in fks:
                print(f"    {fk['constrained_columns']} -> "
                      f"{fk['referred_table']}.{fk['referred_columns']}")
        if idxs:
            print(f"  Indexes:")
            for idx in idxs:
                uniq = ' UNIQUE' if idx['unique'] else ''
                print(f"    {idx['name']}{uniq}: {idx['column_names']}")
        print()
