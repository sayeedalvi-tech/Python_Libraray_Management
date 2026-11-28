"""
frontend_streamlit/pages/book_page.py
Book catalog management: search, filters, pagination, create, update, delete.
"""
import streamlit as st
import pandas as pd
from frontend_streamlit.auth_state import get_token, is_admin
from frontend_streamlit.api_client import api_client
from frontend_streamlit.components.ui import (
    render_header,
    render_pagination_controls,
    show_error,
    show_success,
)


def render_book_page():
    render_header("Book Catalog Management", "Search, filter, view and maintain library books.", "📖")
    token = get_token()
    admin_mode = is_admin()

    # Pre-fetch categories for filters and dropdowns
    cat_ok, cat_res = api_client.get_categories(token)
    categories = cat_res.get("data", []) if cat_ok and isinstance(cat_res, dict) else []
    cat_options = {c["category_id"]: c["name"] for c in categories}
    cat_dropdown_options = {"All Categories": None}
    cat_dropdown_options.update({c["name"]: c["category_id"] for c in categories})

    tab_list, tab_create = st.tabs(["📚 Catalog List & Search", "➕ Add New Book"])

    with tab_create:
        st.subheader("Add a New Book Title")
        with st.form("create_book_form"):
            c1, c2 = st.columns(2)
            with c1:
                title = st.text_input("Title *")
                author = st.text_input("Author *")
                isbn = st.text_input("ISBN * (e.g. 978-0132350884 or 978-...)")
                category_name = st.selectbox(
                    "Category *",
                    options=[c["name"] for c in categories] if categories else ["Default"],
                )
            with c2:
                publisher = st.text_input("Publisher")
                pub_year = st.number_input("Publication Year", min_value=1800, max_value=2100, value=2023)
                total_copies = st.number_input("Initial Copies to Generate", min_value=1, max_value=100, value=1)

            submit_book = st.form_submit_button("Save Book", use_container_width=True)

            if submit_book:
                if not title or not author or not isbn:
                    show_error("Title, Author, and ISBN are required.")
                else:
                    cat_id = next((c["category_id"] for c in categories if c["name"] == category_name), None)
                    payload = {
                        "title": title.strip(),
                        "author": author.strip(),
                        "isbn": isbn.strip(),
                        "category_id": cat_id,
                        "publisher": publisher.strip() if publisher else None,
                        "pub_year": int(pub_year) if pub_year else None,
                        "total_copies": int(total_copies),
                    }
                    ok, res = api_client.create_book(token, payload)
                    if ok:
                        show_success("Book title created successfully!")
                        st.rerun()
                    else:
                        show_error(f"Failed to create book: {res}")

    with tab_list:
        # Search & Filter controls
        fcol1, fcol2, fcol3 = st.columns([2, 1, 1])
        with fcol1:
            search_query = st.text_input("Search Books (Title, Author, ISBN)", key="book_search")
        with fcol2:
            selected_cat_name = st.selectbox("Filter Category", list(cat_dropdown_options.keys()), key="book_cat_filter")
        with fcol3:
            avail_filter = st.selectbox("Availability", ["All", "Available Only"], key="book_avail_filter")

        if "book_page_num" not in st.session_state:
            st.session_state.book_page_num = 1

        params = {"page": st.session_state.book_page_num, "per_page": 10}
        if search_query:
            params["q"] = search_query
        cat_id_selected = cat_dropdown_options.get(selected_cat_name)
        if cat_id_selected:
            params["category_id"] = cat_id_selected
        if avail_filter == "Available Only":
            params["available_only"] = True

        ok, res = api_client.get_books(token, params)
        if not ok:
            show_error(f"Could not load books: {res}")
            return

        book_data = res.get("data", []) if isinstance(res, dict) else []
        pagination = res.get("pagination", {}) if isinstance(res, dict) else {}

        if not book_data:
            st.info("No books matched your criteria.")
            return

        df_books = pd.DataFrame(book_data)
        display_cols = ["book_id", "title", "author", "isbn", "category_name", "total_copies", "available_copies", "pub_year"]
        present_cols = [c for c in display_cols if c in df_books.columns]
        st.dataframe(df_books[present_cols], use_container_width=True, hide_index=True)

        new_page = render_pagination_controls(
            st.session_state.book_page_num, pagination.get("total_pages", 1), key_prefix="books"
        )
        if new_page != st.session_state.book_page_num:
            st.session_state.book_page_num = new_page
            st.rerun()

        # Book Actions (Edit / Delete / Manage Copies)
        st.markdown("---")
        st.subheader("Manage Selected Book")
        selected_book_id = st.selectbox(
            "Select Book by ID to Edit or Delete",
            options=[b["book_id"] for b in book_data],
            format_func=lambda bid: f"ID {bid}: " + next((b['title'] for b in book_data if b['book_id'] == bid), ""),
        )

        curr_book = next((b for b in book_data if b["book_id"] == selected_book_id), None)
        if curr_book:
            e1, e2 = st.columns(2)
            with e1:
                with st.expander("✏️ Edit Book Details", expanded=False):
                    with st.form("edit_book_form"):
                        new_t = st.text_input("Title", value=curr_book.get("title", ""))
                        new_a = st.text_input("Author", value=curr_book.get("author", ""))
                        new_p = st.text_input("Publisher", value=curr_book.get("publisher", "") or "")
                        new_y = st.number_input("Year", value=curr_book.get("pub_year") or 2023)
                        save_btn = st.form_submit_button("Update Book")
                        if save_btn:
                            update_payload = {
                                "title": new_t,
                                "author": new_a,
                                "publisher": new_p if new_p else None,
                                "pub_year": int(new_y) if new_y else None,
                            }
                            u_ok, u_res = api_client.update_book(token, curr_book["book_id"], update_payload)
                            if u_ok:
                                show_success("Book updated!")
                                st.rerun()
                            else:
                                show_error(f"Update failed: {u_res}")

            with e2:
                with st.expander("🗑️ Delete Book (Admin only)", expanded=False):
                    if not admin_mode:
                        st.info("Deleting books requires Admin privileges.")
                    else:
                        st.warning(f"Are you sure you want to delete '{curr_book.get('title')}'?")
                        st.caption("Note: Books with existing loan history cannot be deleted.")
                        if st.button("Confirm Delete Book", key="del_book_btn"):
                            d_ok, d_res = api_client.delete_book(token, curr_book["book_id"])
                            if d_ok:
                                show_success("Book deleted successfully!")
                                st.rerun()
                            else:
                                show_error(f"Delete failed: {d_res}")
