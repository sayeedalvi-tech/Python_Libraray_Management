"""
frontend_streamlit/pages/audit_page.py
System audit log viewer: search, filter actions, entities and users.
"""
import streamlit as st
import pandas as pd
from frontend_streamlit.auth_state import get_token
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import (
    render_header,
    render_pagination_controls,
    show_error,
)


def render_audit_page():
    render_header("System Audit History", "Immutable logs of user actions, transactions, and system mutations.", "📜")
    token = get_token()

    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        action_f = st.selectbox(
            "Action Type",
            ["All", "LOGIN", "ISSUE_LOAN", "RETURN_BOOK", "CREATE_BOOK", "UPDATE_BOOK", "CREATE_MEMBER", "UPDATE_MEMBER", "PAY_FINE", "WAIVE_FINE"],
            key="audit_action_f",
        )
    with c2:
        entity_f = st.selectbox(
            "Entity Type",
            ["All", "Loan", "Book", "Member", "Fine", "Employee", "Branch", "Category", "Auth"],
            key="audit_entity_f",
        )
    with c3:
        search_q = st.text_input("Search Logs (Details, Entity ID, User)", key="audit_search_q")

    if "audit_page_num" not in st.session_state:
        st.session_state.audit_page_num = 1

    params = {"page": st.session_state.audit_page_num, "per_page": 20}
    if action_f != "All":
        params["action"] = action_f
    if entity_f != "All":
        params["entity_type"] = entity_f
    if search_q:
        params["q"] = search_q

    ok, res = api_client.get_audit_logs(token, params)
    if not ok:
        show_error(f"Could not load audit logs: {res}")
        return

    logs = res.get("data", []) if isinstance(res, dict) else []
    pagination = res.get("pagination", {}) if isinstance(res, dict) else {}

    if not logs:
        st.info("No audit logs found matching criteria.")
        return

    df_logs = pd.DataFrame(logs)
    cols = ["log_id", "timestamp", "emp_id", "action", "entity_type", "entity_id", "ip_address", "details"]
    present = [c for c in cols if c in df_logs.columns]
    st.dataframe(df_logs[present], use_container_width=True, hide_index=True)

    new_page = render_pagination_controls(
        st.session_state.audit_page_num, pagination.get("total_pages", 1), key_prefix="audit"
    )
    if new_page != st.session_state.audit_page_num:
        st.session_state.audit_page_num = new_page
        st.rerun()
