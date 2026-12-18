"""Regenerate docs/credits-per-endpoint.png from the published cost table.

    python examples/make_chart.py

Needs matplotlib: pip install -e ".[chart]". Every number in the chart comes
from fortyguard_temperature_client.credits.COSTS, which mirrors the plan table
on https://docs-api.fortyguard.com/docs/limitations (read 2026-12-18).
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fortyguard_temperature_client.credits import COSTS, ENDPOINTS  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "credits-per-endpoint.png"


def main() -> None:
    premium = [COSTS[endpoint].get("premium") for endpoint in ENDPOINTS]
    basic = [COSTS[endpoint].get("basic") for endpoint in ENDPOINTS]
    labels = [endpoint.replace("_", " ") for endpoint in ENDPOINTS]

    fig, ax = plt.subplots(figsize=(7.2, 3.4), dpi=160)
    height = 0.38
    positions = range(len(labels))

    ax.barh(
        [p + height / 2 for p in positions],
        [value or 0 for value in premium],
        height=height,
        color="#1f4e79",
        label="API Premium",
    )
    ax.barh(
        [p - height / 2 for p in positions],
        [value or 0 for value in basic],
        height=height,
        color="#8fb8de",
        label="API Basic or Startup",
    )
    for position, value in zip(positions, premium):
        if value:
            ax.text(value + 200, position + height / 2, f"{value:,}", va="center", fontsize=8)
    for position, value in zip(positions, basic):
        if value:
            ax.text(value + 200, position - height / 2, f"{value:,}", va="center", fontsize=8)
        else:
            ax.text(
                200,
                position - height / 2,
                "premium only",
                va="center",
                fontsize=7.5,
                color="#777777",
            )

    ax.set_yticks(list(positions))
    ax.set_yticklabels(labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("credits per request", fontsize=9)
    ax.set_title("Published credit cost per request", fontsize=11, loc="left")
    ax.tick_params(axis="x", labelsize=8)
    ax.set_xlim(0, max(v for v in premium if v) * 1.15)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.legend(fontsize=8, frameon=False, loc="lower right")
    fig.text(
        0.01,
        0.01,
        "Source: docs-api.fortyguard.com/docs/limitations, read 2026-12-18. "
        "Credits are charged only when an activity reaches Completed.",
        fontsize=6.5,
        color="#555555",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
