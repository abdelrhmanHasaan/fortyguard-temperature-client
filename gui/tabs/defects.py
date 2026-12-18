"""Defects tab: a filterable, severity-sorted table with a detail pane."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Dict, List

from ..data import Defect, Evaluation, filter_defects

#: Row colours per severity, so the table reads at a glance.
SEVERITY_COLOUR: Dict[str, str] = {
    "Critical": "#b3261e",
    "High": "#a24b00",
    "Medium": "#5c5300",
    "Low": "#3d3d3d",
}


class DefectsTab(ttk.Frame):
    """Every defect, most severe first, with a filter and a detail pane."""

    def __init__(self, parent: tk.Misc, evaluation: Evaluation) -> None:
        super().__init__(parent, padding=(16, 12))
        self.evaluation = evaluation
        self._by_iid: Dict[str, Defect] = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=3)
        self.rowconfigure(2, weight=2)

        controls = ttk.Frame(self)
        controls.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        controls.columnconfigure(1, weight=1)

        ttk.Label(controls, text="Filter").grid(row=0, column=0, padx=(0, 8))
        self._query = tk.StringVar()
        entry = ttk.Entry(controls, textvariable=self._query)
        entry.grid(row=0, column=1, sticky="ew")
        self._query.trace_add("write", lambda *_: self._refresh())

        ttk.Button(controls, text="Clear", command=self._clear).grid(row=0, column=2, padx=(8, 0))
        self._count = ttk.Label(controls, style="Note.TLabel", text="")
        self._count.grid(row=0, column=3, padx=(12, 0))

        table = ttk.Frame(self)
        table.grid(row=1, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)

        columns = ("id", "severity", "area", "title")
        self._tree = ttk.Treeview(table, columns=columns, show="headings", selectmode="browse")
        headings = {
            "id": ("ID", 56, "w"),
            "severity": ("Severity", 84, "w"),
            "area": ("Area", 200, "w"),
            "title": ("What it was", 640, "w"),
        }
        for column, (text, width, anchor) in headings.items():
            self._tree.heading(column, text=text, anchor=anchor)
            self._tree.column(column, width=width, anchor=anchor, stretch=(column == "title"))

        for severity, colour in SEVERITY_COLOUR.items():
            self._tree.tag_configure(severity, foreground=colour)

        self._tree.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(table, orient="vertical", command=self._tree.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        self._tree.configure(yscrollcommand=vertical.set)
        self._tree.bind("<<TreeviewSelect>>", self._on_select)

        detail_box = ttk.LabelFrame(self, text="Detail", padding=(12, 8))
        detail_box.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        detail_box.columnconfigure(0, weight=1)
        detail_box.rowconfigure(0, weight=1)

        self._detail = tk.Text(
            detail_box,
            wrap="word",
            height=10,
            relief="flat",
            borderwidth=0,
            padx=8,
            pady=6,
            background="#fbfbfb",
        )
        self._detail.grid(row=0, column=0, sticky="nsew")
        detail_scroll = ttk.Scrollbar(detail_box, orient="vertical", command=self._detail.yview)
        detail_scroll.grid(row=0, column=1, sticky="ns")
        self._detail.configure(yscrollcommand=detail_scroll.set)
        self._detail.configure(state=tk.DISABLED)

        self._refresh()
        entry.focus_set()

    # -- behaviour ---------------------------------------------------------

    def _clear(self) -> None:
        self._query.set("")

    def _refresh(self) -> None:
        matches: List[Defect] = filter_defects(self.evaluation.defects, self._query.get())
        self._tree.delete(*self._tree.get_children())
        self._by_iid.clear()
        for defect in matches:
            iid = self._tree.insert(
                "",
                tk.END,
                values=(defect.id, defect.severity, defect.area, defect.title),
                tags=(defect.severity,),
            )
            self._by_iid[iid] = defect
        total = self.evaluation.total
        self._count.configure(text=f"{len(matches)} of {total} defects")
        self._show(None)

    def _on_select(self, _event: tk.Event) -> None:
        selection = self._tree.selection()
        self._show(self._by_iid.get(selection[0]) if selection else None)

    def _show(self, defect: Defect | None) -> None:
        self._detail.configure(state=tk.NORMAL)
        self._detail.delete("1.0", tk.END)
        if defect is None:
            self._detail.insert(
                "1.0",
                "Select a row to read the full detail: what happened, how to "
                "reproduce it, and what it should have done instead.",
            )
        else:
            self._detail.insert(
                "1.0",
                f"{defect.id}  ·  {defect.severity}  ·  {defect.area}\n"
                f"{defect.title}\n\n"
                f"What happened\n{defect.what}\n\n"
                f"How to reproduce\n{defect.repro}\n\n"
                f"What it should have done\n{defect.expected}\n",
            )
        self._detail.configure(state=tk.DISABLED)
