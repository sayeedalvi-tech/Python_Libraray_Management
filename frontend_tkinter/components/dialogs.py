"""
frontend_tkinter/components/dialogs.py
Reusable modal dialogs for CRUD operations (Books, Copies, Members, Fines, Employees, etc.).
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Callable, Dict, List, Optional
from frontend_tkinter.config import COLORS, FONTS


class BaseModalDialog(tk.Toplevel):
    """Base modal window with standard header, form area, and action buttons."""

    def __init__(self, parent, title: str, on_submit: Callable[[Dict[str, Any]], None], **kwargs):
        super().__init__(parent, **kwargs)
        self.title(title)
        self.on_submit = on_submit
        self.transient(parent)
        self.grab_set()
        self.configure(bg=COLORS["bg_card"], padx=20, pady=16)
        self.resizable(False, False)

        # Header
        self.lbl_title = tk.Label(
            self,
            text=title,
            font=FONTS["title"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_title.pack(fill="x", pady=(0, 14))

        # Form content frame (implemented by subclasses)
        self.form_frame = tk.Frame(self, bg=COLORS["bg_card"])
        self.form_frame.pack(fill="both", expand=True)

        # Button row
        btn_row = tk.Frame(self, bg=COLORS["bg_card"])
        btn_row.pack(fill="x", pady=(16, 0))

        self.btn_cancel = ttk.Button(btn_row, text="Cancel", style="Secondary.TButton", command=self.destroy)
        self.btn_cancel.pack(side="right", padx=(6, 0))

        self.btn_submit = ttk.Button(btn_row, text="Save", style="Primary.TButton", command=self._handle_submit)
        self.btn_submit.pack(side="right")

    def _handle_submit(self) -> None:
        raise NotImplementedError


class BookDialog(BaseModalDialog):
    """Modal dialog for creating or editing a book."""

    def __init__(
        self,
        parent,
        title: str,
        categories: List[Dict[str, Any]],
        on_submit: Callable[[Dict[str, Any]], None],
        initial_data: Optional[Dict[str, Any]] = None,
    ):
        self.categories = categories
        self.initial_data = initial_data or {}
        super().__init__(parent, title, on_submit)
        self.geometry("480x440")
        self._build_fields()

    def _build_fields(self) -> None:
        # Title
        tk.Label(self.form_frame, text="Title *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=0, column=0, sticky="w", pady=4
        )
        self.var_title = tk.StringVar(value=self.initial_data.get("title", ""))
        ttk.Entry(self.form_frame, textvariable=self.var_title, width=38).grid(row=0, column=1, sticky="ew", pady=4)

        # Author
        tk.Label(self.form_frame, text="Author *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=1, column=0, sticky="w", pady=4
        )
        self.var_author = tk.StringVar(value=self.initial_data.get("author", ""))
        ttk.Entry(self.form_frame, textvariable=self.var_author, width=38).grid(row=1, column=1, sticky="ew", pady=4)

        # ISBN
        tk.Label(self.form_frame, text="ISBN *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=2, column=0, sticky="w", pady=4
        )
        self.var_isbn = tk.StringVar(value=self.initial_data.get("isbn", ""))
        ttk.Entry(self.form_frame, textvariable=self.var_isbn, width=38).grid(row=2, column=1, sticky="ew", pady=4)

        # Category
        tk.Label(self.form_frame, text="Category *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=3, column=0, sticky="w", pady=4
        )
        cat_names = [c.get("category_name") or c.get("name", "") for c in self.categories]
        self.var_cat = tk.StringVar()
        init_cat_id = self.initial_data.get("category_id")
        for c in self.categories:
            if c.get("category_id") == init_cat_id:
                self.var_cat.set(c.get("category_name") or c.get("name", ""))
                break
        if not self.var_cat.get() and cat_names:
            self.var_cat.set(cat_names[0])

        cb_cat = ttk.Combobox(self.form_frame, textvariable=self.var_cat, values=cat_names, state="readonly", width=36)
        cb_cat.grid(row=3, column=1, sticky="ew", pady=4)

        # Total copies (only for new book)
        if not self.initial_data:
            tk.Label(self.form_frame, text="Initial Copies", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
                row=4, column=0, sticky="w", pady=4
            )
            self.var_copies = tk.StringVar(value="1")
            ttk.Entry(self.form_frame, textvariable=self.var_copies, width=38).grid(
                row=4, column=1, sticky="ew", pady=4
            )

        # Publication Year
        tk.Label(self.form_frame, text="Pub Year", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=5, column=0, sticky="w", pady=4
        )
        self.var_year = tk.StringVar(value=str(self.initial_data.get("publication_year") or ""))
        ttk.Entry(self.form_frame, textvariable=self.var_year, width=38).grid(row=5, column=1, sticky="ew", pady=4)

        # Location Rack
        tk.Label(self.form_frame, text="Location Rack", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=6, column=0, sticky="w", pady=4
        )
        self.var_rack = tk.StringVar(value=str(self.initial_data.get("location_rack") or ""))
        ttk.Entry(self.form_frame, textvariable=self.var_rack, width=38).grid(row=6, column=1, sticky="ew", pady=4)

    def _handle_submit(self) -> None:
        title = self.var_title.get().strip()
        author = self.var_author.get().strip()
        isbn = self.var_isbn.get().strip()
        if not title or not author or not isbn:
            messagebox.showerror("Validation Error", "Title, Author, and ISBN are required.")
            return

        # Find category_id
        cat_id = None
        for c in self.categories:
            c_name = c.get("category_name") or c.get("name", "")
            if c_name == self.var_cat.get():
                cat_id = c.get("category_id")
                break
        if not cat_id and self.categories:
            cat_id = self.categories[0].get("category_id")

        payload: Dict[str, Any] = {
            "title": title,
            "author": author,
            "isbn": isbn,
            "category_id": cat_id,
        }
        if not self.initial_data:
            try:
                payload["total_copies"] = max(1, int(self.var_copies.get().strip()))
            except ValueError:
                payload["total_copies"] = 1

        year_val = self.var_year.get().strip()
        if year_val:
            try:
                payload["publication_year"] = int(year_val)
            except ValueError:
                pass

        rack_val = self.var_rack.get().strip()
        if rack_val:
            payload["location_rack"] = rack_val

        self.on_submit(payload)
        self.destroy()


class MemberDialog(BaseModalDialog):
    """Modal dialog for creating or editing a library member."""

    def __init__(
        self,
        parent,
        title: str,
        on_submit: Callable[[Dict[str, Any]], None],
        initial_data: Optional[Dict[str, Any]] = None,
    ):
        self.initial_data = initial_data or {}
        super().__init__(parent, title, on_submit)
        self.geometry("460x400")
        self._build_fields()

    def _build_fields(self) -> None:
        # First name
        tk.Label(self.form_frame, text="First Name *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=0, column=0, sticky="w", pady=4
        )
        self.var_fname = tk.StringVar(value=self.initial_data.get("first_name", ""))
        ttk.Entry(self.form_frame, textvariable=self.var_fname, width=34).grid(row=0, column=1, sticky="ew", pady=4)

        # Last name
        tk.Label(self.form_frame, text="Last Name", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=1, column=0, sticky="w", pady=4
        )
        self.var_lname = tk.StringVar(value=self.initial_data.get("last_name", ""))
        ttk.Entry(self.form_frame, textvariable=self.var_lname, width=34).grid(row=1, column=1, sticky="ew", pady=4)

        # Email
        tk.Label(self.form_frame, text="Email *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=2, column=0, sticky="w", pady=4
        )
        self.var_email = tk.StringVar(value=self.initial_data.get("email", ""))
        ttk.Entry(self.form_frame, textvariable=self.var_email, width=34).grid(row=2, column=1, sticky="ew", pady=4)

        # Phone
        tk.Label(self.form_frame, text="Phone", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=3, column=0, sticky="w", pady=4
        )
        self.var_phone = tk.StringVar(value=self.initial_data.get("phone", ""))
        ttk.Entry(self.form_frame, textvariable=self.var_phone, width=34).grid(row=3, column=1, sticky="ew", pady=4)

        # Membership Type
        tk.Label(self.form_frame, text="Type *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=4, column=0, sticky="w", pady=4
        )
        types = ["Student", "Standard", "Senior", "Premium"]
        self.var_type = tk.StringVar(value=self.initial_data.get("membership_type", "Student"))
        ttk.Combobox(self.form_frame, textvariable=self.var_type, values=types, state="readonly", width=32).grid(
            row=4, column=1, sticky="ew", pady=4
        )

        # Address
        tk.Label(self.form_frame, text="Address", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=5, column=0, sticky="w", pady=4
        )
        self.var_addr = tk.StringVar(value=self.initial_data.get("address", ""))
        ttk.Entry(self.form_frame, textvariable=self.var_addr, width=34).grid(row=5, column=1, sticky="ew", pady=4)

    def _handle_submit(self) -> None:
        fname = self.var_fname.get().strip()
        email = self.var_email.get().strip()
        if not fname or not email:
            messagebox.showerror("Validation Error", "First Name and Email are required.")
            return

        payload = {
            "first_name": fname,
            "last_name": self.var_lname.get().strip(),
            "email": email,
            "phone": self.var_phone.get().strip(),
            "membership_type": self.var_type.get(),
            "address": self.var_addr.get().strip(),
        }
        self.on_submit(payload)
        self.destroy()


class PaymentDialog(BaseModalDialog):
    """Modal dialog for recording a fine payment."""

    def __init__(
        self,
        parent,
        fine_id: int,
        outstanding: float,
        on_submit: Callable[[Dict[str, Any]], None],
    ):
        self.fine_id = fine_id
        self.outstanding = outstanding
        super().__init__(parent, f"Record Payment for Fine #{fine_id}", on_submit)
        self.geometry("400x260")
        self._build_fields()

    def _build_fields(self) -> None:
        tk.Label(
            self.form_frame,
            text=f"Outstanding Balance: ${self.outstanding:.2f}",
            font=FONTS["body_bold"],
            fg=COLORS["danger"],
            bg=COLORS["bg_card"],
        ).pack(anchor="w", pady=(0, 10))

        tk.Label(self.form_frame, text="Payment Amount ($) *", font=FONTS["heading"], bg=COLORS["bg_card"]).pack(
            anchor="w", pady=2
        )
        self.var_amt = tk.StringVar(value=f"{self.outstanding:.2f}")
        ttk.Entry(self.form_frame, textvariable=self.var_amt, width=28).pack(anchor="w", pady=(0, 10))

        tk.Label(self.form_frame, text="Payment Method *", font=FONTS["heading"], bg=COLORS["bg_card"]).pack(
            anchor="w", pady=2
        )
        self.var_method = tk.StringVar(value="Cash")
        methods = ["Cash", "Credit Card", "Debit Card", "Online"]
        ttk.Combobox(self.form_frame, textvariable=self.var_method, values=methods, state="readonly", width=26).pack(
            anchor="w"
        )

    def _handle_submit(self) -> None:
        try:
            amt = float(self.var_amt.get().strip())
            if amt <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation Error", "Please enter a valid positive payment amount.")
            return

        if amt > self.outstanding + 0.001:
            messagebox.showerror("Overpayment Blocked", f"Payment cannot exceed balance (${self.outstanding:.2f}).")
            return

        self.on_submit({
            "fine_id": self.fine_id,
            "amount_paid": amt,
            "payment_method": self.var_method.get(),
        })
        self.destroy()


class EmployeeDialog(BaseModalDialog):
    """Modal dialog for creating an employee."""

    def __init__(
        self,
        parent,
        branches: List[Dict[str, Any]],
        on_submit: Callable[[Dict[str, Any]], None],
    ):
        self.branches = branches
        super().__init__(parent, "Add New Employee", on_submit)
        self.geometry("460x450")
        self._build_fields()

    def _build_fields(self) -> None:
        # Username
        tk.Label(self.form_frame, text="Username *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=0, column=0, sticky="w", pady=4
        )
        self.var_user = tk.StringVar()
        ttk.Entry(self.form_frame, textvariable=self.var_user, width=32).grid(row=0, column=1, sticky="ew", pady=4)

        # Password
        tk.Label(self.form_frame, text="Password *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=1, column=0, sticky="w", pady=4
        )
        self.var_pass = tk.StringVar()
        ttk.Entry(self.form_frame, textvariable=self.var_pass, show="*", width=32).grid(
            row=1, column=1, sticky="ew", pady=4
        )

        # First Name
        tk.Label(self.form_frame, text="First Name *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=2, column=0, sticky="w", pady=4
        )
        self.var_fname = tk.StringVar()
        ttk.Entry(self.form_frame, textvariable=self.var_fname, width=32).grid(row=2, column=1, sticky="ew", pady=4)

        # Last Name
        tk.Label(self.form_frame, text="Last Name", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=3, column=0, sticky="w", pady=4
        )
        self.var_lname = tk.StringVar()
        ttk.Entry(self.form_frame, textvariable=self.var_lname, width=32).grid(row=3, column=1, sticky="ew", pady=4)

        # Email
        tk.Label(self.form_frame, text="Email *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=4, column=0, sticky="w", pady=4
        )
        self.var_email = tk.StringVar()
        ttk.Entry(self.form_frame, textvariable=self.var_email, width=32).grid(row=4, column=1, sticky="ew", pady=4)

        # Role
        tk.Label(self.form_frame, text="Role *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=5, column=0, sticky="w", pady=4
        )
        self.var_role = tk.StringVar(value="librarian")
        ttk.Combobox(self.form_frame, textvariable=self.var_role, values=["librarian", "admin"], state="readonly", width=30).grid(
            row=5, column=1, sticky="ew", pady=4
        )

        # Branch
        tk.Label(self.form_frame, text="Branch *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=6, column=0, sticky="w", pady=4
        )
        b_names = [b.get("branch_name", "") for b in self.branches]
        self.var_branch = tk.StringVar(value=b_names[0] if b_names else "")
        ttk.Combobox(self.form_frame, textvariable=self.var_branch, values=b_names, state="readonly", width=30).grid(
            row=6, column=1, sticky="ew", pady=4
        )

    def _handle_submit(self) -> None:
        user = self.var_user.get().strip()
        pw = self.var_pass.get().strip()
        fname = self.var_fname.get().strip()
        email = self.var_email.get().strip()
        if not user or not pw or not fname or not email:
            messagebox.showerror("Validation Error", "Username, Password, First Name, and Email are required.")
            return

        b_id = None
        for b in self.branches:
            if b.get("branch_name") == self.var_branch.get():
                b_id = b.get("branch_id")
                break
        if not b_id and self.branches:
            b_id = self.branches[0].get("branch_id")

        payload = {
            "username": user,
            "password": pw,
            "first_name": fname,
            "last_name": self.var_lname.get().strip(),
            "email": email,
            "role": self.var_role.get(),
            "branch_id": b_id,
        }
        self.on_submit(payload)
        self.destroy()
