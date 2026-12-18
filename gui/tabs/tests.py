"""Tests tab: run the unit suite and the harness dry run, streaming output."""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

from ..data import REPO_ROOT, Evaluation
from ..runner import OutputPump

INTRO = (
    "Both buttons run a local child process in this repository. The unit suite "
    "replaces the HTTP session with a scripted fake, so it needs no key and no "
    "network. The harness runs with --dry-run, which prints the request bodies "
    "and prices and sends nothing. The child environment has "
    "FORTYGUARD_API_KEY removed either way."
)


class TestsTab(ttk.Frame):
    """Two buttons and one streaming output pane."""

    def __init__(self, parent: tk.Misc, evaluation: Evaluation) -> None:
        super().__init__(parent, padding=(16, 12))
        self.evaluation = evaluation

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        ttk.Label(self, style="Note.TLabel", text=INTRO, wraplength=900).grid(
            row=0, column=0, sticky="w", pady=(0, 10)
        )

        actions = ttk.Frame(self)
        actions.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        actions.columnconfigure(2, weight=1)

        self._unit_button = ttk.Button(
            actions, text="Run unit test suite", command=self.run_unit_tests
        )
        self._unit_button.grid(row=0, column=0)

        self._dry_button = ttk.Button(
            actions, text="Run self-test --dry-run --all", command=self.run_dry_run
        )
        self._dry_button.grid(row=0, column=1, padx=(8, 0))

        self._status = ttk.Label(actions, style="Note.TLabel", text="Nothing has been run.")
        self._status.grid(row=0, column=2, sticky="w", padx=(12, 0))

        output_box = ttk.LabelFrame(self, text="Output", padding=(10, 8))
        output_box.grid(row=2, column=0, sticky="nsew")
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
        state = tk.DISABLED if running else tk.NORMAL
        self._unit_button.configure(state=state)
        self._dry_button.configure(state=state)
        if running:
            self._status.configure(text="Running. Output streams below.")

    def _finished(self, code: int) -> None:
        self._set_running(False)
        self._status.configure(
            text="Finished cleanly." if code == 0 else f"Exited with {code}. Read the output above."
        )

    def run_unit_tests(self) -> None:
        argv = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
        self._pump.start(argv, REPO_ROOT)

    def run_dry_run(self) -> None:
        argv = [sys.executable, "-m", "scripts.api_selftest", "--dry-run", "--all"]
        self._pump.start(argv, REPO_ROOT)
