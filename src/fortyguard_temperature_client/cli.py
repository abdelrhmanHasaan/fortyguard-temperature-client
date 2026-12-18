"""Command line entry point: one heatmap job per requested hour, plus a baseline.

    python -m fortyguard_temperature_client.cli \
        --aoi examples/nyc_aoi.json --date 2024-07-15 --time 14:00

Set ``FORTYGUARD_API_KEY`` first. ``--dry-run`` prints the request and its
published credit cost without calling the API; ``--demo`` replays a bundled
fixture and needs no key.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import baseline as baseline_mod
from .client import (
    ActivityFailed,
    ActivityUnavailable,
    ApiError,
    FortyGuardClient,
    JobResult,
    PollTimeout,
    mean_temperature_c,
    temperature_range_c,
)
from .cache import ResultCache
from .credits import ENDPOINTS, cost_of
from .replay import ReplaySession, load_fixture

DEFAULT_GRANULARITY = 100


def load_aoi(path: str) -> Dict[str, Any]:
    """Read an AOI file and return the ``polygon_aoi`` object the API expects."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("AOI file must contain a JSON object")
    kind = payload.get("type")
    if kind == "FeatureCollection":
        return payload
    if kind == "Feature":
        return {"type": "FeatureCollection", "features": [payload]}
    if kind == "Polygon":
        return {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": {}, "geometry": payload}
            ],
        }
    raise ValueError("AOI must be a GeoJSON Polygon, Feature or FeatureCollection")


def aoi_ring(aoi: Mapping[str, Any]) -> List[Tuple[float, float]]:
    """First exterior ring of the AOI, as (lon, lat) pairs."""
    if aoi.get("type") == "FeatureCollection":
        features = aoi.get("features") or []
        if not features:
            raise ValueError("AOI FeatureCollection has no features")
        geometry = features[0].get("geometry") or {}
    else:
        geometry = aoi.get("geometry") or aoi
    coordinates = geometry.get("coordinates") or []
    if not coordinates or not coordinates[0]:
        raise ValueError("AOI geometry has no coordinates")
    return [(float(point[0]), float(point[1])) for point in coordinates[0]]


def ring_centroid(aoi: Mapping[str, Any]) -> Tuple[float, float]:
    """Arithmetic mean of the exterior ring vertices: (lat, lon).

    An approximation, used only to pick the baseline grid cell.
    """
    ring = aoi_ring(aoi)
    if ring[-1] == ring[0]:
        ring = ring[:-1]
    lon = sum(point[0] for point in ring) / len(ring)
    lat = sum(point[1] for point in ring) / len(ring)
    return lat, lon


def build_payload(
    aoi: Mapping[str, Any], date: str, time_utc: str, granularity: int
) -> Dict[str, Any]:
    return {
        "polygon_aoi": dict(aoi),
        "date_time": {
            "start_date": date,
            "start_time": time_utc,
            "filter_type": 1,
        },
        "granularity": granularity,
    }


def hour_of(time_utc: str) -> int:
    """UTC hour out of an ``HH:MM`` string, validated strictly."""
    parts = time_utc.split(":")
    if len(parts) != 2:
        raise ValueError(f"time must be HH:MM, got {time_utc!r}")
    hours, minutes = parts
    if not (hours.isdigit() and minutes.isdigit()):
        raise ValueError(f"time must be HH:MM, got {time_utc!r}")
    hour, minute = int(hours), int(minutes)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"time out of range, got {time_utc!r}")
    return hour


def tile_count(result: Mapping[str, Any]) -> Optional[int]:
    map_data = result.get("map_data")
    if isinstance(map_data, Mapping):
        features = map_data.get("features")
        if isinstance(features, list):
            return len(features)
    return None


def format_job(
    index: int,
    total: int,
    hour: str,
    granularity: int,
    job: JobResult,
    comparison: Optional[baseline_mod.Comparison],
    note: str = "",
) -> List[str]:
    """Lines for one finished job."""
    lines = [
        f"Job {index}/{total}  heatmap  {hour} UTC  granularity {granularity} m",
        f"  activity_id   {job.activity_id}",
    ]
    if job.from_cache:
        lines.append("  status        Cached (same AOI and parameters; no request sent)")
    else:
        lines.append(
            f"  status        {job.status} after {job.elapsed_s:.1f} s "
            f"({job.attempts_404} x 404 on status)"
        )
    mean = mean_temperature_c(job.result)
    spread = temperature_range_c(job.result)
    tiles = tile_count(job.result)
    if mean is not None:
        detail = f"  result        mean {mean:.1f} C"
        if spread:
            detail += f", range {spread[0]:.1f} to {spread[1]:.1f} C"
        if tiles is not None:
            detail += f", {tiles} tiles"
        lines.append(detail)
    lines.append(f"  credits       {job.credits_charged:,} charged")
    if comparison is not None:
        lines.append("")
        lines.append("  Comparison at the AOI centroid, same UTC hour")
        for label, value in comparison.as_rows():
            lines.append(f"    {label:<34} {value}")
        lines.append(f"    baseline source                    {comparison.baseline.source_url}")
        lines.append(f"    baseline grid cell                 {comparison.baseline.latitude}, {comparison.baseline.longitude}")
        lines.append("")
        lines.append(f"  {baseline_mod.QUANTITY_NOTE}")
    if note:
        lines.append(f"  {note}")
    return lines


