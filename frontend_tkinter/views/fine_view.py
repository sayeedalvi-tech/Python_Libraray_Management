"""
frontend_tkinter/views/fine_view.py
Fines management view: inspect overdue penalties, record payments, waive fines, config settings.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Dict, List
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import DataTable
from frontend_tkinter.components.dialogs import PaymentDialog


class FineView(BaseView):
    """Financial desk view for managing penalties, collecting payments, and configuring fine rates."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="Fines & Financial Desk",
            subtitle="Manage overdue penalties, record partial/full payments, and waive fines",
            **kwargs,
        )
        self._build_ui()
        self.load_config()
        self.load_data()

    def _build_ui(self) -> None:
        # Top Config & Actions Bar
        top_bar = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        top_bar.pack(fill="x", pady=(0, 12))

        # Fine status filter
        tk.Label(top_bar, text="Status Filter:", font=FONTS["heading"], bg=COLORS["bg_main"]).pack(
            side="left", padx=(0, 6)
        )
        self.var_status = tk.StringVar(value="All")
        statuses = ["All", "Pending", "Partially Paid", "Paid", "Waived"]
        cb = ttk.Combobox(top_bar, textvariable=self.var_status, values=statuses, state="readonly", width=14)
        cb.pack(side="left", padx=(0, 8))
        cb.bind("<<ComboboxSelected>>", lambda e: self.load_data())

        ttk.Button(top_bar, text="Filter", style="Secondary.TButton", command=self.load_data).pack(
            side="left", padx=(0, 14)
        )

        # Config display
        self.lbl_config = tk.Label(
            top_bar,
            text="Fine Rate: $--/day",
            font=FONTS["body_bold"],
            fg=COLORS["primary"],
            bg=COLORS["bg_main"],
        )
        self.lbl_config.pack(side="left", padx=(0, 8))

        if self.auth.is_admin:
            ttk.Button(top_bar, text="⚙️  Change Rate", style="Secondary.TButton", command=self._handle_change_rate).pack(
                side="left"
            )

        # Action buttons on right
        self.btn_payment = ttk.Button(
            top_bar, text="💳  Record Payment", style="Primary.TButton", command=self._handle_record_payment
        )
        self.btn_payment.pack(side="right", padx=(6, 0))

        self.btn_waive = ttk.Button(
            top_bar, text="🏷️  Waive Fine", style="Secondary.TButton", command=self._handle_waive_fine
        )
        self.btn_waive.pack(side="right")

        # Data Table
        columns = [
            ("fine_id", "Fine ID", 70),
            ("loan_id", "Loan ID", 70),
            ("member_name", "Member", 160),
            ("fine_amount", "Fine ($)", 85),
            ("amount_paid", "Paid ($)", 85),
            ("outstanding_amount", "Balance ($)", 95),
            ("status", "Status", 110),
            ("reason", "Reason", 200),
            ("assessed_date", "Date Assessed", 110),
        ]
        self.table = DataTable(self.content_frame, columns=columns)
        self.table.pack(fill="both", expand=True)

    def load_config(self) -> None:
        token = self.auth.token
        if not token:
            return

        def task():
            return self.api.get_fine_config(token)

        def on_data(res):
            rate = res.get("data", {}).get("fine_per_day", 1.0)
            self.lbl_config.config(text=f"Current Rate: ${float(rate):.2f}/day")

        self.run_api_call(task, on_data)

    def load_data(self) -> None:
        token = self.auth.token
        if not token:
            return

        params = {"per_page": 100}
        stat = self.var_status.get()
        if stat != "All":
            params["status"] = stat

        def task():
            return self.api.get_fines(token, params=params)

        def on_data(res):
            items = res.get("data", [])
            for item in items:
                loan = item.get("loan")
                if isinstance(loan, dict):
                    mem = loan.get("member")
                    if isinstance(mem, dict):
                        fname = mem.get("first_name", "")
                        lname = mem.get("last_name", "")
                        item["member_name"] = f"{fname} {lname}".strip() or mem.get("name", "")
            self.table.set_data(items)

        self.run_api_call(task, on_data)

    def _handle_record_payment(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Fine", "Please select a fine from the table to record payment.")
            return

        status = selected.get("status")
        if status in ("Paid", "Waived"):
            messagebox.showinfo("No Balance", f"This fine is already {status}.")
            return

        fine_id = selected.get("fine_id")
        try:
            outstanding = float(selected.get("outstanding_amount", 0))
        except (ValueError, TypeError):
            outstanding = 0.0

        def on_submit(payload):
            token = self.auth.token

            def task():
                return self.api.record_payment(
                    token,
                    fine_id=payload["fine_id"],
                    amount_paid=payload["amount_paid"],
                    payment_method=payload["payment_method"],
                )

            def on_success(res):
                self.banner.show_success(f"Payment of ${payload['amount_paid']:.2f} recorded successfully.")
                self.load_data()

            self.run_api_call(task, on_success)

        PaymentDialog(self, fine_id, outstanding, on_submit=on_submit)

    def _handle_waive_fine(self) -> None:
        selected = self.table.get_selected()
        if not selected:
            messagebox.showinfo("Select Fine", "Please select a fine from the table to waive.")
            return

        fine_id = selected.get("fine_id")
        status = selected.get("status")
        if status in ("Paid", "Waived"):
            messagebox.showinfo("Invalid Action", f"Cannot waive a fine with status '{status}'.")
            return

        if not messagebox.askyesno("Confirm Waive", f"Are you sure you want to waive Fine #{fine_id}?"):
            return

        token = self.auth.token

        def task():
            return self.api.waive_fine(token, fine_id)

        def on_success(res):
            self.banner.show_success(f"Fine #{fine_id} has been waived.")
            self.load_data()

        self.run_api_call(task, on_success)

    def _handle_change_rate(self) -> None:
        new_rate_str = tk.simpledialog.askstring("Fine Rate", "Enter new fine amount per day ($):", parent=self)
        if not new_rate_str:
            return
        try:
            new_rate = float(new_rate_str.strip())
            if new_rate < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid positive decimal rate.")
            return

        token = self.auth.token

        def task():
            return self.api.update_fine_config(token, new_rate)

        def on_success(res):
            self.banner.show_success(f"Fine rate updated to ${new_rate:.2f}/day.")
            self.load_config()

        self.run_api_call(task, on_success)
