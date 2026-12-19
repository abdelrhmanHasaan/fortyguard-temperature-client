#!/usr/bin/env python3
"""Talk to the FortyGuard Temperature MCP over raw JSON-RPC and exercise it.

This is the client the MCP findings in ``docs/FEEDBACK.md`` came from. It is
deliberately not an MCP SDK client: it builds the JSON-RPC bodies itself, POSTs
them to the endpoint, and parses the ``text/event-stream`` frames by hand, so
every byte on the wire is visible and reportable.

Run it from the repository root::

    python -m scripts.mcp_selftest --dry-run --all
    python -m scripts.mcp_selftest --all
    python -m scripts.mcp_selftest --tool credit_balance

Endpoint ``https://tos-mcp.app.fortyguard.com/mcp``, server header
``FortyGuard v4.0.11``, FastMCP behind envoy, protocol ceiling ``2025-11-25``.
Observed on 2026-12-18 and encoded here as the behaviours a client has to
tolerate:

* No ``Mcp-Session-Id`` is ever returned, and ``tools/list`` answers without
  ``initialize``. This client sends the handshake, then continues without a
  session id instead of waiting for one.
* Every reply is ``text/event-stream``, including single messages, and the
  framing is not consistent: sometimes ``event: message`` then ``data:``,
  sometimes a bare ``data:``. Both are parsed.
* Tool errors are HTTP 200 with ``isError: true`` in the envelope and the real
  error inside a JSON *string* in ``content``, so it has to be parsed twice.
  A missing key is a 401 with an empty body; a malformed token is a 401 with a
  normal OAuth error body; an unknown tool is 200 with plain text.

``--dry-run`` prints every request and its price and sends nothing. ``--tool``
runs one tool on its own. ``--max-credits`` refuses a run that could spend more
than the given amount, counting each billable request at its list price so a
failure probe that unexpectedly succeeds cannot overspend.

Documented credit cost per tool, credits per request. Source: the plan table on
FortyGuard's Known Limitations page, https://docs-api.fortyguard.com/docs/limitations,
read 2026-12-18. The MCP bills exactly what the REST API bills for the same
work, and the read tools and ``credit_balance`` are free.

    tool                        API Premium    API Basic    API Startup
    credit_balance                      0            0              0   (undocumented)
    env_params                      2,900        2,110          2,110
    heatmap                         4,220        3,500          3,500
    heatmap_read                        0            0              0
    temperature_routing             3,500   not included   not included
    temperature_routing_read            0            0              0
    report                          8,600   not included   not included
    report_read                         0            0              0
    satellite                      14,400   not included   not included
    streetview                      8,600   not included   not included
    monitoring                  not published     -              -   (undocumented)
    ---------------------------------------------------------------
    a full run of these            10,620        5,610          5,610

A request is charged only when its activity reaches ``Completed``; a ``Failed``
activity is free, and so is every failure probe this script sends.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import requests

try:  # installed with `pip install -e .`
    from fortyguard_temperature_client.credits import Charge, cost_of
except ModuleNotFoundError:  # running from a checkout that is not installed
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from fortyguard_temperature_client.credits import Charge, cost_of

ENDPOINT = "https://tos-mcp.app.fortyguard.com/mcp"

#: The version this client asks for. The server echoes any version it knows and
#: caps out at 2025-11-25, so a different answer is reported, never fatal.
PROTOCOL_VERSION = "2025-06-18"

CLIENT_NAME = "fortyguard-mcp-selftest"
CLIENT_VERSION = "0.1.0"

COMPLETED = "Completed"
FAILED = "Failed"
ERROR = "Error"
SKIPPED = "Skipped"

#: The nine tools the MCP documentation lists (mcp-tools and mcp-quickstart,
#: read 2026-12-18). Anything else in ``tools/list`` is flagged.
DOCUMENTED_TOOLS: Tuple[str, ...] = (
    "env_params",
    "heatmap",
    "heatmap_read",
    "report",
    "report_read",
    "satellite",
    "streetview",
    "temperature_routing",
    "temperature_routing_read",
)

#: Tools the server serves that no documentation page mentions.
UNDOCUMENTED_TOOLS: Dict[str, str] = {
    "credit_balance": "remaining credits and plan_type; costs nothing",
    "monitoring": "14 operations, including create, update and delete",
}

#: Parameters ``heatmap`` accepts and the documentation never mentions.
UNDOCUMENTED_PARAMS: Dict[str, Tuple[str, ...]] = {
    "heatmap": ("idempotency_key", "notify_by_email"),
}

#: Published cost per request, keyed by MCP tool then plan, from the table in
#: the module docstring. ``LEDGER_ENDPOINT`` ties each billable tool back to the
#: REST endpoint whose price it shares, and ``check_cost_table`` keeps the two
#: tables from drifting.
MCP_CREDIT_COSTS: Dict[str, Dict[str, int]] = {
    "credit_balance": {"premium": 0, "basic": 0, "startup": 0},
    "env_params": {"premium": 2900, "basic": 2110, "startup": 2110},
    "heatmap": {"premium": 4220, "basic": 3500, "startup": 3500},
    "heatmap_read": {"premium": 0, "basic": 0, "startup": 0},
    "temperature_routing": {"premium": 3500},
    "temperature_routing_read": {"premium": 0, "basic": 0, "startup": 0},
    "report": {"premium": 8600},
    "report_read": {"premium": 0, "basic": 0, "startup": 0},
    "satellite": {"premium": 14400},
    "streetview": {"premium": 8600},
}

#: MCP tool -> the REST endpoint in ``credits.COSTS`` that carries its price.
#: A tool missing here is either free or unpriced, and never charged.
LEDGER_ENDPOINT: Dict[str, str] = {
    "env_params": "env_params",
    "heatmap": "heatmap",
    "temperature_routing": "routing",
    "report": "heat_intelligence",
    "satellite": "satellite",
    "streetview": "streetview",
}

#: The cheap tools this script calls, in the order it calls them. ``heatmap``
#: means submit then read, the pair the documentation describes.
CHEAP_TOOLS: Tuple[str, ...] = (
    "credit_balance",
    "env_params",
    "heatmap",
    "temperature_routing",
)

#: Everything ``--tool`` accepts. ``failures`` runs the four error probes.
SELECTABLE: Tuple[str, ...] = CHEAP_TOOLS + ("failures",)

# Phoenix, the point the MCP quickstart uses, at the reference temperature the
# same page passes: 33.4484, -112.074 and 35 C.
PHOENIX = {"latitude": 33.4484, "longitude": -112.074}
REFERENCE_TEMPERATURE_C = 35.0

SAMPLE_DATE = "2025-09-20"
SAMPLE_TIME = "15:00"

#: About 0.65 km2 of downtown Austin, the city the heatmap in the report was
#: taken over. Small enough to be cheap, inside the covered state.
AUSTIN_BOX: List[List[float]] = [
    [-97.7471, 30.2632],
    [-97.7391, 30.2632],
    [-97.7391, 30.2712],
    [-97.7471, 30.2712],
    [-97.7471, 30.2632],
]

#: A box in central London, for the out-of-coverage probe. Coverage is the
#: United States only, so this one is expected to come back ``no_coverage``.
LONDON_BOX: List[List[float]] = [
    [-0.1330, 51.5030],
    [-0.1230, 51.5030],
    [-0.1230, 51.5110],
    [-0.1330, 51.5110],
    [-0.1330, 51.5030],
]

ROUTE_ORIGIN = {"lat": 30.2672, "lon": -97.7431}
ROUTE_DESTINATION = {"lat": 30.2747, "lon": -97.7404}
SAMPLE_DEPARTURE = "2025-09-20T15:00:00Z"


# --------------------------------------------------------------------------
# The wire: SSE frames, JSON-RPC envelopes and the errors hidden inside them
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class SseEvent:
    """One ``text/event-stream`` frame. ``event`` is ``None`` on a bare data line."""

    data: str
    event: Optional[str] = None


def parse_sse(text: str) -> List[SseEvent]:
    """Parse an SSE body into frames, whichever way the server framed it.

    Handles ``event: message`` followed by ``data:`` and a bare ``data:`` line,
    because this server sends both for the same kind of reply. Lines that are
    not ``event:``, ``data:``, ``id:`` or ``retry:`` (comments included) are
    ignored, and multiple ``data:`` lines in one frame are joined with a
    newline, as the SSE specification says. A body with no ``data:`` line
    yields no frames.
    """
    frames: List[SseEvent] = []
    event_name: Optional[str] = None
    data_lines: List[str] = []

    def flush() -> None:
        nonlocal event_name, data_lines
        if data_lines:
            frames.append(SseEvent(data="\n".join(data_lines), event=event_name))
        event_name, data_lines = None, []

    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.rstrip("\n")
        if not line:
            flush()
            continue
        if line.startswith(":"):
            continue
        name, _, value = line.partition(":")
        if value.startswith(" "):
            value = value[1:]
        if name == "event":
            event_name = value
        elif name == "data":
            data_lines.append(value)
    flush()
    return frames


def parse_rpc_body(text: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """Return ``(jsonrpc_message, framing)`` for a reply body.

    ``framing`` is one of ``json`` (a plain JSON body), ``sse`` (one or more
    event-stream frames, the last data frame used), ``text`` (anything else,
    which this server uses for an unknown tool) or ``empty``. The message is
    ``None`` whenever the body carries no JSON-RPC object, which is not an
    error here: the caller decides what an empty body means.
    """
    body = text.strip()
    if not body:
        return None, "empty"
    if body.startswith("{"):
        try:
            parsed = json.loads(body)
        except ValueError:
            return None, "text"
        return (parsed, "json") if isinstance(parsed, dict) else (None, "text")

    frames = parse_sse(text)
    for frame in reversed(frames):
        payload = frame.data.strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            parsed = json.loads(payload)
        except ValueError:
            continue
        if isinstance(parsed, dict):
            return parsed, "sse"
    return (None, "sse") if frames else (None, "text")


def _json_object(value: Any, depth: int = 0) -> Any:
    """Decode a value that may be a JSON object wrapped in one or more strings."""
    current = value
    for _ in range(3):
        if not isinstance(current, str):
            return current
        try:
            current = json.loads(current)
        except ValueError:
            return current
    return current


def content_text(payload: Optional[Mapping[str, Any]]) -> str:
    """The concatenated ``text`` parts of a ``tools/call`` result."""
    if not isinstance(payload, Mapping):
        return ""
    result = payload.get("result")
    if not isinstance(result, Mapping):
        return ""
    content = result.get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts: List[str] = []
    for item in content:
        if isinstance(item, Mapping):
            text = item.get("text")
            if isinstance(text, str):
                parts.append(text)
        elif isinstance(item, str):
            parts.append(item)
    return "\n".join(parts)


@dataclass(frozen=True)
class ToolError:
    """A tool failure dug out of the envelope, however many layers deep."""

    code: str
    message: str
    field_name: str
    raw: str
    payload: Any = None

    @property
    def summary(self) -> str:
        bits = [bit for bit in (self.code, self.message) if bit]
        text = " / ".join(bits) if bits else "(no code or message)"
        if self.field_name:
            text += f"  field={self.field_name}"
        return text


def unwrap_tool_error(payload: Optional[Mapping[str, Any]]) -> Optional[ToolError]:
    """Return the error inside a ``tools/call`` result, or ``None``.

    The server reports a failure as HTTP 200 with ``isError: true`` and the
    real error inside ``content[0].text`` as a JSON *string*::

        {"error": {"code": "no_coverage", "message": "OUT_OF_COVERAGE",
                   "field": "polygon_aoi"}}

    so the string is parsed a second time. Both a string holding the whole
    error object and a string holding an object with an ``error`` key are
    accepted, and a string that will not parse is kept as the message rather
    than thrown away.
    """
    if not isinstance(payload, Mapping):
        return None
    result = payload.get("result")
    if not isinstance(result, Mapping):
        return None
    flagged = bool(result.get("isError"))
    text = content_text(payload)
    inner = _json_object(text) if text else None

    if isinstance(inner, Mapping):
        error = inner.get("error", inner)
        if isinstance(error, Mapping):
            code = str(error.get("code") or error.get("error") or "")
            message = str(
                error.get("message") or error.get("detail") or error.get("description") or ""
            )
            field_name = str(
                error.get("field") or error.get("field_name") or error.get("parameter") or ""
            )
            if not flagged and not (code or message or field_name):
                return None
            return ToolError(code, message, field_name, text, inner)
        if not flagged:
            return None
        return ToolError("", str(inner), "", text, inner)

    if flagged:
        return ToolError("", str(inner) if inner is not None else text, "", text, inner)
    return None


@dataclass(frozen=True)
class RpcReply:
    """One HTTP exchange with the MCP endpoint, parsed but not judged."""

    method: str
    request_id: Optional[int]
    http_status: int
    framing: str
    payload: Optional[Dict[str, Any]]
    raw: str
    headers: Mapping[str, str] = field(default_factory=dict)
    elapsed_s: float = 0.0
    note: str = ""

    @property
    def result(self) -> Dict[str, Any]:
        value = (self.payload or {}).get("result")
        return value if isinstance(value, dict) else {}

    @property
    def rpc_error(self) -> Optional[Dict[str, Any]]:
        value = (self.payload or {}).get("error")
        return value if isinstance(value, dict) else None

    @property
    def tool_error(self) -> Optional[ToolError]:
        return unwrap_tool_error(self.payload)

    @property
    def is_error(self) -> bool:
        return bool(self.rpc_error) or self.tool_error is not None or self.http_status >= 400

    @property
    def body_length(self) -> int:
        return len(self.raw.encode("utf-8"))


def oauth_error(reply: RpcReply) -> Optional[Dict[str, str]]:
    """The OAuth error body a 401 can carry, when it carries one at all."""
    if not isinstance(reply.payload, Mapping):
        return None
    code = reply.payload.get("error")
    if not isinstance(code, str) or not code:
        return None
    description = reply.payload.get("error_description") or ""
    return {"error": code, "error_description": str(description)}


# --------------------------------------------------------------------------
# The JSON-RPC bodies. Pure builders, so --dry-run and a live run cannot drift
# --------------------------------------------------------------------------


def initialize_request(request_id: int) -> Dict[str, Any]:
    """The handshake, exactly as the specification writes it."""
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "initialize",
        "params": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": CLIENT_NAME, "version": CLIENT_VERSION},
        },
    }


def initialized_notification() -> Dict[str, Any]:
    """The notification the specification says to send after ``initialize``."""
    return {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}


def tools_list_request(request_id: int) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "method": "tools/list", "params": {}}


def tool_call_request(
    name: str, arguments: Mapping[str, Any], request_id: int
) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": name, "arguments": dict(arguments)},
    }


def single_hour(start_date: str = SAMPLE_DATE, start_time: str = SAMPLE_TIME) -> Dict[str, Any]:
    """``date_time`` for one hour, the filter type the REST quickstart uses."""
    return {"start_date": start_date, "start_time": start_time, "filter_type": 1}


def full_day(start_date: str = SAMPLE_DATE) -> Dict[str, Any]:
    """``date_time`` for 24 hours: filter type 2 from 00:00 to 23:00."""
    return {
        "start_date": start_date,
        "start_time": "00:00",
        "end_time": "23:00",
        "filter_type": 2,
    }


def polygon_aoi(ring: Sequence[Sequence[float]]) -> Dict[str, Any]:
    """Wrap a ring as the FeatureCollection the REST quickstart sends.

    The MCP page calls ``polygon_aoi`` a "GeoJSON-style polygon" without
    spelling out the wrapper; the REST endpoint it wraps takes a
    FeatureCollection, so that is what this builds.
    """
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[list(point) for point in ring]],
                },
            }
        ],
    }


def env_params_args() -> Dict[str, Any]:
    """A Phoenix point over 24 hours at the quickstart's 35 C reference."""
    return {
        "latitude": PHOENIX["latitude"],
        "longitude": PHOENIX["longitude"],
        "temperature": REFERENCE_TEMPERATURE_C,
        "date_time": full_day(),
    }


