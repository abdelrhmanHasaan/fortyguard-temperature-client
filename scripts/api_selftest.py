#!/usr/bin/env python3
"""Exercise every documented Temperature API endpoint, one request each.

Run it with ``python -m scripts.api_selftest --all`` from the repository root,
or pick a single endpoint with ``--endpoint heatmap``. ``--dry-run`` prints
every request and its price and sends nothing.

Published credit costs, credits per request. Source: the plan table on
FortyGuard's Known Limitations page, https://docs-api.fortyguard.com/docs/limitations,
read 2026-12-18. Each endpoint page repeats its own cost line.

    endpoint              API Premium    API Basic    API Startup
    heatmap                     4,220        3,500          3,500
    env_params                  2,900        2,110          2,110
    satellite                  14,400   not included   not included
    streetview                  8,600   not included   not included
    heat_intelligence           8,600   not included   not included
    routing                     3,500   not included   not included
    ---------------------------------------------------------------
    all six in one run         42,220        5,610          5,610

Monthly credits: API Premium 5,000,000, API Basic 1,000,000, API Startup
1,000,000 (one-time, six-month window). A request is charged only when its
activity reaches ``Completed``; a ``Failed`` activity is free.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

try:  # installed with `pip install -e .`
    from fortyguard_temperature_client.client import (
        ActivityFailed,
        ActivityUnavailable,
        ApiError,
        FortyGuardClient,
        PollTimeout,
        mean_temperature_c,
    )
    from fortyguard_temperature_client.credits import cost_of
except ModuleNotFoundError:  # running from a checkout that is not installed
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from fortyguard_temperature_client.client import (
        ActivityFailed,
        ActivityUnavailable,
        ApiError,
        FortyGuardClient,
        PollTimeout,
        mean_temperature_c,
    )
    from fortyguard_temperature_client.credits import cost_of

BASE_URL = "https://api.fortyguard.com"

#: Published cost per request, keyed by endpoint then plan, from the table in
#: the module docstring. Mirrors ``fortyguard_temperature_client.credits.COSTS``.
CREDIT_COSTS: Dict[str, Dict[str, int]] = {
    "heatmap": {"premium": 4220, "basic": 3500, "startup": 3500},
    "env_params": {"premium": 2900, "basic": 2110, "startup": 2110},
    "satellite": {"premium": 14400},
    "streetview": {"premium": 8600},
    "heat_intelligence": {"premium": 8600},
    "routing": {"premium": 3500},
}

#: Monthly credit allowance per plan. Used only to derive the daily guard.
MONTHLY_CREDITS: Dict[str, int] = {
    "premium": 5_000_000,
    "basic": 1_000_000,
    "startup": 1_000_000,
}

ENDPOINTS: Tuple[str, ...] = (
    "heatmap",
    "env_params",
    "satellite",
    "streetview",
    "heat_intelligence",
    "routing",
)

SUBMIT_PATHS: Dict[str, str] = {
    "heatmap": "/v1/heatmap",
    "env_params": "/v1/env_params",
    "satellite": "/v1/satellite",
    "streetview": "/v1/streetview",
    "heat_intelligence": "/v1/heat_intelligence",
    "routing": "/v1/routing",
}

COMPLETED = "Completed"
FAILED = "Failed"

# A small area of Lower Manhattan, the polygon from FortyGuard's own quickstart.
MANHATTAN_AOI: Dict[str, Any] = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {},
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [-74.0170, 40.7050],
                        [-74.0030, 40.7050],
                        [-74.0030, 40.7180],
                        [-74.0170, 40.7180],
                        [-74.0170, 40.7050],
                    ]
                ],
            },
        }
    ],
}

AUSTIN = {"latitude": 30.2672, "longitude": -97.7431}
NEW_YORK = {"latitude": 40.7128, "longitude": -74.0060}
ROUTE_ORIGIN = {"lat": 40.7812, "lon": -73.9665}
ROUTE_DESTINATION = {"lat": 40.7580, "lon": -73.9855}

SAMPLE_DATE = "2024-07-15"
SAMPLE_TIME = "14:00"
SAMPLE_DEPARTURE = "2024-07-15T14:00:00Z"

#: 97.4 F is about 36.3 C, a plausible July afternoon in Austin. The Heat
#: Intelligence page asks for Fahrenheit while its own `date` field is
#: described as "Date for the supplied Celsius temperature", so the unit on
#: this endpoint is the documented one, not a guess.
SAMPLE_TEMPERATURE_F = 97.4
#: Environmental Parameters takes degrees Celsius.
SAMPLE_TEMPERATURE_C = 32.0


def _date_time(filter_type: int = 1) -> Dict[str, Any]:
    body: Dict[str, Any] = {
        "start_date": SAMPLE_DATE,
        "start_time": SAMPLE_TIME,
        "filter_type": filter_type,
    }
    return body


def build_request(endpoint: str) -> Tuple[Dict[str, Any], str]:
    """Return ``(payload, one line describing what it asks for)``."""
    if endpoint == "heatmap":
        payload = {
            "polygon_aoi": MANHATTAN_AOI,
            "date_time": _date_time(),
            "granularity": 100,
        }
        return payload, "Lower Manhattan polygon, single hour, 100 m tiles"

    if endpoint == "env_params":
        payload = {
            "latitude": AUSTIN["latitude"],
            "longitude": AUSTIN["longitude"],
            "temperature": SAMPLE_TEMPERATURE_C,
            "date_time": _date_time(),
        }
        return payload, "Austin point, single hour, all parameters (Premium)"

    if endpoint == "satellite":
        payload = {
            "sat": {"latitude": AUSTIN["latitude"], "longitude": AUSTIN["longitude"]},
            "date_time": _date_time(),
            "granularity": 80,
        }
        return payload, "Austin point, single hour, 80 m imagery crop"

    if endpoint == "streetview":
        payload = {
            "latitude": NEW_YORK["latitude"],
            "longitude": NEW_YORK["longitude"],
            "vertical_angle": 10.0,
            "horizontal_angle": 90.0,
            "back_view": False,
        }
        return payload, "Manhattan point, front view at 10 deg tilt, 90 deg pan"

    if endpoint == "heat_intelligence":
        payload = {
            "latitude": AUSTIN["latitude"],
            "longitude": AUSTIN["longitude"],
            "temperature": SAMPLE_TEMPERATURE_F,
            "date": SAMPLE_DATE,
            "analysis": ["geographic"],
        }
        return payload, "Austin point, geographic analysis only, PDF report"

    if endpoint == "routing":
        payload = {
            "origin": ROUTE_ORIGIN,
            "destination": ROUTE_DESTINATION,
            "departure_time": SAMPLE_DEPARTURE,
        }
        return payload, "Manhattan origin to destination, about 3 km apart"

    raise ValueError(f"unknown endpoint {endpoint!r}; expected one of {ENDPOINTS}")


def check_cost_table() -> None:
    """Fail loudly if this file's table drifts from the package's table."""
    from fortyguard_temperature_client.credits import COSTS as package_costs

    if package_costs != CREDIT_COSTS:
        raise RuntimeError(
            "the credit table in scripts/api_selftest.py no longer matches "
            "fortyguard_temperature_client.credits.COSTS; update both"
        )


def price_of(endpoint: str, plan: str) -> Optional[int]:
    """Cost of one request, or ``None`` when the plan does not include it."""
    table = CREDIT_COSTS.get(endpoint, {})
    return table.get(plan)


def projected_cost(endpoints: Sequence[str], plan: str) -> int:
    total = 0
    for endpoint in endpoints:
        price = price_of(endpoint, plan)
        if price is not None:
            total += price
    return total


@dataclass
class Outcome:
    endpoint: str
    status: str
    activity_id: str = ""
    elapsed_s: float = 0.0
    credits: int = 0
    detail: str = ""
    attempts_404: int = 0
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.status == COMPLETED


def _tile_count(result: Mapping[str, Any]) -> Optional[int]:
    map_data = result.get("map_data")
    if isinstance(map_data, Mapping):
        features = map_data.get("features")
        if isinstance(features, list):
            return len(features)
    return None


def describe(endpoint: str, result: Mapping[str, Any]) -> str:
    """One short line about a completed result. Never raises."""
    try:
        if endpoint == "heatmap":
            mean = mean_temperature_c(result)
            tiles = _tile_count(result)
            parts = []
            if mean is not None:
                parts.append(f"mean {mean:.1f} C")
            if tiles is not None:
                parts.append(f"{tiles} tiles")
            return ", ".join(parts)

        if endpoint == "env_params":
            parameters = result.get("parameters")
            if isinstance(parameters, Mapping):
                names = ", ".join(list(parameters)[:6])
                more = "" if len(parameters) <= 6 else f", +{len(parameters) - 6} more"
                return f"{len(parameters)} parameter(s): {names}{more}"
            return f"{len(result)} result section(s)"

        if endpoint == "satellite":
            segmentation = result.get("segmentation")
            if isinstance(segmentation, Mapping):
                segments = segmentation.get("segments")
                if isinstance(segments, Mapping):
                    label = "class" if len(segments) == 1 else "classes"
                    return f"{len(segments)} segmented {label}"
            return "image returned"

        if endpoint == "streetview":
            front = result.get("front")
            if isinstance(front, Mapping):
                image_date = front.get("image_date")
                segments = front.get("segments")
                count = len(segments) if isinstance(segments, Mapping) else None
                label = "class" if count == 1 else "classes"
                if count is not None and image_date:
                    return f"{count} segmented {label}, imagery {image_date}"
                if count is not None:
                    return f"{count} segmented {label}"
            return "image returned"

        if endpoint == "heat_intelligence":
            link = result.get("download_link")
            # The signed URL is temporary; report that it came back, not the URL.
            return "download_link present (temporary signed URL, not printed)" if link else ""

        if endpoint == "routing":
            for key in ("routes", "route", "alternatives"):
                value = result.get(key)
                if isinstance(value, list):
                    return f"{len(value)} route(s)"
            return f"{len(result)} result field(s)"
    except Exception:  # a result shape we did not anticipate is not a crash
        return ""
    return ""


def print_request(endpoint: str, payload: Mapping[str, Any], plan: str) -> None:
    price = price_of(endpoint, plan)
    price_text = f"{price:,} credits ({plan})" if price is not None else f"not included in the {plan} plan"
    key_state = "set" if os.environ.get("FORTYGUARD_API_KEY", "").strip() else "NOT SET"
    print(f"POST {BASE_URL}{SUBMIT_PATHS[endpoint]}")
    print(f"  api-key: {key_state}    price: {price_text}")
    for line in json.dumps(payload, indent=2, sort_keys=True).splitlines():
        print(f"  {line}")
    print()


def run_endpoint(client: FortyGuardClient, endpoint: str, plan: str) -> Outcome:
    """Submit one request and poll it. Retries only the documented 404."""
    payload, _ = build_request(endpoint)
    outcome = Outcome(endpoint=endpoint, status="Not run")
    price = price_of(endpoint, plan)
    if price is None:
        outcome.status = "Skipped"
        outcome.error = f"{endpoint} is not included in the {plan} plan"
        return outcome

    started = time.monotonic()
    try:
        activity_id = client.submit(endpoint, payload)
        outcome.activity_id = activity_id
        data, attempts_404 = client.wait_for_result(activity_id)
    except ActivityFailed as exc:
        outcome.elapsed_s = time.monotonic() - started
        outcome.status = FAILED
        outcome.credits = 0
        outcome.error = str(exc)
        client.ledger.record(endpoint, FAILED, activity_id=outcome.activity_id)
        return outcome
    except ActivityUnavailable as exc:
        outcome.elapsed_s = time.monotonic() - started
        outcome.status = "Error"
        outcome.error = f"status stayed 404 past the retry budget ({exc.attempts} attempts)"
        return outcome
    except PollTimeout as exc:
        outcome.elapsed_s = time.monotonic() - started
        outcome.status = "Error"
        outcome.error = f"still processing at the poll deadline: {exc}"
        return outcome
    except ApiError as exc:
        outcome.elapsed_s = time.monotonic() - started
        outcome.status = "Error"
        outcome.error = str(exc)
        outcome.detail = _api_error_kind(exc.status_code)
        return outcome

    outcome.elapsed_s = time.monotonic() - started
    outcome.status = COMPLETED
    outcome.attempts_404 = attempts_404
    result = data.get("result")
    if not isinstance(result, Mapping):
        result = {}
    charge = client.ledger.record(endpoint, COMPLETED, activity_id=activity_id)
    outcome.credits = charge.charged
    outcome.detail = describe(endpoint, result)
    return outcome


def _api_error_kind(status_code: int) -> str:
    if status_code == 429:
        return "429 rate limited: not retried"
    if status_code >= 500:
        return f"{status_code} server error: not retried"
    if status_code in (400, 422):
        return f"{status_code} validation error: not retried"
    if status_code == 401:
        return "401: check FORTYGUARD_API_KEY"
    if status_code == 403:
        return "403: the key's plan does not include this endpoint"
    return f"{status_code}: not retried"


def print_outcome(
    index: int, total: int, outcome: Outcome, plan: str, url: str = ""
) -> None:
    print(f"[{index}/{total}] {outcome.endpoint}")
    if url:
        print(f"  request       POST {url}")
    if outcome.activity_id:
        print(f"  activity_id   {outcome.activity_id}")
    if outcome.status == COMPLETED:
        suffix = f" ({outcome.attempts_404} x 404 on status)" if outcome.attempts_404 else ""
        print(f"  status        Completed in {outcome.elapsed_s:.1f} s{suffix}")
        if outcome.detail:
            print(f"  result        {outcome.detail}")
        print(f"  credits       {outcome.credits:,} charged")
    elif outcome.status == FAILED:
        print(f"  status        Failed after {outcome.elapsed_s:.1f} s")
        print(f"  reason        {outcome.error}")
        print("  credits       0 charged (Failed activities are free)")
    elif outcome.status == "Skipped":
        print(f"  status        Skipped: {outcome.error}")
        print("  credits       0 charged")
    else:
        print(f"  status        {outcome.status} after {outcome.elapsed_s:.1f} s")
        print(f"  error         {outcome.error}")
        print("  credits       0 charged")
    print()


def print_summary(outcomes: Sequence[Outcome], plan: str) -> None:
    print("Summary")
    print(f"  plan              {plan}")
    print(f"  endpoints run     {len(outcomes)}")
    completed = sum(1 for item in outcomes if item.status == COMPLETED)
    failed = sum(1 for item in outcomes if item.status == FAILED)
    errors = sum(1 for item in outcomes if item.status == "Error")
    skipped = sum(1 for item in outcomes if item.status == "Skipped")
    print(f"  completed         {completed}")
    if failed:
        print(f"  failed            {failed}")
    if errors:
        print(f"  errors            {errors}")
    if skipped:
        print(f"  skipped           {skipped}")
    print(f"  credits charged   {sum(item.credits for item in outcomes):,}")
    print()
    print(f"  {'endpoint':<18}{'status':<12}{'elapsed':>9}{'credits':>10}")
    for item in outcomes:
        print(
            f"  {item.endpoint:<18}{item.status:<12}"
            f"{item.elapsed_s:>8.1f}s{item.credits:>10,}"
        )


def daily_allowance(plan: str, override: Optional[int]) -> int:
    if override is not None:
        return override
    return MONTHLY_CREDITS.get(plan, 0) // 30


def check_budget(
    endpoints: Sequence[str],
    plan: str,
    max_credits: Optional[int],
    allowance: int,
    spent_today: int,
    assume_yes: bool,
) -> Optional[str]:
    """Return a reason to stop, or ``None`` to go ahead."""
    projected = projected_cost(endpoints, plan)

    if max_credits is not None and projected > max_credits:
        return (
            f"this run would spend {projected:,} credits, more than the "
            f"--max-credits limit of {max_credits:,}. Nothing was sent."
        )

    remaining = allowance - spent_today
    if projected > remaining:
        print(
            f"WARNING: this run would spend {projected:,} credits, more than the "
            f"{remaining:,} left of a {allowance:,} credit daily allowance "
            f"({spent_today:,} already spent today).",
            file=sys.stderr,
        )
        print(
            "  FortyGuard publishes no daily API limit, so the allowance is the "
            "monthly figure spread over 30 days. The Free plan publishes no monthly "
            "figure either, so on Free even that default is a guess. Set the real one "
            "with --daily-allowance, or lower the run with --endpoint or --max-credits.",
            file=sys.stderr,
        )
        if assume_yes or not sys.stdin.isatty():
            print("  Continuing.", file=sys.stderr)
        else:
            answer = input("Continue anyway? [y/N] ").strip().lower()
            if answer not in ("y", "yes"):
                return "cancelled at the daily allowance warning. Nothing was sent."
    return None


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.api_selftest",
        description=(
            "Send one request to every documented FortyGuard endpoint, poll each to "
            "Completed or Failed, and print the outcome, the elapsed time and the "
            "credits charged."
        ),
    )
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true", help="run every endpoint")
    selection.add_argument(
        "--endpoint",
        action="append",
        choices=ENDPOINTS,
        metavar="NAME",
        help="run one endpoint (repeat the flag to run several): " + ", ".join(ENDPOINTS),
    )
    parser.add_argument("--dry-run", action="store_true", help="print every request and price, send nothing")
    parser.add_argument(
        "--max-credits",
        type=int,
        metavar="N",
        help="abort before sending anything if the run would spend more than N credits",
    )
    parser.add_argument(
        "--daily-allowance",
        type=int,
        metavar="N",
        help="credits allowed per day; default is the plan's monthly credits / 30",
    )
    parser.add_argument(
        "--spent-today",
        type=int,
        default=0,
        metavar="N",
        help="credits already spent today, subtracted from the allowance (default 0)",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="do not prompt at the daily allowance warning",
    )
    parser.add_argument(
        "--plan",
        default="premium",
        choices=("premium", "basic", "startup"),
        help=(
            "plan the key belongs to (default premium). The default is an assumption, not "
            "a fact: the free-key page promises Premium and the welcome email says Free "
            "plan, so check GET /v1/system/fetch-api-key-usage before a live run"
        ),
    )
    parser.add_argument("--base-url", default=BASE_URL, help="API base URL")
    parser.add_argument("--poll-interval", type=float, default=5.0, help="seconds between status calls (default 5)")
    parser.add_argument("--poll-timeout", type=float, default=900.0, help="give up after this many seconds (default 900)")
    parser.add_argument("--request-timeout", type=float, default=60.0, help="HTTP timeout in seconds (default 60)")
    return parser.parse_args(argv)


def selected_endpoints(args: argparse.Namespace) -> List[str]:
    if args.all:
        return list(ENDPOINTS)
    chosen = list(dict.fromkeys(args.endpoint or []))
    return [endpoint for endpoint in ENDPOINTS if endpoint in chosen]


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    check_cost_table()

    endpoints = selected_endpoints(args)
    if not endpoints:
        print("No endpoints selected.", file=sys.stderr)
        return 2

    included = [endpoint for endpoint in endpoints if price_of(endpoint, args.plan) is not None]
    omitted = [endpoint for endpoint in endpoints if price_of(endpoint, args.plan) is None]
    projected = projected_cost(included, args.plan)
    allowance = daily_allowance(args.plan, args.daily_allowance)

    print(f"FortyGuard API self-test   plan {args.plan}   {len(endpoints)} endpoint(s)")
    print(f"projected cost             {projected:,} credits")
    print(f"daily allowance            {allowance:,} credits ({args.spent_today:,} already spent today)")
    if omitted:
        print(f"not in the {args.plan} plan:      {', '.join(omitted)}")
    print()

    if args.dry_run:
        for endpoint in endpoints:
            print_request(endpoint, build_request(endpoint)[0], args.plan)
        print(f"Dry run: nothing was sent. {len(included)} request(s) would cost {projected:,} credits.")
        if omitted:
            print(f"Not included in the {args.plan} plan: {', '.join(omitted)}")
        return 0

    stop = check_budget(
        included,
        args.plan,
        args.max_credits,
        allowance,
        args.spent_today,
        args.yes,
    )
    if stop:
        print(stop, file=sys.stderr)
        return 2

    api_key = os.environ.get("FORTYGUARD_API_KEY", "").strip()
    if not api_key:
        print(
            "FORTYGUARD_API_KEY is not set.\n"
            "Export the key FortyGuard emailed you, then run this again:\n"
            '    export FORTYGUARD_API_KEY="your-key-here"\n'
            "Use --dry-run to see the requests and the prices without a key.",
            file=sys.stderr,
        )
        return 2

    client = FortyGuardClient(
        api_key,
        base_url=args.base_url,
        plan=args.plan,
        poll_interval=args.poll_interval,
        poll_timeout=args.poll_timeout,
        request_timeout=args.request_timeout,
    )

    outcomes: List[Outcome] = []
    spent = 0
    stopped_early = False
    total = len(endpoints)
    for index, endpoint in enumerate(endpoints, start=1):
        price = price_of(endpoint, args.plan)
        if price is None:
            skipped = Outcome(endpoint, "Skipped", error=f"not included in the {args.plan} plan")
            outcomes.append(skipped)
            print_outcome(index, total, skipped, args.plan)
            continue
        if args.max_credits is not None and spent + price > args.max_credits:
            print(
                f"Stopping before {endpoint}: {spent + price:,} credits would exceed "
                f"--max-credits {args.max_credits:,}.",
                file=sys.stderr,
            )
            stopped_early = True
            break

        outcome = run_endpoint(client, endpoint, args.plan)
        outcomes.append(outcome)
        spent += outcome.credits
        print_outcome(
            index, total, outcome, args.plan, args.base_url + SUBMIT_PATHS[endpoint]
        )

        if outcome.status == "Error" and "429" in outcome.error:
            print("Rate limited: stopping the run rather than retrying a 429.", file=sys.stderr)
            stopped_early = True
            break

    print_summary(outcomes, args.plan)
    if stopped_early:
        return 1
    return 0 if outcomes and all(item.ok or item.status == "Skipped" for item in outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
