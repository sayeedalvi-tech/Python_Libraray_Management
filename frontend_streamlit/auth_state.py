"""
frontend_streamlit/auth_state.py
Session state management for JWT authentication, identity and roles.
"""
import streamlit as st
from frontend_streamlit.api_client import api_client


def init_session_state():
    """Ensure all required auth state variables exist in st.session_state."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "token" not in st.session_state:
        st.session_state.token = None
    if "refresh_token" not in st.session_state:
        st.session_state.refresh_token = None
    if "user" not in st.session_state:
        st.session_state.user = None  # {'emp_id': ..., 'username': ..., 'role': ..., 'emp_name': ...}
    if "current_page" not in st.session_state:
        st.session_state.current_page = "Dashboard"


def login_user(username: str, password: str) -> tuple[bool, str]:
    """Attempt login via REST API and set session state upon success."""
    ok, res = api_client.login(username, password)
    if ok and isinstance(res, dict) and "data" in res:
        payload = res["data"]
        st.session_state.authenticated = True
        st.session_state.token = payload.get("access_token")
        st.session_state.refresh_token = payload.get("refresh_token")
        st.session_state.user = payload.get("employee")
        return True, "Login successful!"
    elif ok and isinstance(res, dict) and "access_token" in res:
        st.session_state.authenticated = True
        st.session_state.token = res.get("access_token")
        st.session_state.refresh_token = res.get("refresh_token")
        st.session_state.user = res.get("employee")
        return True, "Login successful!"
    else:
        err = res if isinstance(res, str) else res.get("error", "Login failed")
        return False, err


def logout_user():
    """Log out the current user and revoke access token."""
    if st.session_state.token:
        try:
            api_client.logout(st.session_state.token)
        except Exception:
            pass
    st.session_state.authenticated = False
    st.session_state.token = None
    st.session_state.refresh_token = None
    st.session_state.user = None
    st.session_state.current_page = "Login"


def is_authenticated() -> bool:
    return bool(st.session_state.get("authenticated") and st.session_state.get("token"))


def is_admin() -> bool:
    user = st.session_state.get("user")
    if user and isinstance(user, dict):
        return user.get("role", "").lower() == "admin"
    return False


def get_current_user() -> dict:
    return st.session_state.get("user") or {}


def get_token() -> str:
    return st.session_state.get("token") or ""
