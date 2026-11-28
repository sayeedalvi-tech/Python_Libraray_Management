"""
frontend_tkinter/views/category_branch_view.py
Dual-tab view for managing Categories and Branches with complete CRUD operations.
"""
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from typing import Any, Dict, List
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import DataTable


class CategoryBranchView(BaseView):
    """Manage library categories and physical branch locations in a tabbed notebook."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="Categories & Branch Locations",
            subtitle="Organize book catalog genres and manage library branch locations",
            **kwargs,
        )
        self._build_tabs()
        self.load_data()

    def _build_tabs(self) -> None:
        self.notebook = ttk.Notebook(self.content_frame)
        self.notebook.pack(fill="both", expand=True)

        # Tab 1: Categories
        self.tab_cat = tk.Frame(self.notebook, bg=COLORS["bg_main"], padx=12, pady=12)
        self.notebook.add(self.tab_cat, text="  📁 Book Categories  ")
        self._build_cat_tab()

        # Tab 2: Branches
        self.tab_branch = tk.Frame(self.notebook, bg=COLORS["bg_main"], padx=12, pady=12)
        self.notebook.add(self.tab_branch, text="  🏛️ Branches  ")
        self._build_branch_tab()

    def _build_cat_tab(self) -> None:
        action_bar = tk.Frame(self.tab_cat, bg=COLORS["bg_main"])
        action_bar.pack(fill="x", pady=(0, 10))

        ttk.Button(action_bar, text="+ Add Category", style="Primary.TButton", command=self._handle_add_cat).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(action_bar, text="✏️  Edit Category", style="Secondary.TButton", command=self._handle_edit_cat).pack(
            side="left", padx=(0, 8)
        )
        if self.auth.is_admin:
            ttk.Button(action_bar, text="🗑️  Delete", style="Danger.TButton", command=self._handle_delete_cat).pack(
                side="right"
            )

        cat_cols = [
            ("category_id", "ID", 70),
            ("name", "Category Name", 200),
            ("section_code", "Section", 90),
            ("description", "Description", 380),
        ]
        self.cat_table = DataTable(self.tab_cat, columns=cat_cols)
        self.cat_table.pack(fill="both", expand=True)

    def _build_branch_tab(self) -> None:
        action_bar = tk.Frame(self.tab_branch, bg=COLORS["bg_main"])
        action_bar.pack(fill="x", pady=(0, 10))

        if self.auth.is_admin:
            ttk.Button(action_bar, text="+ Add Branch", style="Primary.TButton", command=self._handle_add_branch).pack(
                side="left", padx=(0, 8)
            )
            ttk.Button(action_bar, text="✏️  Edit Branch", style="Secondary.TButton", command=self._handle_edit_branch).pack(
                side="left", padx=(0, 8)
            )
            ttk.Button(action_bar, text="🗑️  Delete", style="Danger.TButton", command=self._handle_delete_branch).pack(
                side="right"
            )

        branch_cols = [
            ("branch_id", "Branch ID", 90),
            ("branch_address", "Branch Address", 340),
            ("contact_no", "Contact No", 150),
            ("manager_id", "Manager ID", 100),
            ("employee_count", "Staff Count", 90),
        ]
        self.branch_table = DataTable(self.tab_branch, columns=branch_cols)
        self.branch_table.pack(fill="both", expand=True)

    def load_data(self) -> None:
        token = self.auth.token
        if not token:
            return

        # Load Categories
        def task_cat():
            return self.api.get_categories(token)

        def on_cat(res):
            items = res.get("data", [])
            for item in items:
                if "name" not in item and "category_name" in item:
                    item["name"] = item["category_name"]
            self.cat_table.set_data(items)

        self.run_api_call(task_cat, on_cat)

        # Load Branches
        def task_branch():
            return self.api.get_branches(token)

        def on_branch(res):
            self.branch_table.set_data(res.get("data", []))

        self.run_api_call(task_branch, on_branch)

    def _handle_add_cat(self) -> None:
        name = simpledialog.askstring("Add Category", "Category Name:", parent=self)
        if not name:
            return
        code = simpledialog.askstring("Add Category", "Section Code (e.g. SEC-A):", parent=self) or "SEC-1"
        desc = simpledialog.askstring("Add Category", "Description (optional):", parent=self) or ""

        token = self.auth.token

        def task():
            return self.api.create_category(token, {"name": name.strip(), "section_code": code.strip(), "description": desc.strip()})

        def on_success(res):
            self.banner.show_success("Category created successfully.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_edit_cat(self) -> None:
        sel = self.cat_table.get_selected()
        if not sel:
            messagebox.showinfo("Select Category", "Please select a category to edit.")
            return

        cat_id = sel.get("category_id")
        name = simpledialog.askstring("Edit Category", "New Category Name:", initialvalue=sel.get("category_name"), parent=self)
        if not name:
            return
        desc = simpledialog.askstring("Edit Category", "New Description:", initialvalue=sel.get("description", ""), parent=self) or ""

        token = self.auth.token

        def task():
            return self.api.update_category(token, cat_id, {"category_name": name.strip(), "description": desc.strip()})

        def on_success(res):
            self.banner.show_success("Category updated.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_delete_cat(self) -> None:
        sel = self.cat_table.get_selected()
        if not sel:
            messagebox.showinfo("Select Category", "Please select a category to delete.")
            return

        cat_id = sel.get("category_id")
        if not messagebox.askyesno("Confirm Delete", f"Delete category #{cat_id}?"):
            return

        token = self.auth.token

        def task():
            return self.api.delete_category(token, cat_id)

        def on_success(res):
            self.banner.show_success("Category deleted.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_add_branch(self) -> None:
        b_id = simpledialog.askstring("Add Branch", "Branch ID (max 10 chars, e.g. B005):", parent=self)
        if not b_id:
            return
        addr = simpledialog.askstring("Add Branch", "Branch Address *:", parent=self)
        if not addr:
            return
        contact = simpledialog.askstring("Add Branch", "Contact No *:", parent=self)
        if not contact:
            return

        token = self.auth.token

        def task():
            return self.api.create_branch(token, {
                "branch_id": b_id.strip(),
                "branch_address": addr.strip(),
                "contact_no": contact.strip(),
            })

        def on_success(res):
            self.banner.show_success("Branch created successfully.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_edit_branch(self) -> None:
        sel = self.branch_table.get_selected()
        if not sel:
            messagebox.showinfo("Select Branch", "Please select a branch to edit.")
            return

        branch_id = sel.get("branch_id")
        addr = simpledialog.askstring("Edit Branch", "New Address:", initialvalue=sel.get("branch_address", ""), parent=self)
        if not addr:
            return
        contact = simpledialog.askstring("Edit Branch", "New Contact No:", initialvalue=sel.get("contact_no", ""), parent=self) or ""

        token = self.auth.token

        def task():
            return self.api.update_branch(token, branch_id, {"branch_address": addr.strip(), "contact_no": contact.strip()})

        def on_success(res):
            self.banner.show_success("Branch updated.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_delete_branch(self) -> None:
        sel = self.branch_table.get_selected()
        if not sel:
            messagebox.showinfo("Select Branch", "Please select a branch to delete.")
            return

        branch_id = sel.get("branch_id")
        if not messagebox.askyesno("Confirm Delete", f"Delete branch '{branch_id}'?"):
            return

        token = self.auth.token

        def task():
            return self.api.delete_branch(token, branch_id)

        def on_success(res):
            self.banner.show_success("Branch deleted.")
            self.load_data()

        self.run_api_call(task, on_success)
