"""
frontend_tkinter/api_client.py
HTTP API client for communicating exclusively with the Flask REST API via requests.
"""
import requests
from typing import Any, Dict, Optional, Tuple, Union
from frontend_tkinter.config import API_BASE_URL


class APIClient:
    """Encapsulates all REST calls to the backend Flask API using requests."""

    def __init__(self, base_url: str = API_BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()

    def _get_headers(self, token: Optional[str] = None) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _request(
        self,
        method: str,
        endpoint: str,
        token: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        timeout: int = 15,
    ) -> Tuple[bool, Union[Dict[str, Any], list, str]]:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        headers = self._get_headers(token)

        try:
            resp = self.session.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=json_data,
                timeout=timeout,
            )
            try:
                data = resp.json()
            except Exception:
                data = resp.text

            if resp.status_code in (200, 201):
                return True, data
            else:
                err_msg = "Unknown error"
                if isinstance(data, dict):
                    err_msg = data.get("error") or data.get("message") or str(data)
                elif isinstance(data, str):
                    err_msg = data
                return False, err_msg
        except requests.exceptions.ConnectionError:
            return False, "Cannot connect to Flask API server. Make sure it is running on http://127.0.0.1:5000"
        except requests.exceptions.Timeout:
            return False, "Request timed out waiting for Flask API response."
        except Exception as e:
            return False, str(e)

    # ── Auth Endpoints ───────────────────────────────────────────────
    def login(self, username: str, password: str):
        return self._request("POST", "/auth/login", json_data={"username": username, "password": password})

    def logout(self, token: str):
        return self._request("POST", "/auth/logout", token=token)

    def change_password(self, token: str, old_password: str, new_password: str):
        return self._request(
            "PATCH",
            "/employees/me/password",
            token=token,
            json_data={"old_password": old_password, "new_password": new_password},
        )

    # ── Analytics Endpoints ──────────────────────────────────────────
    def get_overview_analytics(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/analytics/overview", token=token, params=params)

    def get_circulation_trends(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/analytics/circulation-trends", token=token, params=params)

    def get_catalog_analytics(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/analytics/catalog", token=token, params=params)

    def get_member_analytics(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/analytics/members", token=token, params=params)

    def get_fines_payments_analytics(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/analytics/fines-payments", token=token, params=params)

    def get_data_quality_analytics(self, token: str):
        return self._request("GET", "/analytics/data-quality", token=token)

    # ── Books & Copies Endpoints ─────────────────────────────────────
    def get_books(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/books", token=token, params=params)

    def get_book(self, token: str, book_id: int):
        return self._request("GET", f"/books/{book_id}", token=token)

    def create_book(self, token: str, data: Dict[str, Any]):
        return self._request("POST", "/books", token=token, json_data=data)

    def update_book(self, token: str, book_id: int, data: Dict[str, Any]):
        return self._request("PATCH", f"/books/{book_id}", token=token, json_data=data)

    def delete_book(self, token: str, book_id: int):
        return self._request("DELETE", f"/books/{book_id}", token=token)

    def get_book_copies(self, token: str, book_id: int):
        return self._request("GET", f"/books/{book_id}/copies", token=token)

    def add_book_copies(self, token: str, book_id: int, quantity: int = 1, barcode: Optional[str] = None):
        return self._request(
            "POST", f"/books/{book_id}/copies", token=token, json_data={"quantity": quantity, "barcode": barcode}
        )

    def get_copy(self, token: str, copy_id: int):
        return self._request("GET", f"/copies/{copy_id}", token=token)

    def update_copy_status(self, token: str, copy_id: int, status: str):
        return self._request("PATCH", f"/copies/{copy_id}", token=token, json_data={"status": status})

    # ── Members Endpoints ────────────────────────────────────────────
    def get_members(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/members", token=token, params=params)

    def get_member(self, token: str, member_id: int):
        return self._request("GET", f"/members/{member_id}", token=token)

    def create_member(self, token: str, data: Dict[str, Any]):
        return self._request("POST", "/members", token=token, json_data=data)

    def update_member(self, token: str, member_id: int, data: Dict[str, Any]):
        return self._request("PATCH", f"/members/{member_id}", token=token, json_data=data)

    def deactivate_member(self, token: str, member_id: int):
        return self._request("POST", f"/members/{member_id}/deactivate", token=token)

    def reactivate_member(self, token: str, member_id: int):
        return self._request("POST", f"/members/{member_id}/reactivate", token=token)

    def delete_member(self, token: str, member_id: int):
        return self._request("DELETE", f"/members/{member_id}", token=token)

    # ── Loans / Circulation Endpoints ────────────────────────────────
    def get_loans(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/loans", token=token, params=params)

    def get_loan(self, token: str, loan_id: int):
        return self._request("GET", f"/loans/{loan_id}", token=token)

    def issue_book(self, token: str, data: Dict[str, Any]):
        return self._request("POST", "/loans/issue", token=token, json_data=data)

    def return_book(self, token: str, loan_id: int, return_date: Optional[str] = None):
        payload = {}
        if return_date:
            payload["return_date"] = return_date
        return self._request("POST", f"/loans/{loan_id}/return", token=token, json_data=payload)

    # ── Fines & Payments Endpoints ───────────────────────────────────
    def get_fines(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/fines", token=token, params=params)

    def get_fine(self, token: str, fine_id: int):
        return self._request("GET", f"/fines/{fine_id}", token=token)

    def create_fine(self, token: str, data: Dict[str, Any]):
        return self._request("POST", "/fines", token=token, json_data=data)

    def update_fine(self, token: str, fine_id: int, fine_amount: float):
        return self._request("PATCH", f"/fines/{fine_id}", token=token, json_data={"fine_amount": fine_amount})

    def waive_fine(self, token: str, fine_id: int):
        return self._request("POST", f"/fines/{fine_id}/waive", token=token)

    def record_payment(self, token: str, fine_id: int, amount_paid: float, payment_method: str = "Cash"):
        return self._request(
            "POST",
            f"/fines/{fine_id}/payments",
            token=token,
            json_data={"amount_paid": amount_paid, "payment_method": payment_method},
        )

    def void_payment(self, token: str, payment_id: int):
        return self._request("POST", f"/fines/payments/{payment_id}/void", token=token)

    def get_fine_config(self, token: str):
        return self._request("GET", "/fines/config", token=token)

    def update_fine_config(self, token: str, fine_per_day: float):
        return self._request("PATCH", "/fines/config", token=token, json_data={"fine_per_day": fine_per_day})

    # ── Categories & Branches Endpoints ──────────────────────────────
    def get_categories(self, token: str, search: Optional[str] = None):
        params = {"q": search} if search else None
        return self._request("GET", "/categories", token=token, params=params)

    def create_category(self, token: str, data: Dict[str, Any]):
        return self._request("POST", "/categories", token=token, json_data=data)

    def update_category(self, token: str, category_id: int, data: Dict[str, Any]):
        return self._request("PATCH", f"/categories/{category_id}", token=token, json_data=data)

    def delete_category(self, token: str, category_id: int):
        return self._request("DELETE", f"/categories/{category_id}", token=token)

    def get_branches(self, token: str):
        return self._request("GET", "/branches", token=token)

    def create_branch(self, token: str, data: Dict[str, Any]):
        return self._request("POST", "/branches", token=token, json_data=data)

    def update_branch(self, token: str, branch_id: str, data: Dict[str, Any]):
        return self._request("PATCH", f"/branches/{branch_id}", token=token, json_data=data)

    def delete_branch(self, token: str, branch_id: str):
        return self._request("DELETE", f"/branches/{branch_id}", token=token)

    # ── Employee Admin Endpoints ─────────────────────────────────────
    def get_employees(self, token: str, search: Optional[str] = None, status: Optional[str] = None):
        params = {}
        if search:
            params["q"] = search
        if status:
            params["status"] = status
        return self._request("GET", "/employees", token=token, params=params)

    def create_employee(self, token: str, data: Dict[str, Any]):
        return self._request("POST", "/employees", token=token, json_data=data)

    def update_employee(self, token: str, emp_id: str, data: Dict[str, Any]):
        return self._request("PATCH", f"/employees/{emp_id}", token=token, json_data=data)

    def update_employee_role(self, token: str, emp_id: str, role: str):
        return self._request("PUT", f"/employees/{emp_id}/role", token=token, json_data={"role": role})

    def deactivate_employee(self, token: str, emp_id: str):
        return self._request("POST", f"/employees/{emp_id}/deactivate", token=token)

    def delete_employee(self, token: str, emp_id: str):
        return self._request("DELETE", f"/employees/{emp_id}", token=token)

    # ── Audit History Endpoint ───────────────────────────────────────
    def get_audit_logs(self, token: str, params: Optional[Dict[str, Any]] = None):
        return self._request("GET", "/audit", token=token, params=params)


# Default singleton instance
api_client = APIClient()
