"""
backend/tests/test_phase7_streamlit.py
Tests verifying the Streamlit application layer, API client communication with Flask REST API,
JWT session lifecycle, RBAC view controls, and MySQL persistence via REST operations.
"""
import pytest
from app.models.employee import Employee
from app.services.auth_service import hash_password
from app.services import etl_service
from frontend_streamlit.api_client import APIClient

ADMIN_PW = "StreamlitAdmin!2026"


@pytest.fixture(scope="module")
def streamlit_seed(app):
    """Seed dataset and test admin employee for Phase 7 Streamlit integration tests."""
    with app.app_context():
        from app.extensions import db
        db.create_all()
        etl_service.run_pipeline(
            zip_path="data/raw/merged_library.zip",
            fallback_dir="data",
            triggered_by="streamlit_fixture",
        )

        admin = Employee.query.filter_by(username="streamlit.admin").first()
        if not admin:
            from app.models.branch import Branch
            first_branch = Branch.query.first()
            admin = Employee(
                emp_id="E777",
                emp_name="Streamlit Admin",
                position="Administrator",
                role="admin",
                branch_id=first_branch.branch_id if first_branch else "B001",
                username="streamlit.admin",
                email="streamlit.admin@librarynet.edu",
                password_hash=hash_password(ADMIN_PW),
                status="Active",
                must_change_password=False,
            )
            db.session.add(admin)
            db.session.commit()
    yield


@pytest.fixture
def api_test_client(client, streamlit_seed):
    """
    Adapter APIClient pointing requests to the pytest Flask test client
    so API client methods can be tested end-to-end against the live Flask app and MySQL test database.
    """
    class FlaskTestAdapterClient(APIClient):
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

    return FlaskTestAdapterClient()


