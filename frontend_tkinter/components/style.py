"""
frontend_tkinter/components/style.py
Configures ttk styles for a clean, modern aesthetic.
"""
from tkinter import ttk
from frontend_tkinter.config import COLORS, FONTS


def apply_theme(root) -> ttk.Style:
    """Applies modern theme and styles to standard ttk widgets."""
    style = ttk.Style(root)
    # Use 'clam' as base for predictable cross-platform ttk customization
    try:
        style.theme_use('clam')
    except Exception:
        pass

    # Root background
    root.configure(bg=COLORS["bg_main"])

    # Base Frame
    style.configure("TFrame", background=COLORS["bg_main"])
    style.configure("Card.TFrame", background=COLORS["bg_card"], relief="flat")
    style.configure("Sidebar.TFrame", background=COLORS["bg_sidebar"])

    # Labels
    style.configure(
        "TLabel",
        background=COLORS["bg_main"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
    )
    style.configure(
        "Card.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
    )
    style.configure(
        "CardTitle.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_secondary"],
        font=FONTS["heading"],
    )
    style.configure(
        "CardValue.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["primary"],
        font=FONTS["kpi_value"],
    )
    style.configure(
        "Header.TLabel",
        background=COLORS["bg_main"],
        foreground=COLORS["text_primary"],
        font=FONTS["title"],
    )
    style.configure(
        "SubHeader.TLabel",
        background=COLORS["bg_main"],
        foreground=COLORS["text_secondary"],
        font=FONTS["subtitle"],
    )

    # Primary Action Button
    style.configure(
        "Primary.TButton",
        background=COLORS["primary"],
        foreground=COLORS["text_light"],
        font=FONTS["body_bold"],
        borderwidth=0,
        padding=(12, 6),
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["primary_hover"]), ("disabled", COLORS["border"])],
        foreground=[("disabled", COLORS["text_muted"])],
    )

    # Danger / Delete Button
    style.configure(
        "Danger.TButton",
        background=COLORS["danger"],
        foreground=COLORS["text_light"],
        font=FONTS["body_bold"],
        borderwidth=0,
        padding=(10, 5),
    )
    style.map(
        "Danger.TButton",
        background=[("active", COLORS["danger_hover"]), ("disabled", COLORS["border"])],
    )

    # Secondary Outline Button
    style.configure(
        "Secondary.TButton",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
        padding=(10, 5),
        relief="solid",
        borderwidth=1,
    )
    style.map(
        "Secondary.TButton",
        background=[("active", COLORS["border"])],
    )

    # Sidebar Navigation Buttons
    style.configure(
        "Nav.TButton",
        background=COLORS["bg_sidebar"],
        foreground=COLORS["text_light"],
        font=FONTS["body"],
        anchor="w",
        padding=(14, 8),
        borderwidth=0,
    )
    style.map(
        "Nav.TButton",
        background=[("active", COLORS["sidebar_hover"])],
        foreground=[("active", "#FFFFFF")],
    )

    style.configure(
        "NavActive.TButton",
        background=COLORS["sidebar_active"],
        foreground="#FFFFFF",
        font=FONTS["body_bold"],
        anchor="w",
        padding=(14, 8),
        borderwidth=0,
    )

    # Treeview (Data Table)
    style.configure(
        "Treeview",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        rowheight=26,
        fieldbackground=COLORS["bg_card"],
        font=FONTS["body"],
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background="#E2E8F0",
        foreground=COLORS["text_primary"],
        font=FONTS["heading"],
        padding=(6, 4),
        relief="flat",
    )
    style.map(
        "Treeview.Heading",
        background=[("active", "#CBD5E1")],
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["primary"])],
        foreground=[("selected", "#FFFFFF")],
    )

    # Entries and Comboboxes
    style.configure(
        "TEntry",
        padding=(6, 4),
        font=FONTS["body"],
    )
    style.configure(
        "TCombobox",
        padding=(4, 4),
        font=FONTS["body"],
    )

    return style
