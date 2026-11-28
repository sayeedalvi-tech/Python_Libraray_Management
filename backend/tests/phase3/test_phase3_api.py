"""
Phase 3 tests — Flask REST API: auth, CRUD, role authorization, safety rules.

Fixtures are defined in conftest.py (this directory).
The test DB is dropped+recreated fresh each session via the `fresh_test_db`
autouse fixture in conftest — no leftover data between runs.
"""
import os
import sys
import pytest
from datetime import date, timedelta

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), '..', '..')))

ADMIN_PASSWORD = 'AdminSecret!2026'
LIB_PASSWORD   = 'LibSecret!2026'


# ─────────────────────────────────────────────────────────────────
# Session-scoped baseline data
# ─────────────────────────────────────────────────────────────────
@pytest.fixture(scope='session')
def seed_data(app, fresh_test_db):
    """Insert one branch, one category, one admin and one librarian."""
    from app.extensions import db
    from app.models.branch import Branch
    from app.models.category import Category
    from app.models.employee import Employee
    from app.services.auth_service import hash_password
    with app.app_context():
        # Branch and category first (employees FK-reference branch)
        db.session.add(Branch(branch_id='B901',
                              branch_address='10 API Test St',
                              contact_no='555-0100'))
        db.session.add(Category(category_id=901, name='Sci-Fi',
                                description='Science fiction',
                                section_code='SF9'))
        db.session.flush()   # write branch before employee FKs resolve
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


# ─────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────
def login(client, username, password):
    return client.post('/api/v1/auth/login',
                       json={'username': username, 'password': password})


def auth_headers(token):
    return {'Authorization': f'Bearer {token}'}


def admin_token(client):
    return login(client, 'admin.test',
                 ADMIN_PASSWORD).get_json()['data']['access_token']


def lib_token(client):
    return login(client, 'lib.test',
                 LIB_PASSWORD).get_json()['data']['access_token']


# ═══════════════════════════════════════════════════════════════
# Part A — Authentication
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

    def test_login_wrong_password(self, client, seed_data):
        r = login(client, 'admin.test', 'wrong-password')
        assert r.status_code == 401
        assert r.get_json()['success'] is False

    def test_login_unknown_user(self, client, seed_data):
        r = login(client, 'nobody', 'whatever')
        assert r.status_code == 401

    def test_login_missing_field(self, client, seed_data):
        r = client.post('/api/v1/auth/login', json={'username': ''})
        assert r.status_code == 422

    def test_me_returns_no_password_fields(self, client, seed_data):
        token = admin_token(client)
        r = client.get('/api/v1/auth/me', headers=auth_headers(token))
        assert r.status_code == 200
        data = r.get_json()['data']
        assert data['username'] == 'admin.test'
        assert 'password_hash' not in data
        assert 'password' not in data

    def test_me_requires_token(self, client, seed_data):
        assert client.get('/api/v1/auth/me').status_code == 401

    def test_logout_revokes_token(self, client, seed_data):
        token = admin_token(client)
        h = auth_headers(token)
        assert client.get('/api/v1/auth/me', headers=h).status_code == 200
        assert client.post('/api/v1/auth/logout', headers=h).status_code == 200
        # Revoked token is rejected
        assert client.get('/api/v1/auth/me', headers=h).status_code == 401

    def test_placeholder_hash_blocks_login(self, client, seed_data, app):
        from app.extensions import db
        from app.services.auth_service import hash_password
        from sqlalchemy import text
        with app.app_context():
            cnt = db.session.execute(
                text("SELECT COUNT(*) FROM employees WHERE username='placeholder.e'")
            ).scalar()
            if cnt == 0:
                db.session.execute(text(
                    "INSERT INTO employees (emp_id, emp_name, position, role, "
                    "branch_id, username, email, password_hash, status, "
                    "must_change_password, created_at) VALUES "
                    "('E982','Placeholder','Clerk','librarian','B901',"
                    "'placeholder.e','placeholder.e@lib.edu',:ph,'Active',1,NOW())"
                ), {'ph': hash_password('SomePwd1!')})
                db.session.commit()
        r = login(client, 'placeholder.e', 'SomePwd1!')
        assert r.status_code == 403
        assert 'reset' in r.get_json()['error'].lower()


