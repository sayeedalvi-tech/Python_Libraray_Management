"""
frontend_tkinter/views/loan_view.py
Active and overdue circulation loans monitor with status filtering and quick return.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Dict, List
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import DataTable


class LoanView(BaseView):
    """Monitor all active, overdue, and returned circulation loans."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="Circulation Loans Monitor",
            subtitle="Track active, overdue, and returned book loans with quick return processing",
            **kwargs,
        )
        self._build_ui()
        self.load_data()

    def _build_ui(self) -> None:
        # Filter Bar
        filter_bar = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        filter_bar.pack(fill="x", pady=(0, 12))

        tk.Label(filter_bar, text="Filter Status:", font=FONTS["heading"], bg=COLORS["bg_main"]).pack(
            side="left", padx=(0, 8)
        )
        self.var_status = tk.StringVar(value="All")
        statuses = ["All", "Issued", "Overdue", "Returned"]
        cb_status = ttk.Combobox(filter_bar, textvariable=self.var_status, values=statuses, state="readonly", width=14)
        cb_status.pack(side="left", padx=(0, 10))
        cb_status.bind("<<ComboboxSelected>>", lambda e: self.load_data())

        ttk.Button(filter_bar, text="Apply Filter", style="Secondary.TButton", command=self.load_data).pack(
            side="left", padx=(0, 10)
        )

        self.btn_quick_return = ttk.Button(
            filter_bar,
            text="📥  Return Selected Book",
            style="Primary.TButton",
            command=self._handle_quick_return,
        )
        self.btn_quick_return.pack(side="right")

        # Data Table
        columns = [
            ("loan_id", "Loan ID", 70),
            ("member_name", "Borrower", 180),
            ("book_title", "Book Title", 260),
            ("copy_id", "Copy ID", 70),
            ("status", "Status", 90),
            ("issue_date", "Issue Date", 110),
            ("due_date", "Due Date", 110),
            ("return_date", "Return Date", 110),
            ("is_overdue", "Overdue?", 80),
        ]
        self.table = DataTable(self.content_frame, columns=columns)
        self.table.pack(fill="both", expand=True)

    def load_data(self) -> None:
        token = self.auth.token
        if not token:
            return

        params: Dict[str, Any] = {"per_page": 100}
        stat = self.var_status.get()
        if stat == "Overdue":
            params["overdue_only"] = "true"
        elif stat in ("Issued", "Returned"):
            params["status"] = stat

        def task():
            return self.api.get_loans(token, params=params)

        def on_data(res):
            items = res.get("data", [])
            for item in items:
                mem = item.get("member")
                if isinstance(mem, dict):
                    fname = mem.get("first_name", "")
                    lname = mem.get("last_name", "")
                    item["member_name"] = f"{fname} {lname}".strip() or mem.get("name", "")
                copy_obj = item.get("copy")
                if isinstance(copy_obj, dict):
                    book = copy_obj.get("book")
                    if isinstance(book, dict):
                        item["book_title"] = book.get("title", "")
                item["is_overdue"] = "YES" if item.get("is_overdue") else "No"
            self.table.set_data(items)

        self.run_api_call(task, on_data)

    def _handle_quick_return(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Loan", "Please select an active loan to return.")
            return

        loan_id = selected.get("loan_id")
        current_status = selected.get("status")
        if current_status == "Returned":
            messagebox.showinfo("Already Returned", f"Loan #{loan_id} has already been returned.")
            return

        if not messagebox.askyesno("Confirm Return", f"Return book for Loan #{loan_id}?"):
            return

        token = self.auth.token

        def task():
            return self.api.return_book(token, loan_id)

        def on_success(res):
            self.banner.show_success(f"Loan #{loan_id} returned successfully.")
            self.load_data()

        self.run_api_call(task, on_success)
