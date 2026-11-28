"""
frontend_streamlit/pages/category_branch_page.py
Manage Categories and Library Branches.
"""
import streamlit as st
import pandas as pd
from frontend_streamlit.auth_state import get_token, is_admin
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import render_header, show_error, show_success


def render_category_branch_page():
    render_header("Categories & Branches", "Manage library classifications, departments and branch locations.", "🏢")
    token = get_token()
    admin_mode = is_admin()

    tab_cat, tab_branch = st.tabs(["📚 Categories", "🏛️ Branches"])

    # ── TAB 1: CATEGORIES ──
    with tab_cat:
        col_c_list, col_c_add = st.columns([2, 1])

        with col_c_add:
            st.subheader("Add Category")
            if not admin_mode:
                st.info("Creating categories requires Admin role.")
            else:
                with st.form("create_cat_form"):
                    cat_name = st.text_input("Category Name *")
                    cat_sec = st.text_input("Section Code (e.g. CS, LIT, SCI)")
                    cat_desc = st.text_area("Description")
                    if st.form_submit_button("Add Category", use_container_width=True):
                        if not cat_name:
                            show_error("Category Name is required.")
                        else:
                            c_ok, c_res = api_client.create_category(
                                token,
                                {"name": cat_name.strip(), "section_code": cat_sec.strip() if cat_sec else None, "description": cat_desc.strip() if cat_desc else None},
                            )
                            if c_ok:
                                show_success("Category created!")
                                st.rerun()
                            else:
                                show_error(f"Failed to create category: {c_res}")

        with col_c_list:
            st.subheader("Category Directory")
            ok, res = api_client.get_categories(token)
            categories = res.get("data", []) if ok and isinstance(res, dict) else []
            if categories:
                df_cat = pd.DataFrame(categories)
                cols = ["category_id", "name", "section_code", "description"]
                present = [c for c in cols if c in df_cat.columns]
                st.dataframe(df_cat[present], use_container_width=True, hide_index=True)

                if admin_mode:
                    st.markdown("##### Delete Category")
                    sel_cat_del = st.selectbox(
                        "Select Category to delete",
                        options=[c["category_id"] for c in categories],
                        format_func=lambda cid: f"ID {cid}: {next((c['name'] for c in categories if c['category_id'] == cid), '')}",
                    )
                    if st.button("Delete Selected Category"):
                        del_ok, del_res = api_client.delete_category(token, sel_cat_del)
                        if del_ok:
                            show_success("Category deleted!")
                            st.rerun()
                        else:
                            show_error(f"Cannot delete category: {del_res}")
            else:
                st.info("No categories found.")

    # ── TAB 2: BRANCHES ──
    with tab_branch:
        col_b_list, col_b_add = st.columns([2, 1])

        with col_b_add:
            st.subheader("Add Branch")
            if not admin_mode:
                st.info("Creating branches requires Admin role.")
            else:
                with st.form("create_branch_form"):
                    b_id = st.text_input("Branch ID * (e.g. B001)")
                    b_name = st.text_input("Branch Name *")
                    b_loc = st.text_input("Location")
                    b_phone = st.text_input("Phone Number")
                    if st.form_submit_button("Add Branch", use_container_width=True):
                        if not b_id or not b_name:
                            show_error("Branch ID and Branch Name are required.")
                        else:
                            b_ok, b_res = api_client.create_branch(
                                token,
                                {"branch_id": b_id.strip(), "branch_name": b_name.strip(), "location": b_loc.strip() if b_loc else None, "phone": b_phone.strip() if b_phone else None},
                            )
                            if b_ok:
                                show_success("Branch created!")
                                st.rerun()
                            else:
                                show_error(f"Failed to create branch: {b_res}")

        with col_b_list:
            st.subheader("Branch Directory")
            b_ok, b_res = api_client.get_branches(token)
            branches = b_res.get("data", []) if b_ok and isinstance(b_res, dict) else []
            if branches:
                df_b = pd.DataFrame(branches)
                cols = ["branch_id", "branch_name", "location", "phone", "manager_id"]
                present = [c for c in cols if c in df_b.columns]
                st.dataframe(df_b[present], use_container_width=True, hide_index=True)

                if admin_mode:
                    st.markdown("##### Delete Branch")
                    sel_b_del = st.selectbox(
                        "Select Branch to delete",
                        options=[b["branch_id"] for b in branches],
                        format_func=lambda bid: f"ID {bid}: {next((b['branch_name'] for b in branches if b['branch_id'] == bid), '')}",
                    )
                    if st.button("Delete Selected Branch"):
                        bdel_ok, bdel_res = api_client.delete_branch(token, sel_b_del)
                        if bdel_ok:
                            show_success("Branch deleted!")
                            st.rerun()
                        else:
                            show_error(f"Cannot delete branch: {bdel_res}")
            else:
                st.info("No branches found.")
