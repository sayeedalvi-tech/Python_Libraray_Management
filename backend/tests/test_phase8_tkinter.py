"""
backend/tests/test_phase8_tkinter.py
Comprehensive tests for Phase 8: Tkinter Desktop Application.
Verifies API client communication with Flask REST API, all CRUD operations,
circulation workflows, audit trail, and cross-application consistency between
Tkinter and Streamlit backed by MySQL.
"""
import uuid
import pytest
from app.models.employee import Employee
from app.models.book import Book
from app.models.book_copy import BookCopy
from app.models.member import Member
from app.models.loan import Loan
from app.models.fine import Fine
from app.models.fine_payment import FinePayment
from app.services.auth_service import hash_password
from app.services import etl_service
from frontend_tkinter.api_client import APIClient as TkinterAPIClient
from frontend_streamlit.api_client import APIClient as StreamlitAPIClient

ADMIN_PW = "TkinterAdmin!2026"


@pytest.fixture(scope="module")
def tkinter_seed(app):
    """Seed dataset and test admin employee for Phase 8 Tkinter integration tests."""
    with app.app_context():
        from app.extensions import db
        db.create_all()
        etl_service.run_pipeline(
            zip_path="data/raw/merged_library.zip",
            fallback_dir="data",
            triggered_by="tkinter_fixture",
        )

        admin = Employee.query.filter_by(username="tkinter.admin").first()
        if not admin:
            from app.models.branch import Branch
            first_branch = Branch.query.first()
            admin = Employee(
                emp_id="E888",
                emp_name="Tkinter Admin",
                position="Administrator",
                role="admin",
                branch_id=first_branch.branch_id if first_branch else "B001",
                username="tkinter.admin",
                email="tkinter.admin@librarynet.edu",
                password_hash=hash_password(ADMIN_PW),
                status="Active",
                must_change_password=False,
            )
            db.session.add(admin)
            db.session.commit()
    yield


@pytest.fixture
def tk_client(client, tkinter_seed):
    """Adapter Tkinter APIClient communicating via Flask test client."""
    class TkinterTestAdapter(TkinterAPIClient):
        def _request(self, method, endpoint, token=None, params=None, json_data=None, timeout=15):
            headers = self._get_headers(token)
            url = f"/api/v1/{endpoint.lstrip('/')}"
            resp = client.open(
                url,
                method=method,
                headers=headers,
                query_string=params,
                json=json_data,
            )
            try:
                data = resp.get_json()
            except Exception:
                data = resp.data.decode("utf-8")

            if resp.status_code in (200, 201):
                return True, data
            else:
                err_msg = "Unknown error"
                if isinstance(data, dict):
                    err_msg = data.get("error") or data.get("message") or str(data)
                elif isinstance(data, str):
                    err_msg = data
                return False, err_msg

    return TkinterTestAdapter()


@pytest.fixture
def st_client(client, tkinter_seed):
    """Adapter Streamlit APIClient communicating via Flask test client."""
    class StreamlitTestAdapter(StreamlitAPIClient):
        def _request(self, method, endpoint, token=None, params=None, json_data=None):
            headers = self._get_headers(token)
            url = f"/api/v1/{endpoint.lstrip('/')}"
            resp = client.open(
                url,
                method=method,
                headers=headers,
                query_string=params,
                json=json_data,
            )
            try:
                data = resp.get_json()
            except Exception:
                data = resp.data.decode("utf-8")

            if resp.status_code in (200, 201):
                return True, data
            else:
                err_msg = "Unknown error"
                if isinstance(data, dict):
                    err_msg = data.get("error") or data.get("message") or str(data)
                elif isinstance(data, str):
                    err_msg = data
                return False, err_msg

    return StreamlitTestAdapter()


