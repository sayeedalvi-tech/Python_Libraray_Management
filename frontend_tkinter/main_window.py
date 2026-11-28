"""
frontend_tkinter/main_window.py
Main application frame managing sidebar navigation and view transitions.
"""
import tkinter as tk
from typing import Callable, Dict, Optional
from frontend_tkinter.config import COLORS
from frontend_tkinter.auth_state import auth_state
from frontend_tkinter.components.sidebar import Sidebar
from frontend_tkinter.views.dashboard_view import DashboardView
from frontend_tkinter.views.book_view import BookView
from frontend_tkinter.views.book_copy_view import BookCopyView
from frontend_tkinter.views.member_view import MemberView
from frontend_tkinter.views.issue_book_view import IssueBookView
from frontend_tkinter.views.return_book_view import ReturnBookView
from frontend_tkinter.views.loan_view import LoanView
from frontend_tkinter.views.fine_view import FineView
from frontend_tkinter.views.category_branch_view import CategoryBranchView
from frontend_tkinter.views.employee_view import EmployeeView
from frontend_tkinter.views.analytics_view import AnalyticsView
from frontend_tkinter.views.audit_view import AuditView


class MainWindow(tk.Frame):
    """Main authenticated shell container with persistent sidebar and swappable view area."""

    def __init__(self, parent, on_logout: Callable[[], None], **kwargs):
        super().__init__(parent, bg=COLORS["bg_main"], **kwargs)
        self.on_logout = on_logout
        self.active_view: Optional[tk.Frame] = None
        self.views: Dict[str, tk.Frame] = {}

        # 1. Left Sidebar
        self.sidebar = Sidebar(self, on_navigate=self.navigate_to, on_logout=self._handle_logout)
        self.sidebar.pack(side="left", fill="y")

        # 2. Right Content Area
        self.content_area = tk.Frame(self, bg=COLORS["bg_main"])
        self.content_area.pack(side="right", fill="both", expand=True)

        # Default start on Dashboard
        self.navigate_to("dashboard")

    def navigate_to(self, key: str, **kwargs) -> None:
        if self.active_view:
            self.active_view.pack_forget()

        # Instantiate or re-instantiate view to ensure fresh data
        if key == "dashboard":
            view = DashboardView(self.content_area, on_navigate=self.navigate_to)
        elif key == "books":
            view = BookView(self.content_area, on_view_copies=lambda bid: self.navigate_to_copies(bid))
        elif key == "copies":
            bid = kwargs.get("book_id")
            view = BookCopyView(self.content_area, initial_book_id=bid)
        elif key == "members":
            view = MemberView(self.content_area)
        elif key == "issue":
            view = IssueBookView(self.content_area)
        elif key == "return":
            view = ReturnBookView(self.content_area)
        elif key == "loans":
            view = LoanView(self.content_area)
        elif key == "fines":
            view = FineView(self.content_area)
        elif key == "cat_branch":
            view = CategoryBranchView(self.content_area)
        elif key == "employees":
            if not auth_state.is_admin:
                self.navigate_to("dashboard")
                return
            view = EmployeeView(self.content_area)
        elif key == "analytics":
            view = AnalyticsView(self.content_area)
        elif key == "audit":
            view = AuditView(self.content_area)
        else:
            view = DashboardView(self.content_area, on_navigate=self.navigate_to)

        self.active_view = view
        self.active_view.pack(fill="both", expand=True)
        self.sidebar.set_active(key)

    def navigate_to_copies(self, book_id: int) -> None:
        self.navigate_to("copies", book_id=book_id)

    def _handle_logout(self) -> None:
        token = auth_state.token
        from frontend_tkinter.api_client import api_client
        if token:
            try:
                api_client.logout(token)
            except Exception:
                pass
        auth_state.clear()
        self.on_logout()
