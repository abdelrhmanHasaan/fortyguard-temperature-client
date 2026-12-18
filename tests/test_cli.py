"""Command line: dry run, demo replay, missing key, centroid."""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support

from fortyguard_temperature_client import cli

REPO = Path(__file__).resolve().parents[1]
AOI = REPO / "examples" / "nyc_aoi.json"


def run_cli(argv):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = cli.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class AoiTests(unittest.TestCase):
    def test_centroid_of_a_square_is_its_middle(self):
        aoi = cli.load_aoi(str(AOI))
        lat, lon = cli.ring_centroid(aoi)
        self.assertAlmostEqual(lat, 40.7115, places=4)
        self.assertAlmostEqual(lon, -74.01, places=4)

    def test_bare_polygon_is_wrapped_into_a_feature_collection(self):
        path = Path(tempfile.mkdtemp()) / "poly.json"
        path.write_text(
            json.dumps(
                {
                    "type": "Polygon",
                    "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]],
                }
            ),
            encoding="utf-8",
        )
        aoi = cli.load_aoi(str(path))
        self.assertEqual(aoi["type"], "FeatureCollection")
        self.assertEqual(aoi["features"][0]["geometry"]["type"], "Polygon")

    def test_non_geojson_is_refused(self):
        path = Path(tempfile.mkdtemp()) / "bad.json"
        path.write_text(json.dumps({"type": "Circle"}), encoding="utf-8")
        with self.assertRaises(ValueError):
            cli.load_aoi(str(path))

    def test_hour_parsing(self):
        self.assertEqual(cli.hour_of("14:00"), 14)
        self.assertEqual(cli.hour_of("00:30"), 0)
        with self.assertRaises(ValueError):
            cli.hour_of("14")


class DryRunTests(unittest.TestCase):
    def test_dry_run_prints_the_request_and_the_cost_and_sends_nothing(self):
        code, out, _ = run_cli(
            ["--aoi", str(AOI), "--date", "2024-07-15", "--time", "14:00", "--dry-run"]
        )
        self.assertEqual(code, 0)
        self.assertIn("Dry run", out)
        self.assertIn("POST https://api.fortyguard.com/v1/heatmap", out)
        self.assertIn('"filter_type": 1', out)
        self.assertIn("cost per job: 4,220 credits (premium plan)", out)
        self.assertIn("heat_intelligence", out)

    def test_dry_run_reports_the_basic_plan_cost(self):
        code, out, _ = run_cli(
            [
                "--aoi", str(AOI), "--date", "2024-07-15", "--time", "14:00",
                "--dry-run", "--plan", "basic",
            ]
        )
        self.assertEqual(code, 0)
        self.assertIn("cost per job: 3,500 credits (basic plan)", out)
        self.assertIn("satellite          not included in the basic plan", out)


class LiveTests(unittest.TestCase):
    def test_missing_key_exits_with_a_clear_message(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            code, _, err = run_cli(["--aoi", str(AOI), "--date", "2024-07-15", "--time", "14:00"])
        self.assertEqual(code, 2)
        self.assertIn("FORTYGUARD_API_KEY is not set", err)


class DemoTests(unittest.TestCase):
    def test_demo_runs_end_to_end_without_a_key(self):
        cache = tempfile.mkdtemp(prefix="fg-demo-cache-")
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch("time.sleep"):
            code, out, _ = run_cli(
                [
                    "--aoi", str(AOI), "--date", "2024-07-15", "--time", "14:00",
                    "--demo", "--cache-dir", cache,
                ]
            )
        self.assertEqual(code, 0)
        self.assertIn("Demo mode", out)
        self.assertIn("mean 33.4 C", out)
        self.assertIn("29.8 C (2024-07-15T14:00 UTC)", out)
        self.assertIn("+3.6 K", out)
        self.assertIn("Different quantities", out)
        self.assertIn("credits charged   4,220", out)

    def test_second_demo_job_in_the_same_session_is_cached(self):
        cache = tempfile.mkdtemp(prefix="fg-demo-cache-")
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch("time.sleep"):
            code, out, _ = run_cli(
                [
                    "--aoi", str(AOI), "--date", "2024-07-15",
                    "--time", "14:00", "--time", "14:00",
                    "--demo", "--cache-dir", cache,
                ]
            )
        self.assertEqual(code, 0)
        self.assertIn("Cached (same AOI and parameters; no request sent)", out)
        self.assertIn("jobs              2", out)
        self.assertIn("credits charged   4,220", out)


if __name__ == "__main__":
    unittest.main()

