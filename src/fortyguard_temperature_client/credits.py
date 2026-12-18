"""Published credit costs and a per-session ledger.

The numbers come from the plan table on FortyGuard's Known Limitations page
(https://docs-api.fortyguard.com/docs/limitations, read 2026-12-18). Each
endpoint page repeats its own cost line. Heatmap and env_params cost less on
Basic and Startup than on Premium, so the cost is plan-dependent.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

PLANS: Tuple[str, ...] = ("premium", "basic", "startup")

#: credits per request, keyed by endpoint then plan. A plan missing from an
#: endpoint's table means the endpoint is not included in that plan.
COSTS: Dict[str, Dict[str, int]] = {
    "heatmap": {"premium": 4220, "basic": 3500, "startup": 3500},
    "env_params": {"premium": 2900, "basic": 2110, "startup": 2110},
    "satellite": {"premium": 14400},
    "streetview": {"premium": 8600},
    "heat_intelligence": {"premium": 8600},
    "routing": {"premium": 3500},
}

ENDPOINTS: Tuple[str, ...] = tuple(COSTS)


def cost_of(endpoint: str, plan: str = "premium") -> int:
    """Return the published credit cost of one request."""
    plan = plan.lower()
    if plan not in PLANS:
        raise ValueError(f"unknown plan {plan!r}; expected one of {PLANS}")
    if endpoint not in COSTS:
        raise ValueError(f"unknown endpoint {endpoint!r}; expected one of {ENDPOINTS}")
    table = COSTS[endpoint]
    if plan not in table:
        raise ValueError(f"{endpoint} is not included in the {plan} plan")
    return table[plan]


@dataclass(frozen=True)
class Charge:
    """One job in the session ledger."""

    endpoint: str
    status: str
    activity_id: str
    list_price: int
    charged: int

    @property
    def avoided(self) -> int:
        """Credits not spent, because the job failed or came from cache."""
        return self.list_price - self.charged


class CreditLedger:
    """Charges per job, plus a running total for the session.

    FortyGuard bills a request only when the activity reaches ``Completed``;
    a ``Failed`` activity is free, and a cache hit never reaches the API.
    """

    def __init__(self, plan: str = "premium") -> None:
        self.plan = plan
        self._charges: List[Charge] = []

    def record(
        self,
        endpoint: str,
        status: str,
        *,
        activity_id: str = "",
        from_cache: bool = False,
    ) -> Charge:
        if from_cache:
            charge = Charge(endpoint, "Cached", activity_id, 0, 0)
        else:
            price = cost_of(endpoint, self.plan)
            charge = Charge(
                endpoint=endpoint,
                status=status,
                activity_id=activity_id,
                list_price=price,
                charged=price if status == "Completed" else 0,
            )
        self._charges.append(charge)
        return charge

    @property
    def charges(self) -> List[Charge]:
        return list(self._charges)

    @property
    def jobs(self) -> int:
        return len(self._charges)

    @property
    def total_charged(self) -> int:
        return sum(charge.charged for charge in self._charges)

    @property
    def total_avoided(self) -> int:
        return sum(charge.avoided for charge in self._charges)
