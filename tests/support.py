"""Shared test doubles: no network, no API key, no sleeping."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, List, Mapping, Optional

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

FIXTURES = Path(__file__).resolve().parents[1] / "examples" / "fixture"


class FakeResponse:
    """The slice of ``requests.Response`` this client uses."""

    def __init__(self, status_code: int, payload: Optional[Mapping[str, Any]] = None) -> None:
        self.status_code = status_code
        self._payload = dict(payload) if payload is not None else None
        self.text = json.dumps(payload) if payload is not None else ""

    def json(self) -> Any:
        if self._payload is None:
            raise ValueError("no JSON body")
        return self._payload


class ScriptedSession:
    """Replays a fixed script of responses and records every call."""

    def __init__(
        self,
        *,
        get: Optional[List[FakeResponse]] = None,
        post: Optional[FakeResponse] = None,
    ) -> None:
        self._gets = list(get or [])
        self._post = post
        self.post_calls: List[dict] = []
        self.get_calls: List[dict] = []

    def post(self, url: str, headers=None, json=None, timeout=None) -> FakeResponse:
        self.post_calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        if self._post is None:
            raise AssertionError("unexpected POST")
        return self._post

    def get(self, url: str, headers=None, timeout=None) -> FakeResponse:
        self.get_calls.append({"url": url, "headers": headers, "timeout": timeout})
        if not self._gets:
            raise AssertionError("unexpected GET: script exhausted")
        return self._gets.pop(0)


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def submitted(activity_id: str = "act-1") -> FakeResponse:
    return FakeResponse(200, {"data": {"activity_id": activity_id, "status": "Processing"}})


def status_processing(activity_id: str = "act-1") -> FakeResponse:
    return FakeResponse(200, {"data": {"activity_id": activity_id, "status": "Processing"}})


def status_completed(activity_id: str = "act-1") -> FakeResponse:
    return FakeResponse(
        200,
        {
            "data": {
                "activity_id": activity_id,
                "status": "Completed",
                "result": {
                    "map_data": {"type": "FeatureCollection", "features": [{}, {}]},
                    "stats_data": {
                        "Temperature_stats": {
                            "Minimum": 31.6,
                            "Maximum": 35.8,
                            "Mean": 33.4,
                            "Standard_deviation": 1.4,
                        }
                    },
                },
            }
        },
    )


def status_failed(activity_id: str = "act-1") -> FakeResponse:
    return FakeResponse(200, {"data": {"activity_id": activity_id, "status": "Failed", "message": "no tiles"}})


def status_404() -> FakeResponse:
    return FakeResponse(404, {"detail": "Activity not found or temporarily unavailable"})


def status_429() -> FakeResponse:
    return FakeResponse(429, {"detail": "Rate limit exceeded"})


class Clock:
    """A monotonic clock the test advances by hand."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: List[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

