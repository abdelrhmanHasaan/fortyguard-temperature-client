"""Offline replay of recorded API traffic, used by ``--demo``.

Nothing here touches the network. The heatmap fixtures are synthetic values that
exercise the real code paths (including the 404-after-submit race); the
Open-Meteo fixture is a recorded response from the public archive endpoint.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "examples" / "fixture"


class _Response:
    def __init__(self, status_code: int, payload: Optional[Mapping[str, Any]] = None) -> None:
        self.status_code = status_code
        self._payload = dict(payload) if payload is not None else None
        self.text = json.dumps(payload) if payload is not None else ""

    def json(self) -> Any:
        if self._payload is None:
            raise ValueError("response has no JSON body")
        return self._payload


def load_fixture(name: str) -> Dict[str, Any]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _from_fixture(name: str) -> _Response:
    item = load_fixture(name)
    return _Response(int(item.get("status_code", 200)), item.get("body"))


class ReplaySession:
    """Serves the fixture: 404, then Processing, then Completed."""

    def __init__(
        self,
        *,
        submit: Optional[Mapping[str, Any]] = None,
        statuses: Optional[List[Any]] = None,
        open_meteo: Optional[Mapping[str, Any]] = None,
    ) -> None:
        self._submit = submit or load_fixture("heatmap_submit.json")
        if statuses is None:
            self._statuses: List[_Response] = [
                _from_fixture("status_404.json"),
                _from_fixture("status_processing.json"),
                _from_fixture("status_completed.json"),
            ]
        else:
            self._statuses = list(statuses)
        self._open_meteo = open_meteo or load_fixture("open_meteo.json")
        self.calls: List[str] = []

    def post(self, url: str, headers=None, json=None, timeout=None) -> _Response:
        self.calls.append(f"POST {url}")
        return _Response(200, self._submit)

    def get(self, url: str, headers=None, timeout=None) -> _Response:
        self.calls.append(f"GET {url}")
        if "open-meteo" in url:
            return _Response(200, self._open_meteo)
        return self._statuses.pop(0)

