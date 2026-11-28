"""
frontend_streamlit/pages/employee_page.py
Employee administration (Admin only): CRUD, roles, deactivation.
"""
import streamlit as st
import pandas as pd
from frontend_streamlit.auth_state import get_token, is_admin
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import render_header, show_error, show_success


def render_employee_page():
    render_header("Employee Administration", "Staff management, account provisioning, roles and permissions.", "🛡️")
    token = get_token()

    if not is_admin():
        show_error("Access Denied: Only administrators can view and manage employees.")
        return

    # Pre-fetch branches for branch assignment
    b_ok, b_res = api_client.get_branches(token)
    branches = b_res.get("data", []) if b_ok and isinstance(b_res, dict) else []
    branch_opts = {b["branch_name"]: b["branch_id"] for b in branches}

    tab_list, tab_create = st.tabs(["👥 Staff Directory", "➕ Provision New Employee"])

    with tab_create:
        st.subheader("Provision New Employee Account")
        with st.form("create_emp_form"):
            c1, c2 = st.columns(2)
            with c1:
                emp_id = st.text_input("Employee ID * (e.g. E012)")
                emp_name = st.text_input("Full Name *")
                username = st.text_input("Username *")
                password = st.text_input("Temporary Password *", type="password")
            with c2:
                position = st.text_input("Job Position (e.g. Senior Librarian)")
                role = st.selectbox("System Role *", ["librarian", "admin"])
                branch_choice = st.selectbox("Assigned Branch", list(branch_opts.keys()) if branch_opts else ["None"])

            if st.form_submit_button("Create Employee Account", use_container_width=True):
                if not emp_id or not emp_name or not username or not password:
                    show_error("Employee ID, Full Name, Username, and Password are required.")
                else:
                    b_id = branch_opts.get(branch_choice)
                    payload = {
                        "emp_id": emp_id.strip(),
                        "emp_name": emp_name.strip(),
                        "username": username.strip().lower(),
                        "password": password,
                        "position": position.strip() if position else None,
                        "role": role,
                        "branch_id": b_id,
                    }
                    e_ok, e_res = api_client.create_employee(token, payload)
                    if e_ok:
                        show_success("Employee created successfully!")
                        st.rerun()
                    else:
                        show_error(f"Failed to create employee: {e_res}")

    with tab_list:
        scol1, scol2 = st.columns([2, 1])
        with scol1:
            q_search = st.text_input("Search Staff (Name, Username, ID)", key="emp_search_q")
        with scol2:
            st_filter = st.selectbox("Status", ["All", "Active", "Inactive"], key="emp_stat_f")

        ok, res = api_client.get_employees(token, search=q_search if q_search else None, status=st_filter if st_filter != "All" else None)
        employees = res.get("data", []) if ok and isinstance(res, dict) else []

        if not employees:
            st.info("No employees found.")
        else:
            df_e = pd.DataFrame(employees)
            cols = ["emp_id", "emp_name", "username", "role", "position", "branch_name", "status"]
            present = [c for c in cols if c in df_e.columns]
            st.dataframe(df_e[present], use_container_width=True, hide_index=True)

            st.markdown("---")
            st.subheader("Manage Staff Account")
            sel_emp_id = st.selectbox(
                "Select Employee",
                options=[e["emp_id"] for e in employees],
                format_func=lambda eid: f"{eid}: {next((e['emp_name'] for e in employees if e['emp_id'] == eid), '')} ({next((e['role'] for e in employees if e['emp_id'] == eid), '')})",
                key="sel_emp_action",
            )

            cur_emp = next((e for e in employees if e["emp_id"] == sel_emp_id), None)
            if cur_emp:
                col_r, col_d = st.columns(2)
                with col_r:
                    with st.expander("🛡️ Change System Role"):
                        new_r = st.selectbox("Role", ["librarian", "admin"], index=0 if cur_emp.get("role") == "librarian" else 1)
                        if st.button("Update Role"):
                            r_ok, r_res = api_client.update_employee_role(token, cur_emp["emp_id"], new_r)
                            if r_ok:
                                show_success("Role updated!")
                                st.rerun()
                            else:
                                show_error(f"Failed to update role: {r_res}")

                with col_d:
                    with st.expander("⚡ Account Status"):
                        if cur_emp.get("status") == "Active":
                            if st.button("🚫 Deactivate Account"):
                                d_ok, d_res = api_client.deactivate_employee(token, cur_emp["emp_id"])
                                if d_ok:
                                    show_success("Employee deactivated!")
                                    st.rerun()
                                else:
                                    show_error(f"Deactivation failed: {d_res}")
                        else:
                            st.caption("Account is currently inactive.")
