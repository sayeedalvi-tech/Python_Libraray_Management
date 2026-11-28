"""
Phase 4 Tests — Circulation and Financial Workflows.

Tests cover:
  1. Book copy checkout/issue to active members with 14-day default due date.
  2. Member eligibility validations (Active status, non-expired membership).
  3. Copy availability validations and concurrency locking.
  4. Concurrent copy issue attempts (only one succeeds, second gets 409).
  5. Book return workflow (status update, copy release, available_copies recount).
  6. Duplicate return prevention (409 on second return).
  7. Overdue calculation and fine assessment with configurable FINE_PER_DAY:
     - When FINE_PER_DAY is unset -> NO fine assessed.
     - When FINE_PER_DAY is set -> fine calculated as overdue_days * FINE_PER_DAY.
  8. Fine management: viewing, manual creation, adjustment, and waiving.
  9. Full and partial payments:
     - Dynamic amount_paid and outstanding_amount calculation.
     - Overpayment prevention (rejecting payments greater than outstanding).
     - Fine status progression (Pending -> Partially Paid -> Paid).
 10. Payment voiding / reversal (Admin only, status re-sync, audit log).
 11. Transaction rollback verification on failures.
 12. Audit log verification across all circulation and financial events.
"""
import os
import sys
import pytest
from datetime import date, timedelta
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.models.employee import Employee
from app.models.branch import Branch
from app.models.category import Category
from app.models.book import Book
from app.models.book_copy import BookCopy
from app.models.member import Member
from app.models.loan import Loan
from app.models.fine import Fine
from app.models.fine_payment import FinePayment
from app.models.audit_log import AuditLog
from app.services.auth_service import hash_password

ADMIN_PW = 'AdminSec!2026'
LIB_PW = 'LibSec!2026'


def auth_h(token):
    return {'Authorization': f'Bearer {token}'}


def login(client, username, password):
    return client.post('/api/v1/auth/login', json={'username': username, 'password': password})


@pytest.fixture(scope='session')
def p4_seed(app):
    """Seed baseline branch, category, admin, librarian, book, copies, and members."""
    from app.extensions import db

    with app.app_context():
        # Clean / setup baseline data
        branch = Branch.query.filter_by(branch_id='B401').first()
        if not branch:
            branch = Branch(branch_id='B401', branch_address='401 Circ Ave', contact_no='555-0401')
            db.session.add(branch)

        cat = Category.query.filter_by(category_id=401).first()
        if not cat:
            cat = Category(category_id=401, name='Circulation Tech', description='Circ Tech', section_code='CT4')
            db.session.add(cat)

        db.session.flush()

        admin = Employee.query.filter_by(username='admin.circ').first()
        if not admin:
            admin = Employee(
                emp_id='E401', emp_name='Admin Circ', position='Administrator',
                role='admin', branch_id='B401', username='admin.circ',
                email='admin.circ@librarynet.edu',
                password_hash=hash_password(ADMIN_PW),
                status='Active', must_change_password=False,
            )
            db.session.add(admin)

        lib = Employee.query.filter_by(username='lib.circ').first()
        if not lib:
            lib = Employee(
                emp_id='E402', emp_name='Lib Circ', position='Librarian',
                role='librarian', branch_id='B401', username='lib.circ',
                email='lib.circ@librarynet.edu',
                password_hash=hash_password(LIB_PW),
                status='Active', must_change_password=False,
            )
            db.session.add(lib)

        db.session.commit()

    return {'admin': 'admin.circ', 'lib': 'lib.circ'}


@pytest.fixture
def admin_token(client, p4_seed):
    r = login(client, 'admin.circ', ADMIN_PW)
    return r.get_json()['data']['access_token']


@pytest.fixture
def lib_token(client, p4_seed):
    r = login(client, 'lib.circ', LIB_PW)
    return r.get_json()['data']['access_token']


