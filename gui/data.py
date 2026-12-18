"""Read-only data layer for the feedback GUI.

This module holds no widget code and makes no network calls. Everything the
GUI displays comes from either ``gui/defects.json`` (the defect list) or the
package's own published-cost table in ``fortyguard_temperature_client.credits``.

Nothing here sends an API request, and nothing here can: there is no HTTP
client imported anywhere in the ``gui`` package.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

#: Repository root, derived from this file's location so the app works from a
#: plain checkout without the package installed.
REPO_ROOT: Path = Path(__file__).resolve().parent.parent
SRC_DIR: Path = REPO_ROOT / "src"
DEFECTS_PATH: Path = Path(__file__).resolve().parent / "defects.json"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fortyguard_temperature_client.credits import COSTS, ENDPOINTS, PLANS  # noqa: E402

#: Severity ordering, most severe first. The GUI sorts by this.
SEVERITY_ORDER: Dict[str, int] = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
SEVERITIES: Tuple[str, ...] = ("Critical", "High", "Medium", "Low")

#: Submit paths, mirroring ``scripts/api_selftest.SUBMIT_PATHS``. Kept local so
#: the GUI never imports the harness (which pulls in ``requests``).
SUBMIT_PATHS: Dict[str, str] = {
    "heatmap": "/v1/heatmap",
    "env_params": "/v1/env_params",
    "satellite": "/v1/satellite",
    "streetview": "/v1/streetview",
    "heat_intelligence": "/v1/heat_intelligence",
    "routing": "/v1/routing",
}

#: One line per endpoint describing what it returns, from the endpoint docs.
ENDPOINT_SUMMARIES: Dict[str, str] = {
    "heatmap": "Temperature heatmap tiles for a polygon AOI",
    "env_params": "Point environmental parameters: heat index, AQI, solar",
    "satellite": "Satellite imagery segmentation, Base64 masks",
    "streetview": "Street-level facade segmentation, Base64 masks",
    "heat_intelligence": "PDF report across five analysis categories",
    "routing": "Temperature-aware driving route alternatives",
}


@dataclass(frozen=True)
class Defect:
    """One defect from the evaluation."""

    id: str
    severity: str
    area: str
    title: str
    what: str
    repro: str
    expected: str

    @property
    def rank(self) -> int:
        """Sort key for severity. Unknown severities sort last."""
        return SEVERITY_ORDER.get(self.severity, len(SEVERITY_ORDER))

    def searchable(self) -> str:
        """Every field, lowercased, for the filter box."""
        return " ".join(
            (self.id, self.severity, self.area, self.title, self.what, self.repro, self.expected)
        ).lower()


@dataclass(frozen=True)
class Endpoint:
    """One documented API endpoint and its published cost."""

    name: str
    path: str
    summary: str
    costs: Mapping[str, int]

    @property
    def plans(self) -> str:
        """Plans that include this endpoint, in the package's order."""
        included = [plan for plan in PLANS if plan in self.costs]
        return ", ".join(plan.title() for plan in included) if included else "none"

    def cost_text(self, plan: str = "premium") -> str:
        """Published cost for one plan, or a clear not-included note."""
        price = self.costs.get(plan)
        return f"{price:,}" if price is not None else "not included"


@dataclass(frozen=True)
class Evaluation:
    """The whole defect file: metadata plus defects."""

    account: str
    plan: str
    tested: str
    viewport: str
    defects: Tuple[Defect, ...]

    @property
    def counts(self) -> Dict[str, int]:
        """Defect count per severity, every severity present."""
        counts = {severity: 0 for severity in SEVERITIES}
        for defect in self.defects:
            counts[defect.severity] = counts.get(defect.severity, 0) + 1
        return counts

    @property
    def total(self) -> int:
        return len(self.defects)


def load_evaluation(path: Optional[Path] = None) -> Evaluation:
    """Load and validate the defect file.

    Raises ``ValueError`` on a malformed entry rather than showing a half-empty
    table, so a bad edit fails loudly.
    """
    source = Path(path) if path is not None else DEFECTS_PATH
    raw: Any = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping):
        raise ValueError(f"{source} must contain a JSON object")

    entries = raw.get("defects")
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"{source} has no defects list")

    defects: List[Defect] = []
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, Mapping):
            raise ValueError(f"defect {index} is not an object")
        missing = [
            key
            for key in ("id", "severity", "area", "title", "what", "repro", "expected")
            if not str(entry.get(key, "")).strip()
        ]
        if missing:
            raise ValueError(f"defect {index} ({entry.get('id', '?')}) is missing {missing}")
        severity = str(entry["severity"])
        if severity not in SEVERITY_ORDER:
            raise ValueError(f"defect {entry['id']} has unknown severity {severity!r}")
        defect_id = str(entry["id"])
        if defect_id in seen:
            raise ValueError(f"duplicate defect id {defect_id}")
        seen.add(defect_id)
        defects.append(
            Defect(
                id=defect_id,
                severity=severity,
                area=str(entry["area"]),
                title=str(entry["title"]),
                what=str(entry["what"]),
                repro=str(entry["repro"]),
                expected=str(entry["expected"]),
            )
        )

    return Evaluation(
        account=str(raw.get("account", "")),
        plan=str(raw.get("plan", "")),
        tested=str(raw.get("tested", "")),
        viewport=str(raw.get("viewport", "")),
        defects=tuple(defects),
    )


def sort_defects(defects: Iterable[Defect]) -> List[Defect]:
    """Most severe first, then by id so the order is stable."""
    return sorted(defects, key=lambda defect: (defect.rank, defect.id))


def filter_defects(defects: Iterable[Defect], query: str) -> List[Defect]:
    """Keep defects matching every whitespace-separated term in ``query``.

    Terms match case-insensitively anywhere in any field, so "high sel" finds
    the High-severity Selesious defects.
    """
    ordered = sort_defects(defects)
    terms = [term for term in query.lower().split() if term]
    if not terms:
        return ordered
    return [defect for defect in ordered if all(term in defect.searchable() for term in terms)]


def load_endpoints() -> List[Endpoint]:
    """The six documented endpoints with their published costs."""
    return [
        Endpoint(
            name=name,
            path=SUBMIT_PATHS.get(name, ""),
            summary=ENDPOINT_SUMMARIES.get(name, ""),
            costs=dict(COSTS.get(name, {})),
        )
        for name in ENDPOINTS
    ]


def total_cost(plan: str = "premium") -> int:
    """Credits for one request to every endpoint included in ``plan``."""
    return sum(COSTS[name].get(plan, 0) for name in ENDPOINTS)
