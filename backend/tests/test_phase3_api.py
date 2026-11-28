"""
Phase 3 tests — Flask REST API, auth, CRUD, safety rules.

Uses the test database (library_analytics_test). All tests verify
persistence via direct MySQL queries through the app context.

Fixtures ensure a clean baseline: one admin, one librarian, one branch,
one category, per-session.
"""
import os
import sys
import pytest
from datetime import date, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pymysql
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))


# ─────────────────────────────────────────────────────────────────
# Session-scoped DB + baseline data
# ─────────────────────────────────────────────────────────────────
@pytest.fixture(scope='session', autouse=True)
def _test_db(app):
    """
    Drop and recreate the test database once per session, before any test
    runs. Using NullPool in TestingConfig means no connections linger, so
    DROP DATABASE never blocks.
    """
    import pymysql

    host = os.environ.get('DB_HOST', 'localhost')
    port = int(os.environ.get('DB_PORT', '3306'))
    user = os.environ.get('DB_USER', 'root')
    pw   = os.environ.get('DB_PASSWORD', '')

    admin_conn = pymysql.connect(host=host, port=port, user=user, password=pw)
    cur = admin_conn.cursor()
    cur.execute("DROP DATABASE IF EXISTS library_analytics_test")
    cur.execute("CREATE DATABASE library_analytics_test "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    admin_conn.commit()
    admin_conn.close()

    from app.extensions import db as _db
    with app.app_context():
        _db.create_all()
    yield
    # NullPool closes all connections automatically.


ADMIN_PASSWORD = 'AdminSecret!2026'
LIB_PASSWORD = 'LibSecret!2026'


@pytest.fixture(scope='session')
def seed_data(app):
    """Create baseline branch, category, admin and librarian accounts."""
    from app.extensions import db
    from app.models.branch import Branch
    from app.models.category import Category
    from app.models.employee import Employee
    from app.services.auth_service import hash_password

    with app.app_context():
        db.session.add(Branch(branch_id='B901',
                               branch_address='10 API Test St',
                               contact_no='555-0100'))
        db.session.add(Category(category_id=901, name='Sci-Fi',
                                 description='Science fiction',
                                 section_code='SF9'))
        db.session.flush()
        db.session.add(Employee(
            emp_id='E980', emp_name='Admin User', position='Administrator',
            role='admin', branch_id='B901', username='admin.test',
            email='admin.test@librarynet.edu',
            password_hash=hash_password(ADMIN_PASSWORD),
            status='Active', must_change_password=False,
        ))
        db.session.add(Employee(
            emp_id='E981', emp_name='Lib User', position='Librarian',
            role='librarian', branch_id='B901', username='lib.test',
            email='lib.test@librarynet.edu',
            password_hash=hash_password(LIB_PASSWORD),
            status='Active', must_change_password=False,
        ))
        db.session.commit()
    return {'admin': 'admin.test', 'librarian': 'lib.test'}


@pytest.fixture(scope='session')
def client(app, seed_data):
    return app.test_client()


def login(client, username, password):
    r = client.post('/api/v1/auth/login',
                    json={'username': username, 'password': password})
    return r


def auth_headers(token):
    return {'Authorization': f'Bearer {token}'}


# ═══════════════════════════════════════════════════════════════
# Part A: Authentication
# ═══════════════════════════════════════════════════════════════
class TestAuth:

    def test_login_success_admin(self, client, seed_data):
        r = login(client, 'admin.test', ADMIN_PASSWORD)
        assert r.status_code == 200
        body = r.get_json()
        assert body['success'] is True
        assert 'access_token' in body['data']
        assert 'refresh_token' in body['data']
        assert body['data']['employee']['role'] == 'admin'

    def test_login_success_librarian(self, client, seed_data):
        r = login(client, 'lib.test', LIB_PASSWORD)
        assert r.status_code == 200
        assert r.get_json()['data']['employee']['role'] == 'librarian'

    def test_login_failure_wrong_password(self, client, seed_data):
        r = login(client, 'admin.test', 'wrong-password')
        assert r.status_code == 401
        body = r.get_json()
        assert body['success'] is False

    def test_login_failure_unknown_user(self, client, seed_data):
        r = login(client, 'nobody.here', 'whatever')
        assert r.status_code == 401

    def test_login_missing_fields(self, client, seed_data):
        r = client.post('/api/v1/auth/login', json={'username': ''})
        assert r.status_code == 422

    def test_me_endpoint(self, client, seed_data):
        token = login(client, 'admin.test', ADMIN_PASSWORD).get_json()['data']['access_token']
        r = client.get('/api/v1/auth/me', headers=auth_headers(token))
        assert r.status_code == 200
        data = r.get_json()['data']
        assert data['username'] == 'admin.test'
        assert 'password_hash' not in data
        assert 'password' not in data

    def test_me_requires_token(self, client, seed_data):
        r = client.get('/api/v1/auth/me')
        assert r.status_code == 401

    def test_logout_revokes_token(self, client, seed_data):
        token = login(client, 'admin.test', ADMIN_PASSWORD).get_json()['data']['access_token']
        h = auth_headers(token)
        # Token works
        assert client.get('/api/v1/auth/me', headers=h).status_code == 200
        # Logout
        r = client.post('/api/v1/auth/logout', headers=h)
        assert r.status_code == 200
        # Token now rejected
        r = client.get('/api/v1/auth/me', headers=h)
        assert r.status_code == 401

    def test_must_change_password_blocks_login(self, client, app, seed_data):
        from app.extensions import db
        from app.models.employee import Employee
        from app.services.auth_service import hash_password
        with app.app_context():
            emp = Employee.query.filter_by(username='placeholder.user').first()
            if emp:
                emp.password_hash = hash_password('PlaceholderPass1!')
                emp.must_change_password = True
                db.session.commit()
            else:
                db.session.add(Employee(
                    emp_id='E982', emp_name='Placeholder User', position='Clerk',
                    role='librarian', branch_id='B901', username='placeholder.user',
                    email='placeholder@librarynet.edu',
                    password_hash=hash_password('PlaceholderPass1!'),
                    status='Active', must_change_password=True,
                ))
                db.session.commit()
            db.session.remove()
        r = login(client, 'placeholder.user', 'PlaceholderPass1!')
        assert r.status_code == 403
        assert 'reset' in r.get_json()['error'].lower()


# ═══════════════════════════════════════════════════════════════
# Role authorization
# ═══════════════════════════════════════════════════════════════
class TestRoleAuth:

    def test_librarian_cannot_create_employee(self, client, seed_data):
        token = login(client, 'lib.test', LIB_PASSWORD).get_json()['data']['access_token']
        r = client.post('/api/v1/employees', headers=auth_headers(token),
                        json={'emp_name': 'X', 'position': 'Clerk',
                              'branch_id': 'B901', 'username': 'x.y',
                              'email': 'x@y.com', 'password': 'LongPass1!xx'})
        assert r.status_code == 403

    def test_librarian_cannot_delete_book(self, client, seed_data, app):
        # create a book as librarian (allowed), then try delete (forbidden)
        token = login(client, 'lib.test', LIB_PASSWORD).get_json()['data']['access_token']
        h = auth_headers(token)
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-ROLE-0001', 'title': 'Role Test',
            'author': 'Auth', 'category_id': 901, 'total_copies': 1})
        assert r.status_code == 201
        book_id = r.get_json()['data']['book_id']
        r = client.delete(f'/api/v1/books/{book_id}', headers=h)
        assert r.status_code == 403

    def test_admin_can_create_employee(self, client, seed_data):
        token = login(client, 'admin.test', ADMIN_PASSWORD).get_json()['data']['access_token']
        r = client.post('/api/v1/employees', headers=auth_headers(token),
                        json={'emp_name': 'New Staff', 'position': 'Clerk',
                              'branch_id': 'B901', 'username': 'new.staff',
                              'email': 'new.staff@librarynet.edu',
                              'password': 'StaffPass1!xyz'})
        assert r.status_code == 201
        data = r.get_json()['data']
        assert 'password_hash' not in data
        assert data['role'] == 'librarian'

    def test_admin_can_change_role(self, client, seed_data):
        token = login(client, 'admin.test', ADMIN_PASSWORD).get_json()['data']['access_token']
        r = client.put('/api/v1/employees/E981/role', headers=auth_headers(token),
                       json={'role': 'admin'})
        assert r.status_code == 200
        assert r.get_json()['data']['role'] == 'admin'
        # revert for other tests
        r = client.put('/api/v1/employees/E981/role', headers=auth_headers(token),
                       json={'role': 'librarian'})
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════
# Book CRUD
# ═══════════════════════════════════════════════════════════════
class TestBookCRUD:

    def _token(self, client, role='librarian'):
        pw = LIB_PASSWORD if role == 'librarian' else ADMIN_PASSWORD
        user = 'lib.test' if role == 'librarian' else 'admin.test'
        return login(client, user, pw).get_json()['data']['access_token']

    def test_create_book(self, client, seed_data, app):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-CRUD-0001', 'title': 'CRUD Test Book',
            'author': 'Test Author', 'category_id': 901,
            'publication_year': 2020, 'total_copies': 3})
        assert r.status_code == 201
        data = r.get_json()['data']
        assert data['isbn'] == '978-CRUD-0001'
        assert data['total_copies'] == 3
        assert data['available_copies'] == 3
        # Copies were created — verify in MySQL
        from app.models.book_copy import BookCopy
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                cnt = conn.execute(text(
                    "SELECT COUNT(*) FROM book_copies WHERE book_id = :b"),
                    {'b': data['book_id']}).scalar()
                assert cnt == 3

    def test_duplicate_isbn_rejected(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-CRUD-0001', 'title': 'Dup',
            'author': 'X', 'category_id': 901})
        assert r.status_code == 409
        assert 'already exists' in r.get_json()['error']

    def test_invalid_category_rejected(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-CRUD-0099', 'title': 'Bad Cat',
            'author': 'X', 'category_id': 99999})
        assert r.status_code == 409

    def test_invalid_isbn_rejected(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': 'NOT-A-ISBN', 'title': 'Bad ISBN',
            'author': 'X', 'category_id': 901})
        assert r.status_code == 422

    def test_list_books_pagination(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/books?page=1&per_page=5', headers=h)
        assert r.status_code == 200
        body = r.get_json()
        assert 'pagination' in body
        assert body['pagination']['per_page'] == 5
        assert len(body['data']) <= 5

    def test_search_books(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/books?q=CRUD', headers=h)
        assert r.status_code == 200
        items = r.get_json()['data']
        assert any('CRUD' in b['title'] for b in items)

    def test_get_book_by_id(self, client, seed_data):
        h = auth_headers(self._token(client))
        # find the book we created
        r = client.get('/api/v1/books?q=CRUD', headers=h)
        book_id = r.get_json()['data'][0]['book_id']
        r = client.get(f'/api/v1/books/{book_id}', headers=h)
        assert r.status_code == 200
        assert r.get_json()['data']['book_id'] == book_id

    def test_get_book_not_found(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/books/999999', headers=h)
        assert r.status_code == 404

    def test_update_book(self, client, seed_data, app):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/books?q=CRUD', headers=h)
        book_id = r.get_json()['data'][0]['book_id']
        r = client.patch(f'/api/v1/books/{book_id}', headers=h,
                         json={'title': 'CRUD Test Book v2'})
        assert r.status_code == 200
        assert r.get_json()['data']['title'] == 'CRUD Test Book v2'

    def test_book_with_loans_not_deleted(self, client, seed_data, app):
        # Create book + member + loan, then attempt delete
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-DEL-0001', 'title': 'Delete Test',
            'author': 'X', 'category_id': 901})
        book_id = r.get_json()['data']['book_id']
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'DelTest', 'last_name': 'Member',
            'email': 'deltest@example.com'})
        member_id = r.get_json()['data']['member_id']

        with app.app_context():
            from app.extensions import db
            from app.models.loan import Loan
            db.session.add(Loan(loan_id=99001, book_id=book_id,
                                 member_id=member_id,
                                 loan_date=date.today(),
                                 due_date=date.today() + timedelta(days=14),
                                 status='Active', source='synthetic'))
            db.session.commit()

        admin_h = auth_headers(self._token(client, role='admin'))
        r = client.delete(f'/api/v1/books/{book_id}', headers=admin_h)
        assert r.status_code == 409
        assert 'loan' in r.get_json()['error'].lower()

    def test_book_without_history_deleted(self, client, seed_data, app):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-DEL-0002', 'title': 'No History',
            'author': 'X', 'category_id': 901})
        book_id = r.get_json()['data']['book_id']
        admin_h = auth_headers(self._token(client, role='admin'))
        r = client.delete(f'/api/v1/books/{book_id}', headers=admin_h)
        assert r.status_code == 200
        r = client.get(f'/api/v1/books/{book_id}', headers=h)
        assert r.status_code == 404

    def test_add_copies(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/books?q=CRUD', headers=h)
        book_id = r.get_json()['data'][0]['book_id']
        r = client.post(f'/api/v1/books/{book_id}/copies', headers=h,
                        json={'quantity': 2})
        assert r.status_code == 201
        copies = r.get_json()['data']
        assert len(copies) == 2
        for c in copies:
            assert c['barcode'].startswith('BC-')

    def test_duplicate_barcode_rejected(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/books?q=CRUD', headers=h)
        book_id = r.get_json()['data'][0]['book_id']
        # get an existing barcode
        r = client.get(f'/api/v1/books/{book_id}/copies', headers=h)
        existing_barcode = r.get_json()['data'][0]['barcode']
        r = client.post(f'/api/v1/books/{book_id}/copies', headers=h,
                        json={'quantity': 1, 'barcode': existing_barcode})
        assert r.status_code == 409

    def test_update_copy_status(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/books?q=CRUD', headers=h)
        book_id = r.get_json()['data'][0]['book_id']
        r = client.get(f'/api/v1/books/{book_id}/copies', headers=h)
        copy_id = r.get_json()['data'][0]['copy_id']
        r = client.patch(f'/api/v1/copies/{copy_id}', headers=h,
                         json={'status': 'repair'})
        assert r.status_code == 200
        assert r.get_json()['data']['status'] == 'repair'
        # restore
        r = client.patch(f'/api/v1/copies/{copy_id}', headers=h,
                         json={'status': 'available'})
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════
# Member CRUD
# ═══════════════════════════════════════════════════════════════
class TestMemberCRUD:

    def _token(self, client, role='librarian'):
        pw = LIB_PASSWORD if role == 'librarian' else ADMIN_PASSWORD
        user = 'lib.test' if role == 'librarian' else 'admin.test'
        return login(client, user, pw).get_json()['data']['access_token']

    def test_create_member(self, client, seed_data, app):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'API', 'last_name': 'Member',
            'email': 'api.member@example.com',
            'membership_type': 'Student',
            'expiration_date': (date.today() + timedelta(days=365)).isoformat()})
        assert r.status_code == 201
        data = r.get_json()['data']
        assert data['is_eligible_to_borrow'] is True
        # persisted in MySQL
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                row = conn.execute(text(
                    "SELECT first_name FROM members WHERE member_id = :m"),
                    {'m': data['member_id']}).scalar()
                assert row == 'API'

    def test_duplicate_email_rejected(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'Dup', 'email': 'api.member@example.com'})
        assert r.status_code == 409

    def test_invalid_membership_type(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'Bad', 'membership_type': 'VIP'})
        assert r.status_code == 422

    def test_invalid_member_id_404(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/members/999999', headers=h)
        assert r.status_code == 404

    def test_list_members_filter_status(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/members?status=Active', headers=h)
        assert r.status_code == 200
        assert all(m['status'] == 'Active' for m in r.get_json()['data'])

    def test_search_members(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/members?q=api.member', headers=h)
        assert r.status_code == 200
        assert len(r.get_json()['data']) >= 1

    def test_update_member(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.get('/api/v1/members?q=API', headers=h)
        mid = r.get_json()['data'][0]['member_id']
        r = client.patch(f'/api/v1/members/{mid}', headers=h,
                         json={'phone': '555-1234'})
        assert r.status_code == 200
        assert r.get_json()['data']['phone'] == '555-1234'

    def test_deactivate_reactivate_member(self, client, seed_data):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'Suspend', 'email': 'suspend@example.com'})
        mid = r.get_json()['data']['member_id']
        r = client.post(f'/api/v1/members/{mid}/deactivate', headers=h,
                        json={'status': 'Suspended'})
        assert r.status_code == 200
        assert r.get_json()['data']['status'] == 'Suspended'
        assert r.get_json()['data']['is_eligible_to_borrow'] is False
        r = client.post(f'/api/v1/members/{mid}/reactivate', headers=h)
        assert r.status_code == 200
        assert r.get_json()['data']['status'] == 'Active'

    def test_member_with_loans_not_deactivated(self, client, seed_data, app):
        h = auth_headers(self._token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'ActiveLoan', 'email': 'activeloan@example.com'})
        mid = r.get_json()['data']['member_id']
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-DEL-0003', 'title': 'Loan Test',
            'author': 'X', 'category_id': 901})
        bid = r.get_json()['data']['book_id']
        with app.app_context():
            from app.extensions import db
            from app.models.loan import Loan
            db.session.add(Loan(book_id=bid, member_id=mid,
                                loan_date=date.today(),
                                due_date=date.today() + timedelta(days=14),
                                status='Active', source='synthetic'))
            db.session.commit()
            db.session.remove()
        r = client.post(f'/api/v1/members/{mid}/deactivate', headers=h,
                        json={'status': 'Suspended'})
        assert r.status_code == 409

    def test_member_with_loans_not_deleted(self, client, seed_data):
        h = auth_headers(self._token(client))
        admin_h = auth_headers(self._token(client, role='admin'))
        r = client.get('/api/v1/members?q=ActiveLoan', headers=h)
        mid = r.get_json()['data'][0]['member_id']
        r = client.delete(f'/api/v1/members/{mid}', headers=admin_h)
        assert r.status_code == 409

    def test_member_without_history_deleted(self, client, seed_data):
        h = auth_headers(self._token(client))
        admin_h = auth_headers(self._token(client, role='admin'))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'DeleteMe', 'email': 'deleteme@example.com'})
        mid = r.get_json()['data']['member_id']
        r = client.delete(f'/api/v1/members/{mid}', headers=admin_h)
        assert r.status_code == 200
        r = client.get(f'/api/v1/members/{mid}', headers=h)
        assert r.status_code == 404


