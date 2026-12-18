"""Client behaviour against a scripted HTTP layer. No key, no network."""
from __future__ import annotations

import unittest

import support
from support import Clock, ScriptedSession

from fortyguard_temperature_client.cache import ResultCache
from fortyguard_temperature_client.client import (
    ActivityFailed,
    ActivityUnavailable,
    ApiError,
    FortyGuardClient,
    PollTimeout,
    mean_temperature_c,
    temperature_range_c,
)

PAYLOAD = {
    "polygon_aoi": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
    "date_time": {"start_date": "2024-07-15", "start_time": "14:00", "filter_type": 1},
    "granularity": 100,
}


def make_client(session, clock=None, **kwargs):
    clock = clock or Clock()
    options = dict(
        session=session,
        sleep=clock.sleep,
        monotonic=clock.monotonic,
        cache=ResultCache(kwargs.pop("cache_dir", None) or _temp_cache()),
        poll_interval=5.0,
        poll_timeout=120.0,
        initial_404_backoff=0.5,
        max_404_backoff=8.0,
        max_404_retries=3,
    )
    options.update(kwargs)
    return FortyGuardClient("test-key", **options), clock


_TEMP_DIRS = []


def _temp_cache():
    import tempfile

    directory = tempfile.mkdtemp(prefix="fg-cache-")
    _TEMP_DIRS.append(directory)
    return directory


class SubmitTests(unittest.TestCase):
    def test_submit_posts_payload_with_api_key_header(self):
        session = ScriptedSession(post=support.submitted("act-9"))
        client, _ = make_client(session)
        activity_id = client.submit("heatmap", PAYLOAD)
        self.assertEqual(activity_id, "act-9")
        call = session.post_calls[0]
        self.assertEqual(call["url"], "https://api.fortyguard.com/v1/heatmap")
        self.assertEqual(call["headers"]["api-key"], "test-key")
        self.assertEqual(call["json"], PAYLOAD)

    def test_submit_raises_on_http_error(self):
        session = ScriptedSession(post=support.FakeResponse(401, {"detail": "bad key"}))
        client, _ = make_client(session)
        with self.assertRaises(ApiError) as raised:
            client.submit("heatmap", PAYLOAD)
        self.assertEqual(raised.exception.status_code, 401)

    def test_submit_without_activity_id_raises(self):
        session = ScriptedSession(post=support.FakeResponse(200, {"data": {}}))
        client, _ = make_client(session)
        with self.assertRaises(Exception):
            client.submit("heatmap", PAYLOAD)


class RaceTests(unittest.TestCase):
    def test_404_after_submit_is_retried_with_backoff_then_succeeds(self):
        session = ScriptedSession(
            post=support.submitted(),
            get=[support.status_404(), support.status_404(), support.status_completed()],
        )
        client, clock = make_client(session)
        data, attempts = client.wait_for_result("act-1")
        self.assertEqual(data["status"], "Completed")
        self.assertEqual(attempts, 2)
        self.assertEqual(clock.sleeps, [0.5, 1.0])
        self.assertEqual(len(session.get_calls), 3)

    def test_backoff_is_capped(self):
        session = ScriptedSession(
            post=support.submitted(),
            get=[
                support.status_404(),
                support.status_404(),
                support.status_404(),
                support.status_404(),
                support.status_completed(),
            ],
        )
        client, clock = make_client(session, max_404_retries=5, max_404_backoff=1.5)
        client.wait_for_result("act-1")
        self.assertEqual(clock.sleeps, [0.5, 1.0, 1.5, 1.5])

    def test_persistent_404_stops_after_the_retry_budget(self):
        session = ScriptedSession(
            post=support.submitted(),
            get=[support.status_404() for _ in range(6)],
        )
        client, _ = make_client(session, max_404_retries=2)
        with self.assertRaises(ActivityUnavailable) as raised:
            client.wait_for_result("act-1")
        self.assertEqual(raised.exception.attempts, 3)

    def test_rate_limit_is_not_retried(self):
        session = ScriptedSession(post=support.submitted(), get=[support.status_429()])
        client, clock = make_client(session)
        with self.assertRaises(ApiError) as raised:
            client.wait_for_result("act-1")
        self.assertEqual(raised.exception.status_code, 429)
        self.assertEqual(len(session.get_calls), 1)
        self.assertEqual(clock.sleeps, [])

    def test_server_error_is_not_retried(self):
        session = ScriptedSession(
            post=support.submitted(), get=[support.FakeResponse(500, {"detail": "boom"})]
        )
        client, _ = make_client(session)
        with self.assertRaises(ApiError):
            client.wait_for_result("act-1")
        self.assertEqual(len(session.get_calls), 1)