# ═══════════════════════════════════════════════════════════════
# Part B — Role authorization
# ═══════════════════════════════════════════════════════════════
class TestRoleAuth:

    def test_librarian_cannot_create_employee(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/employees', headers=h,
                        json={'emp_name': 'X', 'position': 'Clerk',
                              'branch_id': 'B901', 'username': 'x.lib',
                              'email': 'x.lib@lib.edu', 'password': 'LongPass1!xx'})
        assert r.status_code == 403

    def test_librarian_cannot_delete_book(self, client, seed_data):
        h = auth_headers(lib_token(client))
        # Create book (allowed for librarian)
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-ROLE-0001', 'title': 'Role Test',
            'author': 'Auth', 'category_id': 901})
        assert r.status_code == 201
        book_id = r.get_json()['data']['book_id']
        # Delete blocked
        assert client.delete(f'/api/v1/books/{book_id}',
                             headers=h).status_code == 403

    def test_admin_can_create_employee(self, client, seed_data):
        h = auth_headers(admin_token(client))
        r = client.post('/api/v1/employees', headers=h,
                        json={'emp_name': 'New Staff', 'position': 'Clerk',
                              'branch_id': 'B901', 'username': 'new.staff',
                              'email': 'new.staff@lib.edu',
                              'password': 'StaffPass1!xyz'})
        assert r.status_code == 201
        data = r.get_json()['data']
        assert 'password_hash' not in data
        assert data['role'] == 'librarian'

    def test_admin_can_promote_role(self, client, seed_data):
        h = auth_headers(admin_token(client))
        r = client.put('/api/v1/employees/E981/role', headers=h,
                       json={'role': 'admin'})
        assert r.status_code == 200
        assert r.get_json()['data']['role'] == 'admin'
        # revert
        client.put('/api/v1/employees/E981/role', headers=h,
                   json={'role': 'librarian'})

    def test_unauthenticated_blocked(self, client, seed_data):
        assert client.get('/api/v1/books').status_code == 401
        assert client.get('/api/v1/members').status_code == 401