# ═══════════════════════════════════════════════════════════════
# Category safety
# ═══════════════════════════════════════════════════════════════
class TestCategorySafety:

    def _tokens(self, client):
        lib = login(client, 'lib.test', LIB_PASSWORD).get_json()['data']['access_token']
        adm = login(client, 'admin.test', ADMIN_PASSWORD).get_json()['data']['access_token']
        return auth_headers(lib), auth_headers(adm)

    def test_category_with_books_not_deleted(self, client, seed_data):
        lib_h, adm_h = self._tokens(client)
        # 901 (Sci-Fi) has books created in earlier tests
        r = client.delete('/api/v1/categories/901', headers=adm_h)
        assert r.status_code == 409
        assert 'reference' in r.get_json()['error'] or 'book' in r.get_json()['error'].lower()

    def test_unused_category_deleted(self, client, seed_data):
        _, adm_h = self._tokens(client)
        r = client.post('/api/v1/categories', headers=adm_h, json={
            'name': 'TempCat', 'section_code': 'TMP'})
        assert r.status_code == 201
        cid = r.get_json()['data']['category_id']
        r = client.delete(f'/api/v1/categories/{cid}', headers=adm_h)
        assert r.status_code == 200

    def test_duplicate_category_name(self, client, seed_data):
        _, adm_h = self._tokens(client)
        r = client.post('/api/v1/categories', headers=adm_h, json={
            'name': 'Sci-Fi', 'section_code': 'SFX'})
        assert r.status_code == 409

    def test_category_crud_librarian_read_only(self, client, seed_data):
        lib_h, _ = self._tokens(client)
        # list and get allowed
        assert client.get('/api/v1/categories', headers=lib_h).status_code == 200
        assert client.get('/api/v1/categories/901', headers=lib_h).status_code == 200
        # create forbidden
        r = client.post('/api/v1/categories', headers=lib_h, json={
            'name': 'Nope', 'section_code': 'NO9'})
        assert r.status_code == 403


