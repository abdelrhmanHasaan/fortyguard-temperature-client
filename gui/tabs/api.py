"""API tab: the six endpoints, their published prices, and a dry run.

The dry-run button invokes ``scripts/api_selftest`` with ``--dry-run``, which
prints every request body and its price and sends nothing. The child process
runs with ``FORTYGUARD_API_KEY`` removed from its environment, so even a
mistake in the harness cannot become a live request.
"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

from ..data import REPO_ROOT, Endpoint, Evaluation, load_endpoints, total_cost
from ..runner import OutputPump

NOTE = (
    "Prices are the published cost per request, mirrored from FortyGuard's Known "
    "Limitations plan table and read from credits.py, which is checked against "
    "scripts/api_selftest.py at startup. One request to every endpoint included "
    "in Premium totals {total:,} credits."
)


class ApiTab(ttk.Frame):
    """Read-only endpoint table plus the harness dry run."""

    def __init__(self, parent: tk.Misc, evaluation: Evaluation) -> None:
        super().__init__(parent, padding=(16, 12))
        self.evaluation = evaluation
        self.endpoints: list[Endpoint] = load_endpoints()

        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        table_box = ttk.LabelFrame(self, text="Published credit cost per request", padding=(12, 8))
        table_box.grid(row=0, column=0, sticky="nsew")
        table_box.columnconfigure(0, weight=1)

        columns = ("endpoint", "path", "returns", "premium", "basic", "startup")
        self._tree = ttk.Treeview(
            table_box, columns=columns, show="headings", height=len(self.endpoints), selectmode="none"
        )
        headings = {
            "endpoint": ("Endpoint", 150, "w"),
            "path": ("Path", 150, "w"),
            "returns": ("Returns", 330, "w"),
            "premium": ("Premium", 90, "e"),
            "basic": ("Basic", 90, "e"),
            "startup": ("Startup", 90, "e"),
        }
        for column, (text, width, anchor) in headings.items():
            self._tree.heading(column, text=text, anchor=anchor)
            self._tree.column(column, width=width, anchor=anchor, stretch=(column == "returns"))
        for endpoint in self.endpoints:
            self._tree.insert(
                "",
                tk.END,
                values=(
                    endpoint.name,
                    endpoint.path,
                    endpoint.summary,
                    endpoint.cost_text("premium"),
                    endpoint.cost_text("basic"),
                    endpoint.cost_text("startup"),
                ),
            )
        self._tree.grid(row=0, column=0, sticky="ew")

        ttk.Label(
            self, style="Note.TLabel", text=NOTE.format(total=total_cost("premium")), wraplength=1060, justify="left"
        ).grid(row=1, column=0, sticky="w", pady=(8, 10))

        actions = ttk.Frame(self)
        actions.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        actions.columnconfigure(1, weight=1)

        self._button = ttk.Button(
            actions,
            text="Show dry-run request bodies and prices",
            command=self.run_dry_run,
        )
        self._button.grid(row=0, column=0)
        self._status = ttk.Label(actions, style="Note.TLabel", text="Nothing has been sent.")
        self._status.grid(row=0, column=1, sticky="w", padx=(12, 0))

        output_box = ttk.LabelFrame(self, text="Harness output", padding=(10, 8))
        output_box.grid(row=3, column=0, sticky="nsew")
        output_box.columnconfigure(0, weight=1)
        output_box.rowconfigure(0, weight=1)

        self._output = tk.Text(
            output_box,
            wrap="none",
            relief="flat",
            borderwidth=0,
            background="#1e1e1e",
            foreground="#e8e8e8",
            insertbackground="#e8e8e8",
            font=("TkFixedFont", 9),
        )
        self._output.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(output_box, orient="vertical", command=self._output.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(output_box, orient="horizontal", command=self._output.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        self._output.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self._output.configure(state=tk.DISABLED)

        self._pump = OutputPump(
            self._output,
            on_start=lambda: self._set_running(True),
            on_finish=self._finished,
        )

    # -- behaviour ---------------------------------------------------------

    def _set_running(self, running: bool) -> None:
        self._button.configure(state=tk.DISABLED if running else tk.NORMAL)
        if running:
            self._status.configure(text="Running the harness in --dry-run. No key, no network.")

    def _finished(self, code: int) -> None:
        self._set_running(False)
        self._status.configure(
            text=(
                "Dry run finished: nothing was sent."
                if code == 0
                else f"The harness exited with {code}. Read the output above."
            )
        )

    def run_dry_run(self) -> None:
        argv = [sys.executable, "-m", "scripts.api_selftest", "--dry-run", "--all"]
        self._pump.start(argv, REPO_ROOT)
