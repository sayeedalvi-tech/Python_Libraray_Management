"""
frontend_tkinter/app.py
Entry point for the Tkinter desktop librarian application.
"""
import sys
import os

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import tkinter as tk
from frontend_tkinter.config import APP_TITLE, WINDOW_SIZE, MIN_WINDOW_SIZE
from frontend_tkinter.components.style import apply_theme
from frontend_tkinter.auth_state import auth_state
from frontend_tkinter.views.login_view import LoginView
from frontend_tkinter.main_window import MainWindow


class LibraryDesktopApp:
    """Main Tkinter desktop application controller."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(*MIN_WINDOW_SIZE)

        # Apply modern theme
        self.style = apply_theme(self.root)

        self.current_screen = None
        self._show_login()

    def _show_login(self) -> None:
        if self.current_screen:
            self.current_screen.destroy()
        self.current_screen = LoginView(self.root, on_login_success=self._show_main)
        self.current_screen.pack(fill="both", expand=True)

    def _show_main(self) -> None:
        if self.current_screen:
            self.current_screen.destroy()
        self.current_screen = MainWindow(self.root, on_logout=self._show_login)
        self.current_screen.pack(fill="both", expand=True)


def main():
    root = tk.Tk()
    app = LibraryDesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
