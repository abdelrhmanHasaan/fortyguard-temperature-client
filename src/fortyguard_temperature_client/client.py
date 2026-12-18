"""Submit a FortyGuard activity, poll its status, and account for credits.

The API is asynchronous only: a POST returns an ``activity_id`` and the result
arrives later on ``GET /v1/status/{activity_id}``. The documented race where
that status call answers 404 "Activity not found or temporarily unavailable"
straight after submission is retried with exponential backoff. Nothing else is
retried: a 429, a 5xx or a validation error is raised to the caller at once.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional

from .cache import ResultCache
from .credits import CreditLedger, cost_of

DEFAULT_BASE_URL = "https://api.fortyguard.com"

SUBMIT_PATHS: Dict[str, str] = {
    "heatmap": "/v1/heatmap",
    "env_params": "/v1/env_params",
    "satellite": "/v1/satellite",
    "streetview": "/v1/streetview",
    "heat_intelligence": "/v1/heat_intelligence",
    "routing": "/v1/routing",
}
STATUS_PATH = "/v1/status/{activity_id}"

COMPLETED = "Completed"
FAILED = "Failed"


class FortyGuardError(RuntimeError):
    """Base class for every error this client raises."""


class ApiError(FortyGuardError):
    """The API answered with an error status code."""

    def __init__(self, status_code: int, message: str, url: str = "") -> None:
        self.status_code = status_code
        self.url = url
        super().__init__(f"HTTP {status_code} from {url or 'the API'}: {message}")


class ActivityFailed(FortyGuardError):
    """The activity reached the terminal ``Failed`` status."""

    def __init__(self, activity_id: str, detail: str = "") -> None:
        self.activity_id = activity_id
        suffix = f": {detail}" if detail else ""
        super().__init__(f"activity {activity_id} failed{suffix}")


class ActivityUnavailable(FortyGuardError):
    """The status endpoint kept answering 404 past the retry budget."""

    def __init__(self, activity_id: str, attempts: int) -> None:
        self.activity_id = activity_id
        self.attempts = attempts
        super().__init__(
            f"activity {activity_id} still 404 after {attempts} attempts; "
            "the submission may not have been accepted"
        )


class PollTimeout(FortyGuardError):
    """The activity did not reach a terminal status before the deadline."""

    def __init__(self, activity_id: str, seconds: float) -> None:
        self.activity_id = activity_id
        super().__init__(f"activity {activity_id} still processing after {seconds:.0f} s")


@dataclass(frozen=True)
class JobResult:
    """One finished job, with what it cost."""

    endpoint: str
    activity_id: str
    status: str
    result: Mapping[str, Any]
    credits_charged: int
    from_cache: bool
    attempts_404: int
    elapsed_s: float


def _get_case_insensitive(mapping: Mapping[str, Any], name: str) -> Any:
    for key, value in mapping.items():
        if str(key).lower() == name.lower():
            return value
    return None


def mean_temperature_c(result: Mapping[str, Any]) -> Optional[float]:
    """Mean tile temperature in degrees Celsius from a completed heatmap result.

    The field is ``result.stats_data.Temperature_stats.Mean`` in the published
    result schema. Returns ``None`` when the response carries no statistics.
    """
    stats = _get_case_insensitive(result, "stats_data")
    if not isinstance(stats, Mapping):
        return None
    block = _get_case_insensitive(stats, "Temperature_stats")
    if not isinstance(block, Mapping):
        return None
    mean = _get_case_insensitive(block, "Mean")
    return float(mean) if isinstance(mean, (int, float)) else None


def temperature_range_c(result: Mapping[str, Any]) -> Optional[tuple]:
    """(minimum, maximum) tile temperature in Celsius, when published."""
    stats = _get_case_insensitive(result, "stats_data")
    if not isinstance(stats, Mapping):
        return None
    block = _get_case_insensitive(stats, "Temperature_stats")
    if not isinstance(block, Mapping):
        return None
    low = _get_case_insensitive(block, "Minimum")
    high = _get_case_insensitive(block, "Maximum")
    if isinstance(low, (int, float)) and isinstance(high, (int, float)):
        return float(low), float(high)
    return None


class FortyGuardClient:
    """Async submit, poll, cache and account for credits."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        plan: str = "premium",
        session: Optional[Any] = None,
        cache: Optional[ResultCache] = None,
        ledger: Optional[CreditLedger] = None,
        sleep: Optional[Callable[[float], None]] = None,
        monotonic: Optional[Callable[[], float]] = None,
        request_timeout: float = 60.0,
        poll_interval: float = 5.0,
        poll_timeout: float = 900.0,
        initial_404_backoff: float = 0.5,
        max_404_backoff: float = 8.0,
        max_404_retries: int = 6,
    ) -> None:
        if not api_key:
            raise ValueError("an API key is required")
        if session is None:
            import requests

            session = requests.Session()
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.plan = plan
        self.cache = cache if cache is not None else ResultCache()
        self.ledger = ledger if ledger is not None else CreditLedger(plan)
        self._session = session
        self._sleep = sleep if sleep is not None else time.sleep
        self._monotonic = monotonic if monotonic is not None else time.monotonic
        self._request_timeout = request_timeout
        self._poll_interval = poll_interval
        self._poll_timeout = poll_timeout
        self._initial_404_backoff = initial_404_backoff
        self._max_404_backoff = max_404_backoff
        self._max_404_retries = max_404_retries

    # -- HTTP ---------------------------------------------------------

    def _headers(self, *, json_body: bool) -> Dict[str, str]:
        headers = {"api-key": self.api_key}
        if json_body:
            headers["Content-Type"] = "application/json"
        return headers

    def submit(self, endpoint: str, payload: Mapping[str, Any]) -> str:
        """POST the request and return the activity id."""
        if endpoint not in SUBMIT_PATHS:
            raise ValueError(f"unknown endpoint {endpoint!r}")
        url = self.base_url + SUBMIT_PATHS[endpoint]
        response = self._session.post(
            url,
            headers=self._headers(json_body=True),
            json=payload,
            timeout=self._request_timeout,
        )
        if response.status_code >= 400:
            raise ApiError(response.status_code, _short(response.text), url)
        body = response.json()
        data = body.get("data") if isinstance(body, Mapping) else None
        activity_id = None
        if isinstance(data, Mapping):
            activity_id = data.get("activity_id")
        if not activity_id and isinstance(body, Mapping):
            activity_id = body.get("activity_id")
        if not activity_id:
            raise FortyGuardError("submission response carried no activity_id")
        return str(activity_id)

    def wait_for_result(self, activity_id: str) -> tuple:
        """Poll until ``Completed`` or ``Failed``; return (data, 404 count)."""
        url = self.base_url + STATUS_PATH.format(activity_id=activity_id)
        deadline = self._monotonic() + self._poll_timeout
        backoff = self._initial_404_backoff
        attempts_404 = 0
        while True:
            response = self._session.get(
                url, headers=self._headers(json_body=False), timeout=self._request_timeout
            )
            if response.status_code == 404:
                # The documented race: a submitted activity can answer 404 for a
                # short window before the engine registers it.
                attempts_404 += 1
                if attempts_404 > self._max_404_retries:
                    raise ActivityUnavailable(activity_id, attempts_404)
                if self._monotonic() + backoff >= deadline:
                    raise PollTimeout(activity_id, self._poll_timeout)
                self._sleep(backoff)
                backoff = min(backoff * 2, self._max_404_backoff)
                continue
            if response.status_code >= 400:
                raise ApiError(response.status_code, _short(response.text), url)
            body = response.json()
            data = body.get("data") if isinstance(body, Mapping) else None
            if not isinstance(data, Mapping):
                raise FortyGuardError("status response carried no data object")
            status = str(data.get("status") or "")
            if status == COMPLETED:
                return data, attempts_404
            if status == FAILED:
                raise ActivityFailed(activity_id, str(data.get("message") or ""))
            if self._monotonic() >= deadline:
                raise PollTimeout(activity_id, self._poll_timeout)
            self._sleep(self._poll_interval)

    # -- jobs ---------------------------------------------------------

    def run(
        self,
        endpoint: str,
        payload: Mapping[str, Any],
        *,
        use_cache: bool = True,
    ) -> JobResult:
        """Submit, poll, cache and charge one job."""
        key = self.cache.key(endpoint, payload)
        if use_cache:
            cached = self.cache.get(key)
            if cached and cached.get("result"):
                self.ledger.record(
                    endpoint,
                    str(cached.get("status") or COMPLETED),
                    activity_id=str(cached.get("activity_id") or ""),
                    from_cache=True,
                )
                return JobResult(
                    endpoint=endpoint,
                    activity_id=str(cached.get("activity_id") or ""),
                    status=str(cached.get("status") or COMPLETED),
                    result=cached["result"],
                    credits_charged=0,
                    from_cache=True,
                    attempts_404=0,
                    elapsed_s=0.0,
                )

        started = self._monotonic()
        activity_id = self.submit(endpoint, payload)
        try:
            data, attempts_404 = self.wait_for_result(activity_id)
        except ActivityFailed:
            self.ledger.record(endpoint, FAILED, activity_id=activity_id)
            raise
        result = data.get("result")
        if not isinstance(result, Mapping):
            result = {}
        charge = self.ledger.record(endpoint, COMPLETED, activity_id=activity_id)
        if use_cache:
            self.cache.put(
                key,
                endpoint=endpoint,
                payload=payload,
                activity_id=activity_id,
                result=dict(result),
            )
        return JobResult(
            endpoint=endpoint,
            activity_id=activity_id,
            status=COMPLETED,
            result=result,
            credits_charged=charge.charged,
            from_cache=False,
            attempts_404=attempts_404,
            elapsed_s=self._monotonic() - started,
        )

    def estimate(self, endpoint: str) -> int:
        """Published cost of one request, for --dry-run."""
        return cost_of(endpoint, self.plan)


def _short(text: str, limit: int = 300) -> str:
    text = (text or "").strip().replace("\n", " ")
    return text[:limit] + ("..." if len(text) > limit else "")
