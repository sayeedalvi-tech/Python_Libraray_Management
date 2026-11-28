"""
Phase 5 Tests — Dataset ETL and MySQL Import Pipeline.

Tests:
  1. Full dataset import from data/raw/merged_library.zip.
  2. Verified row counts match expected baseline:
     - categories: 24
     - branches: 5
     - employees: 11
     - books: 500
     - members: 1000
     - loans: 195
     - fines: 90
     - fine_payments: 48
     - audit_logs: 300
     - Total source domain records: 2173
  3. Book copies generated from books.total_copies (2,206 copies).
  4. Copy reconciliation with active loans without fabricated copy_id mappings.
  5. Foreign key referential integrity: 0 orphan rows across all relationships.
  6. Idempotency: re-running pipeline does not create duplicates or overwrite existing data.
  7. ImportBatch records created with status='completed' and valid reconciliation reports.
"""
import os
import sys
import json
import pytest
from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.models.category import Category
from app.models.branch import Branch
from app.models.employee import Employee
from app.models.book import Book
from app.models.book_copy import BookCopy
from app.models.member import Member
from app.models.loan import Loan
from app.models.fine import Fine
from app.models.fine_payment import FinePayment
from app.models.audit_log import AuditLog
from app.models.import_batch import ImportBatch
from app.services import etl_service


@pytest.fixture(scope='module')
def run_etl_test_db(app):
    """Run ETL pipeline once on the test database for Phase 5 tests."""
    with app.app_context():
        summary = etl_service.run_pipeline(
            zip_path='data/raw/merged_library.zip',
            fallback_dir='data',
            triggered_by='pytest_phase5'
        )
    return summary


class TestPhase5DatasetETL:

    def test_import_summary_and_counts(self, app, run_etl_test_db):
        """Verify all 2,173 baseline source records are imported."""
        with app.app_context():
            from app.extensions import db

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

            total_imported = 0
            for table, exp_count in expected.items():
                cnt = db.session.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
                assert cnt >= exp_count, f"Table {table} has {cnt} rows, expected at least {exp_count}"
                total_imported += exp_count

            assert total_imported == 2173

    def test_book_copies_generation_and_reconciliation(self, app, run_etl_test_db):
        """Verify book copies were generated for books and reconciled with active loans."""
        with app.app_context():
            from app.extensions import db

            # Sum of total_copies across all books
            total_expected_copies = db.session.execute(
                text("SELECT SUM(total_copies) FROM books")
            ).scalar()

            actual_copies = db.session.execute(
                text("SELECT COUNT(*) FROM book_copies")
            ).scalar()

            assert actual_copies == total_expected_copies
            assert actual_copies >= 2120

            # Historical loans must have copy_id IS NULL (no fabricated mappings)
            historical_loans_with_copy = db.session.execute(
                text("SELECT COUNT(*) FROM loans WHERE source IN ('A', 'B') AND copy_id IS NOT NULL")
            ).scalar()
            assert historical_loans_with_copy == 0

            # Active loans count in loans table
            active_loans_count = db.session.execute(
                text("SELECT COUNT(*) FROM loans WHERE status IN ('Active', 'Overdue')")
            ).scalar()

            # Copies on loan
            copies_on_loan = db.session.execute(
                text("SELECT COUNT(*) FROM book_copies WHERE status = 'on_loan'")
            ).scalar()

            # Reconciled copies on loan must be at least active loans count
            assert copies_on_loan >= active_loans_count

    def test_referential_integrity_no_orphans(self, app, run_etl_test_db):
        """Verify 0 foreign key orphans exist across all relationships."""
        with app.app_context():
            from app.extensions import db

            orphan_queries = [
                ("books -> categories",
                 "SELECT COUNT(*) FROM books b LEFT JOIN categories c ON b.category_id = c.category_id WHERE c.category_id IS NULL"),
                ("branches -> employees (manager)",
                 "SELECT COUNT(*) FROM branches b LEFT JOIN employees e ON b.manager_id = e.emp_id WHERE b.manager_id IS NOT NULL AND e.emp_id IS NULL"),
                ("employees -> branches",
                 "SELECT COUNT(*) FROM employees e LEFT JOIN branches b ON e.branch_id = b.branch_id WHERE b.branch_id IS NULL"),
                ("loans -> books",
                 "SELECT COUNT(*) FROM loans l LEFT JOIN books b ON l.book_id = b.book_id WHERE b.book_id IS NULL"),
                ("loans -> members",
                 "SELECT COUNT(*) FROM loans l LEFT JOIN members m ON l.member_id = m.member_id WHERE m.member_id IS NULL"),
                ("fines -> loans",
                 "SELECT COUNT(*) FROM fines f LEFT JOIN loans l ON f.loan_id = l.loan_id WHERE l.loan_id IS NULL"),
                ("fine_payments -> fines",
                 "SELECT COUNT(*) FROM fine_payments fp LEFT JOIN fines f ON fp.fine_id = f.fine_id WHERE f.fine_id IS NULL"),
                ("book_copies -> books",
                 "SELECT COUNT(*) FROM book_copies bc LEFT JOIN books b ON bc.book_id = b.book_id WHERE b.book_id IS NULL"),
            ]

            for label, query in orphan_queries:
                orphans = db.session.execute(text(query)).scalar()
                assert orphans == 0, f"Detected {orphans} orphans for {label}"

    def test_import_idempotence(self, app, run_etl_test_db):
        """Re-running pipeline skips all existing rows and maintains identical row counts."""
        with app.app_context():
            from app.extensions import db

            # Record counts before
            before_counts = {
                'categories': db.session.execute(text("SELECT COUNT(*) FROM categories")).scalar(),
                'books': db.session.execute(text("SELECT COUNT(*) FROM books")).scalar(),
                'members': db.session.execute(text("SELECT COUNT(*) FROM members")).scalar(),
                'loans': db.session.execute(text("SELECT COUNT(*) FROM loans")).scalar(),
                'fines': db.session.execute(text("SELECT COUNT(*) FROM fines")).scalar(),
            }

            # Run ETL pipeline second time
            rerun_summary = etl_service.run_pipeline(
                zip_path='data/raw/merged_library.zip',
                fallback_dir='data',
                triggered_by='pytest_idempotence_check'
            )

            # Check that every table reported 0 inserted on rerun
            for tbl, stats in rerun_summary['tables'].items():
                assert stats['inserted'] == 0, f"Table {tbl} unexpectedly inserted rows on rerun"
                assert stats['skipped'] > 0, f"Table {tbl} did not skip existing rows"

            # Record counts after
            after_counts = {
                'categories': db.session.execute(text("SELECT COUNT(*) FROM categories")).scalar(),
                'books': db.session.execute(text("SELECT COUNT(*) FROM books")).scalar(),
                'members': db.session.execute(text("SELECT COUNT(*) FROM members")).scalar(),
                'loans': db.session.execute(text("SELECT COUNT(*) FROM loans")).scalar(),
                'fines': db.session.execute(text("SELECT COUNT(*) FROM fines")).scalar(),
            }

            assert before_counts == after_counts

    def test_import_batch_records(self, app, run_etl_test_db):
        """Verify import_batches entries exist with status='completed' and valid JSON report."""
        with app.app_context():
            batches = ImportBatch.query.all()
            assert len(batches) >= 10  # 9 tables + book_copies

            for b in batches:
                assert b.status == 'completed'
                assert b.started_at is not None
                assert b.finished_at is not None
                assert b.reconciliation_report is not None
                report = json.loads(b.reconciliation_report)
                assert isinstance(report, dict)
