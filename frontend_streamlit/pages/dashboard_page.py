"""
frontend_streamlit/pages/dashboard_page.py
Overview dashboard with core KPIs and quick action metrics.
"""
import streamlit as st
import pandas as pd
from frontend_streamlit.auth_state import get_token, get_current_user
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import render_header, render_kpi_card, render_plotly_chart, show_error


def render_dashboard_page():
    user = get_current_user()
    emp_name = user.get("emp_name") or user.get("username", "Staff")
    render_header(f"Dashboard Overview", f"Welcome back, {emp_name}. Real-time library metrics.", "📊")

    token = get_token()
    ok, res = api_client.get_overview_analytics(token)
    if not ok:
        show_error(f"Could not load overview analytics: {res}")
        return

    data = res.get("data", {}) if isinstance(res, dict) else {}
    catalog = data.get("catalog", {})
    members = data.get("members", {})
    circulation = data.get("circulation", {})
    financials = data.get("financials", {})

    # Top KPI Row
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        render_kpi_card("Total Book Titles", catalog.get("total_titles", 0))
    with col2:
        render_kpi_card("Total Copies", catalog.get("total_copies", 0))
    with col3:
        render_kpi_card("Active Members", members.get("active_members", 0))
    with col4:
        render_kpi_card("Active Loans", circulation.get("active_loans", 0))
    with col5:
        render_kpi_card("Overdue Loans", circulation.get("overdue_loans", 0))

    st.markdown("---")

    # Second KPI Row (Financials & Collection)
    fcol1, fcol2, fcol3 = st.columns(3)
    with fcol1:
        render_kpi_card("Total Fines Assessed", f"${float(financials.get('total_fines_assessed', 0.0)):,.2f}")
    with fcol2:
        render_kpi_card("Total Fines Collected", f"${float(financials.get('total_fines_collected', 0.0)):,.2f}")
    with fcol3:
        render_kpi_card("Outstanding Fines", f"${float(financials.get('outstanding_balance', 0.0)):,.2f}")

    st.markdown("---")

    # Quick Visuals
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Monthly Circulation Volumes")
        ok_circ, res_circ = api_client.get_circulation_trends(token)
        if ok_circ and isinstance(res_circ, dict):
            render_plotly_chart(res_circ.get("data", {}).get("chart"))
        else:
            st.info("Circulation charts unavailable.")

    with c2:
        st.subheader("Catalog Category Breakdown")
        ok_cat, res_cat = api_client.get_catalog_analytics(token)
        if ok_cat and isinstance(res_cat, dict):
            render_plotly_chart(res_cat.get("data", {}).get("chart"))
        else:
            st.info("Catalog charts unavailable.")