# ═══════════════════════════════════════════════════════════════
# Branch CRUD
# ═══════════════════════════════════════════════════════════════
class TestBranchCRUD:

    def _tokens(self, client):
        lib = login(client, 'lib.test', LIB_PASSWORD).get_json()['data']['access_token']
        adm = login(client, 'admin.test', ADMIN_PASSWORD).get_json()['data']['access_token']
        return auth_headers(lib), auth_headers(adm)

    def test_list_branches(self, client, seed_data):
        lib_h, _ = self._tokens(client)
        r = client.get('/api/v1/branches', headers=lib_h)
        assert r.status_code == 200
        assert any(b['branch_id'] == 'B901' for b in r.get_json()['data'])

    def test_create_update_branch(self, client, seed_data):
        _, adm_h = self._tokens(client)
        r = client.post('/api/v1/branches', headers=adm_h, json={
            'branch_id': 'B902', 'branch_address': '20 New St',
            'contact_no': '555-0200'})
        assert r.status_code == 201
        r = client.patch('/api/v1/branches/B902', headers=adm_h,
                          json={'contact_no': '555-0201'})
        assert r.status_code == 200
        assert r.get_json()['data']['contact_no'] == '555-0201'

    def test_branch_with_employees_not_deleted(self, client, seed_data):
        _, adm_h = self._tokens(client)
        r = client.delete('/api/v1/branches/B901', headers=adm_h)
        assert r.status_code == 409

    def test_empty_branch_deleted(self, client, seed_data):
        _, adm_h = self._tokens(client)
        r = client.delete('/api/v1/branches/B902', headers=adm_h)
        assert r.status_code == 200


