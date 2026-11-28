"""
frontend_streamlit/pages/fine_page.py
Fine management, fine assessment, payments, waiving, and fine configuration.
"""
import streamlit as st
import pandas as pd
from frontend_streamlit.auth_state import get_token, is_admin
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import (
    render_header,
    render_pagination_controls,
    render_kpi_card,
    show_error,
    show_success,
)


def render_fine_page():
    render_header("Fines & Financial Management", "Track fine assessments, record payments, and manage fee policies.", "💰")
    token = get_token()
    admin_mode = is_admin()

    # Pre-fetch fine configuration
    cfg_ok, cfg_res = api_client.get_fine_config(token)
    fine_cfg = cfg_res.get("data", {}) if cfg_ok and isinstance(cfg_res, dict) else {}
    fine_per_day = fine_cfg.get("fine_per_day")

    # Fine Config Header / Banner
    st.info(f"⚙️ **Current Fine Policy:** FINE_PER_DAY = **${fine_per_day:.2f}** per day" if fine_per_day is not None else "⚠️ **FINE_PER_DAY is NOT CONFIGURED**. Overdue fines cannot be automatically assessed.")

    tab_fines, tab_record_pay, tab_manual, tab_config = st.tabs(
        ["📋 Fines List", "💳 Record Payment", "➕ Assess Manual Fine", "⚙️ Fine Policy Settings"]
    )

    # ── TAB 1: LIST FINES ──
    with tab_fines:
        fcol1, fcol2 = st.columns(2)
        with fcol1:
            status_f = st.selectbox("Filter Status", ["All", "Pending", "Partially Paid", "Paid", "Waived"], key="fine_stat_filter")
        with fcol2:
            member_id_f = st.text_input("Filter by Member ID", key="fine_mem_f")

        if "fine_page_num" not in st.session_state:
            st.session_state.fine_page_num = 1

        params = {"page": st.session_state.fine_page_num, "per_page": 10}
        if status_f != "All":
            params["status"] = status_f
        if member_id_f and member_id_f.isdigit():
            params["member_id"] = int(member_id_f)

        ok, res = api_client.get_fines(token, params)
        if not ok:
            show_error(f"Could not load fines: {res}")
            return

        fines = res.get("data", []) if isinstance(res, dict) else []
        pagination = res.get("pagination", {}) if isinstance(res, dict) else {}

        if not fines:
            st.info("No fines found.")
        else:
            df_f = pd.DataFrame(fines)
            cols = ["fine_id", "loan_id", "member_name", "fine_amount", "amount_paid", "outstanding_amount", "status", "created_at"]
            present = [c for c in cols if c in df_f.columns]
            st.dataframe(df_f[present], use_container_width=True, hide_index=True)

            new_page = render_pagination_controls(
                st.session_state.fine_page_num, pagination.get("total_pages", 1), key_prefix="fines"
            )
            if new_page != st.session_state.fine_page_num:
                st.session_state.fine_page_num = new_page
                st.rerun()

            # Actions on fine
            st.markdown("---")
            st.subheader("Manage Selected Fine")
            sel_fine_id = st.selectbox(
                "Select Fine ID",
                options=[f["fine_id"] for f in fines],
                format_func=lambda fid: f"Fine #{fid}: Outstanding ${next((f['outstanding_amount'] for f in fines if f['fine_id'] == fid), 0.0):.2f} (Status: {next((f['status'] for f in fines if f['fine_id'] == fid), '')})",
                key="sel_fine_action",
            )
            cur_fine = next((f for f in fines if f["fine_id"] == sel_fine_id), None)
            if cur_fine and cur_fine.get("status") in ("Pending", "Partially Paid"):
                wcol1, wcol2 = st.columns(2)
                with wcol1:
                    with st.expander("📝 Adjust Fine Amount"):
                        new_amt = st.number_input("New Total Amount", min_value=0.01, value=float(cur_fine.get("fine_amount", 1.0)), step=0.5)
                        if st.button("Update Fine Amount"):
                            u_ok, u_res = api_client.update_fine(token, cur_fine["fine_id"], new_amt)
                            if u_ok:
                                show_success("Fine amount adjusted!")
                                st.rerun()
                            else:
                                show_error(f"Failed to adjust fine: {u_res}")
                with wcol2:
                    with st.expander("🕊️ Waive / Void Fine"):
                        st.caption("Waiving marks fine as Waived and releases any outstanding balance.")
                        if st.button("Confirm Waive Fine", type="primary"):
                            wv_ok, wv_res = api_client.waive_fine(token, cur_fine["fine_id"])
                            if wv_ok:
                                show_success("Fine waived successfully!")
                                st.rerun()
                            else:
                                show_error(f"Failed to waive fine: {wv_res}")

    # ── TAB 2: RECORD PAYMENT ──
    with tab_record_pay:
        st.subheader("Collect Payment")
        with st.form("pay_fine_form"):
            pay_fine_id = st.number_input("Fine ID to pay", min_value=1, step=1, key="pay_fine_id")
            pay_amount = st.number_input("Payment Amount ($)", min_value=0.01, step=0.5, key="pay_amount")
            pay_method = st.selectbox("Payment Method", ["Cash", "Card", "Online", "Cheque"], key="pay_method")
            submit_pay = st.form_submit_button("Record Payment", use_container_width=True)

            if submit_pay:
                p_ok, p_res = api_client.record_payment(token, int(pay_fine_id), float(pay_amount), pay_method)
                if p_ok:
                    show_success(f"Payment of ${pay_amount:.2f} recorded successfully for Fine #{pay_fine_id}!")
                    st.rerun()
                else:
                    show_error(f"Payment failed: {p_res}")

    # ── TAB 3: ASSESS MANUAL FINE ──
    with tab_manual:
        st.subheader("Assess Fine Manually")
        with st.form("manual_fine_form"):
            loan_id_m = st.number_input("Loan ID associated with fine", min_value=1, step=1)
            fine_amount_m = st.number_input("Fine Amount ($)", min_value=0.01, step=1.0, value=5.0)
            reason_m = st.text_input("Reason (e.g. Lost book, damaged cover, late return)")
            submit_manual = st.form_submit_button("Create Fine", use_container_width=True)

            if submit_manual:
                mf_ok, mf_res = api_client.create_fine(
                    token,
                    {"loan_id": int(loan_id_m), "fine_amount": float(fine_amount_m), "reason": reason_m if reason_m else None},
                )
                if mf_ok:
                    show_success("Fine assessed successfully!")
                    st.rerun()
                else:
                    show_error(f"Failed to assess fine: {mf_res}")

    # ── TAB 4: FINE POLICY SETTINGS (Admin only) ──
    with tab_config:
        st.subheader("Configure Overdue Rate (Admin Only)")
        if not admin_mode:
            st.info("Only administrators can update the fine policy.")
        else:
            with st.form("fine_cfg_form"):
                new_rate = st.number_input("Daily Fine Rate ($)", min_value=0.0, step=0.25, value=float(fine_per_day or 1.0))
                if st.form_submit_button("Save Policy"):
                    c_ok, c_res = api_client.update_fine_config(token, float(new_rate))
                    if c_ok:
                        show_success(f"Daily fine rate updated to ${new_rate:.2f}!")
                        st.rerun()
                    else:
                        show_error(f"Failed to update fine rate: {c_res}")
