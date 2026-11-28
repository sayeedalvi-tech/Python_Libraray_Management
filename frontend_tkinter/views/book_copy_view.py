"""
frontend_tkinter/views/book_copy_view.py
Book copy inventory view: inspect physical copies, add new copies, update status.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Dict, List, Optional
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import DataTable


class BookCopyView(BaseView):
    """View individual physical copies for books and manage operational status."""

    def __init__(self, parent, initial_book_id: Optional[int] = None, **kwargs):
        super().__init__(
            parent,
            title="Book Copy Inventory Management",
            subtitle="Track physical barcode copies, condition, maintenance and loan status",
            **kwargs,
        )
        self.selected_book_id = initial_book_id
        self._build_ui()
        self.load_data()

    def _build_ui(self) -> None:
        # Top Selector Row
        top_bar = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        top_bar.pack(fill="x", pady=(0, 12))

        tk.Label(top_bar, text="Book ID Filter:", font=FONTS["heading"], bg=COLORS["bg_main"]).pack(
            side="left", padx=(0, 6)
        )
        self.var_book_id = tk.StringVar(value=str(self.selected_book_id) if self.selected_book_id else "")
        entry_id = ttk.Entry(top_bar, textvariable=self.var_book_id, width=12)
        entry_id.pack(side="left", padx=(0, 8))
        entry_id.bind("<Return>", lambda e: self._handle_filter())

        ttk.Button(top_bar, text="Filter Copies", style="Primary.TButton", command=self._handle_filter).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(top_bar, text="Show All Copies", style="Secondary.TButton", command=self._handle_show_all).pack(
            side="left", padx=(0, 12)
        )

        ttk.Button(top_bar, text="+ Add New Copy", style="Primary.TButton", command=self._handle_add_copy).pack(
            side="right"
        )

        # Data Table
        columns = [
            ("copy_id", "Copy ID", 80),
            ("book_id", "Book ID", 80),
            ("book_title", "Book Title", 300),
            ("barcode", "Barcode", 160),
            ("status", "Status", 120),
            ("condition", "Condition", 120),
        ]
        self.table = DataTable(self.content_frame, columns=columns)
        self.table.pack(fill="both", expand=True, pady=(0, 12))

        # Bottom Actions: Status update
        action_bar = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        action_bar.pack(fill="x")

        tk.Label(action_bar, text="Set Selected Copy Status:", font=FONTS["heading"], bg=COLORS["bg_main"]).pack(
            side="left", padx=(0, 8)
        )

        self.var_new_status = tk.StringVar(value="available")
        statuses = ["available", "repair", "lost", "retired"]
        ttk.Combobox(action_bar, textvariable=self.var_new_status, values=statuses, state="readonly", width=14).pack(
            side="left", padx=(0, 8)
        )

        ttk.Button(action_bar, text="Update Status", style="Secondary.TButton", command=self._handle_update_status).pack(
            side="left"
        )

    def set_book(self, book_id: int) -> None:
        self.selected_book_id = book_id
        self.var_book_id.set(str(book_id))
        self.load_data()

    def _handle_filter(self) -> None:
        bid = self.var_book_id.get().strip()
        if bid:
            try:
                self.selected_book_id = int(bid)
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter a valid numeric Book ID.")
                return
        else:
            self.selected_book_id = None
        self.load_data()

    def _handle_show_all(self) -> None:
        self.selected_book_id = None
        self.var_book_id.set("")
        self.load_data()

    def load_data(self) -> None:
        token = self.auth.token
        if not token:
            return

        if self.selected_book_id:
            def task():
                return self.api.get_book_copies(token, self.selected_book_id)
        else:
            def task():
                # Get first 100 books and their copies, or query books
                return self.api.get_books(token, params={"per_page": 20})

        def on_data(res):
            if self.selected_book_id:
                items = res.get("data", [])
                self.table.set_data(items)
            else:
                # If viewing all, gather copies for retrieved books
                books = res.get("data", [])
                all_copies = []
                for b in books[:10]:
                    ok, c_res = self.api.get_book_copies(token, b["book_id"])
                    if ok and isinstance(c_res, dict):
                        copies = c_res.get("data", [])
                        for c in copies:
                            c["book_title"] = b.get("title", "")
                        all_copies.extend(copies)
                self.table.set_data(all_copies)

        self.run_api_call(task, on_data)

    def _handle_add_copy(self) -> None:
        bid = self.var_book_id.get().strip()
        if not bid:
            messagebox.showinfo("Specify Book", "Please enter a Book ID in the filter field to add copies to.")
            return

        try:
            book_id = int(bid)
        except ValueError:
            messagebox.showerror("Error", "Invalid Book ID.")
            return

        token = self.auth.token

        def task():
            return self.api.add_book_copies(token, book_id, quantity=1)

        def on_success(res):
            self.banner.show_success(f"Added copy to Book #{book_id} successfully.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_update_status(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Copy", "Please select a copy from the table.")
            return

        copy_id = selected.get("copy_id")
        new_status = self.var_new_status.get()
        token = self.auth.token

        def task():
            return self.api.update_copy_status(token, copy_id, new_status)

        def on_success(res):
            self.banner.show_success(f"Copy #{copy_id} status updated to '{new_status}'.")
            self.load_data()

        self.run_api_call(task, on_success)