# ═══════════════════════════════════════════════════════════════
# Employee safety
# ═══════════════════════════════════════════════════════════════
class TestEmployeeSafety:

    def test_password_never_exposed(self, client, seed_data):
        adm = login(client, 'admin.test', ADMIN_PASSWORD).get_json()['data']['access_token']
        r = client.get('/api/v1/employees', headers=auth_headers(adm))
        for emp in r.get_json()['data']:
            assert 'password_hash' not in emp
            assert 'password' not in emp

    def test_duplicate_username_rejected(self, client, seed_data):
        adm = login(client, 'admin.test', ADMIN_PASSWORD).get_json()['data']['access_token']
        r = client.post('/api/v1/employees', headers=auth_headers(adm),
                        json={'emp_name': 'Dup', 'position': 'Clerk',
                              'branch_id': 'B901', 'username': 'admin.test',
                              'email': 'unique@librarynet.edu',
                              'password': 'LongPass1!xx'})
        assert r.status_code == 409

    def test_change_own_password(self, client, seed_data, app):
        """An employee can change their own password via PATCH /me/password."""
        # Create a dedicated account so we don't break ADMIN_PASSWORD for other tests
        from app.extensions import db
        from app.models.employee import Employee
        from app.services.auth_service import hash_password
        with app.app_context():
            emp = Employee.query.filter_by(username='pw.change.test').first()
            if emp:
                emp.password_hash = hash_password('OldPwdTest1!')
                emp.must_change_password = False
                db.session.commit()
            else:
                db.session.add(Employee(
                    emp_id='E990', emp_name='PW Change', position='Clerk',
                    role='librarian', branch_id='B901', username='pw.change.test',
                    email='pw.change@librarynet.edu',
                    password_hash=hash_password('OldPwdTest1!'),
                    status='Active', must_change_password=False,
                ))
                db.session.commit()
            db.session.remove()

        # Login with old password
        r = login(client, 'pw.change.test', 'OldPwdTest1!')
        assert r.status_code == 200
        token = r.get_json()['data']['access_token']

        # Change password
        r = client.patch('/api/v1/employees/me/password', headers=auth_headers(token),
                         json={'current_password': 'OldPwdTest1!',
                               'new_password': 'NewPwdTest1!!x'})
        assert r.status_code == 200

        # Old password rejected
        assert login(client, 'pw.change.test', 'OldPwdTest1!').status_code == 401
        # New password accepted
        assert login(client, 'pw.change.test', 'NewPwdTest1!!x').status_code == 200


