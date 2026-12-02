"""Shared UI theme, styling, and reusable paginated table / modal components."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

PALETTE = {
    "navy": "#0A2540",
    "navy_hover": "#13365A",
    "navy_active": "#1D6FE8",
    "primary": "#1D6FE8",
    "primary_hover": "#1558BD",
    "bg": "#F4F7FB",
    "card": "#FFFFFF",
    "border": "#DCE4F0",
    "text": "#0F172A",
    "muted": "#64748B",
    "success_bg": "#DCFCE7",
    "success_fg": "#15803D",
    "warn_bg": "#FEF3C7",
    "warn_fg": "#B45309",
    "danger_bg": "#FEE2E2",
    "danger_fg": "#B91C1C",
    "info_bg": "#DBEAFE",
    "info_fg": "#1D4ED8",
}

FONT_FAMILY = "Segoe UI"


def apply_styles(root: tk.Tk | tk.Toplevel) -> None:
    """Configure modern flat ttk styles."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", font=(FONT_FAMILY, 10), background=PALETTE["bg"], foreground=PALETTE["text"])
    style.configure("Card.TFrame", background=PALETTE["card"], relief="flat")
    style.configure(
        "Treeview",
        background=PALETTE["card"],
        fieldbackground=PALETTE["card"],
        foreground=PALETTE["text"],
        rowheight=32,
        borderwidth=0,
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "Treeview.Heading",
        background="#EFF4FA",
        foreground=PALETTE["navy"],
        font=(FONT_FAMILY, 10, "bold"),
        relief="flat",
        padding=(8, 6),
    )
    style.map("Treeview", background=[("selected", "#DBEAFE")], foreground=[("selected", PALETTE["navy"])])

    style.configure(
        "Primary.TButton",
        background=PALETTE["primary"],
        foreground="white",
        font=(FONT_FAMILY, 10, "bold"),
        padding=(14, 7),
        borderwidth=0,
    )
    style.map("Primary.TButton", background=[("active", PALETTE["primary_hover"])])

    style.configure(
        "Secondary.TButton",
        background="#E2E8F0",
        foreground=PALETTE["text"],
        font=(FONT_FAMILY, 10),
        padding=(12, 7),
        borderwidth=0,
    )
    style.map("Secondary.TButton", background=[("active", "#CBD5E1")])

    style.configure(
        "Danger.TButton",
        background="#DC2626",
        foreground="white",
        font=(FONT_FAMILY, 10, "bold"),
        padding=(12, 7),
        borderwidth=0,
    )
    style.map("Danger.TButton", background=[("active", "#B91C1C")])


class PaginatedTable(tk.Frame):
    """Reusable high-performance paginated Treeview for massive hospital datasets."""

    def __init__(
        self,
        parent: tk.Widget,
        columns: list[tuple[str, str, int]],
        page_size: int = 50,
        on_double_click: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        super().__init__(parent, bg=PALETTE["card"], highlightbackground=PALETTE["border"], highlightthickness=1)
        self.columns = columns
        self.page_size = page_size
        self.page = 0
        self.total_count = 0
        self._rows_by_iid: dict[str, dict[str, Any]] = {}
        self._on_double_click = on_double_click
        self._page_callback: Callable[[int, int], None] | None = None

        tree_wrap = tk.Frame(self, bg=PALETTE["card"])
        tree_wrap.pack(fill="both", expand=True)

        col_ids = [c[0] for c in columns]
        self.tree = ttk.Treeview(tree_wrap, columns=col_ids, show="headings", selectmode="browse")
        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_wrap, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        for col_id, heading, width in columns:
            self.tree.heading(col_id, text=heading)
            self.tree.column(col_id, width=width, minwidth=60, anchor="w")

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tree_wrap.rowconfigure(0, weight=1)
        tree_wrap.columnconfigure(0, weight=1)

        self.tree.tag_configure("odd", background="#F8FAFC")
        self.tree.tag_configure("even", background="#FFFFFF")
        if on_double_click:
            self.tree.bind("<Double-1>", self._handle_double_click)

        # Pagination bar
        pager = tk.Frame(self, bg="#F8FAFC", height=38)
        pager.pack(fill="x", side="bottom")
        self.info_label = tk.Label(pager, text="Showing 0 records", bg="#F8FAFC", fg=PALETTE["muted"], font=(FONT_FAMILY, 9))
        self.info_label.pack(side="left", padx=12, pady=6)

        btn_box = tk.Frame(pager, bg="#F8FAFC")
        btn_box.pack(side="right", padx=10, pady=4)
        self.prev_btn = ttk.Button(btn_box, text="◀ Prev", style="Secondary.TButton", command=self.prev_page)
        self.prev_btn.pack(side="left", padx=4)
        self.page_label = tk.Label(btn_box, text="Page 1 / 1", bg="#F8FAFC", fg=PALETTE["text"], font=(FONT_FAMILY, 9, "bold"))
        self.page_label.pack(side="left", padx=8)
        self.next_btn = ttk.Button(btn_box, text="Next ▶", style="Secondary.TButton", command=self.next_page)
        self.next_btn.pack(side="left", padx=4)

    def set_page_callback(self, callback: Callable[[int, int], None]) -> None:
        self._page_callback = callback

    def set_data(self, rows: list[dict[str, Any]], total_count: int) -> None:
        self.total_count = total_count
        self.tree.delete(*self.tree.get_children())
        self._rows_by_iid.clear()
        col_ids = [c[0] for c in self.columns]
        for idx, row in enumerate(rows):
            vals = [row.get(c, "") for c in col_ids]
            tag = "odd" if idx % 2 else "even"
            iid = self.tree.insert("", "end", values=vals, tags=(tag,))
            self._rows_by_iid[iid] = row

        total_pages = max(1, (total_count + self.page_size - 1) // self.page_size)
        if self.page >= total_pages:
            self.page = max(0, total_pages - 1)

        start = self.page * self.page_size + 1 if total_count > 0 else 0
        end = min(total_count, (self.page + 1) * self.page_size)
        self.info_label.config(text=f"Showing {start}–{end} of {total_count:,} records")
        self.page_label.config(text=f"Page {self.page + 1} / {total_pages}")
        self.prev_btn.state(["disabled"] if self.page == 0 else ["!disabled"])
        self.next_btn.state(["disabled"] if self.page + 1 >= total_pages else ["!disabled"])

    def selected_row(self) -> dict[str, Any] | None:
        sel = self.tree.selection()
        if not sel:
            return None
        return self._rows_by_iid.get(sel[0])

    def prev_page(self) -> None:
        if self.page > 0:
            self.page -= 1
            if self._page_callback:
                self._page_callback(self.page_size, self.page * self.page_size)

    def next_page(self) -> None:
        total_pages = max(1, (self.total_count + self.page_size - 1) // self.page_size)
        if self.page + 1 < total_pages:
            self.page += 1
            if self._page_callback:
                self._page_callback(self.page_size, self.page * self.page_size)

    def reset_page(self) -> None:
        self.page = 0

    def _handle_double_click(self, _event: tk.Event) -> None:
        row = self.selected_row()
        if row and self._on_double_click:
            self._on_double_click(row)
