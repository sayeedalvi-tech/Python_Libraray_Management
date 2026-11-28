"""
frontend_streamlit/pages/member_page.py
Member management: CRUD, membership search/filter, activation/deactivation.
"""
import streamlit as st
import pandas as pd
from datetime import date, timedelta
from frontend_streamlit.auth_state import get_token, is_admin
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import (
    render_header,
    render_pagination_controls,
    show_error,
    show_success,
)


def render_member_page():
    render_header("Member Management", "Register, search, update and maintain library memberships.", "👥")
    token = get_token()
    admin_mode = is_admin()

    tab_list, tab_create = st.tabs(["📋 Member Directory", "➕ Register New Member"])

    with tab_create:
        st.subheader("Register New Member")
        with st.form("create_member_form"):
            c1, c2 = st.columns(2)
            with c1:
                first_name = st.text_input("First Name *")
                last_name = st.text_input("Last Name")
                email = st.text_input("Email Address")
                phone = st.text_input("Phone Number")
            with c2:
                mem_type = st.selectbox("Membership Type", ["Standard", "Student", "Faculty", "Senior"])
                expiry_dt = st.date_input("Membership Expiry", value=date.today() + timedelta(days=365))
                address = st.text_area("Address (Optional)")

            submit_mem = st.form_submit_button("Register Member", use_container_width=True)
            if submit_mem:
                if not first_name:
                    show_error("First Name is required.")
                else:
                    payload = {
                        "first_name": first_name.strip(),
                        "last_name": last_name.strip() if last_name else None,
                        "email": email.strip() if email else None,
                        "phone": phone.strip() if phone else None,
                        "membership_type": mem_type,
                        "expiration_date": expiry_dt.isoformat(),
                        "address": address.strip() if address else None,
                    }
                    ok, res = api_client.create_member(token, payload)
                    if ok:
                        show_success("Member registered successfully!")
                        st.rerun()
                    else:
                        show_error(f"Failed to register member: {res}")

    with tab_list:
        col_s, col_st, col_t = st.columns([2, 1, 1])
        with col_s:
            search_q = st.text_input("Search (Name, Email, Phone)", key="member_search_input")
        with col_st:
            status_f = st.selectbox("Status", ["All", "Active", "Inactive", "Suspended", "Expired"], key="member_stat_filter")
        with col_t:
            type_f = st.selectbox("Type", ["All", "Standard", "Student", "Faculty", "Senior"], key="member_type_filter")

        if "member_page_num" not in st.session_state:
            st.session_state.member_page_num = 1

        params = {"page": st.session_state.member_page_num, "per_page": 10}
        if search_q:
            params["q"] = search_q
        if status_f != "All":
            params["status"] = status_f
        if type_f != "All":
            params["membership_type"] = type_f

        ok, res = api_client.get_members(token, params)
        if not ok:
            show_error(f"Could not load members: {res}")
            return

        members = res.get("data", []) if isinstance(res, dict) else []
        pagination = res.get("pagination", {}) if isinstance(res, dict) else {}

        if not members:
            st.info("No members found matching criteria.")
            return

        df_m = pd.DataFrame(members)
        cols = ["member_id", "first_name", "last_name", "full_name", "email", "phone", "membership_type", "status", "expiration_date"]
        present = [c for c in cols if c in df_m.columns]
        st.dataframe(df_m[present], use_container_width=True, hide_index=True)

        new_page = render_pagination_controls(
            st.session_state.member_page_num, pagination.get("total_pages", 1), key_prefix="members"
        )
        if new_page != st.session_state.member_page_num:
            st.session_state.member_page_num = new_page
            st.rerun()

        # Member Actions
        st.markdown("---")
        st.subheader("Manage Member Actions")
        sel_member_id = st.selectbox(
            "Select Member to Manage",
            options=[m["member_id"] for m in members],
            format_func=lambda mid: f"ID {mid}: {next((m['full_name'] for m in members if m['member_id'] == mid), '')} ({next((m['status'] for m in members if m['member_id'] == mid), '')})",
        )

        curr_m = next((m for m in members if m["member_id"] == sel_member_id), None)
        if curr_m:
            act1, act2 = st.columns(2)
            with act1:
                with st.expander("✏️ Update Details", expanded=False):
                    with st.form("edit_member_form"):
                        new_name = st.text_input("First Name", value=curr_m.get("first_name", ""))
                        new_last = st.text_input("Last Name", value=curr_m.get("last_name", "") or "")
                        new_email = st.text_input("Email", value=curr_m.get("email", "") or "")
                        new_phone = st.text_input("Phone", value=curr_m.get("phone", "") or "")
                        if st.form_submit_button("Save Changes"):
                            up_payload = {"first_name": new_name, "last_name": new_last if new_last else None, "email": new_email if new_email else None, "phone": new_phone if new_phone else None}
                            u_ok, u_res = api_client.update_member(token, curr_m["member_id"], up_payload)
                            if u_ok:
                                show_success("Member updated!")
                                st.rerun()
                            else:
                                show_error(f"Update failed: {u_res}")

            with act2:
                with st.expander("⚡ Status & Security Actions", expanded=False):
                    is_active = curr_m.get("status") == "Active"
                    if is_active:
                        if st.button("🚫 Deactivate / Suspend Member", key="deact_btn"):
                            d_ok, d_res = api_client.deactivate_member(token, curr_m["member_id"])
                            if d_ok:
                                show_success("Member deactivated!")
                                st.rerun()
                            else:
                                show_error(f"Deactivation failed: {d_res}")
                    else:
                        if st.button("✅ Reactivate Member", key="react_btn"):
                            r_ok, r_res = api_client.reactivate_member(token, curr_m["member_id"])
                            if r_ok:
                                show_success("Member reactivated!")
                                st.rerun()
                            else:
                                show_error(f"Reactivation failed: {r_res}")

                    if admin_mode:
                        st.markdown("---")
                        if st.button("🗑️ Hard Delete Member (Admin)", key="del_mem_btn"):
                            del_ok, del_res = api_client.delete_member(token, curr_m["member_id"])
                            if del_ok:
                                show_success("Member deleted!")
                                st.rerun()
                            else:
                                show_error(f"Delete failed: {del_res}")
