"""
frontend_streamlit/pages/login_page.py
Login page implementation.
"""
import streamlit as st
from frontend_streamlit.auth_state import login_user, is_authenticated
from frontend_streamlit.components.ui import render_header, show_error, show_success


def render_login_page():
    render_header("Welcome to Library Tracker", "Please sign in with your employee account.", "🔐")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="e.g. admin or employee username")
            password = st.text_input("Password", type="password", placeholder="Enter your password")
            submit = st.form_submit_button("Sign In", use_container_width=True)

            if submit:
                if not username or not password:
                    show_error("Please enter both username and password.")
                else:
                    success, msg = login_user(username, password)
                    if success:
                        st.session_state.current_page = "Dashboard"
                        show_success("Login successful! Redirecting...")
                        st.rerun()
                    else:
                        show_error(f"Login failed: {msg}")

        st.caption("🔒 All sessions are protected with JWT tokens and verified against MySQL.")
