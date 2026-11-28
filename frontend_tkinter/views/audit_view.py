"""
frontend_tkinter/views/audit_view.py
Audit history trail viewer with pagination and entity filtering.
"""
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import DataTable


class AuditView(BaseView):
    """View system-wide immutable audit trail logs recorded for critical operations."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="System Audit History",
            subtitle="Immutable activity ledger tracking book issues, returns, payments, and administrative actions",
            **kwargs,
        )
        self.page = 1
        self.per_page = 50
        self._build_ui()
        self.load_data()

    def _build_ui(self) -> None:
        # Filter & Paging Bar
        top_bar = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        top_bar.pack(fill="x", pady=(0, 12))

        tk.Label(top_bar, text="Filter Table:", font=FONTS["heading"], bg=COLORS["bg_main"]).pack(
            side="left", padx=(0, 6)
        )
        self.var_table = tk.StringVar(value="All")
        tables = ["All", "loans", "fines", "fine_payments", "books", "members", "employees"]
        cb = ttk.Combobox(top_bar, textvariable=self.var_table, values=tables, state="readonly", width=14)
        cb.pack(side="left", padx=(0, 10))
        cb.bind("<<ComboboxSelected>>", lambda e: self._reset_and_load())

        # Pagination controls
        self.btn_prev = ttk.Button(top_bar, text="◀ Previous", style="Secondary.TButton", command=self._prev_page)
        self.btn_prev.pack(side="right")

        self.lbl_page = tk.Label(
            top_bar, text=f"Page {self.page}", font=FONTS["body_bold"], bg=COLORS["bg_main"], fg=COLORS["text_primary"]
        )
        self.lbl_page.pack(side="right", padx=10)

        self.btn_next = ttk.Button(top_bar, text="Next ▶", style="Secondary.TButton", command=self._next_page)
        self.btn_next.pack(side="right")

        # Data Table
        columns = [
            ("log_id", "ID", 60),
            ("action", "Action", 100),
            ("target_table", "Target Table", 120),
            ("target_id", "Record ID", 80),
            ("performed_by", "User", 100),
            ("created_at", "Timestamp", 150),
            ("details", "Details", 400),
        ]
        self.table = DataTable(self.content_frame, columns=columns)
        self.table.pack(fill="both", expand=True)

    def _reset_and_load(self) -> None:
        self.page = 1
        self.load_data()

    def _prev_page(self) -> None:
        if self.page > 1:
            self.page -= 1
            self.load_data()

    def _next_page(self) -> None:
        self.page += 1
        self.load_data()

    def load_data(self) -> None:
        token = self.auth.token
        if not token:
            return

        params: Dict[str, Any] = {"page": self.page, "per_page": self.per_page}
        tbl = self.var_table.get()
        if tbl != "All":
            params["table_name"] = tbl

        self.lbl_page.config(text=f"Page {self.page}")

        def task():
            return self.api.get_audit_logs(token, params=params)

        def on_data(res):
            items = res.get("data", [])
            for item in items:
                # Format details dict if necessary
                d = item.get("details")
                if isinstance(d, dict):
                    item["details"] = str(d)
            self.table.set_data(items)
            self.btn_prev.state(["!disabled"] if self.page > 1 else ["disabled"])

        self.run_api_call(task, on_data)
