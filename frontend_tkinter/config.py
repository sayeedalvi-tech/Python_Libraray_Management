"""
frontend_tkinter/config.py
Configuration and theme settings for the Tkinter desktop application.
"""
import os

API_BASE_URL = os.environ.get("LIBRARY_API_URL", "http://127.0.0.1:5000/api/v1")

# Application window
APP_TITLE = "Library Circulation & Analytics System - Librarian Desktop"
WINDOW_SIZE = "1280x820"
MIN_WINDOW_SIZE = (1024, 680)

# Color Palette (Modern Slate / Navy / Indigo Theme)
COLORS = {
    "bg_main": "#F8FAFC",        # Slate 50
    "bg_card": "#FFFFFF",        # White
    "bg_sidebar": "#0F172A",     # Slate 900
    "sidebar_hover": "#1E293B",  # Slate 800
    "sidebar_active": "#2563EB", # Blue 600
    "text_primary": "#0F172A",   # Slate 900
    "text_secondary": "#64748B", # Slate 500
    "text_light": "#F8FAFC",     # Light for dark bg
    "text_muted": "#94A3B8",     # Slate 400
    "border": "#E2E8F0",         # Slate 200
    "primary": "#2563EB",        # Blue 600
    "primary_hover": "#1D4ED8",  # Blue 700
    "success": "#10B981",        # Emerald 500
    "warning": "#F59E0B",        # Amber 500
    "danger": "#EF4444",         # Red 500
    "danger_hover": "#DC2626",   # Red 600
    "info": "#0EA5E9",           # Sky 500
}

# Typography
FONTS = {
    "title": ("Segoe UI", 16, "bold"),
    "subtitle": ("Segoe UI", 12, "bold"),
    "heading": ("Segoe UI", 10, "bold"),
    "body": ("Segoe UI", 9),
    "body_bold": ("Segoe UI", 9, "bold"),
    "small": ("Segoe UI", 8),
    "kpi_value": ("Segoe UI", 20, "bold"),
    "kpi_label": ("Segoe UI", 9),
}