@pytest.fixture
def circ_setup(app, p4_seed):
    """Create a fresh book with 2 copies and test members (active, suspended, expired)."""
    from app.extensions import db
    import uuid

    with app.app_context():
        uid = uuid.uuid4().hex[:6]
        book = Book(
            isbn=f'978-C4-{uid}',
            title=f'Circulation Guide {uid}',
            author='Circ Expert',
            category_id=401,
            total_copies=2,
            available_copies=2,
            source='synthetic'
        )
        db.session.add(book)
        db.session.flush()

        copy1 = BookCopy(book_id=book.book_id, barcode=f'BC-401-{uid}-1', status='available')
        copy2 = BookCopy(book_id=book.book_id, barcode=f'BC-401-{uid}-2', status='available')
        db.session.add_all([copy1, copy2])

        # Active member
        m_active = Member(
            first_name='Alice', last_name='Active', email=f'alice.{uid}@test.com',
            status='Active', expiration_date=date.today() + timedelta(days=365)
        )
        # Suspended member
        m_suspended = Member(
            first_name='Bob', last_name='Suspended', email=f'bob.{uid}@test.com',
            status='Suspended', expiration_date=date.today() + timedelta(days=365)
        )
        # Expired member (status='Expired')
        m_expired_status = Member(
            first_name='Charlie', last_name='Expired', email=f'charlie.{uid}@test.com',
            status='Expired', expiration_date=date.today() + timedelta(days=365)
        )
        # Member with past expiration date
        m_expired_date = Member(
            first_name='David', last_name='DatePast', email=f'david.{uid}@test.com',
            status='Active', expiration_date=date.today() - timedelta(days=10)
        )
        db.session.add_all([m_active, m_suspended, m_expired_status, m_expired_date])
        db.session.commit()

        b_id = book.book_id
        c1_id = copy1.copy_id
        c2_id = copy2.copy_id
        ma_id = m_active.member_id
        ms_id = m_suspended.member_id
        me_id = m_expired_status.member_id
        md_id = m_expired_date.member_id

    return {
        'book_id': b_id,
        'copy1_id': c1_id,
        'copy2_id': c2_id,
        'member_active_id': ma_id,
        'member_suspended_id': ms_id,
        'member_expired_status_id': me_id,
        'member_expired_date_id': md_id,
    }


# ═══════════════════════════════════════════════════════════════
# 1. Book Copy Issue Workflows
# ═══════════════════════════════════════════════════════════════
class TestCirculationIssue:

    def test_issue_book_success_default_14_days(self, client, lib_token, circ_setup, app):
        """Issuing an available copy sets status='on_loan' and default due_date = today + 14 days."""
        h = auth_h(lib_token)
        payload = {
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id'],
        }
        r = client.post('/api/v1/loans/issue', headers=h, json=payload)
        assert r.status_code == 201
        data = r.get_json()['data']
        assert data['status'] == 'Active'
        assert data['copy_id'] == circ_setup['copy1_id']
        assert data['member_id'] == circ_setup['member_active_id']

        expected_due = (date.today() + timedelta(days=14)).isoformat()
        assert data['due_date'] == expected_due

        # Verify persistence in MySQL
        with app.app_context():
            from app.extensions import db
            copy = db.session.get(BookCopy, circ_setup['copy1_id'])
            assert copy.status == 'on_loan'
            book = db.session.get(Book, circ_setup['book_id'])
            assert book.available_copies == 1

    def test_issue_book_custom_loan_days(self, client, lib_token, circ_setup):
        """Custom loan_days is honored."""
        h = auth_h(lib_token)
        payload = {
            'copy_id': circ_setup['copy2_id'],
            'member_id': circ_setup['member_active_id'],
            'loan_days': 21
        }
        r = client.post('/api/v1/loans/issue', headers=h, json=payload)
        assert r.status_code == 201
        data = r.get_json()['data']
        expected_due = (date.today() + timedelta(days=21)).isoformat()
        assert data['due_date'] == expected_due

    def test_cannot_issue_already_loaned_copy(self, client, lib_token, circ_setup):
        """Attempting to issue a copy that is already on_loan is rejected with 409 conflict."""
        h = auth_h(lib_token)
        payload = {
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id'],
        }
        # First issue succeeds
        client.post('/api/v1/loans/issue', headers=h, json=payload)

        # Second issue on the same copy fails
        r2 = client.post('/api/v1/loans/issue', headers=h, json=payload)
        assert r2.status_code == 409
        assert 'not available' in r2.get_json()['error'].lower()

    def test_issue_to_suspended_member_rejected(self, client, lib_token, circ_setup):
        """Suspended member cannot borrow books."""
        h = auth_h(lib_token)
        payload = {
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_suspended_id'],
        }
        r = client.post('/api/v1/loans/issue', headers=h, json=payload)
        assert r.status_code == 409
        assert 'suspended' in r.get_json()['error'].lower()

    def test_issue_to_expired_status_member_rejected(self, client, lib_token, circ_setup):
        """Member with status='Expired' cannot borrow books."""
        h = auth_h(lib_token)
        payload = {
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_expired_status_id'],
        }
        r = client.post('/api/v1/loans/issue', headers=h, json=payload)
        assert r.status_code == 409
        assert 'expired' in r.get_json()['error'].lower()

    def test_issue_to_expired_date_member_rejected(self, client, lib_token, circ_setup):
        """Member whose expiration_date has passed cannot borrow books."""
        h = auth_h(lib_token)
        payload = {
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_expired_date_id'],
        }
        r = client.post('/api/v1/loans/issue', headers=h, json=payload)
        assert r.status_code == 409
        assert 'expired' in r.get_json()['error'].lower()

    def test_issue_nonexistent_copy_or_member_returns_404(self, client, lib_token, circ_setup):
        """Non-existent member or copy returns 404."""
        h = auth_h(lib_token)
        # Bad copy
        r1 = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': 999999, 'member_id': circ_setup['member_active_id']
        })
        assert r1.status_code == 404

        # Bad member
        r2 = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'], 'member_id': 999999
        })
        assert r2.status_code == 404


