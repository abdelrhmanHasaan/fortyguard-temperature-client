"""One public baseline for the same place and hour: Open-Meteo.

Open-Meteo serves a gridded 2 m air temperature and needs no key. That is a
different quantity from FortyGuard's modelled street-level surface temperature,
so a difference between the two is expected and is not evidence of an error in
either source.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional

OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"

QUANTITY_NOTE = (
    "FortyGuard: modelled street-level surface temperature for the AOI "
    "(tcm, degrees Celsius). Open-Meteo: gridded 2 m air temperature at the "
    "nearest grid cell (degrees Celsius). Different quantities, so a "
    "difference is expected."
)


class BaselineError(RuntimeError):
    """The baseline source returned nothing usable."""


@dataclass(frozen=True)
class BaselineReading:
    """One 2 m air temperature from Open-Meteo."""

    temperature_c: float
    timestamp_utc: str
    latitude: float
    longitude: float
    elevation_m: Optional[float]
    source_url: str


@dataclass(frozen=True)
class Comparison:
    """FortyGuard against the baseline, at one AOI and one hour."""

    surface_c: float
    air_c: float
    difference_k: float
    baseline: BaselineReading

    def as_rows(self) -> List[tuple]:
        return [
            ("FortyGuard mean tile temperature", f"{self.surface_c:.1f} C"),
            (
                "Open-Meteo 2 m air temperature",
                f"{self.air_c:.1f} C ({self.baseline.timestamp_utc} UTC)",
            ),
            ("Difference (surface - air)", f"{self.difference_k:+.1f} K"),
        ]


def build_url(
    *, latitude: float, longitude: float, date: str, hour_utc: int
) -> str:
    """Archive URL for one UTC hour of one UTC day."""
    if not 0 <= hour_utc <= 23:
        raise ValueError("hour_utc must be 0-23")
    return (
        f"{OPEN_METEO_ARCHIVE}?latitude={_num(latitude)}&longitude={_num(longitude)}"
        f"&start_date={date}&end_date={date}&hourly=temperature_2m&timezone=UTC"
    )


def _num(value: float) -> str:
    """Coordinates without float noise in the URL."""
    return f"{float(value):.5f}".rstrip("0").rstrip(".")


def parse_reading(
    payload: Any, *, hour_utc: int, source_url: str
) -> BaselineReading:
    """Pick the requested UTC hour out of an Open-Meteo hourly response."""
    if not isinstance(payload, dict):
        raise BaselineError("baseline response was not a JSON object")
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise BaselineError("baseline response carried no hourly block")
    times = hourly.get("time") or []
    values = hourly.get("temperature_2m") or []
    if len(times) != len(values):
        raise BaselineError("baseline time and value arrays differ in length")
    wanted = f"T{hour_utc:02d}:00"
    for timestamp, value in zip(times, values):
        if str(timestamp).endswith(wanted):
            if value is None:
                raise BaselineError(f"baseline value for {timestamp} is null")
            return BaselineReading(
                temperature_c=float(value),
                timestamp_utc=f"{timestamp}",
                latitude=float(payload.get("latitude", 0.0)),
                longitude=float(payload.get("longitude", 0.0)),
                elevation_m=payload.get("elevation"),
                source_url=source_url,
            )
    raise BaselineError(f"baseline response had no hour {hour_utc:02d}:00")


def fetch_open_meteo_2m(
    *,
    latitude: float,
    longitude: float,
    date: str,
    hour_utc: int,
    session: Optional[Any] = None,
    timeout: float = 30.0,
) -> BaselineReading:
    """Fetch the 2 m air temperature for one UTC hour from Open-Meteo."""
    if session is None:
        import requests

        session = requests.Session()
    url = build_url(
        latitude=latitude, longitude=longitude, date=date, hour_utc=hour_utc
    )
    response = session.get(url, timeout=timeout)
    if response.status_code >= 400:
        raise BaselineError(
            f"Open-Meteo answered HTTP {response.status_code}: "
            f"{(response.text or '')[:200]}"
        )
    return parse_reading(response.json(), hour_utc=hour_utc, source_url=url)


def compare(surface_c: float, baseline: BaselineReading) -> Comparison:
    """Difference between the surface value and the 2 m air value, in kelvin."""
    return Comparison(
        surface_c=float(surface_c),
        air_c=baseline.temperature_c,
        difference_k=float(surface_c) - baseline.temperature_c,
        baseline=baseline,
    )

