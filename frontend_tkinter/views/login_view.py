"""
frontend_tkinter/views/login_view.py
Modern login screen for authenticating librarians and administrators.
"""
import tkinter as tk
from tkinter import ttk
from typing import Callable
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.api_client import api_client
from frontend_tkinter.auth_state import auth_state
from frontend_tkinter.components.widgets import StatusBanner
from frontend_tkinter.utils.async_task import run_async


class LoginView(tk.Frame):
    """Centered card login view with form validation and async API call."""

    def __init__(self, parent, on_login_success: Callable[[], None], **kwargs):
        super().__init__(parent, bg=COLORS["bg_main"], **kwargs)
        self.on_login_success = on_login_success
        self._build_ui()

    def _build_ui(self) -> None:
        # Centering wrapper
        wrapper = tk.Frame(self, bg=COLORS["bg_main"])
        wrapper.place(relx=0.5, rely=0.5, anchor="center")

        card = tk.Frame(wrapper, bg=COLORS["bg_card"], padx=36, pady=32, relief="solid", borderwidth=1)
        card.pack()

        # Logo / Title
        tk.Label(
            card,
            text="📚 LIBRARY MANAGEMENT SYSTEM",
            font=("Segoe UI", 14, "bold"),
            fg=COLORS["primary"],
            bg=COLORS["bg_card"],
        ).pack(pady=(0, 4))

        tk.Label(
            card,
            text="Librarian & Administrator Portal",
            font=FONTS["subtitle"],
            fg=COLORS["text_secondary"],
            bg=COLORS["bg_card"],
        ).pack(pady=(0, 20))

        # Status Banner
        self.banner = StatusBanner(card)

        # Form Fields
        form = tk.Frame(card, bg=COLORS["bg_card"])
        form.pack(fill="x", pady=10)

        # Username
        tk.Label(form, text="Username", font=FONTS["heading"], fg=COLORS["text_primary"], bg=COLORS["bg_card"]).pack(
            anchor="w", pady=(0, 4)
        )
        self.var_user = tk.StringVar(value="")
        self.entry_user = ttk.Entry(form, textvariable=self.var_user, width=32, font=FONTS["body"])
        self.entry_user.pack(fill="x", pady=(0, 14), ipady=3)
        self.entry_user.focus_set()

        # Password
        tk.Label(form, text="Password", font=FONTS["heading"], fg=COLORS["text_primary"], bg=COLORS["bg_card"]).pack(
            anchor="w", pady=(0, 4)
        )
        self.var_pass = tk.StringVar(value="")
        self.entry_pass = ttk.Entry(form, textvariable=self.var_pass, show="•", width=32, font=FONTS["body"])
        self.entry_pass.pack(fill="x", pady=(0, 18), ipady=3)
        self.entry_pass.bind("<Return>", lambda e: self._handle_login())

        # Login Button
        self.btn_login = ttk.Button(
            card,
            text="Sign In",
            style="Primary.TButton",
            command=self._handle_login,
        )
        self.btn_login.pack(fill="x", ipady=4)

        # Footnote
        tk.Label(
            card,
            text="Connected exclusively to Flask REST API",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["bg_card"],
        ).pack(pady=(16, 0))

    def _handle_login(self) -> None:
        user = self.var_user.get().strip()
        pw = self.var_pass.get()
        if not user or not pw:
            self.banner.show_error("Please enter both username and password.")
            return

        self.banner.clear()
        self.btn_login.state(["disabled"])

        def call():
            return api_client.login(user, pw)

        def on_success(res):
            self.btn_login.state(["!disabled"])
            ok, data = res
            if ok and isinstance(data, dict):
                token = data.get("data", {}).get("access_token")
                emp = data.get("data", {}).get("employee", {})
                auth_state.set_auth(token, emp)
                self.on_login_success()
            else:
                err_msg = str(data)
                self.banner.show_error(err_msg)

        def on_error(exc):
            self.btn_login.state(["!disabled"])
            self.banner.show_error(f"Login failed: {exc}")

        run_async(self, call, on_success=on_success, on_error=on_error)
