"""
frontend_streamlit/pages/loan_page.py
Active and overdue loans list, search, filter and details view.
"""
import streamlit as st
import pandas as pd
from datetime import date
from frontend_streamlit.auth_state import get_token
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import (
    render_header,
    render_pagination_controls,
    show_error,
    show_success,
)


def render_loan_page():
    render_header("Active & Overdue Loans", "Monitor active borrowing, overdue loans, and loan history.", "⏳")
    token = get_token()

    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        status_filter = st.selectbox(
            "Status Filter", ["All", "Active", "Overdue", "Returned", "Lost"], index=1, key="loan_status_filter"
        )
    with c2:
        overdue_only = st.checkbox("Show Overdue Only", value=(status_filter == "Overdue"), key="loan_overdue_chk")
    with c3:
        search_q = st.text_input("Search (Member ID or Loan ID)", placeholder="Search...", key="loan_search_q")

    if "loan_page_num" not in st.session_state:
        st.session_state.loan_page_num = 1

    params = {"page": st.session_state.loan_page_num, "per_page": 15}
    if status_filter != "All" and not overdue_only:
        params["status"] = status_filter
    if overdue_only:
        params["is_overdue"] = True
    if search_q:
        if search_q.isdigit():
            params["member_id"] = int(search_q)

    ok, res = api_client.get_loans(token, params)
    if not ok:
        show_error(f"Could not load loans: {res}")
        return

    loans = res.get("data", []) if isinstance(res, dict) else []
    pagination = res.get("pagination", {}) if isinstance(res, dict) else {}

    if not loans:
        st.info("No loans found matching the criteria.")
        return

    df_loans = pd.DataFrame(loans)
    cols = ["loan_id", "book_title", "member_name", "loan_date", "due_date", "return_date", "status", "days_overdue"]
    present = [c for c in cols if c in df_loans.columns]
    st.dataframe(df_loans[present], use_container_width=True, hide_index=True)

    new_page = render_pagination_controls(
        st.session_state.loan_page_num, pagination.get("total_pages", 1), key_prefix="loans"
    )
    if new_page != st.session_state.loan_page_num:
        st.session_state.loan_page_num = new_page
        st.rerun()

    # Quick Return from list
    st.markdown("---")
    st.subheader("Quick Return for Selected Loan")
    sel_loan_id = st.selectbox(
        "Choose an active/overdue loan to return",
        options=[l["loan_id"] for l in loans if l.get("status") in ("Active", "Overdue")],
        format_func=lambda lid: f"Loan #{lid}: {next((l['book_title'] for l in loans if l['loan_id'] == lid), '')} borrowed by {next((l['member_name'] for l in loans if l['loan_id'] == lid), '')}",
        key="quick_ret_select",
    )
    if sel_loan_id:
        if st.button(f"Return Loan #{sel_loan_id} Now", type="primary", key="quick_ret_btn"):
            ok_r, res_r = api_client.return_book(token, sel_loan_id)
            if ok_r:
                show_success(f"Loan #{sel_loan_id} returned successfully!")
                st.rerun()
            else:
                show_error(f"Return failed: {res_r}")
