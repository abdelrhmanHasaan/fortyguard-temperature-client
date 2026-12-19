"""The MCP self-test: SSE framing, no session, double-encoded errors, dry run.

No key and no network. The HTTP session is replaced with a scripted fake that
returns the bodies this server is recorded as sending.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401  (puts src/ on the path)

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts import mcp_selftest as mcp  # noqa: E402


class FakeResponse:
    """The slice of ``requests.Response`` this client uses."""

    def __init__(self, status_code: int, text: str = "", headers=None) -> None:
        self.status_code = status_code
        self.text = text
        self.headers = dict(headers or {})


class ScriptedSession:
    """Replays a fixed script of responses and records every call."""

    def __init__(self, responses=None) -> None:
        self._responses = list(responses or [])
        self.calls = []

    def post(self, url, headers=None, data=None, timeout=None):
        self.calls.append(
            {"url": url, "headers": dict(headers or {}), "data": data, "timeout": timeout}
        )
        if not self._responses:
            raise AssertionError("script exhausted: unexpected POST")
        return self._responses.pop(0)


def sse(payload, event="message") -> str:
    """A frame the way this server frames it: with an event line, or without."""
    body = json.dumps(payload)
    if event:
        return f"event: {event}\ndata: {body}\n\n"
    return f"data: {body}\n\n"


def result(payload, request_id=1, event="message") -> FakeResponse:
    return FakeResponse(200, sse({"jsonrpc": "2.0", "id": request_id, "result": payload}, event))


def initialize_reply(version="2025-06-18", session_id=None) -> FakeResponse:
    headers = {"Mcp-Session-Id": session_id} if session_id else {}
    return FakeResponse(
        200,
        sse(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {
                    "protocolVersion": version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "FortyGuard", "version": "4.0.11"},
                },
            }
        ),
        headers,
    )


TOOL_LIST = [
    {"name": "env_params", "description": "Point environmental parameters"},
    {
        "name": "heatmap",
        "description": "Generate a temperature heatmap",
        "inputSchema": {
            "properties": {
                "polygon_aoi": {},
                "idempotency_key": {},
                "notify_by_email": {},
            }
        },
    },
    {"name": "heatmap_read", "description": "Read a heatmap activity"},
    {"name": "report", "description": "Heat Intelligence report"},
    {"name": "report_read", "description": "Read a report"},
    {"name": "satellite", "description": "Satellite segmentation"},
    {"name": "streetview", "description": "Street view segmentation"},
    {"name": "temperature_routing", "description": "Thermal routes"},
    {"name": "temperature_routing_read", "description": "Read a routing activity"},
    {"name": "credit_balance", "description": "Remaining credits and plan_type"},
    {
        "name": "monitoring",
        "description": "Monitor operations",
        "annotations": {"destructiveHint": True},
    },
]


def tool_list_reply() -> FakeResponse:
    return result({"tools": TOOL_LIST}, request_id=2)


def tool_error_reply(inner) -> FakeResponse:
    """HTTP 200, isError true, the real error inside a JSON string."""
    text = inner if isinstance(inner, str) else json.dumps(inner)
    return result({"content": [{"type": "text", "text": text}], "isError": True}, request_id=3)


def tool_ok_reply(body) -> FakeResponse:
    return result(
        {"content": [{"type": "text", "text": json.dumps(body)}], "isError": False},
        request_id=3,
    )


def run_main(argv, session=None):
    """Run ``main`` with a scripted session in place of ``requests.Session``."""
    stdout, stderr = io.StringIO(), io.StringIO()
    session = session if session is not None else ScriptedSession()
    with mock.patch.object(mcp.requests, "Session", return_value=session):
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = mcp.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


def with_key(value: str = "test-key"):
    return mock.patch.dict(os.environ, {"FORTYGUARD_MCP_KEY": value})


def without_key():
    env = dict(os.environ)
    env.pop("FORTYGUARD_MCP_KEY", None)
    env.pop("FORTYGUARD_API_KEY", None)
    return mock.patch.dict(os.environ, env, clear=True)


class SseTests(unittest.TestCase):
    """Both frame shapes this server sends for the same kind of reply."""

    def test_event_line_then_data_line(self):
        frames = mcp.parse_sse('event: message\ndata: {"a": 1}\n\n')
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].event, "message")
        self.assertEqual(json.loads(frames[0].data), {"a": 1})

    def test_bare_data_line_has_no_event(self):
        frames = mcp.parse_sse('data: {"a": 1}\n\n')
        self.assertEqual(len(frames), 1)
        self.assertIsNone(frames[0].event)
        self.assertEqual(json.loads(frames[0].data), {"a": 1})

    def test_crlf_framing(self):
        frames = mcp.parse_sse('event: message\r\ndata: {"a": 2}\r\n\r\n')
        self.assertEqual(len(frames), 1)
        self.assertEqual(json.loads(frames[0].data), {"a": 2})

    def test_multiple_data_lines_in_one_frame_are_joined(self):
        frames = mcp.parse_sse('data: {"a":\ndata: 3}\n\n')
        self.assertEqual(len(frames), 1)
        self.assertEqual(json.loads(frames[0].data), {"a": 3})

    def test_comments_and_other_fields_are_ignored(self):
        frames = mcp.parse_sse(': keep-alive\nevent: message\nid: 7\ndata: {"a": 4}\n\n')
        self.assertEqual(len(frames), 1)
        self.assertEqual(json.loads(frames[0].data), {"a": 4})

    def test_two_frames_are_both_parsed(self):
        frames = mcp.parse_sse('data: {"a": 1}\n\ndata: {"a": 2}\n\n')
        self.assertEqual([json.loads(frame.data) for frame in frames], [{"a": 1}, {"a": 2}])

    def test_body_without_data_yields_no_frames(self):
        self.assertEqual(mcp.parse_sse("event: message\n\n"), [])


class FramingTests(unittest.TestCase):
    def test_event_stream_is_recognised(self):
        payload, framing = mcp.parse_rpc_body(sse({"jsonrpc": "2.0", "id": 1, "result": {}}))
        self.assertEqual(framing, "sse")
        self.assertEqual(payload["id"], 1)

    def test_bare_data_frame_is_recognised(self):
        payload, framing = mcp.parse_rpc_body(sse({"jsonrpc": "2.0", "id": 2}, event=None))
        self.assertEqual(framing, "sse")
        self.assertEqual(payload["id"], 2)

    def test_plain_json_body_is_recognised(self):
        payload, framing = mcp.parse_rpc_body('{"jsonrpc": "2.0", "id": 3}')
        self.assertEqual(framing, "json")
        self.assertEqual(payload["id"], 3)

    def test_plain_text_body_is_recognised(self):
        payload, framing = mcp.parse_rpc_body("Unknown tool: nope")
        self.assertEqual(framing, "text")
        self.assertIsNone(payload)

    def test_empty_body_is_recognised(self):
        payload, framing = mcp.parse_rpc_body("")
        self.assertEqual(framing, "empty")
        self.assertIsNone(payload)

    def test_last_data_frame_wins(self):
        body = 'data: {"jsonrpc": "2.0", "id": 1}\n\ndata: {"jsonrpc": "2.0", "id": 2}\n\n'
        payload, _ = mcp.parse_rpc_body(body)
        self.assertEqual(payload["id"], 2)


class SessionTests(unittest.TestCase):
    """The handshake this server never completes, and does not need to."""

    def make_client(self, session):
        return mcp.McpClient("test-key", session=session)

    def test_missing_session_header_is_not_an_error(self):
        session = ScriptedSession([initialize_reply(), tool_list_reply()])
        client = self.make_client(session)
        reply = client.initialize()
        self.assertEqual(reply.http_status, 200)
        self.assertIsNone(client.session_id)
        self.assertEqual(client.protocol_version, "2025-06-18")

        listing = client.tools_list()
        self.assertEqual(listing.result["tools"][0]["name"], "env_params")
        self.assertNotIn("Mcp-Session-Id", session.calls[1]["headers"])

    def test_session_header_is_carried_when_the_server_sends_one(self):
        session = ScriptedSession([initialize_reply(session_id="sess-123"), tool_list_reply()])
        client = self.make_client(session)
        client.initialize()
        self.assertEqual(client.session_id, "sess-123")
        client.tools_list()
        self.assertEqual(session.calls[1]["headers"]["Mcp-Session-Id"], "sess-123")

    def test_protocol_version_is_sent_after_the_handshake(self):
        session = ScriptedSession([initialize_reply(), tool_list_reply()])
        client = self.make_client(session)
        client.initialize()
        client.tools_list()
        self.assertNotIn("MCP-Protocol-Version", session.calls[0]["headers"])
        self.assertEqual(session.calls[1]["headers"]["MCP-Protocol-Version"], "2025-06-18")

    def test_a_different_protocol_version_is_reported_not_fatal(self):
        session = ScriptedSession([initialize_reply(version="2025-11-25")])
        client = self.make_client(session)
        client.initialize()
        self.assertEqual(client.protocol_version, "2025-11-25")

    def test_every_request_carries_the_bearer_header(self):
        session = ScriptedSession([initialize_reply()])
        client = self.make_client(session)
        client.initialize()
        self.assertEqual(session.calls[0]["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(
            session.calls[0]["headers"]["Accept"], "application/json, text/event-stream"
        )

    def test_initialize_body_is_the_specified_handshake(self):
        session = ScriptedSession([initialize_reply()])
        client = self.make_client(session)
        client.initialize()
        body = json.loads(session.calls[0]["data"])
        self.assertEqual(body["method"], "initialize")
        self.assertEqual(body["params"]["protocolVersion"], mcp.PROTOCOL_VERSION)
        self.assertIn("clientInfo", body["params"])


class UnwrapTests(unittest.TestCase):
    """The error is a JSON string inside the content, so it is parsed twice."""

    def reply(self, response):
        payload, framing = mcp.parse_rpc_body(response.text)
        return mcp.RpcReply(
            "tools/call", 3, response.status_code, framing, payload, response.text
        )

    def test_double_encoded_error_is_unwrapped(self):
        reply = self.reply(
            tool_error_reply(
                {
                    "error": {
                        "code": "invalid_request",
                        "message": "polygon_aoi is required",
                        "field": "polygon_aoi",
                    }
                }
            )
        )
        error = reply.tool_error
        self.assertIsNotNone(error)
        self.assertEqual(error.code, "invalid_request")
        self.assertEqual(error.field_name, "polygon_aoi")
        self.assertIn("polygon_aoi", error.message)
        self.assertTrue(reply.is_error)

    def test_error_wrapped_twice_as_a_string_is_still_unwrapped(self):
        inner = json.dumps({"error": {"code": "invalid_request", "field": "date_time"}})
        reply = self.reply(tool_error_reply(json.dumps(inner)))
        self.assertEqual(reply.tool_error.field_name, "date_time")

    def test_out_of_coverage_shape(self):
        reply = self.reply(
            tool_error_reply({"error": {"code": "no_coverage", "message": "OUT_OF_COVERAGE"}})
        )
        error = reply.tool_error
        self.assertEqual(error.code, "no_coverage")
        self.assertEqual(error.message, "OUT_OF_COVERAGE")

    def test_unparseable_content_is_kept_as_the_message(self):
        reply = self.reply(tool_error_reply("the server fell over"))
        error = reply.tool_error
        self.assertEqual(error.message, "the server fell over")
        self.assertEqual(error.code, "")

    def test_a_successful_payload_is_not_an_error(self):
        reply = self.reply(tool_ok_reply({"credits": 1000000, "plan_type": "premium"}))
        self.assertIsNone(reply.tool_error)
        self.assertFalse(reply.is_error)

    def test_oauth_error_body(self):
        response = FakeResponse(
            401,
            json.dumps(
                {"error": "invalid_token", "error_description": "The token is malformed"}
            ),
        )
        oauth = mcp.oauth_error(self.reply(response))
        self.assertEqual(oauth["error"], "invalid_token")
        self.assertIn("malformed", oauth["error_description"])

    def test_empty_401_has_nothing_to_unwrap(self):
        reply = self.reply(FakeResponse(401, ""))
        self.assertIsNone(reply.tool_error)
        self.assertIsNone(mcp.oauth_error(reply))
        self.assertEqual(reply.framing, "empty")
        self.assertEqual(reply.body_length, 0)
        self.assertTrue(reply.is_error)


class CostTests(unittest.TestCase):
    def test_the_table_matches_the_rest_prices(self):
        mcp.check_cost_table()  # raises if the two tables have drifted

    def test_reads_and_credit_balance_are_free(self):
        for tool in ("credit_balance", "heatmap_read", "report_read", "temperature_routing_read"):
            self.assertEqual(mcp.price_of(tool, "premium"), 0)

    def test_routing_is_not_sold_on_basic(self):
        self.assertIsNone(mcp.price_of("temperature_routing", "basic"))

    def test_ledger_charges_only_completed_calls(self):
        ledger = mcp.McpLedger("premium")
        ledger.record("heatmap", mcp.COMPLETED)
        ledger.record("heatmap", mcp.FAILED)
        ledger.record("heatmap_read", mcp.COMPLETED)
        self.assertEqual(ledger.total_charged, 4220)
        self.assertEqual(ledger.jobs, 3)

    def test_a_full_run_is_priced_the_way_the_docstring_says(self):
        planned = mcp.build_plan(list(mcp.CHEAP_TOOLS) + ["failures"], "premium")
        self.assertEqual(len(planned), 13)
        self.assertEqual(sum(item.price or 0 for item in planned), 19060)
        self.assertEqual(
            sum(
                item.price or 0
                for item in planned
                if not item.label.startswith("probe:")
            ),
            10620,
        )


class DryRunTests(unittest.TestCase):
    def test_dry_run_builds_every_request_and_sends_nothing(self):
        session = ScriptedSession()  # any POST would raise
        with without_key():
            code, out, _ = run_main(["--dry-run", "--all"], session=session)
        self.assertEqual(code, 0)
        self.assertEqual(session.calls, [])
        for label in (
            "initialize",
            "notifications/initialized",
            "tools/list",
            "credit_balance",
            "env_params",
            "heatmap",
            "heatmap_read",
            "temperature_routing",
            "temperature_routing_read",
            "no Authorization header",
            "malformed token",
            "missing required argument",
            "request outside coverage",
        ):
            self.assertIn(label, out)
        self.assertIn("Dry run: nothing was sent.", out)

    def test_dry_run_never_builds_an_http_session(self):
        class Exploding:
            def __init__(self, *args, **kwargs):
                raise AssertionError("a dry run must not create an HTTP session")

        with without_key(), mock.patch.object(mcp.requests, "Session", Exploding):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = mcp.main(["--dry-run", "--all"])
        self.assertEqual(code, 0)
        self.assertIn("13 request(s) built", stdout.getvalue())

    def test_dry_run_does_not_need_a_key(self):
        with without_key():
            code, out, err = run_main(["--dry-run", "--tool", "credit_balance"])
        self.assertEqual(code, 0)
        self.assertIn("key                        NOT SET", out)
        self.assertEqual(err, "")

    def test_dry_run_of_one_tool_builds_only_that_tool(self):
        with without_key():
            code, out, _ = run_main(["--dry-run", "--tool", "credit_balance"])
        self.assertEqual(code, 0)
        self.assertIn('"name": "credit_balance"', out)
        self.assertNotIn('"name": "env_params"', out)
        self.assertIn("4 request(s) built", out)

    def test_dry_run_never_prints_the_key(self):
        with with_key("super-secret-key-value"):
            code, out, err = run_main(["--dry-run", "--all"])
        self.assertEqual(code, 0)
        self.assertNotIn("super-secret-key-value", out + err)
        self.assertIn("Bearer <key set>", out)

    def test_dry_run_prices_each_request(self):
        with without_key():
            code, out, _ = run_main(["--dry-run", "--all"])
        self.assertEqual(code, 0)
        self.assertIn("price         4,220 credits", out)
        self.assertIn("price         2,900 credits", out)
        self.assertIn("price         0 credits", out)


class KeyTests(unittest.TestCase):
    def test_missing_key_stops_cleanly_with_a_clear_message(self):
        session = ScriptedSession()
        with without_key():
            code, _, err = run_main(["--all"], session=session)
        self.assertEqual(code, 2)
        self.assertIn("FORTYGUARD_MCP_KEY", err)
        self.assertIn("FORTYGUARD_API_KEY", err)
        self.assertIn("--dry-run", err)
        self.assertEqual(session.calls, [])

    def test_the_rest_variable_is_accepted_too(self):
        with mock.patch.dict(os.environ, {"FORTYGUARD_API_KEY": "rest-key"}, clear=True):
            self.assertEqual(mcp.mcp_key(), "rest-key")

    def test_the_mcp_variable_wins(self):
        with mock.patch.dict(
            os.environ, {"FORTYGUARD_MCP_KEY": "mcp-key", "FORTYGUARD_API_KEY": "rest-key"}
        ):
            self.assertEqual(mcp.mcp_key(), "mcp-key")


class GuardTests(unittest.TestCase):
    def test_max_credits_aborts_before_anything_is_sent(self):
        class Exploding:
            def __init__(self, *args, **kwargs):
                raise AssertionError("the guard must stop before the client is built")

        with with_key(), mock.patch.object(mcp.requests, "Session", Exploding):
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = mcp.main(["--all", "--max-credits", "5000"])
        self.assertEqual(code, 2)
        self.assertIn("Nothing was sent", stderr.getvalue())
        self.assertIn("19,060", stderr.getvalue())

    def test_a_limit_above_the_worst_case_does_not_abort(self):
        session = ScriptedSession(
            [
                initialize_reply(),
                FakeResponse(202, ""),
                tool_list_reply(),
                tool_ok_reply({"credits": 1000000, "plan_type": "premium"}),
            ]
        )
        with with_key():
            code, out, _ = run_main(
                ["--tool", "credit_balance", "--max-credits", "20000"], session=session
            )
        self.assertEqual(code, 0)
        self.assertIn("credit_balance", out)

    def test_budget_stop_refuses_the_call_that_would_exceed(self):
        reason = mcp._budget_stop(4000, "heatmap", "premium", 5000)
        self.assertIsNotNone(reason)
        self.assertIn("8,220", reason)
        self.assertIsNone(mcp._budget_stop(0, "heatmap", "premium", 5000))


class InventoryTests(unittest.TestCase):
    def test_the_inventory_flags_tools_the_docs_do_not_list(self):
        session = ScriptedSession(
            [
                initialize_reply(),
                FakeResponse(202, ""),
                tool_list_reply(),
                tool_ok_reply({"credits": 1000000, "plan_type": "premium"}),
            ]
        )
        with with_key():
            code, out, _ = run_main(["--tool", "credit_balance"], session=session)
        self.assertEqual(code, 0)
        self.assertIn("11 tools on the server, 9 in the documentation, 2 not in it", out)
        self.assertIn("NOT IN THE DOCS", out)
        self.assertIn("destructiveHint", out)
        self.assertIn("heatmap accepts idempotency_key, notify_by_email", out)

    def test_a_completed_call_reports_what_came_back_and_what_it_cost(self):
        session = ScriptedSession(
            [
                initialize_reply(),
                FakeResponse(202, ""),
                tool_list_reply(),
                tool_ok_reply({"credits": 1000000, "plan_type": "premium"}),
            ]
        )
        with with_key():
            code, out, _ = run_main(["--tool", "credit_balance"], session=session)
        self.assertEqual(code, 0)
        self.assertIn("plan_type premium", out)
        self.assertIn("1,000,000 credits", out)
        self.assertIn("credits       0 charged", out)

    def test_a_tool_error_is_reported_as_failed_and_charges_nothing(self):
        session = ScriptedSession(
            [
                initialize_reply(),
                FakeResponse(202, ""),
                tool_list_reply(),
                tool_error_reply(
                    {"error": {"code": "no_coverage", "message": "OUT_OF_COVERAGE"}}
                ),
            ]
        )
        with with_key():
            code, out, _ = run_main(["--tool", "credit_balance"], session=session)
        self.assertEqual(code, 1)
        self.assertIn("status        Failed", out)
        self.assertIn("no_coverage", out)

    def test_the_four_failure_probes_run_and_are_compared(self):
        session = ScriptedSession(
            [
                initialize_reply(),
                FakeResponse(202, ""),
                tool_list_reply(),
                FakeResponse(401, ""),
                FakeResponse(
                    401,
                    json.dumps(
                        {"error": "invalid_token", "error_description": "The token is malformed"}
                    ),
                ),
                tool_error_reply(
                    {
                        "error": {
                            "code": "invalid_request",
                            "message": "polygon_aoi is required",
                            "field": "polygon_aoi",
                        }
                    }
                ),
                tool_error_reply(
                    {"error": {"code": "no_coverage", "message": "OUT_OF_COVERAGE"}}
                ),
            ]
        )
        with with_key():
            code, out, _ = run_main(["--tool", "failures"], session=session)
        self.assertEqual(code, 0)
        self.assertIn("no Authorization header", out)
        self.assertIn("0 bytes", out)
        self.assertIn("invalid_token", out)
        self.assertIn("error.field=polygon_aoi", out)
        self.assertIn("no_coverage", out)
        self.assertIn("as documented", out)
        self.assertEqual(len(session.calls), 7)

    def test_an_absent_session_header_is_not_reported_as_a_failure(self):
        session = ScriptedSession(
            [
                initialize_reply(),
                FakeResponse(202, ""),
                tool_list_reply(),
                tool_ok_reply({"credits": 5}),
            ]
        )
        with with_key():
            code, out, _ = run_main(["--tool", "credit_balance"], session=session)
        self.assertEqual(code, 0)
        self.assertIn("session header       absent", out)
        self.assertIn("continues without one", out)
        for call in session.calls[1:]:
            self.assertNotIn("Mcp-Session-Id", call["headers"])

    def test_a_401_on_initialize_stops_with_a_clear_message(self):
        session = ScriptedSession([FakeResponse(401, "")])
        with with_key():
            code, out, err = run_main(["--tool", "credit_balance"], session=session)
        self.assertEqual(code, 1)
        self.assertIn("initialize failed", err)
        self.assertIn("empty body", err)
        self.assertNotIn("Traceback", out + err)


class DescribeTests(unittest.TestCase):
    def describe(self, tool, body):
        response = tool_ok_reply(body)
        payload, framing = mcp.parse_rpc_body(response.text)
        reply = mcp.RpcReply("tools/call", 3, 200, framing, payload, response.text)
        return mcp.describe_result(tool, reply)

    def test_heatmap_statistics_are_summarised(self):
        described = self.describe(
            "heatmap",
            {
                "status": "Completed",
                "stats_data": {
                    "Temperature_stats": {"Minimum": 33.19, "Maximum": 33.23, "Mean": 33.21}
                },
            },
        )
        self.assertIn("mean 33.21 C", described)
        self.assertIn("range 33.19 to 33.23 C", described)

    def test_a_flat_heatmap_says_so(self):
        described = self.describe(
            "heatmap_read",
            {
                "status": "Completed",
                "stats_data": {
                    "Temperature_stats": {"Minimum": 97.4, "Maximum": 97.4, "Mean": 97.4}
                },
            },
        )
        self.assertIn("flat: minimum equals maximum", described)

    def test_credit_balance_is_summarised(self):
        described = self.describe(
            "credit_balance", {"credits": 1000000, "plan_type": "premium"}
        )
        self.assertIn("1,000,000 credits", described)
        self.assertIn("plan_type premium", described)

    def test_routes_are_counted_and_named(self):
        described = self.describe(
            "temperature_routing",
            {"routes": [{"name": "Fastest"}, {"name": "Coolest"}]},
        )
        self.assertEqual(described, "2 routes: Fastest, Coolest")

    def test_an_unexpected_shape_does_not_raise(self):
        self.assertEqual(self.describe("heatmap", ["not", "a", "dict"]), "")
