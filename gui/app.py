"""Window shell: header, notebook, and the four tabs.

This is a reader and a harness. It holds no API key, imports no HTTP client, and
the only child processes it starts are the unit-test runner and the API
self-test in ``--dry-run`` mode.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .data import REPO_ROOT, Evaluation, load_evaluation
from .tabs import ApiTab, DefectsTab, OverviewTab, TestsTab

WINDOW_TITLE = "FortyGuard Free plan: product evaluation"
HEADLINE = "FortyGuard Free plan: product evaluation"
SUBTITLE = "Abdelrhman Hassan  ·  18 December 2026  ·  Temperature Dashboard, API and MCP"
BANNER = (
    "Reader and harness, not a client. This window never sends an API request. "
    "The only network-capable code it runs is the self-test harness in --dry-run."
)


class FeedbackApp:
    """Builds the whole window on a supplied ``Tk`` root."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.evaluation: Evaluation = load_evaluation()
        self._configure_window()
        self._configure_style()
        self._build()
        self.notebook: ttk.Notebook = self._notebook
        self.tabs = self._tabs

    # -- setup -------------------------------------------------------------

    def _configure_window(self) -> None:
        self.root.title(WINDOW_TITLE)
        self.root.geometry("1200x840")
        self.root.minsize(980, 660)
        try:
            self.root.tk.call("tk", "scaling", 1.25)
        except tk.TclError:  # a platform without the scaling command
            pass

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        for theme in ("clam", "vista", "default"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break
        style.configure("Title.TLabel", font=("TkDefaultFont", 15, "bold"))
        style.configure("Sub.TLabel", foreground="#4a4a4a")
        style.configure("Note.TLabel", foreground="#5a5a5a")
        style.configure("Stat.TLabel", font=("TkDefaultFont", 19, "bold"))
        style.configure("Banner.TFrame", background="#fdf1e3")
        style.configure(
            "Banner.TLabel",
            background="#fdf1e3",
            foreground="#7a3d00",
            font=("TkDefaultFont", 9, "bold"),
        )
        style.configure("TNotebook.Tab", padding=(16, 7))

    def _build(self) -> None:
        shell = ttk.Frame(self.root, padding=(16, 14, 16, 10))
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(2, weight=1)

        header = ttk.Frame(shell)
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, text=HEADLINE, style="Title.TLabel").pack(anchor="w")
        ttk.Label(header, text=SUBTITLE, style="Sub.TLabel").pack(anchor="w", pady=(2, 0))

        banner = ttk.Frame(shell, style="Banner.TFrame", padding=(10, 6))
        banner.grid(row=1, column=0, sticky="ew", pady=(10, 10))
        ttk.Label(banner, text=BANNER, style="Banner.TLabel", wraplength=1120).pack(anchor="w")

        notebook = ttk.Notebook(shell)
        notebook.grid(row=2, column=0, sticky="nsew")

        overview = OverviewTab(notebook, self.evaluation)
        defects = DefectsTab(notebook, self.evaluation)
        api = ApiTab(notebook, self.evaluation)
        tests = TestsTab(notebook, self.evaluation)

        notebook.add(overview, text="Overview")
        notebook.add(defects, text=f"Defects ({self.evaluation.total})")
        notebook.add(api, text="API")
        notebook.add(tests, text="Tests")

        self._notebook = notebook
        self._tabs = {
            "overview": overview,
            "defects": defects,
            "api": api,
            "tests": tests,
        }

        footer = ttk.Label(
            shell,
            style="Note.TLabel",
            text=(
                f"Read-only. Defect data: gui/defects.json  ·  "
                f"Full write-up: docs/FEEDBACK.md  ·  repo: {REPO_ROOT.name}"
            ),
        )
        footer.grid(row=3, column=0, sticky="w", pady=(8, 0))


def build_app(root: tk.Tk) -> FeedbackApp:
    """Convenience wrapper so callers do not need the class name."""
    return FeedbackApp(root)