class TestStreamlitIntegration:
    """Test APIClient and state operations against MySQL backend."""

    def test_auth_login_and_logout(self, api_test_client):
        # Admin login
        ok, res = api_test_client.login("streamlit.admin", ADMIN_PW)
        assert ok is True
        token = res["data"]["access_token"]
        assert token is not None
        assert res["data"]["employee"]["role"] == "admin"

        # Logout
        ok_out, _ = api_test_client.logout(token)
        assert ok_out is True

        # Bad login
        bad_ok, bad_res = api_test_client.login("streamlit.admin", "WrongPassword")
        assert bad_ok is False

    def test_analytics_endpoints(self, api_test_client):
        ok, res = api_test_client.login("streamlit.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        # Overview - returns catalog/circulation/financials/provenance_breakdown
        o_ok, o_res = api_test_client.get_overview_analytics(token)
        assert o_ok is True
        assert "catalog" in o_res["data"]
        assert "circulation" in o_res["data"]
        assert "financials" in o_res["data"]

        # Circulation trends
        c_ok, c_res = api_test_client.get_circulation_trends(token)
        assert c_ok is True
        assert "monthly_trends" in c_res["data"]

        # Catalog - returns categories/top_authors/top_borrowed_books/chart
        cat_ok, cat_res = api_test_client.get_catalog_analytics(token)
        assert cat_ok is True
        assert "categories" in cat_res["data"]
        assert "top_authors" in cat_res["data"]

        # Members - returns total_members, status_breakdown, type_breakdown, borrower_penetration_pct
        m_ok, m_res = api_test_client.get_member_analytics(token)
        assert m_ok is True
        assert "status_breakdown" in m_res["data"]
        assert "type_breakdown" in m_res["data"]

        # Fines
        f_ok, f_res = api_test_client.get_fines_payments_analytics(token)
        assert f_ok is True
        assert "total_assessed" in f_res["data"] or "total_fines_assessed" in f_res["data"]

        # Data quality
        dq_ok, dq_res = api_test_client.get_data_quality_analytics(token)
        assert dq_ok is True
        assert "source_provenance" in dq_res["data"] or "provenance" in dq_res["data"]

    def test_book_and_copy_crud_workflow(self, api_test_client):
        ok, res = api_test_client.login("streamlit.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        # Fetch an existing category
        cat_ok, cat_res = api_test_client.get_categories(token)
        category_id = cat_res["data"][0]["category_id"] if cat_ok and cat_res["data"] else 1

        # 1. Create a book
        import uuid
        isbn = f"978-ST-{uuid.uuid4().hex[:8]}"
        book_payload = {
            "title": "Streamlit Test Book",
            "author": "Streamlit Author",
            "isbn": isbn,
            "category_id": category_id,
            "total_copies": 2,
        }
        b_ok, b_res = api_test_client.create_book(token, book_payload)
        assert b_ok is True, f"Error: {b_res}"
        book_id = b_res["data"]["book_id"]

        # 2. Verify book in list
        list_ok, list_res = api_test_client.get_books(token, {"q": "Streamlit Test Book"})
        assert list_ok is True
        assert any(b["book_id"] == book_id for b in list_res["data"])

        # 3. Verify copies generated
        c_ok, c_res = api_test_client.get_book_copies(token, book_id)
        assert c_ok is True
        copies = c_res["data"]
        assert len(copies) >= 2
        copy_id = copies[0]["copy_id"]

        # 4. Update copy status (enum: available, on_loan, retired, lost, repair)
        u_ok, u_res = api_test_client.update_copy_status(token, copy_id, "repair")
        assert u_ok is True
        assert u_res["data"]["status"] == "repair"

        # 5. Update book details
        up_ok, up_res = api_test_client.update_book(token, book_id, {"title": "Updated Streamlit Title"})
        assert up_ok is True
        assert up_res["data"]["title"] == "Updated Streamlit Title"

    def test_circulation_and_fine_workflow(self, api_test_client):
        ok, res = api_test_client.login("streamlit.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        # Fetch an existing category
        cat_ok, cat_res = api_test_client.get_categories(token)
        category_id = cat_res["data"][0]["category_id"] if cat_ok and cat_res["data"] else 1

        # Create fresh book and member for circulation test
        import uuid
        isbn = f"978-CIRC-{uuid.uuid4().hex[:8]}"
        b_ok, b_res = api_test_client.create_book(token, {
            "title": "Circulation Test Book",
            "author": "Circ Author",
            "isbn": isbn,
            "category_id": category_id,
            "total_copies": 1,
        })
        assert b_ok is True, f"Error creating book: {b_res}"
        book_id = b_res["data"]["book_id"]
        c_ok, c_res = api_test_client.get_book_copies(token, book_id)
        copy_id = c_res["data"][0]["copy_id"]

        email = f"circ_{uuid.uuid4().hex[:6]}@example.com"
        m_ok, m_res = api_test_client.create_member(token, {
            "first_name": "CircTest",
            "last_name": "Member",
            "email": email,
            "membership_type": "Student",
        })
        assert m_ok is True, f"Error creating member: {m_res}"
        member_id = m_res["data"]["member_id"]

        # 1. Issue Book
        iss_ok, iss_res = api_test_client.issue_book(token, {
            "copy_id": copy_id,
            "member_id": member_id,
        })
        assert iss_ok is True
        loan_id = iss_res["data"]["loan_id"]

        # 2. Return Book - response is {"loan": {...}, "fine": null/obj}
        ret_ok, ret_res = api_test_client.return_book(token, loan_id)
        assert ret_ok is True
        assert ret_res["data"]["loan"]["status"] == "Returned"

        # 3. Assess Manual Fine
        f_ok, f_res = api_test_client.create_fine(token, {
            "loan_id": loan_id,
            "fine_amount": 10.0,
            "reason": "Damaged cover page",
        })
        assert f_ok is True
        fine_id = f_res["data"]["fine_id"]

        # 4. Partial Payment
        p_ok, p_res = api_test_client.record_payment(token, fine_id, 4.0, "Cash")
        assert p_ok is True
        assert float(p_res["data"]["amount_paid"]) == 4.0

        # Check fine status
        g_ok, g_res = api_test_client.get_fine(token, fine_id)
        assert g_ok is True
        assert g_res["data"]["status"] == "Partially Paid"
        assert float(g_res["data"]["outstanding_amount"]) == 6.0

        # 5. Waive remaining
        w_ok, w_res = api_test_client.waive_fine(token, fine_id)
        assert w_ok is True
        assert w_res["data"]["status"] == "Waived"

    def test_audit_logs_endpoint(self, api_test_client):
        ok, res = api_test_client.login("streamlit.admin", ADMIN_PW)
        token = res["data"]["access_token"]

        a_ok, a_res = api_test_client.get_audit_logs(token, {"per_page": 5})
        assert a_ok is True
        assert "data" in a_res
        assert len(a_res["data"]) > 0
        assert "action" in a_res["data"][0]
