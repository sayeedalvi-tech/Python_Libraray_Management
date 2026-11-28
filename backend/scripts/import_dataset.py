"""
Phase 5: CLI Script to run the full dataset ETL and MySQL import pipeline.

Usage:
    python backend/scripts/import_dataset.py [--env development|testing] [--zip path/to/zip]
"""
import sys
import os
import argparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.extensions import db
from app.services import etl_service
from sqlalchemy import text


def main():
    parser = argparse.ArgumentParser(description="Import dataset CSVs into MySQL database.")
    parser.add_argument('--env', default='development', choices=['development', 'testing', 'production'],
                        help="Flask configuration environment (default: development)")
    parser.add_argument('--zip', default='data/raw/merged_library.zip',
                        help="Path to merged library zip file")
    parser.add_argument('--fallback-dir', default='data',
                        help="Fallback directory containing CSVs")
    args = parser.parse_args()

    app = create_app(args.env)
    print(f"Connecting to database: {app.config['SQLALCHEMY_DATABASE_URI'].split('@')[-1]}")

    with app.app_context():
        print("\nStarting ETL pipeline...")
        summary = etl_service.run_pipeline(
            zip_path=args.zip,
            fallback_dir=args.fallback_dir,
            triggered_by='cli_import'
        )

        print("\n" + "=" * 60)
        print("IMPORT SUMMARY")
        print("=" * 60)
        for tbl, res in summary['tables'].items():
            print(f"  {tbl:<18}: total={res['total']:>5}, inserted={res['inserted']:>5}, skipped={res['skipped']:>5}")

        print("\n" + "=" * 60)
        print("DATABASE ROW COUNTS & VERIFICATION")
        print("=" * 60)
        total_source_imported = 0
        expected = {
            'categories': 24,
            'branches': 5,
            'employees': 11,
            'books': 500,
            'members': 1000,
            'loans': 195,
            'fines': 90,
            'fine_payments': 48,
            'audit_logs': 300,
        }

        for tbl, exp_cnt in expected.items():
            cnt = db.session.execute(text(f"SELECT COUNT(*) FROM `{tbl}`")).scalar()
            total_source_imported += cnt
            status = "✅ OK" if cnt >= exp_cnt else f"❌ MISMATCH (expected {exp_cnt})"
            print(f"  {tbl:<18}: {cnt:>5} rows  {status}")

        copies_cnt = db.session.execute(text("SELECT COUNT(*) FROM `book_copies`")).scalar()
        print(f"  {'book_copies':<18}: {copies_cnt:>5} rows  (generated from books)")

        print("-" * 60)
        print(f"  TOTAL DOMAIN ROWS : {total_source_imported} (expected baseline: 2173)")
        print("=" * 60)

        # Check foreign keys
        print("\nVerifying Foreign Key Referential Integrity...")
        orphan_checks = [
            ("books.category_id -> categories.category_id",
             "SELECT COUNT(*) FROM books b LEFT JOIN categories c ON b.category_id = c.category_id WHERE c.category_id IS NULL"),
            ("branches.manager_id -> employees.emp_id",
             "SELECT COUNT(*) FROM branches b LEFT JOIN employees e ON b.manager_id = e.emp_id WHERE b.manager_id IS NOT NULL AND e.emp_id IS NULL"),
            ("employees.branch_id -> branches.branch_id",
             "SELECT COUNT(*) FROM employees e LEFT JOIN branches b ON e.branch_id = b.branch_id WHERE b.branch_id IS NULL"),
            ("loans.book_id -> books.book_id",
             "SELECT COUNT(*) FROM loans l LEFT JOIN books b ON l.book_id = b.book_id WHERE b.book_id IS NULL"),
            ("loans.member_id -> members.member_id",
             "SELECT COUNT(*) FROM loans l LEFT JOIN members m ON l.member_id = m.member_id WHERE m.member_id IS NULL"),
            ("fines.loan_id -> loans.loan_id",
             "SELECT COUNT(*) FROM fines f LEFT JOIN loans l ON f.loan_id = l.loan_id WHERE l.loan_id IS NULL"),
            ("fine_payments.fine_id -> fines.fine_id",
             "SELECT COUNT(*) FROM fine_payments fp LEFT JOIN fines f ON fp.fine_id = f.fine_id WHERE f.fine_id IS NULL"),
            ("book_copies.book_id -> books.book_id",
             "SELECT COUNT(*) FROM book_copies bc LEFT JOIN books b ON bc.book_id = b.book_id WHERE b.book_id IS NULL"),
        ]

        all_clean = True
        for desc, query in orphan_checks:
            orphans = db.session.execute(text(query)).scalar()
            if orphans == 0:
                print(f"  ✅ [Clean] {desc}: 0 orphans")
            else:
                print(f"  ❌ [Orphan detected] {desc}: {orphans} orphans")
                all_clean = False

        if all_clean:
            print("\n🎉 ALL FOREIGN KEY RELATIONSHIPS ARE 100% CLEAN AND VERIFIED!")
        else:
            print("\n⚠️ Foreign key inconsistencies detected.")
            sys.exit(1)


if __name__ == '__main__':
    main()
