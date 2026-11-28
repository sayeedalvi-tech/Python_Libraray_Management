"""
frontend_tkinter/views/base_view.py
Base view providing consistent header, status notifications, and async API integration.
"""
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Optional
from frontend_tkinter.config import COLORS, FONTS
from frontend_tkinter.auth_state import auth_state
from frontend_tkinter.api_client import api_client
from frontend_tkinter.components.widgets import StatusBanner
from frontend_tkinter.utils.async_task import run_async


class BaseView(tk.Frame):
    """Base class for all full-page views in the application."""

    def __init__(self, parent, title: str, subtitle: str = "", **kwargs):
        super().__init__(parent, bg=COLORS["bg_main"], padx=24, pady=20, **kwargs)
        self.api = api_client
        self.auth = auth_state

        # Top Header Bar
        self.header_frame = tk.Frame(self, bg=COLORS["bg_main"])
        self.header_frame.pack(fill="x", pady=(0, 14))

        titles_box = tk.Frame(self.header_frame, bg=COLORS["bg_main"])
        titles_box.pack(side="left", fill="y")

        self.lbl_title = tk.Label(
            titles_box,
            text=title,
            font=FONTS["title"],
            fg=COLORS["text_primary"],
            bg=COLORS["bg_main"],
            anchor="w",
        )
        self.lbl_title.pack(anchor="w")

        if subtitle:
            self.lbl_subtitle = tk.Label(
                titles_box,
                text=subtitle,
                font=FONTS["subtitle"],
                fg=COLORS["text_secondary"],
                bg=COLORS["bg_main"],
                anchor="w",
            )
            self.lbl_subtitle.pack(anchor="w", pady=(2, 0))

        # Actions area on top-right (e.g. Refresh button)
        self.actions_frame = tk.Frame(self.header_frame, bg=COLORS["bg_main"])
        self.actions_frame.pack(side="right", fill="y")

        self.btn_refresh = ttk.Button(
            self.actions_frame,
            text="🔄  Refresh",
            style="Secondary.TButton",
            command=self.load_data,
        )
        self.btn_refresh.pack(side="right")

        # Status Alert Banner
        self.banner = StatusBanner(self)
        self.banner.pack(fill="x", pady=(0, 10))

        # Main content container
        self.content_frame = tk.Frame(self, bg=COLORS["bg_main"])
        self.content_frame.pack(fill="both", expand=True)

    def load_data(self) -> None:
        """Override in subclasses to fetch data from API."""
        pass

    def run_api_call(
        self,
        task_func: Callable[[], Any],
        on_success: Callable[[Any], None],
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        """Executes API task asynchronously to prevent freezing the UI."""
        self.banner.clear()
        self.btn_refresh.state(["disabled"])

        def success_wrapper(result):
            self.btn_refresh.state(["!disabled"])
            ok, data = result
            if ok:
                on_success(data)
            else:
                err_msg = str(data)
                self.banner.show_error(err_msg)
                if on_error:
                    on_error(err_msg)

        def error_wrapper(exc):
            self.btn_refresh.state(["!disabled"])
            err_msg = f"Network/Internal Error: {exc}"
            self.banner.show_error(err_msg)
            if on_error:
                on_error(err_msg)

        run_async(self, task_func, on_success=success_wrapper, on_error=error_wrapper)
