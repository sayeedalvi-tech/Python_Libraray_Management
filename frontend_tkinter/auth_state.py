"""
frontend_tkinter/auth_state.py
Centralized authentication state management for the Tkinter desktop app.
"""
from typing import Callable, Dict, List, Optional


class AuthState:
    """Manages active JWT token, current employee details, and observers."""

    def __init__(self):
        self._token: Optional[str] = None
        self._employee: Optional[Dict] = None
        self._listeners: List[Callable[['AuthState'], None]] = []

    def set_auth(self, token: str, employee_data: Dict) -> None:
        self._token = token
        self._employee = employee_data
        self._notify_listeners()

    def clear(self) -> None:
        self._token = None
        self._employee = None
        self._notify_listeners()

    @property
    def token(self) -> Optional[str]:
        return self._token

    @property
    def employee(self) -> Optional[Dict]:
        return self._employee

    @property
    def is_authenticated(self) -> bool:
        return self._token is not None and bool(self._token.strip())

    @property
    def is_admin(self) -> bool:
        if not self._employee:
            return False
        return str(self._employee.get("role", "")).lower() == "admin"

    @property
    def username(self) -> str:
        if not self._employee:
            return "Anonymous"
        return self._employee.get("username", "Unknown")

    @property
    def display_name(self) -> str:
        if not self._employee:
            return "Guest"
        first = self._employee.get("first_name", "")
        last = self._employee.get("last_name", "")
        if first or last:
            return f"{first} {last}".strip()
        return self._employee.get("username", "User")

    @property
    def role(self) -> str:
        if not self._employee:
            return ""
        return str(self._employee.get("role", "")).capitalize()

    def add_listener(self, callback: Callable[['AuthState'], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def remove_listener(self, callback: Callable[['AuthState'], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify_listeners(self) -> None:
        for listener in list(self._listeners):
            try:
                listener(self)
            except Exception as e:
                print(f"[AuthState] Listener error: {e}")


# Global auth state singleton
auth_state = AuthState()
