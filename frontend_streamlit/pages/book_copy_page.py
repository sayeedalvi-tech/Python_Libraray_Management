"""
frontend_streamlit/pages/book_copy_page.py
Book copy management: view physical copies, add copies, update statuses (Available, Loaned, Lost, Damaged).
"""
import streamlit as st
import pandas as pd
from frontend_streamlit.auth_state import get_token
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import render_header, show_error, show_success


def render_book_copy_page():
    render_header("Book Copy Management", "Manage individual physical copies, barcodes and inventory statuses.", "🏷️")
    token = get_token()

    # Step 1: Select or search a book
    search_q = st.text_input("Search Book to inspect copies", placeholder="Search title or ISBN...", key="copy_book_q")
    params = {"per_page": 20}
    if search_q:
        params["q"] = search_q
    ok, res = api_client.get_books(token, params)
    if not ok:
        show_error(f"Failed to fetch books: {res}")
        return

    books = res.get("data", []) if isinstance(res, dict) else []
    if not books:
        st.info("No books found.")
        return

    selected_book_id = st.selectbox(
        "Choose Book Title",
        options=[b["book_id"] for b in books],
        format_func=lambda bid: f"ID {bid}: {next((b['title'] for b in books if b['book_id'] == bid), '')} ({next((b['available_copies'] for b in books if b['book_id'] == bid), 0)}/{next((b['total_copies'] for b in books if b['book_id'] == bid), 0)} available)",
        key="copy_select_book",
    )

    book = next((b for b in books if b["book_id"] == selected_book_id), None)
    if not book:
        return

    st.markdown(f"**Book:** *{book['title']}* | **Author:** {book['author']} | **ISBN:** `{book['isbn']}`")
    st.markdown("---")

    # Load copies for this book
    c_ok, c_res = api_client.get_book_copies(token, book["book_id"])
    copies = c_res.get("data", []) if c_ok and isinstance(c_res, dict) else []

    col_view, col_add = st.columns([2, 1])

    with col_add:
        st.subheader("➕ Add Copies")
        with st.form("add_copies_form"):
            qty = st.number_input("Quantity of copies", min_value=1, max_value=50, value=1)
            barcode = st.text_input("Barcode Prefix / Specific Barcode (Optional)")
            add_btn = st.form_submit_button("Generate & Add Copies", use_container_width=True)
            if add_btn:
                a_ok, a_res = api_client.add_book_copies(
                    token, book["book_id"], quantity=int(qty), barcode=barcode if barcode else None
                )
                if a_ok:
                    show_success(f"Added {qty} copy/copies!")
                    st.rerun()
                else:
                    show_error(f"Failed to add copies: {a_res}")

    with col_view:
        st.subheader("Inventory Copies")
        if not copies:
            st.info("No copies found for this book.")
        else:
            df_copies = pd.DataFrame(copies)
            display_cols = ["copy_id", "barcode", "copy_number", "status", "branch_name"]
            present = [c for c in display_cols if c in df_copies.columns]
            st.dataframe(df_copies[present], use_container_width=True, hide_index=True)

            # Update copy status
            st.markdown("##### Change Copy Status")
            ucol1, ucol2, ucol3 = st.columns([1, 1, 1])
            with ucol1:
                copy_to_edit = st.selectbox(
                    "Select Copy ID",
                    options=[c["copy_id"] for c in copies],
                    format_func=lambda cid: f"Copy #{cid} (Barcode: {next((c['barcode'] for c in copies if c['copy_id'] == cid), 'N/A')})",
                )
            with ucol2:
                new_status = st.selectbox("New Status", ["available", "lost", "repair", "retired"])
            with ucol3:
                st.write("")
                st.write("")
                if st.button("Update Status"):
                    u_ok, u_res = api_client.update_copy_status(token, copy_to_edit, new_status)
                    if u_ok:
                        show_success(f"Copy #{copy_to_edit} updated to {new_status}!")
                        st.rerun()
                    else:
                        show_error(f"Status update failed: {u_res}")
