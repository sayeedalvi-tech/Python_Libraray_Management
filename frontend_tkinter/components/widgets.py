"""
frontend_tkinter/components/widgets.py
Reusable UI widgets: KPI cards, search bars, data tables with scrollbars, banners.
"""
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional, Tuple
from frontend_tkinter.config import COLORS, FONTS


class KPICard(ttk.Frame):
    """Modern KPI metric card display widget."""

    def __init__(self, parent, title: str, value: Any = "--", subtitle: str = "", **kwargs):
        super().__init__(parent, style="Card.TFrame", **kwargs)
        self.configure(relief="solid", borderwidth=1)

        self._container = tk.Frame(self, bg=COLORS["bg_card"], padx=14, pady=12)
        self._container.pack(fill="both", expand=True)

        self.title_lbl = tk.Label(
            self._container,
            text=title.upper(),
            font=FONTS["heading"],
            fg=COLORS["text_secondary"],
            bg=COLORS["bg_card"],
            anchor="w",
        )
        self.title_lbl.pack(fill="x")

        self.val_lbl = tk.Label(
            self._container,
            text=str(value),
            font=FONTS["kpi_value"],
            fg=COLORS["primary"],
            bg=COLORS["bg_card"],
            anchor="w",
        )
        self.val_lbl.pack(fill="x", pady=(4, 2))

        self.sub_lbl = tk.Label(
            self._container,
            text=subtitle,
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["bg_card"],
            anchor="w",
        )
        if subtitle:
            self.sub_lbl.pack(fill="x")

    def update_value(self, value: Any, subtitle: Optional[str] = None) -> None:
        self.val_lbl.config(text=str(value))
        if subtitle is not None:
            self.sub_lbl.config(text=subtitle)
            if not self.sub_lbl.winfo_ismapped():
                self.sub_lbl.pack(fill="x")


class DataTable(ttk.Frame):
    """Reusable Treeview table with vertical/horizontal scrollbars, row striping, and sorting."""

    def __init__(
        self,
        parent,
        columns: List[Tuple[str, str, int]],  # (id, heading, width)
        on_select: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_double_click: Optional[Callable[[Dict[str, Any]], None]] = None,
        **kwargs,
    ):
        super().__init__(parent, **kwargs)
        self.col_defs = columns
        self.on_select = on_select
        self.on_double_click = on_double_click
        self._items_cache: List[Dict[str, Any]] = []

        col_ids = [c[0] for c in columns]
        self.tree = ttk.Treeview(self, columns=col_ids, show="headings", selectmode="browse")

        # Scrollbars
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=self.vsb.set, xscrollcommand=self.hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        self.vsb.grid(row=0, column=1, sticky="ns")
        self.hsb.grid(row=1, column=0, sticky="ew")

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Setup columns
        for col_id, heading, width in columns:
            self.tree.heading(col_id, text=heading, command=lambda c=col_id: self._sort_by(c, False))
            self.tree.column(col_id, width=width, minwidth=40, anchor="w")

        # Bind events
        self.tree.bind("<<TreeviewSelect>>", self._handle_select)
        if on_double_click:
            self.tree.bind("<Double-1>", self._handle_double_click)

        # Tag configuration for striped rows
        self.tree.tag_configure("even", background="#FFFFFF")
        self.tree.tag_configure("odd", background="#F8FAFC")

    def set_data(self, records: List[Dict[str, Any]]) -> None:
        self.clear()
        self._items_cache = list(records)
        col_ids = [c[0] for c in self.col_defs]

        for idx, rec in enumerate(records):
            values = [rec.get(cid, "") for cid in col_ids]
            tag = "even" if idx % 2 == 0 else "odd"
            self.tree.insert("", "end", iid=str(idx), values=values, tags=(tag,))

    def clear(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self._items_cache = []

    def get_selected(self) -> Optional[Dict[str, Any]]:
        sel = self.tree.selection()
        if not sel:
            return None
        idx = int(sel[0])
        if 0 <= idx < len(self._items_cache):
            return self._items_cache[idx]
        return None

    def _handle_select(self, event) -> None:
        if self.on_select:
            rec = self.get_selected()
            if rec:
                self.on_select(rec)

    def _handle_double_click(self, event) -> None:
        if self.on_double_click:
            rec = self.get_selected()
            if rec:
                self.on_double_click(rec)

    def _sort_by(self, col: str, reverse: bool) -> None:
        try:
            # Sort cached items
            def sort_key(item):
                val = item.get(col, "")
                if val is None:
                    return ""
                try:
                    return float(val)
                except (ValueError, TypeError):
                    return str(val).lower()

            self._items_cache.sort(key=sort_key, reverse=reverse)
            records = list(self._items_cache)
            self.set_data(records)
            self.tree.heading(col, command=lambda: self._sort_by(col, not reverse))
        except Exception:
            pass


class SearchBar(ttk.Frame):
    """Reusable search bar with text input, search button, clear button, and refresh."""

    def __init__(
        self,
        parent,
        on_search: Callable[[str], None],
        placeholder: str = "Search...",
        on_add: Optional[Callable[[], None]] = None,
        add_text: str = "+ Add New",
        **kwargs,
    ):
        super().__init__(parent, **kwargs)
        self.on_search = on_search

        self.query_var = tk.StringVar()
        self.entry = ttk.Entry(self, textvariable=self.query_var, width=32)
        self.entry.pack(side="left", padx=(0, 6), ipady=2)
        self.entry.bind("<Return>", lambda e: self._do_search())

        self.btn_search = ttk.Button(self, text="Search", style="Primary.TButton", command=self._do_search)
        self.btn_search.pack(side="left", padx=(0, 4))

        self.btn_clear = ttk.Button(self, text="Clear", style="Secondary.TButton", command=self._do_clear)
        self.btn_clear.pack(side="left", padx=(0, 6))

        if on_add:
            self.btn_add = ttk.Button(self, text=add_text, style="Primary.TButton", command=on_add)
            self.btn_add.pack(side="right")

    def _do_search(self) -> None:
        self.on_search(self.query_var.get().strip())

    def _do_clear(self) -> None:
        self.query_var.set("")
        self.on_search("")


class StatusBanner(tk.Frame):
    """Collapsible banner showing success or error status alerts."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.lbl = tk.Label(self, text="", font=FONTS["body"], anchor="w", padx=12, pady=6)
        self.lbl.pack(fill="x")
        self.pack_forget()

    def show_success(self, message: str) -> None:
        self.config(bg="#DCFCE7")
        self.lbl.config(text=f"✓  {message}", bg="#DCFCE7", fg="#166534")
        self.pack(fill="x", pady=(0, 8))

    def show_error(self, message: str) -> None:
        self.config(bg="#FEE2E2")
        self.lbl.config(text=f"✗  {message}", bg="#FEE2E2", fg="#991B1B")
        self.pack(fill="x", pady=(0, 8))

    def clear(self) -> None:
        self.pack_forget()