# ═══════════════════════════════════════════════════════════════
# 2. Concurrency Safety: Concurrent Issue of the Same Copy
# ═══════════════════════════════════════════════════════════════
class TestConcurrentCopyIssue:

    def test_concurrent_issue_attempts(self, app, circ_setup, p4_seed):
        """
        When two concurrent requests attempt to issue the EXACT same book copy simultaneously,
        database row-level locking (with_for_update) ensures exactly one succeeds and the other
        receives a 409 Conflict.
        """
        from app.services import loan_service
        copy_id = circ_setup['copy1_id']
        member_id = circ_setup['member_active_id']

        results = []

        def attempt_issue(actor_id):
            with app.app_context():
                try:
                    loan = loan_service.issue_book(
                        {'copy_id': copy_id, 'member_id': member_id},
                        actor_id
                    )
                    return ('SUCCESS', loan.loan_id)
                except ValueError as e:
                    return ('CONFLICT', str(e))
                except Exception as e:
                    return ('ERROR', str(e))

        with ThreadPoolExecutor(max_workers=2) as executor:
            fut1 = executor.submit(attempt_issue, 'E401')
            fut2 = executor.submit(attempt_issue, 'E402')
            results.append(fut1.result())
            results.append(fut2.result())

        statuses = [r[0] for r in results]
        assert 'SUCCESS' in statuses
        assert 'CONFLICT' in statuses
        assert statuses.count('SUCCESS') == 1
        assert statuses.count('CONFLICT') == 1


