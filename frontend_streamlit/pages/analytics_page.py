"""
frontend_streamlit/pages/analytics_page.py
Deep library analytics dashboard powered by the Analytics REST API and Plotly.
Uses actual API response keys as returned by Phase 6 analytics service.
"""
import streamlit as st
import pandas as pd
from frontend_streamlit.auth_state import get_token
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import (
    render_header,
    render_kpi_card,
    render_plotly_chart,
    show_error,
)


def render_analytics_page():
    render_header("Library Analytics Engine", "Interactive data analytics, borrowing trends, financials and catalog distributions.", "📈")
    token = get_token()

    tab_overview, tab_circ, tab_cat, tab_mem, tab_fin, tab_dq = st.tabs(
        ["📊 Overview", "🔄 Circulation Trends", "📚 Catalog & Books", "👥 Member Analytics", "💰 Fines & Payments", "🔍 Data Quality & Provenance"]
    )

    # ── TAB 0: OVERVIEW ──
    with tab_overview:
        st.subheader("Library-Wide KPIs")
        o_ok, o_res = api_client.get_overview_analytics(token)
        if o_ok and isinstance(o_res, dict):
            o_data = o_res.get("data", {})
            catalog = o_data.get("catalog", {})
            members = o_data.get("members", {})
            circulation = o_data.get("circulation", {})
            financials = o_data.get("financials", {})

            krow1 = st.columns(5)
            krow1[0].metric("Total Titles", catalog.get("total_titles", 0))
            krow1[1].metric("Total Copies", catalog.get("total_copies", 0))
            krow1[2].metric("Available Copies", catalog.get("available_copies", 0))
            krow1[3].metric("Total Members", members.get("total_members", 0))
            krow1[4].metric("Active Members", members.get("active_members", 0))

            krow2 = st.columns(5)
            krow2[0].metric("Active Loans", circulation.get("active_loans", 0))
            krow2[1].metric("Overdue Loans", circulation.get("overdue_loans", 0))
            krow2[2].metric("Fines Assessed", f"${float(financials.get('total_fines_assessed', 0)):,.2f}")
            krow2[3].metric("Fines Collected", f"${float(financials.get('total_fines_collected', 0)):,.2f}")
            krow2[4].metric("Outstanding", f"${float(financials.get('outstanding_balance', 0)):,.2f}")
        else:
            show_error(f"Failed to load overview: {o_res}")

    # ── TAB 1: CIRCULATION TRENDS ──
    with tab_circ:
        st.subheader("Monthly Circulation Trends")
        c_ok, c_res = api_client.get_circulation_trends(token)
        if c_ok and isinstance(c_res, dict):
            c_data = c_res.get("data", {})
            render_plotly_chart(c_data.get("chart"), "Loan Volume & Overdue Loan Evolution")

            col1, col2 = st.columns(2)
            with col1:
                rate = c_data.get("return_rate_percent") or c_data.get("return_rate") or 0
                render_kpi_card("Overall Return Rate", f"{float(rate):.1f}%")
            with col2:
                avg_dur = c_data.get("avg_duration_days") or c_data.get("avg_loan_duration_days") or 0
                render_kpi_card("Average Loan Duration", f"{float(avg_dur):.1f} days")

            st.markdown("##### Monthly Trends Data Table")
            df_m = pd.DataFrame(c_data.get("monthly_trends", []))
            if not df_m.empty:
                st.dataframe(df_m, use_container_width=True, hide_index=True)
        else:
            show_error(f"Failed to load circulation trends: {c_res}")

    # ── TAB 2: CATALOG & BOOKS ──
    with tab_cat:
        st.subheader("Catalog & Category Distribution")
        cat_ok, cat_res = api_client.get_catalog_analytics(token)
        if cat_ok and isinstance(cat_res, dict):
            cat_data = cat_res.get("data", {})
            render_plotly_chart(cat_data.get("chart"), "Books by Category")

            col_a, col_p = st.columns(2)
            with col_a:
                st.markdown("##### 🏆 Top Authors")
                # API returns top_authors (not top_10_authors)
                top_authors = cat_data.get("top_authors") or cat_data.get("top_10_authors", [])
                df_auth = pd.DataFrame(top_authors)
                if not df_auth.empty:
                    st.dataframe(df_auth, use_container_width=True, hide_index=True)
            with col_p:
                st.markdown("##### 📚 Top Borrowed Books")
                top_books = cat_data.get("top_borrowed_books") or cat_data.get("top_publishers", [])
                df_pub = pd.DataFrame(top_books)
                if not df_pub.empty:
                    st.dataframe(df_pub, use_container_width=True, hide_index=True)
        else:
            show_error(f"Failed to load catalog analytics: {cat_res}")

    # ── TAB 3: MEMBER ANALYTICS ──
    with tab_mem:
        st.subheader("Member Demographics & Engagement")
        m_ok, m_res = api_client.get_member_analytics(token)
        if m_ok and isinstance(m_res, dict):
            m_data = m_res.get("data", {})
            render_plotly_chart(m_data.get("chart"), "Member Status & Membership Type Breakdown")

            mc1, mc2 = st.columns(2)
            with mc1:
                total = m_data.get("total_members") or 0
                render_kpi_card("Total Members", total)
            with mc2:
                pen = m_data.get("borrower_penetration_pct") or m_data.get("borrower_penetration_percent") or m_data.get("borrower_penetration") or 0
                render_kpi_card("Borrower Penetration", f"{float(pen):.1f}%")

            st.markdown("##### Membership Type Counts")
            type_data = m_data.get("type_breakdown") or m_data.get("type_distribution", {})
            df_mtypes = pd.DataFrame(list(type_data.items()), columns=["Type", "Count"])
            st.dataframe(df_mtypes, use_container_width=True, hide_index=True)
        else:
            show_error(f"Failed to load member analytics: {m_res}")

    # ── TAB 4: FINES & PAYMENTS ──
    with tab_fin:
        st.subheader("Financial Performance & Collections")
        f_ok, f_res = api_client.get_fines_payments_analytics(token)
        if f_ok and isinstance(f_res, dict):
            f_data = f_res.get("data", {})
            render_plotly_chart(f_data.get("chart"), "Payment Methods Distribution")

            fc1, fc2, fc3 = st.columns(3)
            with fc1:
                total_assessed = f_data.get("total_fines_assessed") or 0
                render_kpi_card("Total Assessed Fines", f"${float(total_assessed):,.2f}")
            with fc2:
                collected = f_data.get("total_collected") or f_data.get("total_fines_collected") or 0
                render_kpi_card("Total Collections", f"${float(collected):,.2f}")
            with fc3:
                rate = f_data.get("collection_rate_percent") or f_data.get("collection_rate") or 0
                render_kpi_card("Collection Efficiency", f"{float(rate):.1f}%")
        else:
            show_error(f"Failed to load fine analytics: {f_res}")

    # ── TAB 5: DATA QUALITY & PROVENANCE ──
    with tab_dq:
        st.subheader("ETL Provenance & Data Quality Audit")
        dq_ok, dq_res = api_client.get_data_quality_analytics(token)
        if dq_ok and isinstance(dq_res, dict):
            dq_data = dq_res.get("data", {})
            st.markdown("##### Source Provenance Split (Source A, Source B, Synthetic)")
            prov_data = dq_data.get("source_provenance") or dq_data.get("provenance", {})
            if isinstance(prov_data, dict):
                rows = []
                for entity, sources in prov_data.items():
                    if isinstance(sources, dict):
                        row = {"Entity": entity.capitalize()}
                        row.update(sources)
                        rows.append(row)
                    else:
                        rows.append({"Entity": entity, "Count": sources})
                df_prov = pd.DataFrame(rows)
            else:
                df_prov = pd.DataFrame(prov_data)
            if not df_prov.empty:
                st.dataframe(df_prov, use_container_width=True, hide_index=True)

            st.markdown("##### Missing / Null Values Audit")
            null_audit = dq_data.get("null_audit", {})
            if null_audit:
                df_nulls = pd.DataFrame(list(null_audit.items()), columns=["Table/Field", "Null Count"])
                st.dataframe(df_nulls, use_container_width=True, hide_index=True)

            st.markdown("##### ETL Import Batches")
            batches = dq_data.get("recent_import_batches") or dq_data.get("import_batches", [])
            df_batches = pd.DataFrame(batches)
            if not df_batches.empty:
                st.dataframe(df_batches, use_container_width=True, hide_index=True)
        else:
            show_error(f"Failed to load data quality analytics: {dq_res}")
