"""Tests for the feedback GUI's data layer, and for its no-network promise.

The GUI's widgets need a display, but everything it reads does not, so these
tests cover the parts that can run anywhere: the defect file, the severity
ordering, the filter, the endpoint table, and the guard that the ``gui``
package never imports an HTTP client.
"""
from __future__ import annotations

import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gui import data as gui_data  # noqa: E402
from gui.runner import child_env  # noqa: E402


class EvaluationFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluation = gui_data.load_evaluation()

    def test_every_defect_has_the_fields_the_table_shows(self) -> None:
        self.assertGreater(len(self.evaluation.defects), 0)
        for defect in self.evaluation.defects:
            self.assertIn(defect.id[0], ("D", "M"), f"{defect.id} is not a dashboard or MCP id")
            self.assertIn(defect.severity, gui_data.SEVERITY_ORDER)
            for field in (defect.area, defect.title, defect.what, defect.repro, defect.expected):
                self.assertTrue(field.strip(), f"{defect.id} has an empty field")

    def test_ids_are_unique(self) -> None:
        ids = [defect.id for defect in self.evaluation.defects]
        self.assertEqual(len(ids), len(set(ids)))

    def test_counts_match_the_defect_list(self) -> None:
        counts = self.evaluation.counts
        self.assertEqual(sum(counts.values()), self.evaluation.total)
        raw = json.loads((ROOT / "gui" / "defects.json").read_text())["defects"]
        expected: dict[str, int] = {}
        for defect in raw:
            expected[defect["severity"]] = expected.get(defect["severity"], 0) + 1
        self.assertEqual(counts, expected)
        self.assertGreaterEqual(counts.get("Critical", 0), 2)

    def test_metadata_is_present(self) -> None:
        self.assertEqual(self.evaluation.plan, "Free")
        self.assertIn("2026", self.evaluation.tested)


class OrderingTest(unittest.TestCase):
    def setUp(self) -> None:
        self.defects = gui_data.load_evaluation().defects

    def test_sorted_by_severity_then_id(self) -> None:
        ordered = gui_data.sort_defects(self.defects)
        ranks = [defect.rank for defect in ordered]
        self.assertEqual(ranks, sorted(ranks))
        critical = [defect.id for defect in ordered if defect.severity == "Critical"]
        self.assertEqual(critical, sorted(critical))

    def test_critical_comes_first(self) -> None:
        ordered = gui_data.sort_defects(self.defects)
        self.assertEqual(ordered[0].severity, "Critical")
        self.assertEqual(ordered[-1].severity, "Low")

    def test_unknown_severity_sorts_last(self) -> None:
        odd = gui_data.Defect("D99", "Unknown", "x", "t", "w", "r", "e")
        ordered = gui_data.sort_defects(list(self.defects) + [odd])
        self.assertEqual(ordered[-1].id, "D99")


class FilterTest(unittest.TestCase):
    def setUp(self) -> None:
        self.defects = gui_data.load_evaluation().defects

    def test_empty_query_keeps_everything(self) -> None:
        self.assertEqual(len(gui_data.filter_defects(self.defects, "")), len(self.defects))
        self.assertEqual(len(gui_data.filter_defects(self.defects, "   ")), len(self.defects))

    def test_every_term_must_match(self) -> None:
        matches = gui_data.filter_defects(self.defects, "high selesious")
        self.assertTrue(matches)
        for defect in matches:
            self.assertEqual(defect.severity, "High")
            self.assertEqual(defect.area, "Selesious")

    def test_is_case_insensitive_and_matches_id(self) -> None:
        matches = gui_data.filter_defects(self.defects, "d01")
        self.assertEqual([defect.id for defect in matches], ["D01"])

    def test_no_match_returns_empty(self) -> None:
        self.assertEqual(gui_data.filter_defects(self.defects, "zzzz-no-such-thing"), [])

    def test_filter_keeps_severity_order(self) -> None:
        matches = gui_data.filter_defects(self.defects, "heatmap")
        ranks = [defect.rank for defect in matches]
        self.assertEqual(ranks, sorted(ranks))


