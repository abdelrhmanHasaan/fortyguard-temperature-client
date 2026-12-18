"""Open-Meteo baseline: URL building, hour selection and the difference."""
from __future__ import annotations

import unittest

import support
from support import FakeResponse

from fortyguard_temperature_client.baseline import (
    BaselineError,
    build_url,
    compare,
    fetch_open_meteo_2m,
    parse_reading,
)

PAYLOAD = support.fixture("open_meteo.json")


class UrlTests(unittest.TestCase):
    def test_url_names_the_day_the_hour_and_the_variable(self):
        url = build_url(latitude=40.71, longitude=-74.01, date="2024-07-15", hour_utc=14)
        self.assertIn("latitude=40.71", url)
        self.assertIn("longitude=-74.01", url)
        self.assertIn("start_date=2024-07-15", url)
        self.assertIn("hourly=temperature_2m", url)
        self.assertIn("timezone=UTC", url)

    def test_bad_hour_is_refused(self):
        with self.assertRaises(ValueError):
            build_url(latitude=0.0, longitude=0.0, date="2024-07-15", hour_utc=24)


class ParseTests(unittest.TestCase):
    def test_reads_the_requested_hour(self):
        reading = parse_reading(PAYLOAD, hour_utc=14, source_url="u")
        self.assertEqual(reading.temperature_c, 29.8)
        self.assertEqual(reading.timestamp_utc, "2024-07-15T14:00")
        self.assertEqual(reading.latitude, 40.738136)
        self.assertEqual(reading.elevation_m, 30.0)

    def test_hour_zero_is_not_confused_with_hour_twelve(self):
        reading = parse_reading(PAYLOAD, hour_utc=0, source_url="u")
        self.assertEqual(reading.temperature_c, 28.5)

    def test_missing_hour_raises(self):
        with self.assertRaises(BaselineError):
            parse_reading({"hourly": {"time": ["2024-07-15T01:00"], "temperature_2m": [20.0]}}, hour_utc=5, source_url="u")

    def test_null_value_raises_instead_of_counting_as_zero(self):
        payload = {"hourly": {"time": ["2024-07-15T14:00"], "temperature_2m": [None]}}
        with self.assertRaises(BaselineError):
            parse_reading(payload, hour_utc=14, source_url="u")

    def test_response_without_hourly_block_raises(self):
        with self.assertRaises(BaselineError):
            parse_reading({"error": True}, hour_utc=14, source_url="u")


class CompareTests(unittest.TestCase):
    def test_difference_is_surface_minus_air(self):
        reading = parse_reading(PAYLOAD, hour_utc=14, source_url="u")
        comparison = compare(33.4, reading)
        self.assertAlmostEqual(comparison.difference_k, 3.6, places=6)
        rows = dict(comparison.as_rows())
        self.assertEqual(rows["FortyGuard mean tile temperature"], "33.4 C")
        self.assertEqual(rows["Difference (surface - air)"], "+3.6 K")

    def test_negative_difference_keeps_its_sign(self):
        reading = parse_reading(PAYLOAD, hour_utc=22, source_url="u")
        comparison = compare(31.0, reading)
        self.assertAlmostEqual(comparison.difference_k, -4.2, places=6)
        self.assertEqual(dict(comparison.as_rows())["Difference (surface - air)"], "-4.2 K")


class FetchTests(unittest.TestCase):
    def test_http_error_is_reported(self):
        session = support.ScriptedSession(get=[FakeResponse(500, {"error": True})])
        with self.assertRaises(BaselineError):
            fetch_open_meteo_2m(
                latitude=40.7, longitude=-74.0, date="2024-07-15", hour_utc=14, session=session
            )

    def test_successful_fetch_returns_the_hour(self):
        session = support.ScriptedSession(get=[FakeResponse(200, PAYLOAD)])
        reading = fetch_open_meteo_2m(
            latitude=40.7, longitude=-74.0, date="2024-07-15", hour_utc=14, session=session
        )
        self.assertEqual(reading.temperature_c, 29.8)


if __name__ == "__main__":
    unittest.main()