def heatmap_args(wait_for_completion: bool = False) -> Dict[str, Any]:
    arguments: Dict[str, Any] = {
        "polygon_aoi": polygon_aoi(AUSTIN_BOX),
        "date_time": single_hour(),
        "granularity": 100,
    }
    if wait_for_completion:
        # Documented in the prose, absent from the declared input schema, which
        # says additionalProperties: false and does not enforce it.
        arguments["wait_for_completion"] = True
    return arguments


def routing_args(wait_for_completion: bool = False) -> Dict[str, Any]:
    arguments: Dict[str, Any] = {
        "origin": dict(ROUTE_ORIGIN),
        "destination": dict(ROUTE_DESTINATION),
        "departure_time": SAMPLE_DEPARTURE,
    }
    if wait_for_completion:
        arguments["wait_for_completion"] = True
    return arguments


#: Placeholder the dry run prints where a live run would carry an identifier the
#: previous reply has not produced yet.
PENDING_HEATMAP_ID = "<heatmap_id from the heatmap reply>"
PENDING_ROUTING_ID = "<activity_id from the temperature_routing reply>"


@dataclass(frozen=True)
class PlannedRequest:
    """One request the script intends to send, with what it should cost."""

    label: str
    method: str
    body: Dict[str, Any]
    price: Optional[int]
    note: str = ""
    with_auth: bool = True
    api_key_override: Optional[str] = None