class PollTests(unittest.TestCase):
    def test_processing_is_polled_until_completed(self):
        session = ScriptedSession(
            post=support.submitted(),
            get=[support.status_processing(), support.status_processing(), support.status_completed()],
        )
        client, clock = make_client(session)
        data, attempts = client.wait_for_result("act-1")
        self.assertEqual(data["status"], "Completed")
        self.assertEqual(attempts, 0)
        self.assertEqual(clock.sleeps, [5.0, 5.0])
        self.assertTrue(session.get_calls[0]["url"].endswith("/v1/status/act-1"))

    def test_failed_status_stops_polling(self):
        session = ScriptedSession(post=support.submitted(), get=[support.status_failed()])
        client, _ = make_client(session)
        with self.assertRaises(ActivityFailed):
            client.wait_for_result("act-1")
        self.assertEqual(len(session.get_calls), 1)

    def test_poll_timeout_is_enforced(self):
        session = ScriptedSession(
            post=support.submitted(),
            get=[support.status_processing() for _ in range(10)],
        )
        client, _ = make_client(session, poll_interval=5.0, poll_timeout=12.0)
        with self.assertRaises(PollTimeout):
            client.wait_for_result("act-1")


class RunTests(unittest.TestCase):
    def test_completed_job_is_charged_once_and_cached(self):
        session = ScriptedSession(post=support.submitted(), get=[support.status_completed()])
        client, _ = make_client(session)
        job = client.run("heatmap", PAYLOAD)
        self.assertEqual(job.status, "Completed")
        self.assertFalse(job.from_cache)
        self.assertEqual(job.credits_charged, 4220)
        self.assertEqual(mean_temperature_c(job.result), 33.4)
        self.assertEqual(temperature_range_c(job.result), (31.6, 35.8))

    def test_second_identical_run_is_free_and_sends_nothing(self):
        session = ScriptedSession(post=support.submitted(), get=[support.status_completed()])
        client, _ = make_client(session)
        first = client.run("heatmap", PAYLOAD)
        second = client.run("heatmap", PAYLOAD)
        self.assertFalse(first.from_cache)
        self.assertTrue(second.from_cache)
        self.assertEqual(second.credits_charged, 0)
        self.assertEqual(len(session.post_calls), 1)
        self.assertEqual(len(session.get_calls), 1)
        self.assertEqual(client.ledger.total_charged, 4220)

    def test_different_parameters_are_a_cache_miss(self):
        session = ScriptedSession(
            post=support.submitted(),
            get=[support.status_completed(), support.status_completed()],
        )
        client, _ = make_client(session)
        client.run("heatmap", PAYLOAD)
        other = dict(PAYLOAD)
        other["granularity"] = 20
        job = client.run("heatmap", other)
        self.assertFalse(job.from_cache)
        self.assertEqual(client.ledger.total_charged, 8440)

    def test_failed_job_costs_nothing_and_is_not_cached(self):
        session = ScriptedSession(post=support.submitted(), get=[support.status_failed()])
        client, _ = make_client(session)
        with self.assertRaises(ActivityFailed):
            client.run("heatmap", PAYLOAD)
        self.assertEqual(client.ledger.total_charged, 0)
        self.assertEqual(client.ledger.total_avoided, 4220)
        self.assertIsNone(client.cache.get(client.cache.key("heatmap", PAYLOAD)))


class ParseTests(unittest.TestCase):
    def test_mean_is_read_case_insensitively(self):
        result = {"stats_data": {"temperature_stats": {"mean": 30.25}}}
        self.assertEqual(mean_temperature_c(result), 30.25)

    def test_missing_statistics_return_none(self):
        self.assertIsNone(mean_temperature_c({"map_data": {}}))
        self.assertIsNone(temperature_range_c({"stats_data": {}}))


if __name__ == "__main__":
    unittest.main()