# ═══════════════════════════════════════════════════════════════
# Part C — Book CRUD
# ═══════════════════════════════════════════════════════════════
class TestBookCRUD:

    def test_create_book_generates_copies(self, client, seed_data, app):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-CRUD-0001', 'title': 'CRUD Test Book',
            'author': 'Test Author', 'category_id': 901,
            'publication_year': 2020, 'total_copies': 3})
        assert r.status_code == 201
        data = r.get_json()['data']
        assert data['total_copies'] == 3
        assert data['available_copies'] == 3
        # Verify copy rows in MySQL
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                cnt = conn.execute(
                    text("SELECT COUNT(*) FROM book_copies WHERE book_id=:b"),
                    {'b': data['book_id']}).scalar()
            assert cnt == 3

    def test_duplicate_isbn_rejected(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-CRUD-0001', 'title': 'Dup',
            'author': 'X', 'category_id': 901})
        assert r.status_code == 409
        assert 'already exists' in r.get_json()['error']

    def test_nonexistent_category_rejected(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-CRUD-0099', 'title': 'Bad Cat',
            'author': 'X', 'category_id': 99999})
        assert r.status_code == 409

    def test_invalid_isbn_rejected(self, client, seed_data):
        h = auth_headers(lib_token(client))
        # ISBN that is too long (>20 chars) should be rejected by length validation
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': 'THIS-IS-WAY-TOO-LONG-TO-BE-AN-ISBN-IDENTIFIER',
            'title': 'T', 'author': 'A', 'category_id': 901})
        assert r.status_code == 422

    def test_list_paginated(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.get('/api/v1/books?page=1&per_page=5', headers=h)
        assert r.status_code == 200
        body = r.get_json()
        assert 'pagination' in body
        assert body['pagination']['per_page'] == 5
        assert len(body['data']) <= 5

    def test_search_by_title(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.get('/api/v1/books?q=CRUD', headers=h)
        assert r.status_code == 200
        assert any('CRUD' in b['title'] for b in r.get_json()['data'])

    def test_get_by_id(self, client, seed_data):
        h = auth_headers(lib_token(client))
        bid = client.get('/api/v1/books?q=CRUD',
                         headers=h).get_json()['data'][0]['book_id']
        r = client.get(f'/api/v1/books/{bid}', headers=h)
        assert r.status_code == 200

    def test_get_not_found(self, client, seed_data):
        h = auth_headers(lib_token(client))
        assert client.get('/api/v1/books/999999', headers=h).status_code == 404

    def test_update_book(self, client, seed_data):
        h = auth_headers(lib_token(client))
        bid = client.get('/api/v1/books?q=CRUD',
                         headers=h).get_json()['data'][0]['book_id']
        r = client.patch(f'/api/v1/books/{bid}', headers=h,
                         json={'title': 'CRUD Test Book v2'})
        assert r.status_code == 200
        assert r.get_json()['data']['title'] == 'CRUD Test Book v2'

    def test_delete_with_loans_rejected(self, client, seed_data, app):
        h = auth_headers(lib_token(client))
        ah = auth_headers(admin_token(client))
        # Create book + member + loan
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-DEL-0001', 'title': 'Has Loans',
            'author': 'X', 'category_id': 901})
        assert r.status_code == 201
        bid = r.get_json()['data']['book_id']
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'LoanHolder', 'email': 'loanholder@example.com'})
        assert r.status_code == 201
        mid = r.get_json()['data']['member_id']
        # Insert via raw SQL to bypass SA session cache
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.begin() as conn:
                conn.execute(text(
                    "INSERT INTO loans (book_id, member_id, loan_date, due_date, "
                    "status, source) VALUES (:bid, :mid, CURDATE(), "
                    "DATE_ADD(CURDATE(), INTERVAL 14 DAY), 'Active', 'synthetic')"
                ), {'bid': bid, 'mid': mid})
        r = client.delete(f'/api/v1/books/{bid}', headers=ah)
        assert r.status_code == 409

    def test_delete_without_history(self, client, seed_data):
        h = auth_headers(lib_token(client))
        ah = auth_headers(admin_token(client))
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-CLEAN-DEL-01', 'title': 'No History Unique',
            'author': 'X', 'category_id': 901})
        assert r.status_code == 201
        bid = r.get_json()['data']['book_id']
        dr = client.delete(f'/api/v1/books/{bid}', headers=ah)
        assert dr.status_code == 200, (
            f"DELETE /books/{bid} returned {dr.status_code}: {dr.get_json()}")
        assert client.get(f'/api/v1/books/{bid}', headers=h).status_code == 404

    def test_add_copies(self, client, seed_data):
        h = auth_headers(lib_token(client))
        bid = client.get('/api/v1/books?q=CRUD',
                         headers=h).get_json()['data'][0]['book_id']
        r = client.post(f'/api/v1/books/{bid}/copies', headers=h,
                        json={'quantity': 2})
        assert r.status_code == 201
        copies = r.get_json()['data']
        assert len(copies) == 2
        assert all(c['barcode'].startswith('BC-') for c in copies)

    def test_duplicate_barcode_rejected(self, client, seed_data):
        h = auth_headers(lib_token(client))
        bid = client.get('/api/v1/books?q=CRUD',
                         headers=h).get_json()['data'][0]['book_id']
        existing = client.get(f'/api/v1/books/{bid}/copies',
                              headers=h).get_json()['data'][0]['barcode']
        r = client.post(f'/api/v1/books/{bid}/copies', headers=h,
                        json={'quantity': 1, 'barcode': existing})
        assert r.status_code == 409

    def test_update_copy_status(self, client, seed_data):
        h = auth_headers(lib_token(client))
        bid = client.get('/api/v1/books?q=CRUD',
                         headers=h).get_json()['data'][0]['book_id']
        cid = client.get(f'/api/v1/books/{bid}/copies',
                         headers=h).get_json()['data'][0]['copy_id']
        r = client.patch(f'/api/v1/copies/{cid}', headers=h,
                         json={'status': 'repair'})
        assert r.status_code == 200
        assert r.get_json()['data']['status'] == 'repair'
        # restore
        client.patch(f'/api/v1/copies/{cid}', headers=h,
                     json={'status': 'available'})