def build_plan(
    selection: Sequence[str], plan: str, wait_for_completion: bool = False
) -> List[PlannedRequest]:
    """Every request a run would send, in order, priced.

    ``--dry-run`` prints this list; the guard prices it. Failure probes are
    priced at their tool's list price, so an unexpected success cannot slip
    past ``--max-credits``.
    """
    planned: List[PlannedRequest] = [
        PlannedRequest("initialize", "initialize", initialize_request(1), 0),
        PlannedRequest(
            "notifications/initialized",
            "notifications/initialized",
            initialized_notification(),
            0,
            note="notification, no id, no reply expected",
        ),
        PlannedRequest("tools/list", "tools/list", tools_list_request(2), 0),
    ]
    request_id = 3
    for tool in selection:
        if tool == "failures":
            for probe in FAILURE_PROBES:
                planned.append(
                    PlannedRequest(
                        f"probe: {probe.label}",
                        probe.method,
                        probe.body(request_id),
                        price_of(probe.tool, plan),
                        note=probe.expectation,
                        with_auth=probe.with_auth,
                        api_key_override=probe.api_key_override,
                    )
                )
                request_id += 1
            continue

        if tool == "credit_balance":
            planned.append(
                PlannedRequest(
                    "credit_balance",
                    "tools/call",
                    tool_call_request("credit_balance", {}, request_id),
                    price_of("credit_balance", plan),
                )
            )
            request_id += 1
        elif tool == "env_params":
            planned.append(
                PlannedRequest(
                    "env_params",
                    "tools/call",
                    tool_call_request("env_params", env_params_args(), request_id),
                    price_of("env_params", plan),
                )
            )
            request_id += 1
        elif tool == "heatmap":
            planned.append(
                PlannedRequest(
                    "heatmap",
                    "tools/call",
                    tool_call_request("heatmap", heatmap_args(wait_for_completion), request_id),
                    price_of("heatmap", plan),
                )
            )
            request_id += 1
            planned.append(
                PlannedRequest(
                    "heatmap_read",
                    "tools/call",
                    tool_call_request(
                        "heatmap_read", {"heatmap_id": PENDING_HEATMAP_ID}, request_id
                    ),
                    price_of("heatmap_read", plan),
                    note="id comes from the heatmap reply at run time",
                )
            )
            request_id += 1
        elif tool == "temperature_routing":
            planned.append(
                PlannedRequest(
                    "temperature_routing",
                    "tools/call",
                    tool_call_request(
                        "temperature_routing", routing_args(wait_for_completion), request_id
                    ),
                    price_of("temperature_routing", plan),
                )
            )
            request_id += 1
            planned.append(
                PlannedRequest(
                    "temperature_routing_read",
                    "tools/call",
                    tool_call_request(
                        "temperature_routing_read",
                        {"activity_id": PENDING_ROUTING_ID},
                        request_id,
                    ),
                    price_of("temperature_routing_read", plan),
                    note="id comes from the temperature_routing reply at run time",
                )
            )
            request_id += 1
    return planned


# --------------------------------------------------------------------------
# Credits, kept the way the REST self-test keeps them
# --------------------------------------------------------------------------


def price_of(tool: str, plan: str) -> Optional[int]:
    """Published cost of one call, or ``None`` when the plan has no such price."""
    table = MCP_CREDIT_COSTS.get(tool)
    if table is None:
        return None
    return table.get(plan)


def check_cost_table() -> None:
    """Fail loudly if the MCP table drifts from ``credits.COSTS``."""
    for tool, endpoint in LEDGER_ENDPOINT.items():
        table = MCP_CREDIT_COSTS.get(tool)
        if table is None:
            raise RuntimeError(f"{tool} is billable but has no row in MCP_CREDIT_COSTS")
        for plan_name, published in table.items():
            try:
                rest_price = cost_of(endpoint, plan_name)
            except ValueError:
                raise RuntimeError(
                    f"{tool} is priced for {plan_name} but the REST endpoint "
                    f"{endpoint} is not sold on that plan; fix both tables"
                ) from None
            if rest_price != published:
                raise RuntimeError(
                    f"{tool} costs {published:,} credits on {plan_name} here but "
                    f"{rest_price:,} through {endpoint} in credits.py; update both"
                )

    for tool in ("credit_balance", "heatmap_read", "report_read", "temperature_routing_read"):
        table = MCP_CREDIT_COSTS.get(tool, {})
        if any(value != 0 for value in table.values()):
            raise RuntimeError(f"{tool} reads existing work and must cost 0 credits")


