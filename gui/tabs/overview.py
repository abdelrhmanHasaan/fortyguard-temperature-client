"""Overview tab: what this is, what was tested, and the headline findings."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..data import Evaluation

INTRO = (
    "FortyGuard asked me to get a free API key, evaluate their three temperature "
    "products and send feedback in my own words, as the next stage of their Machine "
    "Learning Engineer Internship application.\n\n"
    "This window is a reader for that evaluation. It is not a client: it never sends "
    "an API request, holds no key, and cannot be pointed at their servers. The API tab "
    "only ever runs the self-test harness with --dry-run, which builds the request "
    "bodies and prices and sends nothing."
)

FINDINGS = (
    "Headline findings\n\n"
    "1. The one heatmap I generated came back flat. Minimum 97.4 F, maximum 97.4 F, a "
    "single legend class of 97.45 - 97.45 F, and one flat colour inside the polygon. A "
    "map whose minimum equals its maximum is a filled polygon, not a heatmap, and "
    "nothing in the interface flags it.\n\n"
    "2. Two enabled buttons do nothing. \"Generate Statistics\" and \"Generate analysis "
    "from selected tile\" both produce no spinner, no panel and no error. Statistics is "
    "the first panel a technical buyer opens.\n\n"
    "3. The Size Estimate freezes after the first shape. Because both the size-limit "
    "warning and the Generate Map button read that stale number, a first drag outside "
    "the allowed range locks the core action for the rest of the session, with no "
    "message.\n\n"
    "4. The Free plan does not match what their own material promises. Their signup page "
    "offers \"full Premium access\"; the welcome email says Free plan. Their pricing page "
    "says every plan includes a 12 hour forecast and the full analytics set; on Free "
    "there is no forecast surface and every one of those five analytics is padlocked or "
    "inert.\n\n"
    "5. The brief said to pick any US city. The dashboard allows one subscribed state, "
    "and rejects everything outside it with a hard error.\n\n"
    "6. The MCP gives the plan question a third answer. Its credit_balance tool reports "
    "plan_type premium and bills heatmaps at the Premium price, while the welcome email "
    "says Free plan and the 1,000,000-credit allowance is Basic\u2019s. Every tool error "
    "also arrives as HTTP 200 with a double-encoded message, and a missing key as a 401 "
    "with an empty body.\n\n"
    "What held up: Selesious's question-to-configuration step, the Map Controls panel, "
    "the metadata panel, the usage meter, and the API documentation's plan badges and "
    "per-endpoint credit lines."
)


class OverviewTab(ttk.Frame):
    """Read-only summary of the evaluation."""

    def __init__(self, parent: tk.Misc, evaluation: Evaluation) -> None:
        super().__init__(parent, padding=(16, 12))
        self.evaluation = evaluation
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        facts = ttk.Frame(self)
        facts.grid(row=0, column=0, sticky="ew")
        for column in range(4):
            facts.columnconfigure(column, weight=1)

        counts = evaluation.counts
        cards = (
            ("Defects", str(evaluation.total), "across the dashboard, the MCP and the plan surface"),
            ("Critical", str(counts.get("Critical", 0)), "break the core promise silently"),
            ("High", str(counts.get("High", 0)), "block work or mislead a buyer"),
            ("Plan", evaluation.plan, evaluation.account),
        )
        for index, (label, value, note) in enumerate(cards):
            box = ttk.LabelFrame(facts, text=label, padding=(12, 8))
            box.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 8, 0))
            ttk.Label(box, text=value, style="Stat.TLabel").pack(anchor="w")
            ttk.Label(box, text=note, style="Note.TLabel", wraplength=210).pack(anchor="w")

        meta = ttk.Label(
            self,
            style="Note.TLabel",
            text=(
                f"Tested {evaluation.tested}  ·  {evaluation.viewport}  ·  "
                "Free plan  ·  one heatmap generated"
            ),
        )
        meta.grid(row=1, column=0, sticky="w", pady=(12, 8))

        body = ttk.Frame(self)
        body.grid(row=2, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        self._text = tk.Text(
            body,
            wrap="word",
            relief="flat",
            borderwidth=0,
            padx=12,
            pady=10,
            background="#ffffff",
            font=("TkDefaultFont", 10),
        )
        self._text.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(body, orient="vertical", command=self._text.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self._text.configure(yscrollcommand=scroll.set)

        self._text.insert("1.0", INTRO)
        self._text.insert(tk.END, "\n\n" + FINDINGS)
        self._text.configure(state=tk.DISABLED)
