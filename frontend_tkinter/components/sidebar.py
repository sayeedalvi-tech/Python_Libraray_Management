"""
frontend_tkinter/components/sidebar.py
Navigation sidebar with role-aware items, active state highlighting, and user session badge.
"""
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, List
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.auth_state import auth_state


class Sidebar(tk.Frame):
    """Modern dark navy sidebar with icon-styled navigation items and user badge."""

    NAV_ITEMS = [
        ("dashboard", "📊  Dashboard", False),
        ("books", "📚  Books", False),
        ("copies", "🏷️  Book Copies", False),
        ("members", "👥  Members", False),
        ("issue", "📤  Issue Book", False),
        ("return", "📥  Return Book", False),
        ("loans", "⏱️  Active & Overdue Loans", False),
        ("fines", "💰  Fines & Payments", False),
        ("cat_branch", "🏛️  Categories & Branches", False),
        ("employees", "🛡️  Employees (Admin)", True),  # Admin only
        ("analytics", "📈  Analytics", False),
        ("audit", "📜  Audit History", False),
    ]

    def __init__(
        self,
        parent,
        on_navigate: Callable[[str], None],
        on_logout: Callable[[], None],
        **kwargs,
    ):
        super().__init__(parent, bg=COLORS["bg_sidebar"], width=230, **kwargs)
        self.pack_propagate(False)
        self.on_navigate = on_navigate
        self.on_logout = on_logout
        self.active_key = "dashboard"
        self._buttons: Dict[str, ttk.Button] = {}

        self._build_header()
        self._build_nav()
        self._build_footer()

        # Listen for auth changes to re-render role-specific items
        auth_state.add_listener(self._on_auth_changed)

    def _build_header(self) -> None:
        header_frame = tk.Frame(self, bg=COLORS["bg_sidebar"], padx=16, pady=20)
        header_frame.pack(fill="x")

        lbl_app = tk.Label(
            header_frame,
            text="LIBRARY PRO",
            font=("Segoe UI", 13, "bold"),
            fg="#FFFFFF",
            bg=COLORS["bg_sidebar"],
            anchor="w",
        )
        lbl_app.pack(fill="x")

        lbl_sub = tk.Label(
            header_frame,
            text="Librarian Workstation",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["bg_sidebar"],
            anchor="w",
        )
        lbl_sub.pack(fill="x")

        # Divider line
        div = tk.Frame(self, bg=COLORS["sidebar_hover"], height=1)
        div.pack(fill="x", padx=12, pady=(0, 10))

    def _build_nav(self) -> None:
        self.nav_container = tk.Frame(self, bg=COLORS["bg_sidebar"])
        self.nav_container.pack(fill="both", expand=True, padx=8)

        is_admin = auth_state.is_admin

        for key, label, admin_only in self.NAV_ITEMS:
            if admin_only and not is_admin:
                continue

            btn = ttk.Button(
                self.nav_container,
                text=label,
                style="Nav.TButton",
                command=lambda k=key: self._handle_click(k),
            )
            btn.pack(fill="x", pady=2)
            self._buttons[key] = btn

        self._update_active_style()

    def _build_footer(self) -> None:
        # Divider line
        div = tk.Frame(self, bg=COLORS["sidebar_hover"], height=1)
        div.pack(fill="x", padx=12, pady=(10, 8))

        footer_frame = tk.Frame(self, bg=COLORS["bg_sidebar"], padx=14, pady=10)
        footer_frame.pack(fill="x", side="bottom")

        self.lbl_user = tk.Label(
            footer_frame,
            text=auth_state.display_name,
            font=FONTS["body_bold"],
            fg="#FFFFFF",
            bg=COLORS["bg_sidebar"],
            anchor="w",
        )
        self.lbl_user.pack(fill="x")

        self.lbl_role = tk.Label(
            footer_frame,
            text=f"Role: {auth_state.role}",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["bg_sidebar"],
            anchor="w",
        )
        self.lbl_role.pack(fill="x", pady=(1, 8))

        self.btn_logout = ttk.Button(
            footer_frame,
            text="🚪  Sign Out",
            style="Danger.TButton",
            command=self.on_logout,
        )
        self.btn_logout.pack(fill="x")

    def _handle_click(self, key: str) -> None:
        self.active_key = key
        self._update_active_style()
        self.on_navigate(key)

    def set_active(self, key: str) -> None:
        self.active_key = key
        self._update_active_style()

    def _update_active_style(self) -> None:
        for k, btn in self._buttons.items():
            if k == self.active_key:
                btn.configure(style="NavActive.TButton")
            else:
                btn.configure(style="Nav.TButton")

    def _on_auth_changed(self, state) -> None:
        self.lbl_user.config(text=state.display_name)
        self.lbl_role.config(text=f"Role: {state.role}")

        # Rebuild nav buttons if admin status changed
        for btn in self._buttons.values():
            btn.destroy()
        self._buttons.clear()

        is_admin = state.is_admin
        for key, label, admin_only in self.NAV_ITEMS:
            if admin_only and not is_admin:
                continue

            btn = ttk.Button(
                self.nav_container,
                text=label,
                style="Nav.TButton",
                command=lambda k=key: self._handle_click(k),
            )
            btn.pack(fill="x", pady=2)
            self._buttons[key] = btn

        self._update_active_style()
