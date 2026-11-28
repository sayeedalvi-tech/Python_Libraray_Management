"""
frontend_tkinter/views/member_view.py
Member directory management view: search, add, edit, deactivate, reactivate.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Dict, List
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import DataTable, SearchBar
from frontend_tkinter.components.dialogs import MemberDialog


class MemberView(BaseView):
    """Member directory management view."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="Library Member Directory",
            subtitle="Manage member profiles, membership types, contact details, and account standing",
            **kwargs,
        )
        self._build_ui()
        self.load_data()

    def _build_ui(self) -> None:
        # Search and Add Bar
        self.search_bar = SearchBar(
            self.content_frame,
            on_search=self._handle_search,
            placeholder="Search members by name, email, or phone...",
            on_add=self._handle_add_member,
            add_text="+ Register New Member",
        )
        self.search_bar.pack(fill="x", pady=(0, 12))

        # Data Table
        columns = [
            ("member_id", "ID", 60),
            ("full_name", "Full Name", 180),
            ("email", "Email", 220),
            ("phone", "Phone", 130),
            ("membership_type", "Type", 110),
            ("status", "Status", 100),
            ("expiration_date", "Expiration Date", 120),
        ]
        self.table = DataTable(self.content_frame, columns=columns)
        self.table.pack(fill="both", expand=True, pady=(0, 12))

        # Bottom Action Bar
        btn_bar = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        btn_bar.pack(fill="x")

        self.btn_edit = ttk.Button(btn_bar, text="✏️  Edit Details", style="Secondary.TButton", command=self._handle_edit)
        self.btn_edit.pack(side="left", padx=(0, 8))

        self.btn_toggle_status = ttk.Button(
            btn_bar,
            text="🔄  Toggle Status (Active/Suspended)",
            style="Secondary.TButton",
            command=self._handle_toggle_status,
        )
        self.btn_toggle_status.pack(side="left", padx=(0, 8))

        if self.auth.is_admin:
            self.btn_delete = ttk.Button(btn_bar, text="🗑️  Delete Member", style="Danger.TButton", command=self._handle_delete)
            self.btn_delete.pack(side="right")

    def load_data(self, search_query: str = "") -> None:
        token = self.auth.token
        if not token:
            return

        params = {"per_page": 100}
        if search_query:
            params["q"] = search_query

        def task():
            return self.api.get_members(token, params=params)

        def on_data(res):
            items = res.get("data", [])
            for item in items:
                fname = item.get("first_name", "")
                lname = item.get("last_name", "")
                item["full_name"] = f"{fname} {lname}".strip() or item.get("name", "")
            self.table.set_data(items)

        self.run_api_call(task, on_data)

    def _handle_search(self, query: str) -> None:
        self.load_data(search_query=query)

    def _handle_add_member(self) -> None:
        def on_submit(payload):
            token = self.auth.token

            def task():
                return self.api.create_member(token, payload)

            def on_success(res):
                self.banner.show_success("Member registered successfully.")
                self.load_data()

            self.run_api_call(task, on_success)

        MemberDialog(self, "Register New Member", on_submit=on_submit)

    def _handle_edit(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Member", "Please select a member from the table to edit.")
            return

        def on_submit(payload):
            token = self.auth.token
            member_id = selected.get("member_id")

            def task():
                return self.api.update_member(token, member_id, payload)

            def on_success(res):
                self.banner.show_success(f"Member #{member_id} updated successfully.")
                self.load_data()

            self.run_api_call(task, on_success)

        MemberDialog(self, f"Edit Member #{selected.get('member_id')}", on_submit=on_submit, initial_data=selected)

    def _handle_toggle_status(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Member", "Please select a member to toggle status.")
            return

        member_id = selected.get("member_id")
        current_status = str(selected.get("status", "")).lower()
        token = self.auth.token

        if current_status == "active":
            def task():
                return self.api.deactivate_member(token, member_id)
        else:
            def task():
                return self.api.reactivate_member(token, member_id)

        def on_success(res):
            self.banner.show_success(f"Member #{member_id} status updated successfully.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_delete(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Member", "Please select a member to delete.")
            return

        member_id = selected.get("member_id")
        name = selected.get("full_name")
        if not messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete member #{member_id} ('{name}')?"):
            return

        token = self.auth.token

        def task():
            return self.api.delete_member(token, member_id)

        def on_success(res):
            self.banner.show_success(f"Member #{member_id} deleted successfully.")
            self.load_data()

        self.run_api_call(task, on_success)
