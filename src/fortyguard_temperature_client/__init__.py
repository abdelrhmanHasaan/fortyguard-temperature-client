"""A small client for FortyGuard's Temperature API.

Submits an asynchronous activity, polls it, retries the documented
404-after-submit race, caches results by request body, and tracks credits.
"""
from .baseline import BaselineReading, Comparison, compare, fetch_open_meteo_2m
from .cache import ResultCache
from .client import (
    ActivityFailed,
    ActivityUnavailable,
    ApiError,
    FortyGuardClient,
    FortyGuardError,
    JobResult,
    PollTimeout,
    mean_temperature_c,
    temperature_range_c,
)
from .credits import COSTS, CreditLedger, cost_of

__all__ = [
    "ActivityFailed",
    "ActivityUnavailable",
    "ApiError",
    "BaselineReading",
    "COSTS",
    "Comparison",
    "CreditLedger",
    "FortyGuardClient",
    "FortyGuardError",
    "JobResult",
    "PollTimeout",
    "ResultCache",
    "compare",
    "cost_of",
    "fetch_open_meteo_2m",
    "mean_temperature_c",
    "temperature_range_c",
]

__version__ = "0.1.0"