@dataclass
class McpLedger:
    """Charges per call, plus a running total for the session.

    Same rule as the REST ledger: a call is charged at its published price only
    when it completes. A failed or errored call costs nothing.
    """

    plan: str = "premium"
    _charges: List[Charge] = field(default_factory=list)

    def record(self, tool: str, status: str, *, call_id: str = "") -> Charge:
        price = price_of(tool, self.plan) or 0
        charge = Charge(
            endpoint=tool,
            status=status,
            activity_id=call_id,
            list_price=price,
            charged=price if status == COMPLETED else 0,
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


# --------------------------------------------------------------------------
# The four failure shapes, as probes
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Probe:
    """One deliberately broken request, and what the server should do with it."""

    label: str
    tool: str
    method: str
    build: str
    expectation: str
    with_auth: bool = True
    api_key_override: Optional[str] = None

    def body(self, request_id: int) -> Dict[str, Any]:
        if self.build == "tools_list":
            return tools_list_request(request_id)
        if self.build == "heatmap_missing_polygon":
            return tool_call_request(
                "heatmap", {"date_time": single_hour(), "granularity": 100}, request_id
            )
        if self.build == "heatmap_outside_coverage":
            return tool_call_request(
                "heatmap",
                {
                    "polygon_aoi": polygon_aoi(LONDON_BOX),
                    "date_time": single_hour(),
                    "granularity": 100,
                },
                request_id,
            )
        raise ValueError(f"unknown probe builder {self.build!r}")


#: The four shapes the MCP section of docs/FEEDBACK.md records, in its order.
FAILURE_PROBES: Tuple[Probe, ...] = (
    Probe(
        label="no Authorization header",
        tool="",
        method="tools/list",
        build="tools_list",
        expectation="HTTP 401 with a completely empty body",
        with_auth=False,
    ),
    Probe(
        label="malformed token",
        tool="",
        method="tools/list",
        build="tools_list",
        expectation="HTTP 401 with an OAuth error body naming the failure",
        api_key_override="not-a-real-key-0000000000000000",
    ),
    Probe(
        label="missing required argument",
        tool="heatmap",
        method="tools/call",
        build="heatmap_missing_polygon",
        expectation="HTTP 200, isError true, error double-encoded, error.field set",
    ),
    Probe(
        label="request outside coverage",
        tool="heatmap",
        method="tools/call",
        build="heatmap_outside_coverage",
        expectation="HTTP 200, isError true, code no_coverage, message OUT_OF_COVERAGE",
    ),
)


# --------------------------------------------------------------------------
# The client
# --------------------------------------------------------------------------


class McpTransportError(RuntimeError):
    """The request never reached the server, or its reply never came back."""


_DEFAULT_KEY = object()


def _header(headers: Mapping[str, str], name: str) -> str:
    for key, value in (headers or {}).items():
        if str(key).lower() == name.lower():
            return str(value)
    return ""


class McpClient:
    """Raw JSON-RPC over HTTPS. No MCP library, no session waiting.

    ``initialize`` records the session id when the server sends one and carries
    on when it does not: this server sends none, and a client that waited for
    ``Mcp-Session-Id`` before its first ``tools/list`` would hang forever.
    """

    def __init__(
        self,
        api_key: str,
        *,
        endpoint: str = ENDPOINT,
        session: Any = None,
        request_timeout: float = 120.0,
        monotonic: Any = time.monotonic,
    ) -> None:
        self.api_key = api_key
        self.endpoint = endpoint
        self.session = session if session is not None else requests.Session()
        self.request_timeout = request_timeout
        self._monotonic = monotonic
        self.session_id: Optional[str] = None
        self.protocol_version: Optional[str] = None
        self.server_name: str = ""
        self.server_version: str = ""
        self._next_id = 1

    def next_id(self) -> int:
        current = self._next_id
        self._next_id += 1
        return current

    def headers(
        self, *, api_key: Any = _DEFAULT_KEY, with_auth: bool = True
    ) -> Dict[str, str]:
        """Request headers. The key is never printed or written anywhere."""
        headers = {
            "Content-Type": "application/json",
            # Both are advertised because this server answers either way.
            "Accept": "application/json, text/event-stream",
        }
        if with_auth:
            key = self.api_key if api_key is _DEFAULT_KEY else str(api_key)
            if key:
                headers["Authorization"] = f"Bearer {key}"
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        if self.protocol_version:
            headers["MCP-Protocol-Version"] = self.protocol_version
        return headers

    def post(
        self,
        body: Mapping[str, Any],
        *,
        method: str,
        request_id: Optional[int],
        api_key: Any = _DEFAULT_KEY,
        with_auth: bool = True,
    ) -> RpcReply:
        """Send one JSON-RPC body and return the parsed reply, whatever it is."""
        headers = self.headers(api_key=api_key, with_auth=with_auth)
        started = self._monotonic()
        try:
            response = self.session.post(
                self.endpoint,
                headers=headers,
                data=json.dumps(body),
                timeout=self.request_timeout,
            )
        except Exception as exc:  # requests raises a family of them
            raise McpTransportError(f"{type(exc).__name__}: {exc}") from exc
        elapsed = self._monotonic() - started

        raw = getattr(response, "text", "") or ""
        reply_headers = dict(getattr(response, "headers", {}) or {})
        payload, framing = parse_rpc_body(raw)
        return RpcReply(
            method=method,
            request_id=request_id,
            http_status=int(getattr(response, "status_code", 0) or 0),
            framing=framing,
            payload=payload,
            raw=raw,
            headers=reply_headers,
            elapsed_s=elapsed,
        )

    def initialize(self) -> RpcReply:
        request_id = self.next_id()
        reply = self.post(initialize_request(request_id), method="initialize", request_id=request_id)
        self.session_id = _header(reply.headers, "Mcp-Session-Id") or None
        version = reply.result.get("protocolVersion")
        self.protocol_version = str(version) if version else PROTOCOL_VERSION
        server = reply.result.get("serverInfo")
        if isinstance(server, Mapping):
            self.server_name = str(server.get("name") or "")
            self.server_version = str(server.get("version") or "")
        return reply

    def notify_initialized(self) -> RpcReply:
        body = initialized_notification()
        return self.post(body, method="notifications/initialized", request_id=None)

    def tools_list(self) -> RpcReply:
        request_id = self.next_id()
        return self.post(tools_list_request(request_id), method="tools/list", request_id=request_id)

    def call_tool(self, name: str, arguments: Mapping[str, Any]) -> RpcReply:
        request_id = self.next_id()
        return self.post(
            tool_call_request(name, arguments, request_id),
            method="tools/call",
            request_id=request_id,
        )

    def raw_post(self, body: Mapping[str, Any], *, method: str, request_id: int,
                 with_auth: bool = True, api_key: Any = _DEFAULT_KEY) -> RpcReply:
        """Send a body the probes built themselves."""
        return self.post(
            body,
            method=method,
            request_id=request_id,
            api_key=api_key,
            with_auth=with_auth,
        )


# --------------------------------------------------------------------------
# Reading what came back
# --------------------------------------------------------------------------


@dataclass
class CallOutcome:
    """One tool call, as the summary table needs it."""

    tool: str
    status: str
    elapsed_s: float = 0.0
    credits: int = 0
    detail: str = ""
    error: str = ""
    call_id: str = ""
    http_status: int = 0
    framing: str = ""
    state: str = ""
    body: str = ""


def _walk(value: Any, keys: Sequence[str], depth: int = 0) -> str:
    """First value found under any of ``keys`` in a nested structure."""
    if depth > 4:
        return ""
    if isinstance(value, Mapping):
        for key in keys:
            found = value.get(key)
            if isinstance(found, (str, int)) and not isinstance(found, bool) and str(found):
                return str(found)
        for item in value.values():
            found = _walk(item, keys, depth + 1)
            if found:
                return found
    elif isinstance(value, list):
        for item in value:
            found = _walk(item, keys, depth + 1)
            if found:
                return found
    return ""


def identifier_from(reply: RpcReply, keys: Sequence[str]) -> str:
    """The activity identifier inside a submit reply, whatever it is called."""
    return _walk(_json_object(content_text(reply.payload)), keys)


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _find_stat(value: Any, name: str, depth: int = 0) -> Optional[float]:
    if depth > 4:
        return None
    if isinstance(value, Mapping):
        for key, item in value.items():
            if str(key).lower() == name.lower():
                number = _number(item)
                if number is not None:
                    return number
        for item in value.values():
            number = _find_stat(item, name, depth + 1)
            if number is not None:
                return number
    elif isinstance(value, list):
        for item in value:
            number = _find_stat(item, name, depth + 1)
            if number is not None:
                return number
    return None


def _count_leaves(value: Any, depth: int = 0) -> int:
    """How many scalar readings a parameters block carries."""
    if depth > 4:
        return 0
    if isinstance(value, Mapping):
        return sum(_count_leaves(item, depth + 1) for item in value.values())
    if isinstance(value, list):
        return sum(_count_leaves(item, depth + 1) for item in value)
    return 1 if value is not None else 0


def describe_result(tool: str, reply: RpcReply) -> str:
    """One short line about a successful reply. Never raises."""
    try:
        body = _json_object(content_text(reply.payload))
        if tool == "credit_balance":
            credits = _walk(body, ("credits", "credit_balance", "remaining_credits", "balance"))
            plan = _walk(body, ("plan_type", "plan"))
            parts = []
            if credits:
                try:
                    parts.append(f"{int(float(credits)):,} credits")
                except ValueError:
                    parts.append(f"{credits} credits")
            if plan:
                parts.append(f"plan_type {plan}")
            return ", ".join(parts)
        if tool == "env_params":
            parameters = body.get("parameters") if isinstance(body, Mapping) else None
            if isinstance(parameters, Mapping) and parameters:
                lengths = {len(value) for value in parameters.values() if isinstance(value, list)}
                count = len(parameters)
                label = "parameter" if count == 1 else "parameters"
                if len(lengths) == 1:
                    return f"{count} {label}, {lengths.pop()} hourly values"
                return f"{count} {label}"
            readings = _count_leaves(body)
            return f"{readings} readings across the requested hours" if readings else ""
        if tool in ("heatmap", "heatmap_read"):
            minimum = _find_stat(body, "Minimum")
            maximum = _find_stat(body, "Maximum")
            mean = _find_stat(body, "Mean")
            parts = []
            if mean is not None:
                parts.append(f"mean {mean:.2f} C")
            if minimum is not None and maximum is not None:
                parts.append(f"range {minimum:.2f} to {maximum:.2f} C")
            if minimum is not None and maximum is not None and minimum == maximum:
                parts.append("flat: minimum equals maximum")
            status = _walk(body, ("status", "state"))
            if status:
                parts.append(f"status {status}")
            return ", ".join(parts)
        if tool in ("temperature_routing", "temperature_routing_read"):
            routes = body.get("routes") if isinstance(body, Mapping) else None
            if isinstance(routes, list):
                names = [
                    str(route.get("name") or route.get("type") or "")
                    for route in routes
                    if isinstance(route, Mapping)
                ]
                names = [name for name in names if name]
                label = "route" if len(routes) == 1 else "routes"
                return f"{len(routes)} {label}" + (f": {', '.join(names)}" if names else "")
            status = _walk(body, ("status", "state"))
            return f"status {status}" if status else ""
    except Exception:  # a shape we did not anticipate is not a crash
        return ""
    return ""


def _truncate(text: str, limit: int) -> str:
    flat = text.strip()
    if len(flat) <= limit:
        return flat
    return f"{flat[:limit]}... ({len(flat) - limit:,} more characters, --verbose to print it all)"


# --------------------------------------------------------------------------
# Printing
# --------------------------------------------------------------------------


def key_state() -> str:
    return "set" if mcp_key() else "NOT SET"


def redacted(headers: Mapping[str, str]) -> Dict[str, str]:
    """Headers safe to print: the key itself never leaves the process."""
    safe = dict(headers)
    for name in list(safe):
        if name.lower() == "authorization":
            safe[name] = "Bearer <key set>"
    return safe


def print_cost_table(plan: str) -> None:
    print(f"Published credit cost per call ({plan})")
    for tool in (
        "credit_balance",
        "env_params",
        "heatmap",
        "heatmap_read",
        "temperature_routing",
        "temperature_routing_read",
        "report",
        "report_read",
        "satellite",
        "streetview",
    ):
        price = price_of(tool, plan)
        if price is None:
            shown = f"not included in the {plan} plan"
        else:
            shown = f"{price:,}"
        marker = "  (not in the docs)" if tool in UNDOCUMENTED_TOOLS else ""
        print(f"  {tool:<26}{shown:>8}{marker}")
    print("  monitoring                not published  (not in the docs)")
    print()


def print_dry_request(index: int, total: int, planned: PlannedRequest, client: McpClient) -> None:
    headers = client.headers(api_key="placeholder", with_auth=planned.with_auth)
    if planned.api_key_override:
        headers["Authorization"] = "Bearer <malformed token>"
    elif planned.with_auth:
        headers["Authorization"] = f"Bearer <key {key_state().lower()}>"
    print(f"[{index}/{total}] {planned.label}")
    print(f"  POST {client.endpoint}")
    print(f"  method        {planned.method}")
    for name, value in redacted(headers).items():
        if name.lower() == "authorization":
            print(f"  header        {name}: {headers[name]}")
        else:
            print(f"  header        {name}: {value}")
    price = planned.price
    if price is None:
        print("  price         not published for this plan")
    else:
        print(f"  price         {price:,} credits")
    if planned.note:
        print(f"  note          {planned.note}")
    for line in json.dumps(planned.body, indent=2, sort_keys=True).splitlines():
        print(f"  {line}")
    print()


def print_handshake(
    initialize: RpcReply, notify: RpcReply, client: McpClient, asked: str
) -> None:
    print("Handshake")
    print(f"  endpoint             {client.endpoint}")
    print(
        f"  initialize           HTTP {initialize.http_status}, "
        f"{initialize.body_length} bytes, framing {initialize.framing}, "
        f"{initialize.elapsed_s:.2f} s"
    )
    print(f"  protocol asked       {asked}")
    returned = client.protocol_version or "(none)"
    print(f"  protocol returned    {returned}")
    if returned != asked:
        print("  negotiation          the server answered a different version; carried on with it")
    if client.server_name:
        print(f"  server               {client.server_name} {client.server_version}".rstrip())
    session = _header(initialize.headers, "Mcp-Session-Id")
    if session:
        print(f"  session header       present ({len(session)} characters), sent on every later request")
    else:
        print(
            "  session header       absent. This server is stateless, so the client "
            "continues without one"
        )
        print("                       instead of waiting for it the way the specification says to.")
    if notify.http_status >= 400:
        print(
            f"  notifications/initialized  HTTP {notify.http_status}: refused; "
            "continuing, because this server answers tools/list without it"
        )
    elif notify.http_status:
        print(
            f"  notifications/initialized  HTTP {notify.http_status}, "
            f"{notify.body_length} bytes (no reply expected)"
        )
    else:
        print(f"  notifications/initialized  not sent: {notify.note}")
    print()


def print_inventory(reply: RpcReply) -> int:
    """Print the real tool inventory and flag anything undocumented."""
    print("Tool inventory")
    if reply.http_status >= 400 or reply.rpc_error:
        print(f"  tools/list failed: HTTP {reply.http_status} {reply.rpc_error or ''}".rstrip())
        print()
        return 0

    listed = reply.result.get("tools")
    if not isinstance(listed, list):
        print("  tools/list returned no tool array")
        print()
        return 0
    tools = [tool for tool in listed if isinstance(tool, Mapping)]

    documented = [tool for tool in tools if tool.get("name") in DOCUMENTED_TOOLS]
    extra = [tool for tool in tools if tool.get("name") not in DOCUMENTED_TOOLS]
    print(
        f"  {len(tools)} tools on the server, {len(documented)} in the documentation, "
        f"{len(extra)} not in it"
    )
    for tool in tools:
        name = str(tool.get("name") or "")
        annotations = tool.get("annotations")
        flags: List[str] = []
        if name not in DOCUMENTED_TOOLS:
            flags.append("NOT IN THE DOCS")
        if isinstance(annotations, Mapping) and annotations.get("destructiveHint"):
            flags.append("destructiveHint")
        suffix = f"  [{', '.join(flags)}]" if flags else ""
        description = str(tool.get("description") or "").strip().splitlines()
        first_line = description[0] if description else ""
        print(f"    {name:<26}{first_line[:90]}{suffix}")
    missing = [name for name in DOCUMENTED_TOOLS if name not in {t.get("name") for t in tools}]
    if missing:
        print(f"  documented but missing from the server: {', '.join(missing)}")

    undocumented_params: List[str] = []
    for tool in tools:
        name = str(tool.get("name") or "")
        wanted = UNDOCUMENTED_PARAMS.get(name)
        if not wanted:
            continue
        schema = tool.get("inputSchema")
        properties = schema.get("properties") if isinstance(schema, Mapping) else None
        if not isinstance(properties, Mapping):
            continue
        present = [param for param in wanted if param in properties]
        if present:
            undocumented_params.append(f"    {name} accepts {', '.join(present)}")
    if undocumented_params:
        print("  parameters the documentation never mentions:")
        for line in undocumented_params:
            print(line)
    print()
    return len(tools)


def print_reply_body(text: str, verbose: bool) -> None:
    if not text:
        print("  body          (empty)")
        return
    inner = _json_object(text)
    if isinstance(inner, (dict, list)):
        text = json.dumps(inner, indent=2, sort_keys=True)
    for line in _truncate(text, 4000 if verbose else 600).splitlines():
        print(f"  body          {line}")


def print_outcome(outcome: CallOutcome, verbose: bool, label: str = "") -> None:
    if label:
        print(f"  {label}")
    print(
        f"  reply         HTTP {outcome.http_status}, framing {outcome.framing}, "
        f"{outcome.elapsed_s:.2f} s"
    )
    if outcome.status == COMPLETED:
        if outcome.state and outcome.state not in DONE_STATES:
            print(f"  status        Accepted, activity {outcome.state}")
        else:
            print("  status        Completed")
        if outcome.detail:
            print(f"  result        {outcome.detail}")
    elif outcome.status == FAILED:
        print("  status        Failed")
        print(f"  error         {outcome.error}")
    else:
        print(f"  status        {outcome.status}")
        print(f"  error         {outcome.error}")
    print(f"  credits       {outcome.credits:,} charged")
    print_reply_body(outcome.body, verbose)
    print()


def print_probe(index: int, total: int, probe: Probe, reply: RpcReply) -> None:
    print(f"[{index}/{total}] {probe.label}")
    if not probe.with_auth:
        auth = "no Authorization header"
    elif probe.api_key_override:
        auth = "Authorization: Bearer <malformed token>"
    else:
        auth = "Authorization: Bearer <key>"
    print(f"  request       {probe.method}  ({auth})")
    print(f"  expected      {probe.expectation}")
    print(
        f"  got           HTTP {reply.http_status}, {reply.body_length} bytes, "
        f"framing {reply.framing}"
    )
    error = reply.tool_error
    oauth = oauth_error(reply)
    if error is not None:
        print("  isError       true")
        print(f"  unwrapped     {error.summary}")
        if error.payload is not None:
            print(f"  inner payload {_truncate(json.dumps(error.payload, sort_keys=True), 300)}")
    elif oauth is not None:
        print(f"  oauth error   {oauth['error']}")
        if oauth["error_description"]:
            print(f"  description   {oauth['error_description']}")
    elif reply.rpc_error is not None:
        print(f"  rpc error     {json.dumps(reply.rpc_error, sort_keys=True)}")
    elif reply.framing == "empty":
        print("  body          empty: there is nothing here to show a user")
    elif reply.framing == "text":
        print(f"  body          plain text, not JSON: {_truncate(reply.raw, 200)}")

    print(f"  verdict       {_verdict(probe, reply)}")
    print("  credits       0 charged (nothing reached Completed)")
    print()


def _verdict(probe: Probe, reply: RpcReply) -> str:
    """Compare what came back with what the report recorded."""
    if probe.build == "tools_list":
        oauth = oauth_error(reply)
        if probe.api_key_override:
            if reply.http_status == 401 and oauth:
                return f"as documented: 401 with an OAuth body ({oauth['error']})"
            if reply.http_status == 401:
                return "401, but with no OAuth body to read"
            return f"not reproduced: HTTP {reply.http_status}, {reply.body_length} bytes"
        if reply.http_status == 401 and reply.body_length == 0:
            return "as documented: 401 with an empty body"
        if reply.http_status == 401:
            return "401, but with a body: the empty-body finding has changed"
        return f"not reproduced: HTTP {reply.http_status}, {reply.body_length} bytes"

    error = reply.tool_error
    if reply.http_status != 200 or error is None:
        return f"not reproduced: HTTP {reply.http_status}, no isError envelope"
    if probe.build == "heatmap_missing_polygon":
        if error.field_name:
            return f"as documented: HTTP 200, isError, double-encoded, error.field={error.field_name}"
        return "HTTP 200 with isError, but the payload names no field"
    if error.code == "no_coverage" or "OUT_OF_COVERAGE" in error.message:
        return "as documented: HTTP 200, isError, code no_coverage, OUT_OF_COVERAGE"
    return f"HTTP 200 with isError, but code {error.code or '(none)'} instead of no_coverage"


def print_summary(outcomes: Sequence[CallOutcome], plan: str, probes: int) -> None:
    print("Summary")
    print(f"  plan              {plan}")
    if outcomes:
        completed = sum(1 for item in outcomes if item.status == COMPLETED)
        failed = sum(1 for item in outcomes if item.status == FAILED)
        errors = sum(1 for item in outcomes if item.status == ERROR)
        print(f"  tool calls        {len(outcomes)}")
        print(f"  completed         {completed}")
        if failed:
            print(f"  failed            {failed}")
        if errors:
            print(f"  errors            {errors}")
    if probes:
        print(f"  failure probes    {probes} (0 credits, every one of them)")
    print(f"  credits charged   {sum(item.credits for item in outcomes):,}")
    print()
    if not outcomes:
        return
    print(f"  {'tool':<26}{'status':<12}{'elapsed':>9}{'credits':>10}")
    for item in outcomes:
        print(
            f"  {item.tool:<26}{item.status:<12}"
            f"{item.elapsed_s:>8.2f}s{item.credits:>10,}"
        )
    print()


# --------------------------------------------------------------------------
# Running the calls
# --------------------------------------------------------------------------

DONE_STATES = ("completed", "complete", "success", "succeeded")
FAILED_STATES = ("failed", "failure", "error")


def mcp_key() -> str:
    """The key, from ``FORTYGUARD_MCP_KEY`` first, then ``FORTYGUARD_API_KEY``."""
    for name in ("FORTYGUARD_MCP_KEY", "FORTYGUARD_API_KEY"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def read_status(reply: RpcReply) -> str:
    """The status string a submit or read reply carries, lowercased."""
    body = _json_object(content_text(reply.payload))
    return _walk(body, ("status", "state", "activity_status")).strip().lower()


def call_once(client: McpClient, ledger: McpLedger, tool: str, arguments: Mapping[str, Any]) -> CallOutcome:
    """Send one ``tools/call``, judge it, and charge it."""
    try:
        reply = client.call_tool(tool, arguments)
    except McpTransportError as exc:
        return CallOutcome(tool, ERROR, error=str(exc), credits=0)

    outcome = CallOutcome(
        tool=tool,
        status=COMPLETED,
        elapsed_s=reply.elapsed_s,
        http_status=reply.http_status,
        framing=reply.framing,
    )
    error = reply.tool_error
    if reply.http_status >= 400 or reply.http_status == 0:
        outcome.status = ERROR
        oauth = oauth_error(reply)
        if oauth:
            outcome.error = f"HTTP {reply.http_status} {oauth['error']}: {oauth['error_description']}"
        elif reply.body_length == 0:
            outcome.error = f"HTTP {reply.http_status} with an empty body"
        else:
            outcome.error = f"HTTP {reply.http_status}: {_truncate(reply.raw, 200)}"
    elif reply.rpc_error is not None:
        outcome.status = ERROR
        outcome.error = f"JSON-RPC error {json.dumps(reply.rpc_error, sort_keys=True)}"
    elif error is not None:
        outcome.status = FAILED
        outcome.error = error.summary
    elif reply.payload is None:
        outcome.status = ERROR
        outcome.error = f"no JSON-RPC message in a {reply.framing} body"

    outcome.state = read_status(reply)
    outcome.body = content_text(reply.payload) or reply.raw
    if outcome.status == COMPLETED:
        outcome.detail = describe_result(tool, reply)
        outcome.call_id = identifier_from(
            reply,
            ("heatmap_id", "activity_id", "analytics_id", "routing_id", "id"),
        )
    charge = ledger.record(tool, outcome.status, call_id=outcome.call_id)
    outcome.credits = charge.charged
    return outcome


def run_submit_then_read(
    client: McpClient,
    ledger: McpLedger,
    submit_tool: str,
    read_tool: str,
    read_argument: str,
    arguments: Mapping[str, Any],
    *,
    poll_interval: float,
    poll_timeout: float,
    verbose: bool,
) -> List[CallOutcome]:
    """Submit an async tool, then poll its read tool until it stops moving.

    The server sends no progress and no ``retry-after``, so the only signal is
    the read tool's own status. Every read is free, which is what makes blind
    polling affordable rather than cheap.
    """
    outcomes: List[CallOutcome] = []
    submit = call_once(client, ledger, submit_tool, arguments)
    outcomes.append(submit)
    if submit.status != COMPLETED:
        print_outcome(submit, verbose, label=submit_tool)
        return outcomes
    if not submit.call_id:
        submit.status = ERROR
        submit.error = "the reply carried no activity identifier, so it cannot be read"
        print_outcome(submit, verbose, label=submit_tool)
        return outcomes

    print(f"  identifier    {submit.call_id}")
    print()
    print_outcome(submit, verbose, label=submit_tool)

    started = time.monotonic()
    attempt = 0
    while True:
        attempt += 1
        read = call_once(client, ledger, read_tool, {read_argument: submit.call_id})
        if read.status != COMPLETED:
            break
        state = read.state
        elapsed = time.monotonic() - started
        if state in FAILED_STATES:
            read.status = FAILED
            read.error = f"{read_tool} reports {state}"
            break
        if state in DONE_STATES or not state:
            break
        if elapsed >= poll_timeout:
            read.status = ERROR
            read.error = (
                f"still {state or 'processing'} after {elapsed:.0f} s of polling; the server "
                "sends no progress and no retry-after, so this is a deadline, not a failure"
            )
            break
        print(f"  ... {read_tool} attempt {attempt}: {state or 'processing'} at {elapsed:.0f} s")
        time.sleep(poll_interval)

    outcomes.append(read)
    print_outcome(read, verbose, label=read_tool)
    return outcomes


def run_selection(
    client: McpClient,
    ledger: McpLedger,
    selection: Sequence[str],
    args: argparse.Namespace,
) -> Tuple[List[CallOutcome], List[Tuple[Probe, RpcReply]]]:
    """Run the selected tools, honouring ``--max-credits`` before every send."""
    outcomes: List[CallOutcome] = []
    probes: List[Tuple[Probe, RpcReply]] = []
    spent = 0
    total = len(selection)

    for index, tool in enumerate(selection, start=1):
        if tool == "failures":
            for position, probe in enumerate(FAILURE_PROBES, start=1):
                request_id = client.next_id()
                try:
                    reply = client.raw_post(
                        probe.body(request_id),
                        method=probe.method,
                        request_id=request_id,
                        with_auth=probe.with_auth,
                        api_key=probe.api_key_override,
                    )
                except McpTransportError as exc:
                    print(f"[probe {position}/{len(FAILURE_PROBES)}] {probe.label}")
                    print(f"  transport error  {exc}")
                    print()
                    continue
                probes.append((probe, reply))
                print_probe(position, len(FAILURE_PROBES), probe, reply)
            continue

        price = price_of(tool, args.plan) or 0
        stop = _budget_stop(spent, tool, args.plan, args.max_credits)
        if stop:
            print(stop, file=sys.stderr)
            break

        if tool == "heatmap":
            print(f"[{index}/{total}] heatmap -> heatmap_read")
            print(f"  price         {price:,} credits for the heatmap, 0 for the read")
            print()
            batch = run_submit_then_read(
                client,
                ledger,
                "heatmap",
                "heatmap_read",
                "heatmap_id",
                heatmap_args(args.wait_for_completion),
                poll_interval=args.poll_interval,
                poll_timeout=args.poll_timeout,
                verbose=args.verbose,
            )
        elif tool == "temperature_routing":
            print(f"[{index}/{total}] temperature_routing -> temperature_routing_read")
            print(f"  price         {price:,} credits for the route, 0 for the read")
            print()
            batch = run_submit_then_read(
                client,
                ledger,
                "temperature_routing",
                "temperature_routing_read",
                "activity_id",
                routing_args(args.wait_for_completion),
                poll_interval=args.poll_interval,
                poll_timeout=args.poll_timeout,
                verbose=args.verbose,
            )
        elif tool == "credit_balance":
            print(f"[{index}/{total}] credit_balance")
            print(f"  price         {price:,} credits")
            print()
            batch = [call_once(client, ledger, "credit_balance", {})]
        elif tool == "env_params":
            print(f"[{index}/{total}] env_params")
            print(f"  price         {price:,} credits")
            print()
            batch = [call_once(client, ledger, "env_params", env_params_args())]
        else:
            continue

        pair = tool in ("heatmap", "temperature_routing")
        for outcome in batch:
            outcomes.append(outcome)
            spent += outcome.credits
            if not pair:
                print_outcome(outcome, args.verbose)
    return outcomes, probes


def _budget_stop(spent: int, tool: str, plan: str, max_credits: Optional[int]) -> Optional[str]:
    if max_credits is None:
        return None
    price = price_of(tool, plan) or 0
    if spent + price > max_credits:
        return (
            f"stopping before {tool}: {spent + price:,} credits would exceed "
            f"--max-credits {max_credits:,}. Nothing more was sent."
        )
    return None


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.mcp_selftest",
        description=(
            "Speak raw JSON-RPC to the FortyGuard Temperature MCP, run its cheap "
            "tools, and print what came back, the elapsed time and the credits "
            "charged. The four failure shapes are probed in the same run."
        ),
    )
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true", help="run every cheap tool and the failure probes")
    selection.add_argument(
        "--tool",
        action="append",
        choices=SELECTABLE,
        metavar="NAME",
        help="run one tool (repeat the flag for several): " + ", ".join(SELECTABLE),
    )
    parser.add_argument("--dry-run", action="store_true", help="print every request and price, send nothing")
    parser.add_argument(
        "--max-credits",
        type=int,
        metavar="N",
        help=(
            "abort before sending anything that would take the run past N credits. "
            "Each billable request is counted at its list price, including the "
            "failure probes, so an unexpected success cannot overspend"
        ),
    )
    parser.add_argument(
        "--plan",
        default="premium",
        choices=("premium", "basic", "startup"),
        help=(
            "plan the key belongs to (default premium). The default is an assumption: "
            "credit_balance reports plan_type premium against a Basic allowance, so "
            "check it with --tool credit_balance before a run"
        ),
    )
    parser.add_argument("--endpoint", default=ENDPOINT, help="MCP endpoint URL")
    parser.add_argument(
        "--poll-interval", type=float, default=10.0, help="seconds between read calls (default 10)"
    )
    parser.add_argument(
        "--poll-timeout",
        type=float,
        default=300.0,
        help="give up polling an async tool after this many seconds (default 300)",
    )
    parser.add_argument(
        "--request-timeout", type=float, default=120.0, help="HTTP timeout in seconds (default 120)"
    )
    parser.add_argument(
        "--wait-for-completion",
        action="store_true",
        help=(
            "send wait_for_completion on heatmap and temperature_routing. The prose "
            "documents it; the declared input schema says additionalProperties: false "
            "and does not enforce it"
        ),
    )
    parser.add_argument("--verbose", action="store_true", help="print whole reply bodies, not the first 600 characters")
    return parser.parse_args(argv)


def selected_tools(args: argparse.Namespace) -> List[str]:
    if args.all:
        return list(CHEAP_TOOLS) + ["failures"]
    chosen = set(args.tool or [])
    return [tool for tool in SELECTABLE if tool in chosen]


class _DryRunSession:
    """Stands in for the HTTP session so a dry run cannot send anything."""

    def post(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover - never reached
        raise AssertionError("--dry-run tried to send a request")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    check_cost_table()

    selection = selected_tools(args)
    if not selection:
        print("Nothing selected.", file=sys.stderr)
        return 2

    planned = build_plan(selection, args.plan, args.wait_for_completion)
    worst_case = sum(item.price or 0 for item in planned)
    expected = sum(
        item.price or 0
        for item in planned
        if not item.label.startswith("probe:")
    )

    print(f"FortyGuard MCP self-test   plan {args.plan}   {len(selection)} selection(s)")
    print(f"endpoint                   {args.endpoint}")
    print(f"key                        {key_state()} (FORTYGUARD_MCP_KEY, then FORTYGUARD_API_KEY)")
    print(f"projected cost             {expected:,} credits for the cheap tools")
    print(f"worst case                 {worst_case:,} credits if every probe also completed")
    print()

    if args.dry_run:
        print_cost_table(args.plan)
        client = McpClient("", endpoint=args.endpoint, session=_DryRunSession())
        total = len(planned)
        for index, item in enumerate(planned, start=1):
            print_dry_request(index, total, item, client)
        print(
            f"Dry run: nothing was sent. {total} request(s) built; "
            f"{expected:,} credits expected, {worst_case:,} at worst."
        )
        return 0

    if args.max_credits is not None and worst_case > args.max_credits:
        print(
            f"this run could spend {worst_case:,} credits, more than the "
            f"--max-credits limit of {args.max_credits:,}. Nothing was sent.\n"
            "Lower it with --tool, or raise the limit if the worst case is acceptable.",
            file=sys.stderr,
        )
        return 2

    api_key = mcp_key()
    if not api_key:
        print(
            "No MCP key found. Set one of these, then run this again:\n"
            '    export FORTYGUARD_MCP_KEY="your-key-here"\n'
            '    export FORTYGUARD_API_KEY="your-key-here"   # the same key, the name the REST self-test uses\n'
            "The key is read from the environment only and never written to disk.\n"
            "Use --dry-run to see every request and its price without a key.",
            file=sys.stderr,
        )
        return 2

    print_cost_table(args.plan)

    client = McpClient(
        api_key,
        endpoint=args.endpoint,
        request_timeout=args.request_timeout,
    )
    ledger = McpLedger(args.plan)

    try:
        initialize = client.initialize()
    except McpTransportError as exc:
        print(f"Could not reach {args.endpoint}: {exc}", file=sys.stderr)
        return 1
    if initialize.payload is None and initialize.http_status < 400:
        print(
            f"initialize returned HTTP {initialize.http_status} with no JSON-RPC message "
            f"(framing {initialize.framing}). Cannot continue without a handshake.",
            file=sys.stderr,
        )
        return 1
    if initialize.http_status >= 400 or initialize.rpc_error:
        oauth = oauth_error(initialize)
        detail = ""
        if oauth:
            detail = f" {oauth['error']}: {oauth['error_description']}"
        elif initialize.body_length == 0:
            detail = " with an empty body"
        print(
            f"initialize failed: HTTP {initialize.http_status}{detail}. "
            "Check the key.",
            file=sys.stderr,
        )
        return 1

    try:
        notify = client.notify_initialized()
    except McpTransportError as exc:
        notify = RpcReply("notifications/initialized", None, 0, "error", None, "", note=str(exc))

    print_handshake(initialize, notify, client, PROTOCOL_VERSION)

    try:
        listing = client.tools_list()
    except McpTransportError as exc:
        print(f"tools/list failed to send: {exc}", file=sys.stderr)
        return 1
    print_inventory(listing)
    if listing.http_status >= 400:
        return 1

    outcomes, probes = run_selection(client, ledger, selection, args)

    print_summary(outcomes, args.plan, len(probes))
    if not outcomes:
        return 0 if probes else 1
    return 0 if all(item.status in (COMPLETED, SKIPPED) for item in outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
