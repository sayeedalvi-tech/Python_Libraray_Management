"""
frontend_tkinter/views/analytics_view.py
Comprehensive library analytics dashboard with KPI metrics and embedded Matplotlib charts.
"""
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.views.base_view import BaseView
from frontend_tkinter.components.widgets import KPICard

# Matplotlib embedding in Tkinter
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


class AnalyticsView(BaseView):
    """Analytics dashboard presenting charts and KPIs across circulation, catalog, and financials."""

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent,
            title="Library Analytics & Intelligence",
            subtitle="Circulation trends, fine collection efficiency, and catalog distribution",
            **kwargs,
        )
        self._build_tabs()
        self.load_data()

    def _build_tabs(self) -> None:
        self.notebook = ttk.Notebook(self.content_frame)
        self.notebook.pack(fill="both", expand=True)

        # Tab 1: Circulation Trends Chart
        self.tab_circ = tk.Frame(self.notebook, bg=COLORS["bg_card"], padx=16, pady=16)
        self.notebook.add(self.tab_circ, text="  📈 Circulation Trends  ")

        # Tab 2: Financials & Collections Chart
        self.tab_fin = tk.Frame(self.notebook, bg=COLORS["bg_card"], padx=16, pady=16)
        self.notebook.add(self.tab_fin, text="  💰 Financial Analytics  ")

        # Tab 3: Member Breakdown
        self.tab_mem = tk.Frame(self.notebook, bg=COLORS["bg_card"], padx=16, pady=16)
        self.notebook.add(self.tab_mem, text="  👥 Member Demographics  ")

        # Canvases
        self.fig_circ = Figure(figsize=(8, 4), dpi=100)
        self.canvas_circ = FigureCanvasTkAgg(self.fig_circ, master=self.tab_circ)
        self.canvas_circ.get_tk_widget().pack(fill="both", expand=True)

        self.fig_fin = Figure(figsize=(8, 4), dpi=100)
        self.canvas_fin = FigureCanvasTkAgg(self.fig_fin, master=self.tab_fin)
        self.canvas_fin.get_tk_widget().pack(fill="both", expand=True)

        self.fig_mem = Figure(figsize=(8, 4), dpi=100)
        self.canvas_mem = FigureCanvasTkAgg(self.fig_mem, master=self.tab_mem)
        self.canvas_mem.get_tk_widget().pack(fill="both", expand=True)

    def load_data(self) -> None:
        token = self.auth.token
        if not token:
            return

        # 1. Circulation Trends
        def task_circ():
            return self.api.get_circulation_trends(token)

        def on_circ(res):
            data = res.get("data", {})
            trends = data.get("monthly_trends", [])
            self.fig_circ.clear()
            ax = self.fig_circ.add_subplot(111)

            if trends:
                # Plot last 12 months
                recent = trends[-12:]
                months = [t.get("month", "") for t in recent]
                loans = [t.get("loans_count", 0) for t in recent]
                returns = [t.get("returns_count", 0) for t in recent]

                import numpy as np
                x = np.arange(len(months))
                width = 0.35

                ax.bar(x - width/2, loans, width, label='Loans Issued', color='#2563EB')
                ax.bar(x + width/2, returns, width, label='Returns', color='#10B981')
                ax.set_xticks(x)
                ax.set_xticklabels(months, rotation=30, ha='right', fontsize=8)
                ax.set_ylabel("Volume")
                ax.set_title("Monthly Circulation Volume (Loans vs Returns)", fontsize=11, fontweight='bold')
                ax.legend()
                ax.grid(axis='y', linestyle='--', alpha=0.5)
            else:
                ax.text(0.5, 0.5, "No monthly trends data available.", ha="center", va="center")

            self.fig_circ.tight_layout()
            self.canvas_circ.draw()

        self.run_api_call(task_circ, on_circ)

        # 2. Financial Analytics
        def task_fin():
            return self.api.get_fines_payments_analytics(token)

        def on_fin(res):
            data = res.get("data", {})
            pay_methods = data.get("payment_methods", [])
            self.fig_fin.clear()
            ax = self.fig_fin.add_subplot(111)

            if pay_methods:
                labels = [p.get("method", "Other") for p in pay_methods]
                vals = [float(p.get("total_collected", 0)) for p in pay_methods]
                colors = ['#2563EB', '#10B981', '#F59E0B', '#8B5CF6']
                ax.pie(vals, labels=labels, autopct='%1.1f%%', colors=colors[:len(labels)], startangle=140)
                ax.set_title("Fines Collected by Payment Method", fontsize=11, fontweight='bold')
            else:
                ax.text(0.5, 0.5, "No payment methods data available.", ha="center", va="center")

            self.fig_fin.tight_layout()
            self.canvas_fin.draw()

        self.run_api_call(task_fin, on_fin)

        # 3. Member Analytics
        def task_mem():
            return self.api.get_member_analytics(token)

        def on_mem(res):
            data = res.get("data", {})
            mtypes = data.get("type_breakdown") or data.get("type_distribution", {})
            self.fig_mem.clear()
            ax = self.fig_mem.add_subplot(111)

            if mtypes:
                labels = list(mtypes.keys())
                vals = list(mtypes.values())
                colors = ['#0EA5E9', '#6366F1', '#EC4899', '#14B8A6']
                ax.bar(labels, vals, color=colors[:len(labels)], width=0.5)
                ax.set_ylabel("Member Count")
                ax.set_title("Members by Membership Type", fontsize=11, fontweight='bold')
                ax.grid(axis='y', linestyle='--', alpha=0.5)
            else:
                ax.text(0.5, 0.5, "No member type data available.", ha="center", va="center")

            self.fig_mem.tight_layout()
            self.canvas_mem.draw()

        self.run_api_call(task_mem, on_mem)
