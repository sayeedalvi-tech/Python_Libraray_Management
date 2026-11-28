"""
frontend_streamlit/components/sidebar.py
Navigation sidebar and active session controls.
"""
import streamlit as st
from frontend_streamlit.auth_state import (
    is_authenticated,
    is_admin,
    get_current_user,
    logout_user,
)


def render_sidebar():
    """Render the application sidebar with role-aware navigation and user info."""
    st.sidebar.title("📚 Library Manager")

    if not is_authenticated():
        st.sidebar.info("Please log in to access the system.")
        return "Login"

    user = get_current_user()
    emp_name = user.get("emp_name") or user.get("username", "Staff")
    role = user.get("role", "librarian").upper()
    admin_mode = is_admin()

    st.sidebar.markdown(f"**User:** {emp_name}")
    st.sidebar.markdown(f"**Role:** `{role}`")
    st.sidebar.markdown("---")

    # Define navigation options
    nav_options = [
        "📊 Dashboard",
        "📖 Book Management",
        "🏷️ Book Copy Management",
        "👥 Member Management",
        "🔄 Circulation (Issue/Return)",
        "⏳ Active & Overdue Loans",
        "💰 Fines & Payments",
        "🏢 Categories & Branches",
    ]

    if admin_mode:
        nav_options.append("🛡️ Employee Administration")

    nav_options.extend([
        "📈 Analytics Engine",
        "📜 Audit History",
    ])

    current_selection = st.sidebar.radio("Navigate to:", nav_options, index=0)

    st.sidebar.markdown("---")
    if st.sidebar.button("🚪 Logout", use_container_width=True):
        logout_user()
        st.rerun()

    # Map radio choice back to canonical page name
    mapping = {
        "📊 Dashboard": "Dashboard",
        "📖 Book Management": "Book Management",
        "🏷️ Book Copy Management": "Book Copy Management",
        "👥 Member Management": "Member Management",
        "🔄 Circulation (Issue/Return)": "Circulation",
        "⏳ Active & Overdue Loans": "Active and Overdue Loans",
        "💰 Fines & Payments": "Fines and Payments",
        "🏢 Categories & Branches": "Categories and Branches",
        "🛡️ Employee Administration": "Employee Administration",
        "📈 Analytics Engine": "Analytics",
        "📜 Audit History": "Audit History",
    }

    return mapping.get(current_selection, "Dashboard")