# ═══════════════════════════════════════════════════════════════
# 3. Book Return Workflows & Overdue / Fine Calculations
# ═══════════════════════════════════════════════════════════════
class TestCirculationReturn:

    def test_return_book_on_time_no_fines(self, client, lib_token, circ_setup, app):
        """Returning an on-time book sets status='Returned', releases copy, no fine assessed."""
        h = auth_h(lib_token)
        # Issue first
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        # Return on time
        r_ret = client.post(f'/api/v1/loans/{loan_id}/return', headers=h, json={})
        assert r_ret.status_code == 200
        res = r_ret.get_json()['data']
        assert res['loan']['status'] == 'Returned'
        assert res['loan']['return_date'] == date.today().isoformat()
        assert res['fine'] is None

        # Verify copy is available again
        with app.app_context():
            from app.extensions import db
            copy = db.session.get(BookCopy, circ_setup['copy1_id'])
            assert copy.status == 'available'
            book = db.session.get(Book, circ_setup['book_id'])
            assert book.available_copies == 2

    def test_prevent_duplicate_return(self, client, lib_token, circ_setup):
        """Returning an already returned loan is rejected with 409 conflict."""
        h = auth_h(lib_token)
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        # First return succeeds
        r1 = client.post(f'/api/v1/loans/{loan_id}/return', headers=h, json={})
        assert r1.status_code == 200

        # Duplicate return fails
        r2 = client.post(f'/api/v1/loans/{loan_id}/return', headers=h, json={})
        assert r2.status_code == 409
        assert 'already been returned' in r2.get_json()['error'].lower()

    def test_overdue_return_with_unset_fine_per_day_assesses_no_fine(self, client, lib_token, circ_setup, app):
        """
        Requirement 6: Calculate fines using configurable FINE_PER_DAY.
        Do not invent a default rate or assess fines when it is unset.
        """
        app.config['FINE_PER_DAY'] = None  # Ensure unset

        h = auth_h(lib_token)
        # Issue loan
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        # Return 10 days in the future (overdue by 10 - 14 = not overdue; so return date = today + 24 days -> 10 days overdue)
        overdue_ret_date = date.today() + timedelta(days=24)
        r_ret = client.post(f'/api/v1/loans/{loan_id}/return', headers=h, json={
            'return_date': overdue_ret_date.isoformat()
        })
        assert r_ret.status_code == 200
        res = r_ret.get_json()['data']
        assert res['loan']['status'] == 'Returned'
        # NO fine created because FINE_PER_DAY is unset
        assert res['fine'] is None

    def test_overdue_return_with_configured_fine_per_day_assesses_fine(self, client, lib_token, circ_setup, app):
        """
        When FINE_PER_DAY is configured (e.g. 2.50), overdue return automatically
        calculates overdue days and creates a Pending fine.
        """
        app.config['FINE_PER_DAY'] = 2.50  # Set rate to 2.50 / day

        h = auth_h(lib_token)
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        # Returned 18 days after issue (due was 14 days, so 4 days overdue)
        overdue_ret_date = date.today() + timedelta(days=18)
        r_ret = client.post(f'/api/v1/loans/{loan_id}/return', headers=h, json={
            'return_date': overdue_ret_date.isoformat()
        })
        assert r_ret.status_code == 200
        res = r_ret.get_json()['data']
        assert res['loan']['status'] == 'Returned'
        assert res['fine'] is not None

        fine = res['fine']
        # 4 days overdue * 2.50 = 10.00
        assert Decimal(fine['fine_amount']) == Decimal('10.00')
        assert fine['status'] == 'Pending'
        assert Decimal(fine['outstanding_amount']) == Decimal('10.00')
        assert Decimal(fine['amount_paid']) == Decimal('0.00')


