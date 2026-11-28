"""
frontend_streamlit/app.py
Main entry point for Streamlit application.
"""
import streamlit as st
import sys
import os

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from frontend_streamlit.config import PAGE_TITLE, PAGE_ICON, PAGE_LAYOUT
from frontend_streamlit.auth_state import init_session_state, is_authenticated
from frontend_streamlit.components.sidebar import render_sidebar
from frontend_streamlit.pages import (
    render_login_page,
    render_dashboard_page,
    render_book_page,
    render_book_copy_page,
    render_member_page,
    render_circulation_page,
    render_loan_page,
    render_fine_page,
    render_category_branch_page,
    render_employee_page,
    render_analytics_page,
    render_audit_page,
)

# Configure Streamlit page layout
st.set_page_config(
    page_title=PAGE_TITLE,
    page_icon=PAGE_ICON,
    layout=PAGE_LAYOUT,
    initial_sidebar_state="expanded",
)

# Initialize JWT session state
init_session_state()

# Custom CSS for modern clean styling
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.8rem;
        font-weight: 700;
    }
    button[kind="primary"] {
        border-radius: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def main():
    if not is_authenticated():
        render_login_page()
        return

    # Render role-aware sidebar navigation
    selected_page = render_sidebar()

    # Dispatch to target page
    page_router = {
        "Dashboard": render_dashboard_page,
        "Book Management": render_book_page,
        "Book Copy Management": render_book_copy_page,
        "Member Management": render_member_page,
        "Circulation": render_circulation_page,
        "Active and Overdue Loans": render_loan_page,
        "Fines and Payments": render_fine_page,
        "Categories and Branches": render_category_branch_page,
        "Employee Administration": render_employee_page,
        "Analytics": render_analytics_page,
        "Audit History": render_audit_page,
    }

    handler = page_router.get(selected_page, render_dashboard_page)
    handler()


if __name__ == "__main__":
    main()
