"""
Phase 2 tests — schema, models, constraints and transaction support.

Uses a dedicated test database (library_analytics_test) created fresh.
Verifies:
  - All 11 tables exist with correct structure
  - Circular Branch <-> Employee FK works
  - Unique constraints enforce (ISBN, username, email, barcode, section_code)
  - DECIMAL monetary fields
  - Fine amount_paid dynamic aggregation
  - Member borrow eligibility logic
  - Transaction rollback works (atomicity check)
"""
import os
import sys
import pytest
from decimal import Decimal
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pymysql
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))


# ─────────────────────────────────────────────────────────────────
# Fixtures: create/drop the test database around the session
# ─────────────────────────────────────────────────────────────────
@pytest.fixture(scope='session', autouse=True)
def _test_db(app):
    """Create library_analytics_test DB before, drop after."""
    conn = pymysql.connect(
        host=os.environ.get('DB_HOST', 'localhost'),
        port=int(os.environ.get('DB_PORT', '3306')),
        user=os.environ.get('DB_USER', 'root'),
        password=os.environ.get('DB_PASSWORD', ''),
    )
    cur = conn.cursor()
    cur.execute("DROP DATABASE IF EXISTS library_analytics_test")
    cur.execute("CREATE DATABASE library_analytics_test "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.commit()

    from app.extensions import db as _db
    with app.app_context():
        _db.create_all()
        yield
        # Drop using raw SQL (avoids use_alter FK name bug in drop_all)
        try:
            from sqlalchemy import text
            with _db.engine.connect() as sa_conn:
                sa_conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
                for tbl in reversed(_db.metadata.sorted_tables):
                    sa_conn.execute(text(f"DROP TABLE IF EXISTS `{tbl.name}`"))
                sa_conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
                sa_conn.commit()
        except Exception:
            pass
        finally:
            try:
                _db.session.remove()
            except Exception:
                pass
            try:
                _db.engine.dispose()
            except Exception:
                pass

    try:
        cur.execute("DROP DATABASE IF EXISTS library_analytics_test")
        conn.commit()
    except Exception:
        pass
    try:
        conn.close()
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────────
# Table existence
# ─────────────────────────────────────────────────────────────────
class TestTablesExist:
    EXPECTED = [
        'categories', 'branches', 'employees', 'books', 'book_copies',
        'members', 'loans', 'fines', 'fine_payments', 'audit_logs',
        'import_batches',
    ]

    def test_all_11_tables_exist(self, app):
        from app.extensions import db
        from sqlalchemy import inspect
        with app.app_context():
            inspector = inspect(db.engine)
            names = set(inspector.get_table_names())
            for t in self.EXPECTED:
                assert t in names, f"Missing table: {t}"


# ─────────────────────────────────────────────────────────────────
# Circular Branch <-> Employee relationship
# ─────────────────────────────────────────────────────────────────
class TestCircularBranchEmployee:
    def test_circular_fk_insert_and_query(self, app):
        """Branch.manager_id -> Employee AND Employee.branch_id -> Branch."""
        from app.extensions import db
        from app.models.branch import Branch
        from app.models.employee import Employee
        with app.app_context():
            # Insert branch with NULL manager first (resolves circularity)
            b = Branch(branch_id='T001', branch_address='Test Addr 1',
                       contact_no='999')
            db.session.add(b)
            db.session.commit()

            # Insert employee assigned to branch
            e = Employee(
                emp_id='E901', emp_name='Circ Tester', position='Clerk',
                role='librarian', branch_id='T001', username='circ.tester',
                email='circ.tester@test.com', password_hash='x' * 60,
                status='Active',
            )
            db.session.add(e)
            db.session.commit()

            # Now backfill branch manager
            b.manager_id = 'E901'
            db.session.commit()

            # Query both directions
            branch = Branch.query.get('T001')
            assert branch.manager.emp_id == 'E901'
            assert branch.employees.count() == 1

            emp = Employee.query.get('E901')
            assert emp.branch.branch_id == 'T001'
            assert list(emp.managed_branches) != []

            db.session.rollback()

    def test_employee_role_enum(self, app):
        from app.models.employee import Employee
        with app.app_context():
            e = Employee.query.filter_by(username='circ.tester').first()
            assert e.role == 'librarian'
            assert e.is_admin is False

    def test_role_is_separate_from_position(self, app):
        """Manager-position employees must NOT auto-map to admin role."""
        from app.extensions import db
        from app.models.branch import Branch
        from app.models.employee import Employee
        with app.app_context():
            # A Manager-position employee with librarian role (per Q1 decision)
            e = Employee(
                emp_id='E902', emp_name='Manager Librarian', position='Manager',
                role='librarian', branch_id='T001', username='mgr.lib',
                email='mgr.lib@test.com', password_hash='x' * 60,
                status='Active',
            )
            db.session.add(e)
            db.session.commit()
            assert e.position == 'Manager'
            assert e.role == 'librarian'
            assert e.is_admin is False
            db.session.rollback()


# ─────────────────────────────────────────────────────────────────
# Unique constraints
# ─────────────────────────────────────────────────────────────────
class TestUniqueConstraints:
    def test_duplicate_isbn_rejected(self, app):
        from app.extensions import db
        from app.models.category import Category
        from app.models.book import Book
        from sqlalchemy.exc import IntegrityError
        with app.app_context():
            for bid in [9001, 9002]:
                b = db.session.get(Book, bid)
                if b: db.session.delete(b)
            c = db.session.get(Category, 900)
            if c: db.session.delete(c)
            db.session.commit()

            cat = Category(category_id=900, name='UniqueTest Cat',
                           section_code='UTC')
            b1 = Book(book_id=9001, isbn='978-TEST-0001', title='T1',
                      author='A1', category_id=900, total_copies=1,
                      available_copies=1, source='synthetic')
            b2 = Book(book_id=9002, isbn='978-TEST-0001', title='T2',
                      author='A2', category_id=900, total_copies=1,
                      available_copies=1, source='synthetic')
            db.session.add_all([cat, b1])
            db.session.commit()
            db.session.add(b2)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
            db.session.delete(b1)
            db.session.delete(cat)
            db.session.commit()

    def test_duplicate_username_rejected(self, app):
        from app.extensions import db
        from app.models.employee import Employee
        from sqlalchemy.exc import IntegrityError
        with app.app_context():
            for eid in ['E910', 'E911']:
                e = db.session.get(Employee, eid)
                if e: db.session.delete(e)
            db.session.commit()

            e1 = Employee(
                emp_id='E910', emp_name='U1', position='Clerk',
                branch_id='T001', username='dup.user', email='u1@t.com',
                password_hash='x' * 60, status='Active',
            )
            e2 = Employee(
                emp_id='E911', emp_name='U2', position='Clerk',
                branch_id='T001', username='dup.user', email='u2@t.com',
                password_hash='x' * 60, status='Active',
            )
            db.session.add(e1)
            db.session.commit()
            db.session.add(e2)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
            db.session.delete(e1)
            db.session.commit()

    def test_duplicate_barcode_rejected(self, app):
        from app.extensions import db
        from app.models.category import Category
        from app.models.book import Book
        from app.models.book_copy import BookCopy
        from sqlalchemy.exc import IntegrityError
        with app.app_context():
            for cid in [9001, 9002]:
                c = db.session.get(BookCopy, cid)
                if c: db.session.delete(c)
            b = db.session.get(Book, 9001)
            if not b:
                cat = db.session.get(Category, 900) or Category(category_id=900, name='UniqueTest Cat', section_code='UTC')
                b = Book(book_id=9001, isbn='978-TEST-0001', title='T1', author='A1', category_id=900, total_copies=1, available_copies=1, source='synthetic')
                db.session.add_all([cat, b])
            db.session.commit()

            c1 = BookCopy(copy_id=9001, book_id=9001, barcode='BC-TEST-0001')
            c2 = BookCopy(copy_id=9002, book_id=9001, barcode='BC-TEST-0001')
            db.session.add(c1)
            db.session.commit()
            db.session.add(c2)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
            db.session.delete(c1)
            db.session.commit()

    def test_duplicate_section_code_rejected(self, app):
        from app.extensions import db
        from app.models.category import Category
        from sqlalchemy.exc import IntegrityError
        with app.app_context():
            c1 = Category(name='SC Cat 1', section_code='SCX')
            c2 = Category(name='SC Cat 2', section_code='SCX')
            db.session.add(c1)
            db.session.commit()
            db.session.add(c2)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
            db.session.delete(c1)
            db.session.commit()


# ─────────────────────────────────────────────────────────────────
# Monetary precision
# ─────────────────────────────────────────────────────────────────
class TestMonetaryPrecision:
    def test_fine_amount_is_decimal(self, app):
        from app.extensions import db
        from app.models.category import Category
        from app.models.book import Book
        from app.models.member import Member
        from app.models.loan import Loan
        from app.models.fine import Fine
        with app.app_context():
            # Create all needed dependencies in this test
            db.session.add(Category(category_id=800, name='DecimalCat',
                                    section_code='DCT'))
            db.session.add(Book(book_id=8001, isbn='978-DEC-0001', title='DecBook',
                                author='A', category_id=800, total_copies=1,
                                available_copies=1, source='synthetic'))
            db.session.add(Member(member_id=8001, first_name='Dec',
                                  status='Active', source='synthetic'))
            db.session.add(Loan(loan_id=8001, book_id=8001, member_id=8001,
                                loan_date=date(2026, 1, 1),
                                due_date=date(2026, 1, 15),
                                status='Returned', source='synthetic'))
            f = Fine(fine_id=8001, loan_id=8001, member_id=8001,
                     fine_amount=Decimal('12.75'), issue_date=date(2026, 1, 1))
            db.session.add(f)
            db.session.commit()
            assert isinstance(f.fine_amount, Decimal)
            assert f.fine_amount == Decimal('12.75')
            db.session.rollback()


# ─────────────────────────────────────────────────────────────────
# Fine dynamic aggregation (Q3)
# ─────────────────────────────────────────────────────────────────
class TestFinePaymentAggregation:
    def _setup_all(self, db):
        """Create a fresh fine of 10.00 with two payments: 2.50 + 3.50.

        Idempotent: deletes any prior test rows with these IDs first.
        """
        from app.models.category import Category
        from app.models.book import Book
        from app.models.member import Member
        from app.models.loan import Loan
        from app.models.fine import Fine
        from app.models.fine_payment import FinePayment

        # Clean any leftovers from a previous test run (committed data)
        for model, ids in [
            (FinePayment, [8500, 8501]), (Fine, [8500]), (Loan, [8500]),
            (Member, [8500]), (Book, [8500]), (Category, [850]),
        ]:
            for i in ids:
                obj = db.session.get(model, i)
                if obj:
                    db.session.delete(obj)
        db.session.commit()

        db.session.add(Category(category_id=850, name='AggCat',
                                section_code='AGC'))
        db.session.add(Book(book_id=8500, isbn='978-AGG-8500', title='Agg',
                            author='A', category_id=850, total_copies=1,
                            available_copies=0, source='synthetic'))
        m = Member(member_id=8500, first_name='Agg', status='Active',
                   source='synthetic')
        db.session.add(m)
        ln = Loan(loan_id=8500, book_id=8500, member_id=8500,
                  loan_date=date(2026, 1, 1), due_date=date(2026, 1, 15),
                  status='Returned', source='synthetic')
        db.session.add(ln)
        fine = Fine(fine_id=8500, loan_id=8500, member_id=8500,
                    fine_amount=Decimal('10.00'), status='Pending',
                    issue_date=date(2026, 2, 1))
        db.session.add(fine)
        p1 = FinePayment(payment_id=8500, fine_id=8500,
                         payment_date=date(2026, 2, 5),
                         amount_paid=Decimal('2.50'), payment_method='Cash')
        p2 = FinePayment(payment_id=8501, fine_id=8500,
                         payment_date=date(2026, 2, 10),
                         amount_paid=Decimal('3.50'), payment_method='Cash')
        db.session.add_all([p1, p2])
        db.session.commit()
        return fine

    def test_amount_paid_and_outstanding(self, app):
        from app.extensions import db
        with app.app_context():
            fine = self._setup_all(db)
            assert fine.amount_paid == 6.00
            assert fine.outstanding_amount == 4.00
            assert fine.is_fully_paid is False
            fine.sync_status()
            assert fine.status == 'Partially Paid'
            db.session.rollback()

    def test_voided_payment_excluded(self, app):
        """Voided payments are excluded from fine.amount_paid dynamic sum."""
        from app.extensions import db
        from app.models.fine_payment import FinePayment
        with app.app_context():
            fine = self._setup_all(db)
            # Void one payment
            pay = db.session.get(FinePayment, 8500)
            pay.is_voided = True
            db.session.commit()
            # Voided payment (2.50) is excluded; active payment is 3.50
            assert fine.amount_paid == 3.50
            assert fine.outstanding_amount == 6.50
            db.session.rollback()


# ─────────────────────────────────────────────────────────────────
# Member eligibility
# ─────────────────────────────────────────────────────────────────
class TestMemberEligibility:
    def test_active_member_can_borrow(self, app):
        from app.extensions import db
        from app.models.member import Member
        with app.app_context():
            m = Member(member_id=9200, first_name='Active', last_name='M',
                       status='Active', source='synthetic',
                       expiration_date=date.today() + timedelta(days=30))
            db.session.add(m)
            db.session.commit()
            assert m.is_eligible_to_borrow is True
            db.session.rollback()

    def test_expired_member_blocked(self, app):
        from app.extensions import db
        from app.models.member import Member
        with app.app_context():
            m = Member(member_id=9201, first_name='Expired', last_name='M',
                       status='Expired', source='synthetic')
            db.session.add(m)
            db.session.commit()
            assert m.is_eligible_to_borrow is False
            db.session.rollback()

    def test_past_expiration_date_blocked(self, app):
        from app.extensions import db
        from app.models.member import Member
        with app.app_context():
            m = Member(member_id=9202, first_name='PastDate', last_name='M',
                       status='Active', source='synthetic',
                       expiration_date=date.today() - timedelta(days=1))
            db.session.add(m)
            db.session.commit()
            assert m.is_eligible_to_borrow is False
            db.session.rollback()

    def test_suspended_member_blocked(self, app):
        from app.extensions import db
        from app.models.member import Member
        with app.app_context():
            m = Member(member_id=9203, first_name='Suspend', last_name='M',
                       status='Suspended', source='synthetic')
            db.session.add(m)
            db.session.commit()
            assert m.is_eligible_to_borrow is False
            db.session.rollback()


# ─────────────────────────────────────────────────────────────────
# Copy availability & loan atomicity
# ─────────────────────────────────────────────────────────────────
class TestCopyAvailability:
    def test_unavailable_copy_flag(self, app):
        from app.extensions import db
        from app.models.category import Category
        from app.models.book import Book
        from app.models.book_copy import BookCopy
        with app.app_context():
            db.session.add(Category(category_id=870, name='AvlCat',
                                    section_code='AVC'))
            db.session.add(Book(book_id=8700, isbn='978-AVL-8700', title='AvlT',
                                author='A', category_id=870, total_copies=1,
                                available_copies=0, source='synthetic'))
            c = BookCopy(copy_id=8700, book_id=8700, barcode='BC-AVL-8700',
                         status='on_loan')
            db.session.add(c)
            db.session.commit()
            assert c.is_available_for_issue is False
            db.session.rollback()

    def test_recalculate_availability(self, app):
        from app.extensions import db
        from app.models.category import Category
        from app.models.book import Book
        from app.models.book_copy import BookCopy
        with app.app_context():
            db.session.add(Category(category_id=871, name='RecalcCat',
                                    section_code='RCC'))
            b = Book(book_id=8710, isbn='978-AVL-8710', title='Avl Test',
                     author='A', category_id=871, total_copies=3,
                     available_copies=3, source='synthetic')
            db.session.add(b)
            for i, st in enumerate(['available', 'available', 'on_loan']):
                db.session.add(BookCopy(copy_id=8710 + i, book_id=8710,
                                        barcode=f'BC-RA2-{i}', status=st))
            db.session.commit()
            b.recalculate_availability()
            assert b.total_copies == 3
            assert b.available_copies == 2
            db.session.rollback()

    def test_transaction_rollback_atomicity(self, app):
        """If a loan insert fails, the copy status change must roll back too."""
        from app.extensions import db
        from app.models.category import Category
        from app.models.book import Book
        from app.models.book_copy import BookCopy
        from app.models.loan import Loan
        from sqlalchemy.exc import IntegrityError
        with app.app_context():
            db.session.add(Category(category_id=872, name='AtomCat',
                                    section_code='ATC'))
            db.session.add(Book(book_id=8720, isbn='978-ATM-8720',
                                title='Atom Test', author='A',
                                category_id=872, total_copies=1,
                                available_copies=1, source='synthetic'))
            c = BookCopy(copy_id=8720, book_id=8720, barcode='BC-ATM-8720',
                         status='available')
            db.session.add(c)
            db.session.commit()

            # Atomically: change copy to on_loan + insert bad loan (FK fail)
            c.status = 'on_loan'
            bad_loan = Loan(loan_id=88888, copy_id=c.copy_id, book_id=c.book_id,
                            member_id=99999,  # does not exist → FK error
                            loan_date=date.today(),
                            due_date=date.today() + timedelta(days=14),
                            status='Active', source='synthetic')
            db.session.add(bad_loan)
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()
            # After rollback, copy must still be 'available'
            db.session.expire_all()
            c2 = db.session.get(BookCopy, 8720)
            assert c2.status == 'available'


# ─────────────────────────────────────────────────────────────────
# Loan overdue logic
# ─────────────────────────────────────────────────────────────────
class TestLoanOverdue:
    def test_overdue_detection(self, app):
        from app.extensions import db
        from app.models.category import Category
        from app.models.book import Book
        from app.models.member import Member
        from app.models.loan import Loan
        with app.app_context():
            db.session.add(Category(category_id=880, name='OverdueCat',
                                    section_code='OVC'))
            db.session.add(Book(book_id=8800, isbn='978-OVD-8800',
                                title='Overdue Book', author='A',
                                category_id=880, total_copies=1,
                                available_copies=0, source='synthetic'))
            m = Member(member_id=8800, first_name='Late', status='Active',
                       source='synthetic')
            db.session.add(m)
            past_due = Loan(
                loan_id=8800, book_id=8800, member_id=8800,
                loan_date=date.today() - timedelta(days=30),
                due_date=date.today() - timedelta(days=16),
                status='Active', source='synthetic',
            )
            db.session.add(past_due)
            db.session.commit()
            assert past_due.is_overdue is True
            assert past_due.days_overdue == 16  # today - (today-16) = 16
            db.session.rollback()


# ─────────────────────────────────────────────────────────────────
# Import batch
# ─────────────────────────────────────────────────────────────────
class TestImportBatch:
    def test_batch_record(self, app):
        from app.extensions import db
        from app.models.import_batch import ImportBatch
        with app.app_context():
            b = ImportBatch(table_name='books', source_file='books.csv',
                            status='completed', rows_total=500,
                            rows_inserted=500, rows_skipped=0, rows_error=0,
                            triggered_by='system')
            db.session.add(b)
            db.session.commit()
            assert b.batch_id is not None
            assert b.status == 'completed'
            db.session.rollback()