class TestTkinterApplication:
    """Test suite for Phase 8 Tkinter desktop application operations."""

    def test_tkinter_auth_and_session(self, tk_client):
        """Test Tkinter client authentication, JWT token handling, and logout."""
        # 1. Successful Admin Login
        ok, res = tk_client.login("tkinter.admin", ADMIN_PW)
        assert ok is True
        token = res["data"]["access_token"]
        assert token is not None
        emp = res["data"]["employee"]
        assert emp["role"] == "admin"
        assert emp["username"] == "tkinter.admin"

        # 2. Failed Login
        bad_ok, bad_res = tk_client.login("tkinter.admin", "IncorrectPassword")
        assert bad_ok is False

        # 3. Logout
        ok_out, _ = tk_client.logout(token)
        assert ok_out is True

    def test_tkinter_dashboard_and_analytics(self, tk_client):
        """Test Tkinter client fetching dashboard KPIs and embedded chart data."""
        ok, res = tk_client.login("tkinter.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        # Overview KPIs
        o_ok, o_res = tk_client.get_overview_analytics(token)
        assert o_ok is True
        data = o_res["data"]
        assert "catalog" in data
        assert "circulation" in data
        assert "financials" in data
        assert "members" in data
        assert data["catalog"]["total_titles"] > 0

        # Circulation trends for Matplotlib chart
        c_ok, c_res = tk_client.get_circulation_trends(token)
        assert c_ok is True
        assert "monthly_trends" in c_res["data"]

        # Catalog analytics
        cat_ok, cat_res = tk_client.get_catalog_analytics(token)
        assert cat_ok is True
        assert "categories" in cat_res["data"]

        # Member demographics
        m_ok, m_res = tk_client.get_member_analytics(token)
        assert m_ok is True
        assert "status_breakdown" in m_res["data"]
        assert "type_breakdown" in m_res["data"]

        # Fines and payments
        f_ok, f_res = tk_client.get_fines_payments_analytics(token)
        assert f_ok is True
        assert "total_assessed" in f_res["data"] or "total_fines_assessed" in f_res["data"]

    def test_tkinter_book_and_copy_crud(self, tk_client):
        """Test book creation, copy generation, copy status updates, and book editing."""
        ok, res = tk_client.login("tkinter.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        cat_ok, cat_res = tk_client.get_categories(token)
        category_id = cat_res["data"][0]["category_id"] if cat_ok and cat_res["data"] else 1

        # 1. Create Book
        isbn = f"978-TK-{uuid.uuid4().hex[:8]}"
        b_ok, b_res = tk_client.create_book(token, {
            "title": "Tkinter Desktop Book",
            "author": "Tkinter Author",
            "isbn": isbn,
            "category_id": category_id,
            "total_copies": 2,
        })
        assert b_ok is True, f"Create Book failed: {b_res}"
        book_id = b_res["data"]["book_id"]

        # 2. Verify Copies Generated
        c_ok, c_res = tk_client.get_book_copies(token, book_id)
        assert c_ok is True
        copies = c_res["data"]
        assert len(copies) >= 2
        copy_id = copies[0]["copy_id"]

        # 3. Update Copy Status
        u_ok, u_res = tk_client.update_copy_status(token, copy_id, "repair")
        assert u_ok is True
        assert u_res["data"]["status"] == "repair"

        # 4. Update Book
        up_ok, up_res = tk_client.update_book(token, book_id, {"title": "Updated Tkinter Title"})
        assert up_ok is True
        assert up_res["data"]["title"] == "Updated Tkinter Title"

    def test_tkinter_member_management(self, tk_client):
        """Test member registration, lookup, and status toggle."""
        ok, res = tk_client.login("tkinter.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        email = f"tk_member_{uuid.uuid4().hex[:6]}@example.com"
        m_ok, m_res = tk_client.create_member(token, {
            "first_name": "Tkinter",
            "last_name": "User",
            "email": email,
            "phone": "555-0199",
            "membership_type": "Standard",
        })
        assert m_ok is True, f"Error creating member: {m_res}"
        member_id = m_res["data"]["member_id"]

        # Deactivate
        d_ok, d_res = tk_client.deactivate_member(token, member_id)
        assert d_ok is True
        assert d_res["data"]["status"] == "Suspended"

        # Reactivate
        r_ok, r_res = tk_client.reactivate_member(token, member_id)
        assert r_ok is True
        assert r_res["data"]["status"] == "Active"

    def test_tkinter_circulation_and_fines(self, tk_client):
        """Test issuing book, returning book, assessing fine, partial payment, and waiving."""
        ok, res = tk_client.login("tkinter.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        cat_ok, cat_res = tk_client.get_categories(token)
        category_id = cat_res["data"][0]["category_id"] if cat_ok and cat_res["data"] else 1

        # Create book and copy
        b_ok, b_res = tk_client.create_book(token, {
            "title": "Circulation Tkinter Book",
            "author": "Circ Tkinter Author",
            "isbn": f"978-TKC-{uuid.uuid4().hex[:8]}",
            "category_id": category_id,
            "total_copies": 1,
        })
        assert b_ok is True
        book_id = b_res["data"]["book_id"]
        c_ok, c_res = tk_client.get_book_copies(token, book_id)
        copy_id = c_res["data"][0]["copy_id"]

        # Create member
        m_ok, m_res = tk_client.create_member(token, {
            "first_name": "Borrower",
            "last_name": "Tkinter",
            "email": f"borrower_{uuid.uuid4().hex[:6]}@example.com",
            "membership_type": "Student",
        })
        assert m_ok is True
        member_id = m_res["data"]["member_id"]

        # 1. Issue Book
        iss_ok, iss_res = tk_client.issue_book(token, {
            "copy_id": copy_id,
            "member_id": member_id,
            "duration_days": 14,
        })
        assert iss_ok is True
        loan_id = iss_res["data"]["loan_id"]

        # 2. Return Book
        ret_ok, ret_res = tk_client.return_book(token, loan_id)
        assert ret_ok is True
        loan_status = ret_res["data"]["loan"]["status"] if "loan" in ret_res["data"] else ret_res["data"]["status"]
        assert loan_status == "Returned"

        # 3. Assess Fine
        f_ok, f_res = tk_client.create_fine(token, {
            "loan_id": loan_id,
            "fine_amount": 15.0,
            "reason": "Damaged binding",
        })
        assert f_ok is True
        fine_id = f_res["data"]["fine_id"]

        # 4. Partial Payment ($5.00)
        p_ok, p_res = tk_client.record_payment(token, fine_id, 5.0, "Cash")
        assert p_ok is True
        assert float(p_res["data"]["amount_paid"]) == 5.0

        # Check balance
        g_ok, g_res = tk_client.get_fine(token, fine_id)
        assert g_ok is True
        assert g_res["data"]["status"] == "Partially Paid"
        assert float(g_res["data"]["outstanding_amount"]) == 10.0

        # 5. Waive remaining balance
        w_ok, w_res = tk_client.waive_fine(token, fine_id)
        assert w_ok is True
        assert w_res["data"]["status"] == "Waived"

    def test_tkinter_categories_and_branches(self, tk_client):
        """Test category and branch CRUD operations via Tkinter API client."""
        ok, res = tk_client.login("tkinter.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        # Category
        cat_name = f"Genre-{uuid.uuid4().hex[:6]}"
        sec_code = f"S{uuid.uuid4().hex[:4].upper()}"
        c_ok, c_res = tk_client.create_category(token, {"name": cat_name, "section_code": sec_code, "description": "Test genre"})
        assert c_ok is True, f"Error creating category: {c_res}"
        cat_id = c_res["data"]["category_id"]

        up_ok, _ = tk_client.update_category(token, cat_id, {"description": "Updated genre description"})
        assert up_ok is True

        # Branch
        b_id = f"B{uuid.uuid4().hex[:4].upper()}"
        br_ok, br_res = tk_client.create_branch(token, {
            "branch_id": b_id,
            "branch_address": "123 Library Lane",
            "contact_no": "555-1111",
        })
        assert br_ok is True, f"Error creating branch: {br_res}"
        branch_id = br_res["data"]["branch_id"]

        # Verify listed
        b_list_ok, b_list_res = tk_client.get_branches(token)
        assert b_list_ok is True
        assert any(b["branch_id"] == branch_id for b in b_list_res["data"])

    def test_tkinter_audit_history(self, tk_client):
        """Test audit trail query from Tkinter client."""
        ok, res = tk_client.login("tkinter.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        a_ok, a_res = tk_client.get_audit_logs(token, params={"per_page": 10})
        assert a_ok is True
        assert "data" in a_res
        assert len(a_res["data"]) > 0

    def test_cross_application_data_consistency(self, tk_client, st_client, app):
        """
        Verify cross-application consistency between Tkinter, Streamlit, and MySQL:
        1. Tkinter creates Book and Member, and issues a Loan.
        2. Streamlit queries the Loan, verifies details, returns the book, and records a fine payment.
        3. Tkinter reads back the updated Loan and Fine.
        4. MySQL database tables directly queried via SQLAlchemy to verify 100% data consistency.
        """
        # Auth both clients
        tk_ok, tk_res = tk_client.login("tkinter.admin", ADMIN_PW)
        assert tk_ok is True
        tk_token = tk_res["data"]["access_token"]

        st_ok, st_res = st_client.login("tkinter.admin", ADMIN_PW)
        assert st_ok is True
        st_token = st_res["data"]["access_token"]

        # 1. Tkinter creates Book
        cat_ok, cat_res = tk_client.get_categories(tk_token)
        category_id = cat_res["data"][0]["category_id"] if cat_ok and cat_res["data"] else 1

        isbn = f"978-XAPP-{uuid.uuid4().hex[:8]}"
        b_ok, b_res = tk_client.create_book(tk_token, {
            "title": "Cross-App Consistency Book",
            "author": "Unified Author",
            "isbn": isbn,
            "category_id": category_id,
            "total_copies": 1,
        })
        assert b_ok is True
        book_id = b_res["data"]["book_id"]

        c_ok, c_res = tk_client.get_book_copies(tk_token, book_id)
        assert c_ok is True
        copy_id = c_res["data"][0]["copy_id"]

        # Tkinter creates Member
        m_email = f"xapp_{uuid.uuid4().hex[:6]}@librarynet.edu"
        m_ok, m_res = tk_client.create_member(tk_token, {
            "first_name": "CrossApp",
            "last_name": "Tester",
            "email": m_email,
            "membership_type": "Standard",
        })
        assert m_ok is True, f"Error creating member: {m_res}"
        member_id = m_res["data"]["member_id"]

        # Tkinter issues Book
        iss_ok, iss_res = tk_client.issue_book(tk_token, {
            "member_id": member_id,
            "copy_id": copy_id,
            "duration_days": 14,
        })
        assert iss_ok is True
        loan_id = iss_res["data"]["loan_id"]

        # 2. Streamlit queries the Loan created by Tkinter
        st_loan_ok, st_loan_res = st_client.get_loan(st_token, loan_id)
        assert st_loan_ok is True
        assert st_loan_res["data"]["member_id"] == member_id
        assert st_loan_res["data"]["copy_id"] == copy_id
        assert st_loan_res["data"]["status"] in ("Active", "Issued")

        # Streamlit returns the Book
        st_ret_ok, st_ret_res = st_client.return_book(st_token, loan_id)
        assert st_ret_ok is True

        # Tkinter creates a fine on the loan
        tk_fine_ok, tk_fine_res = tk_client.create_fine(tk_token, {
            "loan_id": loan_id,
            "fine_amount": 8.0,
            "reason": "Late return handling fee",
        })
        assert tk_fine_ok is True
        fine_id = tk_fine_res["data"]["fine_id"]

        # Streamlit records full payment for the fine
        st_pay_ok, st_pay_res = st_client.record_payment(st_token, fine_id, 8.0, "Credit Card")
        assert st_pay_ok is True
        assert float(st_pay_res["data"]["amount_paid"]) == 8.0

        # 3. Tkinter reads back the Fine and Loan
        tk_fine_get_ok, tk_fine_get_res = tk_client.get_fine(tk_token, fine_id)
        assert tk_fine_get_ok is True
        assert tk_fine_get_res["data"]["status"] == "Paid"
        assert float(tk_fine_get_res["data"]["outstanding_amount"]) == 0.0

        tk_loan_get_ok, tk_loan_get_res = tk_client.get_loan(tk_token, loan_id)
        assert tk_loan_get_ok is True
        assert tk_loan_get_res["data"]["status"] == "Returned"

        # 4. Direct MySQL verification via SQLAlchemy models
        with app.app_context():
            from app.extensions import db
            db_book = db.session.get(Book, book_id)
            assert db_book is not None
            assert db_book.isbn == isbn
            assert db_book.title == "Cross-App Consistency Book"

            db_copy = db.session.get(BookCopy, copy_id)
            assert db_copy is not None
            assert db_copy.status == "available"

            db_member = db.session.get(Member, member_id)
            assert db_member is not None
            assert db_member.email == m_email

            db_loan = db.session.get(Loan, loan_id)
            assert db_loan is not None
            assert db_loan.status == "Returned"
            assert db_loan.return_date is not None

            db_fine = db.session.get(Fine, fine_id)
            assert db_fine is not None
            assert db_fine.status == "Paid"

            payments = FinePayment.query.filter_by(fine_id=fine_id).all()
            assert len(payments) == 1
            assert float(payments[0].amount_paid) == 8.0
            assert payments[0].payment_method == "Credit Card"