# ═══════════════════════════════════════════════════════════════
# Part D — Member CRUD
# ═══════════════════════════════════════════════════════════════
class TestMemberCRUD:

    def test_create_member(self, client, seed_data, app):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'API', 'last_name': 'Member',
            'email': 'api.member@example.com',
            'membership_type': 'Student',
            'expiration_date': (date.today() + timedelta(days=365)).isoformat()})
        assert r.status_code == 201
        data = r.get_json()['data']
        assert data['is_eligible_to_borrow'] is True
        # Verify persistence
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                name = conn.execute(
                    text("SELECT first_name FROM members WHERE member_id=:m"),
                    {'m': data['member_id']}).scalar()
            assert name == 'API'

    def test_duplicate_email_rejected(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'Dup', 'email': 'api.member@example.com'})
        assert r.status_code == 409

    def test_invalid_membership_type(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'Bad', 'membership_type': 'VIP'})
        assert r.status_code == 422

    def test_not_found(self, client, seed_data):
        h = auth_headers(lib_token(client))
        assert client.get('/api/v1/members/999999', headers=h).status_code == 404

    def test_list_filter_status(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.get('/api/v1/members?status=Active', headers=h)
        assert r.status_code == 200
        assert all(m['status'] == 'Active' for m in r.get_json()['data'])

    def test_search(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.get('/api/v1/members?q=api.member', headers=h)
        assert r.status_code == 200
        assert len(r.get_json()['data']) >= 1

    def test_update(self, client, seed_data):
        h = auth_headers(lib_token(client))
        mid = client.get('/api/v1/members?q=API',
                         headers=h).get_json()['data'][0]['member_id']
        r = client.patch(f'/api/v1/members/{mid}', headers=h,
                         json={'phone': '555-1234'})
        assert r.status_code == 200
        assert r.get_json()['data']['phone'] == '555-1234'

    def test_deactivate_and_reactivate(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'Suspend', 'email': 'suspend@example.com'})
        mid = r.get_json()['data']['member_id']
        r = client.post(f'/api/v1/members/{mid}/deactivate', headers=h,
                        json={'status': 'Suspended'})
        assert r.status_code == 200
        assert r.get_json()['data']['is_eligible_to_borrow'] is False
        r = client.post(f'/api/v1/members/{mid}/reactivate', headers=h)
        assert r.status_code == 200
        assert r.get_json()['data']['status'] == 'Active'

    def test_deactivate_blocked_with_active_loans(self, client, seed_data, app):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'ActiveLoan', 'email': 'activeloan2@example.com'})
        assert r.status_code == 201
        mid = r.get_json()['data']['member_id']
        # Create a book
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-LOAN-TEST1', 'title': 'Loan Test Book',
            'author': 'X', 'category_id': 901})
        assert r.status_code == 201
        bid = r.get_json()['data']['book_id']
        # Insert an Active loan via raw SQL to bypass SA session cache
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.begin() as conn:
                conn.execute(text(
                    "INSERT INTO loans (book_id, member_id, loan_date, due_date, "
                    "status, source) VALUES (:bid, :mid, CURDATE(), "
                    "DATE_ADD(CURDATE(), INTERVAL 14 DAY), 'Active', 'synthetic')"
                ), {'bid': bid, 'mid': mid})
        # Now deactivate should be blocked
        r = client.post(f'/api/v1/members/{mid}/deactivate', headers=h,
                        json={'status': 'Suspended'})
        assert r.status_code == 409, (
            f"Expected 409 but got {r.status_code}: {r.get_json()}")

    def test_delete_with_loans_rejected(self, client, seed_data, app):
        h = auth_headers(lib_token(client))
        ah = auth_headers(admin_token(client))
        # Create book + member with an active loan via raw SQL
        r = client.post('/api/v1/books', headers=h, json={
            'isbn': '978-MDEL-TEST1', 'title': 'Member Del Test',
            'author': 'X', 'category_id': 901})
        assert r.status_code == 201
        bid = r.get_json()['data']['book_id']
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'MemberDel', 'email': 'memberdel@example.com'})
        assert r.status_code == 201
        mid = r.get_json()['data']['member_id']
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.begin() as conn:
                conn.execute(text(
                    "INSERT INTO loans (book_id, member_id, loan_date, due_date, "
                    "status, source) VALUES (:bid, :mid, CURDATE(), "
                    "DATE_ADD(CURDATE(), INTERVAL 14 DAY), 'Active', 'synthetic')"
                ), {'bid': bid, 'mid': mid})
        assert client.delete(f'/api/v1/members/{mid}',
                             headers=ah).status_code == 409

    def test_delete_without_history(self, client, seed_data):
        h = auth_headers(lib_token(client))
        ah = auth_headers(admin_token(client))
        r = client.post('/api/v1/members', headers=h, json={
            'first_name': 'DeleteMe', 'email': 'deleteme@example.com'})
        mid = r.get_json()['data']['member_id']
        assert client.delete(f'/api/v1/members/{mid}',
                             headers=ah).status_code == 200
        assert client.get(f'/api/v1/members/{mid}',
                          headers=h).status_code == 404


