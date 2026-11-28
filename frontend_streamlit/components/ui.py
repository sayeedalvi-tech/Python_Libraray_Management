"""
frontend_streamlit/components/ui.py
Reusable UI components: page headers, KPI cards, alerts, confirmation dialogs, and pagination.
"""
import streamlit as st
import plotly.io as pio
from typing import Optional, List, Dict, Any


def render_header(title: str, subtitle: Optional[str] = None, icon: Optional[str] = None):
    """Render a standard header with consistent modern styling."""
    icon_str = f"{icon} " if icon else ""
    st.markdown(f"### {icon_str}{title}")
    if subtitle:
        st.caption(subtitle)
    st.markdown("---")


def render_kpi_card(label: str, value: Any, delta: Optional[str] = None, help_text: Optional[str] = None):
    """Render a metric card in a clean container."""
    st.metric(label=label, value=value, delta=delta, help=help_text)


def show_error(msg: str):
    st.error(f"⚠️ {msg}")


def show_success(msg: str):
    st.success(f"✅ {msg}")


def show_info(msg: str):
    st.info(f"ℹ️ {msg}")


def render_plotly_chart(figure_json: Any, title: Optional[str] = None):
    """Safely parse and render a Plotly figure from JSON string or dict."""
    if not figure_json:
        st.info("No visual data available for this chart.")
        return

    try:
        if isinstance(figure_json, str):
            fig = pio.from_json(figure_json)
        elif isinstance(figure_json, dict):
            import plotly.graph_objects as go
            fig = go.Figure(figure_json)
        else:
            fig = figure_json

        if title:
            fig.update_layout(title_text=title)
        fig.update_layout(
            template="plotly_white",
            margin=dict(l=20, r=20, t=40, b=20),
            autosize=True
        )
        st.plotly_chart(fig, use_container_width=True)
    except Exception as e:
        st.warning(f"Could not render chart: {e}")


def render_pagination_controls(current_page: int, total_pages: int, key_prefix: str = "p") -> int:
    """Render Next/Previous pagination controls."""
    if total_pages <= 1:
        return current_page

    col1, col2, col3, col4, col5 = st.columns([1, 1, 2, 1, 1])
    with col2:
        prev_disabled = current_page <= 1
        if st.button("⬅️ Previous", disabled=prev_disabled, key=f"{key_prefix}_prev"):
            return max(1, current_page - 1)
    with col3:
        st.markdown(
            f"<div style='text-align: center; padding-top: 8px;'>Page <b>{current_page}</b> of <b>{total_pages}</b></div>",
            unsafe_allow_html=True,
        )
    with col4:
        next_disabled = current_page >= total_pages
        if st.button("Next ➡️", disabled=next_disabled, key=f"{key_prefix}_next"):
            return min(total_pages, current_page + 1)

    return current_page
