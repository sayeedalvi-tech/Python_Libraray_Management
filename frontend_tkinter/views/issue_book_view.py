"""
frontend_tkinter/views/issue_book_view.py
Issue book workflow view: validate member, validate available copy, set default 14-day loan.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Dict
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView


class IssueBookView(BaseView):
    """Librarian checkout desk view for issuing available book copies to active members."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="Circulation — Issue Book",
            subtitle="Checkout available physical copy to an active library member",
            **kwargs,
        )
        self._build_ui()

    def _build_ui(self) -> None:
        card = tk.Frame(self.content_frame, bg=COLORS["bg_card"], padx=28, pady=24, relief="solid", borderwidth=1)
        card.pack(fill="x", pady=10)

        # Form layout
        grid_frame = tk.Frame(card, bg=COLORS["bg_card"])
        grid_frame.pack(fill="x")

        # 1. Member ID
        tk.Label(grid_frame, text="Member ID *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=0, column=0, sticky="w", pady=8, padx=(0, 14)
        )
        self.var_member_id = tk.StringVar()
        self.entry_member = ttk.Entry(grid_frame, textvariable=self.var_member_id, width=28)
        self.entry_member.grid(row=0, column=1, sticky="w", pady=8)

        # 2. Book Copy ID
        tk.Label(grid_frame, text="Book Copy ID *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=1, column=0, sticky="w", pady=8, padx=(0, 14)
        )
        self.var_copy_id = tk.StringVar()
        self.entry_copy = ttk.Entry(grid_frame, textvariable=self.var_copy_id, width=28)
        self.entry_copy.grid(row=1, column=1, sticky="w", pady=8)

        # 3. Loan Duration
        tk.Label(grid_frame, text="Loan Duration (Days)", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=2, column=0, sticky="w", pady=8, padx=(0, 14)
        )
        self.var_duration = tk.StringVar(value="14")
        ttk.Entry(grid_frame, textvariable=self.var_duration, width=28).grid(row=2, column=1, sticky="w", pady=8)

        # 4. Issue Button
        btn_row = tk.Frame(card, bg=COLORS["bg_card"])
        btn_row.pack(fill="x", pady=(16, 0))

        self.btn_issue = ttk.Button(
            btn_row,
            text="📤  Confirm & Issue Book",
            style="Primary.TButton",
            command=self._handle_issue,
        )
        self.btn_issue.pack(side="left")

        # Result Details Box
        self.result_box = tk.LabelFrame(
            self.content_frame,
            text="  Issue Confirmation Details  ",
            font=FONTS["heading"],
            bg=COLORS["bg_main"],
            padx=16,
            pady=14,
        )
        self.lbl_result = tk.Label(
            self.result_box,
            text="Enter Member ID and Copy ID above to issue a book.",
            font=FONTS["body"],
            fg=COLORS["text_secondary"],
            bg=COLORS["bg_main"],
            justify="left",
        )
        self.lbl_result.pack(anchor="w")

    def _handle_issue(self) -> None:
        mem_str = self.var_member_id.get().strip()
        copy_str = self.var_copy_id.get().strip()
        if not mem_str or not copy_str:
            self.banner.show_error("Both Member ID and Copy ID are required.")
            return

        try:
            member_id = int(mem_str)
            copy_id = int(copy_str)
        except ValueError:
            self.banner.show_error("Member ID and Copy ID must be numeric.")
            return

        try:
            duration = int(self.var_duration.get().strip() or "14")
        except ValueError:
            duration = 14

        payload = {
            "member_id": member_id,
            "copy_id": copy_id,
            "duration_days": duration,
        }

        token = self.auth.token

        def task():
            return self.api.issue_book(token, payload)

        def on_success(res):
            data = res.get("data", {})
            loan_id = data.get("loan_id", "N/A")
            due_date = data.get("due_date", "N/A")
            self.banner.show_success(f"Book issued successfully! Loan ID: #{loan_id}, Due Date: {due_date}")

            self.result_box.pack(fill="x", pady=16)
            self.lbl_result.config(
                text=f"✓ Loan Created Successfully\n\n"
                     f"• Loan ID: #{loan_id}\n"
                     f"• Member ID: #{member_id}\n"
                     f"• Copy ID: #{copy_id}\n"
                     f"• Status: {data.get('status', 'Issued')}\n"
                     f"• Issue Date: {data.get('issue_date', 'Today')}\n"
                     f"• Due Date: {due_date}\n",
                fg="#166534",
            )
            self.var_member_id.set("")
            self.var_copy_id.set("")

        def on_error(err):
            self.result_box.pack_forget()

        self.run_api_call(task, on_success, on_error=on_error)