# ═══════════════════════════════════════════════════════════════
# Part E — Category safety
# ═══════════════════════════════════════════════════════════════
class TestCategorySafety:

    def test_category_with_books_not_deleted(self, client, seed_data):
        ah = auth_headers(admin_token(client))
        lh = auth_headers(lib_token(client))
        # Create a book in category 901 to guarantee it's referenced
        r = client.post('/api/v1/books', headers=lh, json={
            'isbn': '978-CATDEL-001', 'title': 'Cat Del Test',
            'author': 'X', 'category_id': 901})
        assert r.status_code == 201
        # Now try to delete the category — must be rejected
        r = client.delete('/api/v1/categories/901', headers=ah)
        assert r.status_code == 409

    def test_unused_category_deleted(self, client, seed_data):
        ah = auth_headers(admin_token(client))
        r = client.post('/api/v1/categories', headers=ah, json={
            'name': 'TempCat', 'section_code': 'TMP'})
        assert r.status_code == 201
        cid = r.get_json()['data']['category_id']
        assert client.delete(f'/api/v1/categories/{cid}',
                             headers=ah).status_code == 200

    def test_duplicate_category_name_rejected(self, client, seed_data):
        ah = auth_headers(admin_token(client))
        r = client.post('/api/v1/categories', headers=ah, json={
            'name': 'Sci-Fi', 'section_code': 'SFX'})
        assert r.status_code == 409

    def test_librarian_cannot_create_category(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.post('/api/v1/categories', headers=h, json={
            'name': 'Nope', 'section_code': 'NO9'})
        assert r.status_code == 403

    def test_librarian_can_read_categories(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.get('/api/v1/categories', headers=h)
        assert r.status_code == 200
        assert len(r.get_json()['data']) >= 1
        # Get by ID — verify the category seeded at id=901 still exists
        ids = [c['category_id'] for c in r.get_json()['data']]
        assert 901 in ids
        assert client.get(f'/api/v1/categories/901', headers=h).status_code == 200


# ═══════════════════════════════════════════════════════════════
# Part F — Branch CRUD
# ═══════════════════════════════════════════════════════════════
class TestBranchCRUD:

    def test_list_branches(self, client, seed_data):
        h = auth_headers(lib_token(client))
        r = client.get('/api/v1/branches', headers=h)
        assert r.status_code == 200
        assert any(b['branch_id'] == 'B901' for b in r.get_json()['data'])

    def test_create_and_update_branch(self, client, seed_data):
        ah = auth_headers(admin_token(client))
        r = client.post('/api/v1/branches', headers=ah, json={
            'branch_id': 'B902', 'branch_address': '20 New St',
            'contact_no': '555-0200'})
        assert r.status_code == 201
        r = client.patch('/api/v1/branches/B902', headers=ah,
                         json={'contact_no': '555-0201'})
        assert r.status_code == 200
        assert r.get_json()['data']['contact_no'] == '555-0201'

    def test_branch_with_employees_not_deleted(self, client, seed_data):
        ah = auth_headers(admin_token(client))
        assert client.delete('/api/v1/branches/B901',
                             headers=ah).status_code == 409

    def test_empty_branch_deleted(self, client, seed_data):
        ah = auth_headers(admin_token(client))
        assert client.delete('/api/v1/branches/B902',
                             headers=ah).status_code == 200


# ═══════════════════════════════════════════════════════════════
# Part G — Employee safety
# ═══════════════════════════════════════════════════════════════
class TestEmployeeSafety:

    def test_password_never_in_response(self, client, seed_data):
        ah = auth_headers(admin_token(client))
        for emp in client.get('/api/v1/employees',
                              headers=ah).get_json()['data']:
            assert 'password_hash' not in emp
            assert 'password' not in emp

    def test_duplicate_username_rejected(self, client, seed_data):
        ah = auth_headers(admin_token(client))
        r = client.post('/api/v1/employees', headers=ah,
                        json={'emp_name': 'Dup', 'position': 'Clerk',
                              'branch_id': 'B901', 'username': 'admin.test',
                              'email': 'unique2@lib.edu',
                              'password': 'LongPass1!xx'})
        assert r.status_code == 409

    def test_change_own_password(self, client, seed_data, app):
        """An employee can change their own password via PATCH /me/password."""
        from app.extensions import db
        from app.models.employee import Employee
        from app.services.auth_service import hash_password
        from sqlalchemy import text
        with app.app_context():
            # Use raw SQL count to bypass SA identity map
            cnt = db.session.execute(
                text("SELECT COUNT(*) FROM employees WHERE username='pw.change'")
            ).scalar()
            if cnt == 0:
                db.session.add(Employee(
                    emp_id='E990', emp_name='PW Change', position='Clerk',
                    role='librarian', branch_id='B901', username='pw.change',
                    email='pw.change@lib.edu',
                    password_hash=hash_password('OldPwd1!'),
                    status='Active', must_change_password=False,
                ))
                db.session.commit()

        r = login(client, 'pw.change', 'OldPwd1!')
        assert r.status_code == 200, f"Login failed: {r.get_json()}"
        token = r.get_json()['data']['access_token']
        r = client.patch('/api/v1/employees/me/password',
                         headers=auth_headers(token),
                         json={'current_password': 'OldPwd1!',
                               'new_password': 'NewPwd1!!xyz'})
        assert r.status_code == 200
        assert login(client, 'pw.change', 'OldPwd1!').status_code == 401
        assert login(client, 'pw.change', 'NewPwd1!!xyz').status_code == 200


# ═══════════════════════════════════════════════════════════════
# Part H — Audit log generation
# ═══════════════════════════════════════════════════════════════
class TestAuditLog:

    def _count_logs(self, app):
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                return conn.execute(
                    text("SELECT COUNT(*) FROM audit_logs")).scalar()

    def test_login_audited(self, client, seed_data, app):
        before = self._count_logs(app)
        login(client, 'admin.test', ADMIN_PASSWORD)
        assert self._count_logs(app) >= before + 1

    def test_add_book_audited(self, client, seed_data, app):
        h = auth_headers(lib_token(client))
        client.post('/api/v1/books', headers=h, json={
            'isbn': '978-AUD-0001', 'title': 'Audit Test',
            'author': 'X', 'category_id': 901})
        with app.app_context():
            from app.extensions import db
            from sqlalchemy import text
            with db.engine.connect() as conn:
                cnt = conn.execute(
                    text("SELECT COUNT(*) FROM audit_logs "
                         "WHERE action='ADD_BOOK'")).scalar()
            assert cnt >= 1

    def test_create_member_audited(self, client, seed_data, app):
        before = self._count_logs(app)
        h = auth_headers(lib_token(client))
        client.post('/api/v1/members', headers=h, json={
            'first_name': 'AuditMember', 'email': 'auditmember@example.com'})
        assert self._count_logs(app) >= before + 1