class ValidationTest(unittest.TestCase):
    def _load(self, payload: dict) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "defects.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            gui_data.load_evaluation(path)

    def _entry(self, **overrides: str) -> dict:
        entry = {
            "id": "D01",
            "severity": "High",
            "area": "Area",
            "title": "Title",
            "what": "What",
            "repro": "Repro",
            "expected": "Expected",
        }
        entry.update(overrides)
        return entry

    def test_missing_field_raises(self) -> None:
        with self.assertRaises(ValueError):
            self._load({"defects": [self._entry(repro="")]})

    def test_unknown_severity_raises(self) -> None:
        with self.assertRaises(ValueError):
            self._load({"defects": [self._entry(severity="Severe")]})

    def test_duplicate_id_raises(self) -> None:
        with self.assertRaises(ValueError):
            self._load({"defects": [self._entry(), self._entry()]})

    def test_empty_list_raises(self) -> None:
        with self.assertRaises(ValueError):
            self._load({"defects": []})


class EndpointTableTest(unittest.TestCase):
    def test_six_endpoints_with_paths_and_costs(self) -> None:
        endpoints = gui_data.load_endpoints()
        self.assertEqual(len(endpoints), 6)
        for endpoint in endpoints:
            self.assertIn(endpoint.name, gui_data.SUBMIT_PATHS)
            self.assertTrue(endpoint.path.startswith("/v1/"))
            self.assertTrue(endpoint.costs)
            self.assertTrue(endpoint.summary)

    def test_costs_match_the_package_table(self) -> None:
        from fortyguard_temperature_client.credits import COSTS

        for endpoint in gui_data.load_endpoints():
            self.assertEqual(endpoint.costs, COSTS[endpoint.name])

    def test_paths_match_the_selftest_harness(self) -> None:
        source = (ROOT / "scripts" / "api_selftest.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        harness = None
        for node in tree.body:
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, ast.AnnAssign):
                targets = [node.target]
            if any(getattr(target, "id", "") == "SUBMIT_PATHS" for target in targets):
                harness = ast.literal_eval(node.value)
        self.assertIsNotNone(harness, "api_selftest.py no longer defines SUBMIT_PATHS")
        self.assertEqual(harness, gui_data.SUBMIT_PATHS)

    def test_premium_total_matches_the_documented_figure(self) -> None:
        self.assertEqual(gui_data.total_cost("premium"), 42_220)
        self.assertEqual(gui_data.total_cost("basic"), 5_610)


class NoNetworkTest(unittest.TestCase):
    """The app claims it never sends a request. Enforce it."""

    def test_gui_package_imports_no_http_client(self) -> None:
        banned = {"requests", "urllib", "http", "socket", "httpx", "aiohttp", "ssl"}
        for path in sorted((ROOT / "gui").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(
                            alias.name.split(".")[0], banned, f"{path.name} imports {alias.name}"
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(
                        node.module.split(".")[0], banned, f"{path.name} imports {node.module}"
                    )

    def test_every_harness_invocation_passes_dry_run(self) -> None:
        """Any argv list that launches the harness must carry --dry-run."""
        found = 0
        for path in sorted((ROOT / "gui").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, (ast.List, ast.Tuple)):
                    continue
                parts = [item.value for item in node.elts if isinstance(item, ast.Constant)]
                if "scripts.api_selftest" not in parts:
                    continue
                found += 1
                self.assertIn(
                    "--dry-run", parts, f"{path.name} launches the harness without --dry-run"
                )
                self.assertNotIn(
                    "--all", [part for part in parts if part == "--endpoint"], path.name
                )
        self.assertGreater(found, 0, "no harness invocation found; has it been renamed?")

    def test_child_env_drops_the_api_key(self) -> None:
        env = child_env({"FORTYGUARD_API_KEY": "secret", "PATH": "/bin"})
        self.assertNotIn("FORTYGUARD_API_KEY", env)
        self.assertEqual(env["PATH"], "/bin")


if __name__ == "__main__":
    unittest.main()