# ═══════════════════════════════════════════════════════════════
# Audit log generation
# ═══════════════════════════════════════════════════════════════
class TestAuditLog:

    def test_login_audited(self, client, seed_data, app):
        before = self._count_logs(app)
        login(client, 'admin.test', ADMIN_PASSWORD)
        after = self._count_logs(app)
        assert after >= before + 1

    def test_book_creation_audited(self, client, seed_data, app):
        before = self._count_logs(app)
        lib = login(client, 'lib.test', LIB_PASSWORD).get_json()['data']['access_token']
        client.post('/api/v1/books', headers=auth_headers(lib), json={
            'isbn': '978-AUD-0001', 'title': 'Audit Test',
            'author': 'X', 'category_id': 901})
        after = self._count_logs(app)
        assert after >= before + 1
        # ADD_BOOK entry exists
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                cnt = conn.execute(text(
                    "SELECT COUNT(*) FROM audit_logs "
                    "WHERE action='ADD_BOOK'")).scalar()
                assert cnt >= 1

    def test_member_creation_audited(self, client, seed_data, app):
        before = self._count_logs(app)
        lib = login(client, 'lib.test', LIB_PASSWORD).get_json()['data']['access_token']
        client.post('/api/v1/members', headers=auth_headers(lib), json={
            'first_name': 'Audit', 'email': 'audit@example.com'})
        after = self._count_logs(app)
        assert after >= before + 1

    def _count_logs(self, app):
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                return conn.execute(
                    text("SELECT COUNT(*) FROM audit_logs")).scalar()