def format_session(ledger, plan: str) -> List[str]:
    lines = [
        "",
        "Session",
        f"  plan              {plan}",
        f"  jobs              {ledger.jobs}",
        f"  credits charged   {ledger.total_charged:,}",
    ]
    if ledger.total_avoided:
        lines.append(f"  credits not spent {ledger.total_avoided:,}")
    for charge in ledger.charges:
        state = "cached" if charge.charged == 0 and charge.list_price == 0 else charge.status.lower()
        lines.append(
            f"    {charge.endpoint:<18} {state:<10} {charge.charged:>7,} charged"
        )
    return lines


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="fortyguard-temperature-client",
        description="Submit a FortyGuard heatmap, poll it, and compare against Open-Meteo.",
    )
    parser.add_argument("--aoi", required=True, help="GeoJSON AOI file")
    parser.add_argument("--date", required=True, help="start date, YYYY-MM-DD")
    parser.add_argument(
        "--time",
        dest="times",
        action="append",
        required=True,
        metavar="HH:MM",
        help="start hour in UTC; repeat to run several jobs in one session",
    )
    parser.add_argument(
        "--granularity",
        type=int,
        default=DEFAULT_GRANULARITY,
        choices=(20, 60, 80, 100),
        help="tile size in metres (default 100)",
    )
    parser.add_argument(
        "--plan",
        default="premium",
        choices=("premium", "basic", "startup"),
        help="plan the key belongs to; sets the published cost per request",
    )
    parser.add_argument("--cache-dir", default=".fortyguard-cache", help="result cache directory")
    parser.add_argument("--no-cache", action="store_true", help="ignore and do not write the cache")
    parser.add_argument("--no-baseline", action="store_true", help="skip the Open-Meteo comparison")
    parser.add_argument("--dry-run", action="store_true", help="print the request and cost, send nothing")
    parser.add_argument("--demo", action="store_true", help="replay a bundled fixture, no key, no network")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    aoi = load_aoi(args.aoi)
    lat, lon = ring_centroid(aoi)

    if args.dry_run:
        payload = build_payload(aoi, args.date, args.times[0], args.granularity)
        ring = aoi_ring(aoi)
        payload["polygon_aoi"] = (
            f"<{aoi.get('type')}: {len(aoi.get('features') or [1])} feature(s), "
            f"{len(ring)} points, first {ring[0]}>"
        )
        print("Dry run: no request will be sent.")
        print("POST https://api.fortyguard.com/v1/heatmap")
        print(f"header api-key: {'set' if os.environ.get('FORTYGUARD_API_KEY') else 'NOT SET'}")
        print(json.dumps(payload, indent=2, sort_keys=True))
        print(f"cost per job: {cost_of('heatmap', args.plan):,} credits ({args.plan} plan)")
        print(f"cost for {len(args.times)} job(s): {cost_of('heatmap', args.plan) * len(args.times):,} credits")
        print("published costs, credits/request:")
        for endpoint in ENDPOINTS:
            try:
                print(f"  {endpoint:<18} {cost_of(endpoint, args.plan):>7,}")
            except ValueError:
                print(f"  {endpoint:<18} not included in the {args.plan} plan")
        return 0

    if args.demo:
        api_key = "demo-key"
        session: Any = ReplaySession()
        open_meteo_session: Any = session
        print("Demo mode: replaying examples/fixture. Heatmap values are synthetic.")
    else:
        api_key = os.environ.get("FORTYGUARD_API_KEY", "").strip()
        if not api_key:
            print("FORTYGUARD_API_KEY is not set. Export it, or use --dry-run or --demo.", file=sys.stderr)
            return 2
        session = None
        open_meteo_session = None

    use_cache = not args.no_cache
    client = FortyGuardClient(
        api_key, plan=args.plan, session=session, cache=ResultCache(args.cache_dir)
    )

    print(f"AOI centroid {lat:.4f}, {lon:.4f}   date {args.date}   plan {args.plan}")
    exit_code = 0
    for index, time_utc in enumerate(args.times, start=1):
        payload = build_payload(aoi, args.date, time_utc, args.granularity)
        try:
            job = client.run("heatmap", payload, use_cache=use_cache)
        except ActivityFailed as exc:
            print(f"Job {index}/{len(args.times)}  {time_utc} UTC: failed ({exc}); no credits charged")
            exit_code = 1
            continue
        except (ApiError, ActivityUnavailable, PollTimeout) as exc:
            print(f"Job {index}/{len(args.times)}  {time_utc} UTC: {exc}", file=sys.stderr)
            return 3

        comparison = None
        note = ""
        mean = mean_temperature_c(job.result)
        if not args.no_baseline and mean is not None:
            reading = baseline_mod.fetch_open_meteo_2m(
                latitude=lat,
                longitude=lon,
                date=args.date,
                hour_utc=hour_of(time_utc),
                session=open_meteo_session,
            )
            comparison = baseline_mod.compare(mean, reading)
        elif mean is None:
            note = "result carried no temperature statistics; baseline skipped"

        print()
        for line in format_job(
            index, len(args.times), time_utc, args.granularity, job, comparison, note
        ):
            print(line)

    for line in format_session(client.ledger, args.plan):
        print(line)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

