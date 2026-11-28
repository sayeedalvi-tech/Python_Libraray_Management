"""
frontend_tkinter/views/book_view.py
Book catalog management view with search, pagination, add, edit, and safe delete.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Dict, List
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import DataTable, SearchBar
from frontend_tkinter.components.dialogs import BookDialog


class BookView(BaseView):
    """Catalog view for browsing, searching, creating, editing, and deleting books."""

    def __init__(self, parent, on_view_copies=None, **kwargs):
        super().__init__(
            parent,
            title="Book Catalog Management",
            subtitle="Browse and maintain library titles, categories, and inventory counts",
            **kwargs,
        )
        self.on_view_copies = on_view_copies
        self.categories: List[Dict[str, Any]] = []
        self._build_ui()
        self.load_categories()
        self.load_data()

    def _build_ui(self) -> None:
        # Action Bar (Search + Add)
        self.search_bar = SearchBar(
            self.content_frame,
            on_search=self._handle_search,
            placeholder="Search by title, author, or ISBN...",
            on_add=self._handle_add_book,
            add_text="+ Add New Book",
        )
        self.search_bar.pack(fill="x", pady=(0, 12))

        # Data Table
        columns = [
            ("book_id", "ID", 60),
            ("title", "Title", 280),
            ("author", "Author", 180),
            ("isbn", "ISBN", 130),
            ("category_name", "Category", 130),
            ("total_copies", "Total", 60),
            ("available_copies", "Available", 70),
            ("publication_year", "Year", 60),
        ]
        self.table = DataTable(self.content_frame, columns=columns)
        self.table.pack(fill="both", expand=True, pady=(0, 12))

        # Bottom Action Bar
        btn_bar = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        btn_bar.pack(fill="x")

        self.btn_edit = ttk.Button(btn_bar, text="✏️  Edit Book", style="Secondary.TButton", command=self._handle_edit)
        self.btn_edit.pack(side="left", padx=(0, 8))

        self.btn_copies = ttk.Button(btn_bar, text="🏷️  View Copies", style="Secondary.TButton", command=self._handle_view_copies)
        self.btn_copies.pack(side="left", padx=(0, 8))

        if self.auth.is_admin:
            self.btn_delete = ttk.Button(btn_bar, text="🗑️  Delete Book", style="Danger.TButton", command=self._handle_delete)
            self.btn_delete.pack(side="right")

    def load_categories(self) -> None:
        token = self.auth.token
        if not token:
            return

        def task():
            return self.api.get_categories(token)

        def on_data(res):
            self.categories = res.get("data", [])

        self.run_api_call(task, on_data)

    def load_data(self, search_query: str = "") -> None:
        token = self.auth.token
        if not token:
            return

        params = {"per_page": 100}
        if search_query:
            params["q"] = search_query

        def task():
            return self.api.get_books(token, params=params)

        def on_data(res):
            items = res.get("data", [])
            # Flatten category name if present as dict
            for item in items:
                cat = item.get("category")
                if isinstance(cat, dict):
                    item["category_name"] = cat.get("category_name", "")
                elif "category_name" not in item:
                    item["category_name"] = str(item.get("category_id", ""))
            self.table.set_data(items)

        self.run_api_call(task, on_data)

    def _handle_search(self, query: str) -> None:
        self.load_data(search_query=query)

    def _handle_add_book(self) -> None:
        def on_submit(payload):
            token = self.auth.token

            def task():
                return self.api.create_book(token, payload)

            def on_success(res):
                self.banner.show_success("Book created successfully.")
                self.load_data()

            self.run_api_call(task, on_success)

        BookDialog(self, "Add New Book", self.categories, on_submit=on_submit)

    def _handle_edit(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Book", "Please select a book to edit.")
            return

        def on_submit(payload):
            token = self.auth.token
            book_id = selected.get("book_id")

            def task():
                return self.api.update_book(token, book_id, payload)

            def on_success(res):
                self.banner.show_success(f"Book #{book_id} updated successfully.")
                self.load_data()

            self.run_api_call(task, on_success)

        BookDialog(self, f"Edit Book #{selected.get('book_id')}", self.categories, on_submit=on_submit, initial_data=selected)

    def _handle_delete(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Book", "Please select a book to delete.")
            return

        book_id = selected.get("book_id")
        title = selected.get("title")
        if not messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete book #{book_id} ('{title}')?"):
            return

        token = self.auth.token

        def task():
            return self.api.delete_book(token, book_id)

        def on_success(res):
            self.banner.show_success(f"Book #{book_id} deleted successfully.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_view_copies(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Book", "Please select a book to view its copies.")
            return
        if self.on_view_copies:
            self.on_view_copies(selected.get("book_id"))
