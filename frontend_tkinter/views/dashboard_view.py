"""
frontend_tkinter/views/dashboard_view.py
Dashboard view showing library KPI cards, quick circulation metrics, and fast navigation shortcuts.
"""
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import KPICard


class DashboardView(BaseView):
    """Overview dashboard displaying top metrics, catalog summary, and quick action shortcuts."""

    def __init__(self, parent, on_navigate: Callable[[str], None], **kwargs):
        super().__init__(
            parent,
            title="Library Operations Dashboard",
            subtitle="Real-time key performance indicators and circulation status",
            **kwargs,
        )
        self.on_navigate = on_navigate
        self._build_dashboard()
        self.load_data()

    def _build_dashboard(self) -> None:
        # 1. KPI Cards Row
        self.kpi_frame = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        self.kpi_frame.pack(fill="x", pady=(0, 16))

        for i in range(4):
            self.kpi_frame.columnconfigure(i, weight=1)

        self.card_titles = KPICard(self.kpi_frame, title="Total Titles", value="--", subtitle="Unique catalog books")
        self.card_titles.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.card_avail = KPICard(self.kpi_frame, title="Available Copies", value="--", subtitle="Ready for loan")
        self.card_avail.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        self.card_active = KPICard(self.kpi_frame, title="Active Loans", value="--", subtitle="Books currently borrowed")
        self.card_active.grid(row=0, column=2, sticky="ew", padx=(0, 10))

        self.card_fines = KPICard(self.kpi_frame, title="Outstanding Fines", value="--", subtitle="Uncollected balance")
        self.card_fines.grid(row=0, column=3, sticky="ew")

        # 2. Second KPI Row
        self.kpi_row2 = tk.Frame(self.content_frame, bg=COLORS["bg_main"])
        self.kpi_row2.pack(fill="x", pady=(0, 20))
        for i in range(4):
            self.kpi_row2.columnconfigure(i, weight=1)

        self.card_members = KPICard(self.kpi_row2, title="Total Members", value="--", subtitle="Registered borrowers")
        self.card_members.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.card_overdue = KPICard(self.kpi_row2, title="Overdue Loans", value="--", subtitle="Late returns")
        self.card_overdue.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        self.card_utilization = KPICard(self.kpi_row2, title="Copy Utilization", value="--", subtitle="% copies on loan")
        self.card_utilization.grid(row=0, column=2, sticky="ew", padx=(0, 10))

        self.card_col_rate = KPICard(self.kpi_row2, title="Collection Rate", value="--", subtitle="Fine payment efficiency")
        self.card_col_rate.grid(row=0, column=3, sticky="ew")

        # 3. Quick Action Shortcuts Section
        quick_box = tk.LabelFrame(
            self.content_frame,
            text="  Quick Circulation Actions  ",
            font=FONTS["heading"],
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            padx=16,
            pady=16,
        )
        quick_box.pack(fill="x", pady=(0, 20))

        ttk.Button(
            quick_box,
            text="📤  Issue Book to Member",
            style="Primary.TButton",
            command=lambda: self.on_navigate("issue"),
        ).pack(side="left", padx=(0, 10))

        ttk.Button(
            quick_box,
            text="📥  Return Borrowed Book",
            style="Primary.TButton",
            command=lambda: self.on_navigate("return"),
        ).pack(side="left", padx=(0, 10))

        ttk.Button(
            quick_box,
            text="⏱️  View Overdue Loans",
            style="Secondary.TButton",
            command=lambda: self.on_navigate("loans"),
        ).pack(side="left", padx=(0, 10))

        ttk.Button(
            quick_box,
            text="💰  Collect Fines",
            style="Secondary.TButton",
            command=lambda: self.on_navigate("fines"),
        ).pack(side="left")

        # 4. Info Card / Status Summary
        info_card = tk.Frame(self.content_frame, bg=COLORS["bg_card"], padx=18, pady=16, relief="solid", borderwidth=1)
        info_card.pack(fill="both", expand=True)

        tk.Label(
            info_card,
            text="System Architecture Status",
            font=FONTS["heading"],
            fg=COLORS["text_primary"],
            bg=COLORS["bg_card"],
        ).pack(anchor="w")

        tk.Label(
            info_card,
            text="• Frontend: Tkinter Desktop Application running natively on Windows\n"
                 "• Backend: Flask REST API on http://127.0.0.1:5000 via requests session\n"
                 "• Database: MySQL 9.1 with ACID transaction guarantees and audit history\n"
                 "• Authentication: Role-Based Access Control (Admin / Librarian) via JWT tokens",
            font=FONTS["body"],
            fg=COLORS["text_secondary"],
            bg=COLORS["bg_card"],
            justify="left",
        ).pack(anchor="w", pady=(8, 0))

    def load_data(self) -> None:
        token = self.auth.token
        if not token:
            return

        def task():
            return self.api.get_overview_analytics(token)

        def on_data(res):
            data = res.get("data", {})
            catalog = data.get("catalog", {})
            circ = data.get("circulation", {})
            fin = data.get("financials", {})
            mem = data.get("members", {})

            self.card_titles.update_value(catalog.get("total_titles", 0))
            self.card_avail.update_value(catalog.get("available_copies", 0))
            self.card_active.update_value(circ.get("active_loans", 0))
            self.card_overdue.update_value(circ.get("overdue_loans", 0))

            bal = fin.get("outstanding_balance", "0.00")
            self.card_fines.update_value(f"${float(bal):,.2f}")

            self.card_members.update_value(mem.get("total_members", 0))

            util = catalog.get("utilization_rate_pct", 0)
            self.card_utilization.update_value(f"{float(util):.1f}%")

            rate = fin.get("collection_rate_pct", 0)
            self.card_col_rate.update_value(f"{float(rate):.1f}%")

        self.run_api_call(task, on_data)