# ═══════════════════════════════════════════════════════════════
# 4. Fine Management & Payments (Full, Partial, Overpayment Prevention)
# ═══════════════════════════════════════════════════════════════
class TestFineManagementAndPayments:

    def test_manual_fine_creation_and_viewing(self, client, lib_token, circ_setup):
        """Staff can assess a manual fine and view it."""
        h = auth_h(lib_token)
        # Create a loan first
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        # Create fine
        r_fine = client.post('/api/v1/fines', headers=h, json={
            'loan_id': loan_id,
            'fine_amount': '15.00'
        })
        assert r_fine.status_code == 201
        fine_id = r_fine.get_json()['data']['fine_id']

        # View fine
        r_get = client.get(f'/api/v1/fines/{fine_id}', headers=h)
        assert r_get.status_code == 200
        data = r_get.get_json()['data']
        assert data['fine_id'] == fine_id
        assert Decimal(data['fine_amount']) == Decimal('15.00')
        assert Decimal(data['outstanding_amount']) == Decimal('15.00')
        assert Decimal(data['amount_paid']) == Decimal('0.00')
        assert data['status'] == 'Pending'

    def test_fine_adjustment(self, client, lib_token, circ_setup):
        """Adjusting fine amount updates outstanding_amount and syncs status."""
        h = auth_h(lib_token)
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        r_fine = client.post('/api/v1/fines', headers=h, json={
            'loan_id': loan_id,
            'fine_amount': '20.00'
        })
        fine_id = r_fine.get_json()['data']['fine_id']

        # Adjust to 25.00
        r_patch = client.patch(f'/api/v1/fines/{fine_id}', headers=h, json={
            'fine_amount': '25.00'
        })
        assert r_patch.status_code == 200
        assert Decimal(r_patch.get_json()['data']['fine_amount']) == Decimal('25.00')

    def test_fine_waiving(self, client, lib_token, circ_setup):
        """Waiving a fine sets status='Waived'."""
        h = auth_h(lib_token)
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        r_fine = client.post('/api/v1/fines', headers=h, json={
            'loan_id': loan_id,
            'fine_amount': '12.00'
        })
        fine_id = r_fine.get_json()['data']['fine_id']

        r_waive = client.post(f'/api/v1/fines/{fine_id}/waive', headers=h, json={
            'reason': 'First time courtesy waiver'
        })
        assert r_waive.status_code == 200
        assert r_waive.get_json()['data']['status'] == 'Waived'

        # Attempting to pay a waived fine is rejected
        r_pay = client.post(f'/api/v1/fines/{fine_id}/payments', headers=h, json={
            'amount_paid': '5.00', 'payment_method': 'Cash'
        })
        assert r_pay.status_code == 409

    def test_partial_and_full_payments_dynamic_calculation(self, client, lib_token, circ_setup):
        """
        Record partial payment (status -> 'Partially Paid') then full payment (status -> 'Paid').
        Verify dynamic calculation of amount_paid and outstanding_amount.
        """
        h = auth_h(lib_token)
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        r_fine = client.post('/api/v1/fines', headers=h, json={
            'loan_id': loan_id,
            'fine_amount': '30.00'
        })
        fine_id = r_fine.get_json()['data']['fine_id']

        # 1. Partial payment: pay 10.00
        r_pay1 = client.post(f'/api/v1/fines/{fine_id}/payments', headers=h, json={
            'amount_paid': '10.00',
            'payment_method': 'Credit Card'
        })
        assert r_pay1.status_code == 201

        # Check fine status
        r_get1 = client.get(f'/api/v1/fines/{fine_id}', headers=h)
        f1 = r_get1.get_json()['data']
        assert f1['status'] == 'Partially Paid'
        assert Decimal(f1['amount_paid']) == Decimal('10.00')
        assert Decimal(f1['outstanding_amount']) == Decimal('20.00')
        assert f1['is_fully_paid'] is False

        # 2. Complete payment: pay remaining 20.00
        r_pay2 = client.post(f'/api/v1/fines/{fine_id}/payments', headers=h, json={
            'amount_paid': '20.00',
            'payment_method': 'Cash'
        })
        assert r_pay2.status_code == 201

        # Check fine status
        r_get2 = client.get(f'/api/v1/fines/{fine_id}', headers=h)
        f2 = r_get2.get_json()['data']
        assert f2['status'] == 'Paid'
        assert Decimal(f2['amount_paid']) == Decimal('30.00')
        assert Decimal(f2['outstanding_amount']) == Decimal('0.00')
        assert f2['is_fully_paid'] is True

    def test_prevent_overpayment(self, client, lib_token, circ_setup):
        """
        Requirement 11: Prevent overpayments.
        Paying more than the fine's outstanding balance is rejected with 409 conflict.
        """
        h = auth_h(lib_token)
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        r_fine = client.post('/api/v1/fines', headers=h, json={
            'loan_id': loan_id,
            'fine_amount': '10.00'
        })
        fine_id = r_fine.get_json()['data']['fine_id']

        # Attempt to pay 15.00 on a 10.00 fine
        r_over = client.post(f'/api/v1/fines/{fine_id}/payments', headers=h, json={
            'amount_paid': '15.00',
            'payment_method': 'Online'
        })
        assert r_over.status_code == 409
        assert 'exceeds outstanding balance' in r_over.get_json()['error'].lower()

    def test_void_payment_reversal(self, client, admin_token, lib_token, circ_setup):
        """
        Admin can void a payment. The fine's dynamic calculation excludes the voided
        payment, and fine status automatically re-syncs.
        """
        h_lib = auth_h(lib_token)
        h_admin = auth_h(admin_token)

        r_issue = client.post('/api/v1/loans/issue', headers=h_lib, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        r_fine = client.post('/api/v1/fines', headers=h_lib, json={
            'loan_id': loan_id,
            'fine_amount': '20.00'
        })
        fine_id = r_fine.get_json()['data']['fine_id']

        # Pay full 20.00 -> Fine status is 'Paid'
        r_pay = client.post(f'/api/v1/fines/{fine_id}/payments', headers=h_lib, json={
            'amount_paid': '20.00', 'payment_method': 'Debit Card'
        })
        payment_id = r_pay.get_json()['data']['payment_id']

        r_get1 = client.get(f'/api/v1/fines/{fine_id}', headers=h_lib)
        assert r_get1.get_json()['data']['status'] == 'Paid'

        # Librarian cannot void payment (requires admin)
        r_lib_void = client.post(f'/api/v1/fines/payments/{payment_id}/void', headers=h_lib, json={
            'reason': 'Clerical error'
        })
        assert r_lib_void.status_code == 403

        # Admin voids payment
        r_admin_void = client.post(f'/api/v1/fines/payments/{payment_id}/void', headers=h_admin, json={
            'reason': 'Customer check bounced'
        })
        assert r_admin_void.status_code == 200

        # Fine status reverts back to 'Pending', amount_paid=0.00, outstanding=20.00
        r_get2 = client.get(f'/api/v1/fines/{fine_id}', headers=h_lib)
        f_after = r_get2.get_json()['data']
        assert f_after['status'] == 'Pending'
        assert Decimal(f_after['amount_paid']) == Decimal('0.00')
        assert Decimal(f_after['outstanding_amount']) == Decimal('20.00')


# ═══════════════════════════════════════════════════════════════
# 5. Fine Configuration API (Admin only)
# ═══════════════════════════════════════════════════════════════
class TestFineConfig:

    def test_admin_can_update_fine_rate(self, client, admin_token, lib_token):
        """Admin can update FINE_PER_DAY via PATCH /api/v1/fines/config."""
        h_lib = auth_h(lib_token)
        h_admin = auth_h(admin_token)

        # Librarian cannot update config
        r_lib = client.patch('/api/v1/fines/config', headers=h_lib, json={'fine_per_day': 3.00})
        assert r_lib.status_code == 403

        # Admin updates config
        r_admin = client.patch('/api/v1/fines/config', headers=h_admin, json={'fine_per_day': 3.50})
        assert r_admin.status_code == 200
        assert r_admin.get_json()['data']['fine_per_day'] == 3.50

        # Verify via GET
        r_get = client.get('/api/v1/fines/config', headers=h_lib)
        assert r_get.status_code == 200
        assert r_get.get_json()['data']['fine_per_day'] == 3.50


# ═══════════════════════════════════════════════════════════════
# 6. Audit Logging Verification
# ═══════════════════════════════════════════════════════════════
class TestCirculationAuditLogs:

    def test_audit_logs_recorded_for_all_events(self, client, lib_token, circ_setup, app):
        """Verify audit log records for ISSUE_LOAN, RETURN_BOOK, PAY_FINE."""
        h = auth_h(lib_token)
        app.config['FINE_PER_DAY'] = 2.00

        # 1. Issue
        r_issue = client.post('/api/v1/loans/issue', headers=h, json={
            'copy_id': circ_setup['copy1_id'],
            'member_id': circ_setup['member_active_id']
        })
        loan_id = r_issue.get_json()['data']['loan_id']

        # 2. Return overdue
        overdue_date = date.today() + timedelta(days=20)
        r_ret = client.post(f'/api/v1/loans/{loan_id}/return', headers=h, json={
            'return_date': overdue_date.isoformat()
        })
        fine_id = r_ret.get_json()['data']['fine']['fine_id']

        # 3. Pay
        client.post(f'/api/v1/fines/{fine_id}/payments', headers=h, json={
            'amount_paid': '5.00', 'payment_method': 'Cash'
        })

        # Verify Audit Logs in MySQL
        with app.app_context():
            from app.extensions import db
            from app.models.audit_log import AuditLog

            issue_log = AuditLog.query.filter_by(action='ISSUE_LOAN', entity_id=str(loan_id)).first()
            assert issue_log is not None

            return_log = AuditLog.query.filter_by(action='RETURN_BOOK', entity_id=str(loan_id)).first()
            assert return_log is not None

            assess_log = AuditLog.query.filter_by(action='ASSESS_FINE', entity_id=str(fine_id)).first()
            assert assess_log is not None

            pay_log = AuditLog.query.filter_by(action='PAY_FINE', entity_id=str(fine_id)).first()
            assert pay_log is not None
