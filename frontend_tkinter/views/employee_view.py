"""
frontend_tkinter/views/employee_view.py
Admin-only employee administration view: manage library staff accounts and roles.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Dict, List
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import DataTable, SearchBar
from frontend_tkinter.components.dialogs import EmployeeDialog


class EmployeeView(BaseView):
    """Admin-only view for managing employee accounts, roles, and branch assignments."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="Employee Administration (Admin Only)",
            subtitle="Manage librarian accounts, access privileges, and system roles",
            **kwargs,
        )
        self.branches: List[Dict[str, Any]] = []
        self._build_ui()
        self.load_branches()
        self.load_data()

    def _build_ui(self) -> None:
        self.search_bar = SearchBar(
            self.content_frame,
            on_search=self._handle_search,
            placeholder="Search employees by name or username...",
            on_add=self._handle_add_employee,
            add_text="+ Add Employee",
        )
        self.search_bar.pack(fill="x", pady=(0, 12))

        columns = [
            ("employee_id", "ID", 70),
            ("username", "Username", 140),
            ("full_name", "Full Name", 180),
            ("email", "Email", 220),
            ("role", "Role", 100),
            ("branch_id", "Branch", 90),
            ("is_active", "Active?", 80),
        ]
        self.table = DataTable(self.content_frame, columns=columns)
        self.table.pack(fill="both", expand=True, pady=(0, 12))

        btn_bar = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        btn_bar.pack(fill="x")

        ttk.Button(btn_bar, text="🛡️  Change Role (Admin / Librarian)", style="Secondary.TButton", command=self._handle_change_role).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(btn_bar, text="🚫  Deactivate Employee", style="Secondary.TButton", command=self._handle_deactivate).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(btn_bar, text="🗑️  Delete", style="Danger.TButton", command=self._handle_delete).pack(
            side="right"
        )

    def load_branches(self) -> None:
        token = self.auth.token
        if not token:
            return

        def task():
            return self.api.get_branches(token)

        def on_data(res):
            self.branches = res.get("data", [])

        self.run_api_call(task, on_data)

    def load_data(self, search_query: str = "") -> None:
        token = self.auth.token
        if not token:
            return

        params = {}
        if search_query:
            params["q"] = search_query

        def task():
            return self.api.get_employees(token, search=search_query)

        def on_data(res):
            items = res.get("data", [])
            for item in items:
                fname = item.get("first_name", "")
                lname = item.get("last_name", "")
                item["full_name"] = f"{fname} {lname}".strip()
                item["is_active"] = "Yes" if item.get("is_active", True) else "No"
            self.table.set_data(items)

        self.run_api_call(task, on_data)

    def _handle_search(self, query: str) -> None:
        self.load_data(search_query=query)

    def _handle_add_employee(self) -> None:
        def on_submit(payload):
            token = self.auth.token

            def task():
                return self.api.create_employee(token, payload)

            def on_success(res):
                self.banner.show_success("Employee created successfully.")
                self.load_data()

            self.run_api_call(task, on_success)

        EmployeeDialog(self, self.branches, on_submit=on_submit)

    def _handle_change_role(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            messagebox.showinfo("Select Employee", "Please select an employee.")
            return

        emp_id = sel.get("employee_id")
        current_role = sel.get("role", "librarian").lower()
        new_role = "admin" if current_role == "librarian" else "librarian"

        if not messagebox.askyesno("Change Role", f"Change role of '{sel.get('username')}' to '{new_role}'?"):
            return

        token = self.auth.token

        def task():
            return self.api.update_employee_role(token, emp_id, new_role)

        def on_success(res):
            self.banner.show_success(f"Employee role changed to '{new_role}'.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_deactivate(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            messagebox.showinfo("Select Employee", "Please select an employee.")
            return

        emp_id = sel.get("employee_id")
        token = self.auth.token

        def task():
            return self.api.deactivate_employee(token, emp_id)

        def on_success(res):
            self.banner.show_success(f"Employee #{emp_id} deactivated.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_delete(self) -> None:
        sel = self.table.get_selected()
        if not sel:
            messagebox.showinfo("Select Employee", "Please select an employee to delete.")
            return

        emp_id = sel.get("employee_id")
        if not messagebox.askyesno("Confirm Delete", f"Permanently delete employee #{emp_id}?"):
            return

        token = self.auth.token

        def task():
            return self.api.delete_employee(token, emp_id)

        def on_success(res):
            self.banner.show_success(f"Employee #{emp_id} deleted.")
            self.load_data()

        self.run_api_call(task, on_success)
