"""
frontend_streamlit/pages/circulation_page.py
Circulation workflows: Issue book copies and return loaned books.
"""
import streamlit as st
from datetime import date
from frontend_streamlit.auth_state import get_token
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import render_header, show_error, show_success


def render_circulation_page():
    render_header("Circulation Desk", "Issue physical book copies to members or process book returns.", "🔄")
    token = get_token()

    tab_issue, tab_return = st.tabs(["📤 Issue Book Copy", "📥 Return Book"])

    # ── TAB 1: ISSUE BOOK ──
    with tab_issue:
        st.subheader("Issue a Book to a Member")
        st.caption("Validates member active status, expiry, and copy availability with concurrency protection.")

        col_search_book, col_search_mem = st.columns(2)

        with col_search_book:
            st.markdown("##### 1. Find Available Copy")
            book_kw = st.text_input("Search Book", placeholder="Title, author, or ISBN...", key="issue_book_kw")
            b_params = {"available_only": True, "per_page": 10}
            if book_kw:
                b_params["q"] = book_kw

            b_ok, b_res = api_client.get_books(token, b_params)
            avail_books = b_res.get("data", []) if b_ok and isinstance(b_res, dict) else []

            selected_book_id = None
            if avail_books:
                selected_book_id = st.selectbox(
                    "Select Book Title",
                    options=[b["book_id"] for b in avail_books],
                    format_func=lambda bid: f"ID {bid}: {next((b['title'] for b in avail_books if b['book_id'] == bid), '')} ({next((b['available_copies'] for b in avail_books if b['book_id'] == bid), 0)} avail)",
                    key="issue_book_select",
                )

            selected_copy_id = None
            if selected_book_id:
                c_ok, c_res = api_client.get_book_copies(token, selected_book_id)
                all_copies = c_res.get("data", []) if c_ok and isinstance(c_res, dict) else []
                avail_copies = [c for c in all_copies if c.get("status") == "available"]

                if avail_copies:
                    selected_copy_id = st.selectbox(
                        "Select Available Copy",
                        options=[c["copy_id"] for c in avail_copies],
                        format_func=lambda cid: f"Copy #{cid} (Barcode: {next((c['barcode'] for c in avail_copies if c['copy_id'] == cid), 'N/A')})",
                        key="issue_copy_select",
                    )
                else:
                    st.warning("No copies are currently in 'Available' status for this book.")

        with col_search_mem:
            st.markdown("##### 2. Find Active Member")
            mem_kw = st.text_input("Search Member", placeholder="Name, email, or phone...", key="issue_mem_kw")
            m_params = {"status": "Active", "per_page": 10}
            if mem_kw:
                m_params["q"] = mem_kw

            m_ok, m_res = api_client.get_members(token, m_params)
            active_mems = m_res.get("data", []) if m_ok and isinstance(m_res, dict) else []

            selected_member_id = None
            if active_mems:
                selected_member_id = st.selectbox(
                    "Select Active Member",
                    options=[m["member_id"] for m in active_mems],
                    format_func=lambda mid: f"ID {mid}: {next((m['name'] for m in active_mems if m['member_id'] == mid), '')} ({next((m['membership_type'] for m in active_mems if m['member_id'] == mid), '')})",
                    key="issue_member_select",
                )
            else:
                st.warning("No active members found.")

        st.markdown("---")
        notes = st.text_input("Issue Notes (Optional)", key="issue_notes")
        if st.button("Confirm Book Issue", type="primary", use_container_width=True, key="btn_issue_confirm"):
            if not selected_copy_id or not selected_member_id:
                show_error("Please select both an available book copy and an active member.")
            else:
                payload = {
                    "copy_id": selected_copy_id,
                    "member_id": selected_member_id,
                    "notes": notes if notes else None,
                }
                iss_ok, iss_res = api_client.issue_book(token, payload)
                if iss_ok:
                    loan_data = iss_res.get("data", {}) if isinstance(iss_res, dict) else {}
                    show_success(
                        f"Book issued successfully! Loan #{loan_data.get('loan_id')}, Due Date: {loan_data.get('due_date')}"
                    )
                    st.rerun()
                else:
                    show_error(f"Issue failed: {iss_res}")

    # ── TAB 2: RETURN BOOK ──
    with tab_return:
        st.subheader("Process Book Return")
        st.caption("Calculates overdue days and automatically assesses fines if overdue and configured.")

        loan_id_input = st.number_input("Enter Loan ID to return", min_value=1, step=1, key="ret_loan_id_input")
        return_date = st.date_input("Return Date", value=date.today(), key="ret_date_input")

        if st.button("Process Return", type="primary", key="btn_process_return"):
            ok_ret, res_ret = api_client.return_book(token, int(loan_id_input), return_date=return_date.isoformat())
            if ok_ret:
                ret_data = res_ret.get("data", {}) if isinstance(res_ret, dict) else {}
                fine = ret_data.get("fine")
                msg = f"Loan #{loan_id_input} returned successfully! Status: {ret_data.get('status')}."
                if fine:
                    msg += f" Overdue fine assessed: ${fine.get('fine_amount'):.2f} ({fine.get('days_overdue')} days overdue)."
                show_success(msg)
                st.rerun()
            else:
                show_error(f"Return failed: {res_ret}")
