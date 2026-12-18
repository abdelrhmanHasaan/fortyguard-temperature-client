"""Cache keys and the free repeat run."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import support
from support import ScriptedSession

from fortyguard_temperature_client.cache import ResultCache

PAYLOAD = {
    "polygon_aoi": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
    "date_time": {"start_date": "2024-07-15", "start_time": "14:00", "filter_type": 1},
    "granularity": 100,
}


class KeyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="fg-cache-test-")
        self.cache = ResultCache(self.directory)

    def test_key_ignores_dictionary_ordering(self):
        reordered = {
            "granularity": 100,
            "date_time": PAYLOAD["date_time"],
            "polygon_aoi": PAYLOAD["polygon_aoi"],
        }
        self.assertEqual(
            self.cache.key("heatmap", PAYLOAD), self.cache.key("heatmap", reordered)
        )

    def test_key_changes_with_the_request(self):
        other = dict(PAYLOAD)
        other["granularity"] = 20
        self.assertNotEqual(
            self.cache.key("heatmap", PAYLOAD), self.cache.key("heatmap", other)
        )
        self.assertNotEqual(
            self.cache.key("heatmap", PAYLOAD), self.cache.key("env_params", PAYLOAD)
        )


class RoundTripTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="fg-cache-test-")
        self.cache = ResultCache(self.directory)
        self.key = self.cache.key("heatmap", PAYLOAD)

    def test_missing_key_returns_none(self):
        self.assertIsNone(self.cache.get(self.key))

    def test_put_then_get_returns_the_stored_result(self):
        self.cache.put(
            self.key,
            endpoint="heatmap",
            payload=PAYLOAD,
            activity_id="act-1",
            result={"stats_data": {"Temperature_stats": {"Mean": 33.4}}},
        )
        stored = self.cache.get(self.key)
        self.assertEqual(stored["activity_id"], "act-1")
        self.assertEqual(stored["endpoint"], "heatmap")
        self.assertEqual(stored["result"]["stats_data"]["Temperature_stats"]["Mean"], 33.4)
        self.assertTrue((Path(self.directory) / f"{self.key}.json").is_file())

    def test_corrupt_file_is_treated_as_a_miss(self):
        path = Path(self.directory) / f"{self.key}.json"
        path.write_text("{not json", encoding="utf-8")
        self.assertIsNone(self.cache.get(self.key))

    def test_no_temporary_file_is_left_behind(self):
        self.cache.put(
            self.key,
            endpoint="heatmap",
            payload=PAYLOAD,
            activity_id="act-1",
            result={},
        )
        leftovers = [p.name for p in Path(self.directory).iterdir() if p.suffix == ".tmp"]
        self.assertEqual(leftovers, [])


class CacheMissTests(unittest.TestCase):
    def test_empty_cache_directory_is_created_on_write(self):
        directory = tempfile.mkdtemp(prefix="fg-cache-test-") + "/nested"
        cache = ResultCache(directory)
        cache.put(
            cache.key("heatmap", PAYLOAD),
            endpoint="heatmap",
            payload=PAYLOAD,
            activity_id="act-1",
            result={},
        )
        self.assertTrue(Path(directory).is_dir())


if __name__ == "__main__":
    unittest.main()

