"""
frontend_tkinter/views/return_book_view.py
Return book workflow view: lookup active loan, record return, and assess overdue fines.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any, Dict
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView


class ReturnBookView(BaseView):
    """Librarian check-in desk view for processing book returns and overdue calculations."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="Circulation — Return Book",
            subtitle="Process return of borrowed books and calculate any overdue penalties",
            **kwargs,
        )
        self._build_ui()

    def _build_ui(self) -> None:
        card = tk.Frame(self.content_frame, bg=COLORS["bg_card"], padx=28, pady=24, relief="solid", borderwidth=1)
        card.pack(fill="x", pady=10)

        grid_frame = tk.Frame(card, bg=COLORS["bg_card"])
        grid_frame.pack(fill="x")

        # 1. Loan ID
        tk.Label(grid_frame, text="Loan ID *", font=FONTS["heading"], bg=COLORS["bg_card"]).grid(
            row=0, column=0, sticky="w", pady=8, padx=(0, 14)
        )
        self.var_loan_id = tk.StringVar()
        self.entry_loan = ttk.Entry(grid_frame, textvariable=self.var_loan_id, width=28)
        self.entry_loan.grid(row=0, column=1, sticky="w", pady=8)

        # 2. Return Button
        btn_row = tk.Frame(card, bg=COLORS["bg_card"])
        btn_row.pack(fill="x", pady=(16, 0))

        self.btn_return = ttk.Button(
            btn_row,
            text="📥  Process Book Return",
            style="Primary.TButton",
            command=self._handle_return,
        )
        self.btn_return.pack(side="left")

        # Confirmation / Fine Details Box
        self.result_box = tk.LabelFrame(
            self.content_frame,
            text="  Return Summary Details  ",
            font=FONTS["heading"],
            bg=COLORS["bg_main"],
            padx=16,
            pady=14,
        )
        self.lbl_result = tk.Label(
            self.result_box,
            text="Enter Loan ID above and click Process Book Return.",
            font=FONTS["body"],
            fg=COLORS["text_secondary"],
            bg=COLORS["bg_main"],
            justify="left",
        )
        self.lbl_result.pack(anchor="w")

    def _handle_return(self) -> None:
        loan_str = self.var_loan_id.get().strip()
        if not loan_str:
            self.banner.show_error("Loan ID is required.")
            return

        try:
            loan_id = int(loan_str)
        except ValueError:
            self.banner.show_error("Loan ID must be a numeric integer.")
            return

        token = self.auth.token

        def task():
            return self.api.return_book(token, loan_id)

        def on_success(res):
            data = res.get("data", {})
            loan_info = data.get("loan", data)
            fine_info = data.get("fine")

            msg = f"Book returned successfully for Loan #{loan_id}."
            if fine_info:
                fine_amt = fine_info.get("fine_amount", 0)
                msg += f" Overdue fine assessed: ${float(fine_amt):.2f}"
            self.banner.show_success(msg)

            self.result_box.pack(fill="x", pady=16)
            summary_text = (
                f"✓ Return Processed Successfully\n\n"
                f"• Loan ID: #{loan_id}\n"
                f"• Member ID: #{loan_info.get('member_id', 'N/A')}\n"
                f"• Copy ID: #{loan_info.get('copy_id', 'N/A')}\n"
                f"• Return Status: {loan_info.get('status', 'Returned')}\n"
                f"• Return Date: {loan_info.get('return_date', 'Today')}\n"
            )
            if fine_info:
                summary_text += (
                    f"\n⚠️ Overdue Fine Assessed:\n"
                    f"• Fine ID: #{fine_info.get('fine_id')}\n"
                    f"• Amount: ${float(fine_info.get('fine_amount', 0)):.2f}\n"
                    f"• Reason: {fine_info.get('reason', 'Overdue')}\n"
                )
            else:
                summary_text += "\n✓ No overdue fines assessed."

            self.lbl_result.config(text=summary_text, fg=COLORS["text_primary"])
            self.var_loan_id.set("")

        self.run_api_call(task, on_success)
