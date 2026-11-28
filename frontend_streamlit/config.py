"""
frontend_streamlit/config.py
Configuration settings for the Streamlit application.
"""
import os

API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:5000/api/v1")
PAGE_TITLE = "Library Circulation & Analytics Tracker"
PAGE_ICON = "📚"
PAGE_LAYOUT = "wide"
ITEMS_PER_PAGE = 15
