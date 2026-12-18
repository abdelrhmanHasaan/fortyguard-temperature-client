"""Credit costs and the session ledger."""
from __future__ import annotations

import unittest

import support  # noqa: F401  (puts src/ on sys.path)

from fortyguard_temperature_client.credits import CreditLedger, cost_of


class CostTests(unittest.TestCase):
    def test_published_costs_match_the_plan_table(self):
        self.assertEqual(cost_of("heatmap", "premium"), 4220)
        self.assertEqual(cost_of("heatmap", "basic"), 3500)
        self.assertEqual(cost_of("heatmap", "startup"), 3500)
        self.assertEqual(cost_of("env_params", "premium"), 2900)
        self.assertEqual(cost_of("env_params", "basic"), 2110)
        self.assertEqual(cost_of("satellite", "premium"), 14400)
        self.assertEqual(cost_of("streetview", "premium"), 8600)
        self.assertEqual(cost_of("heat_intelligence", "premium"), 8600)
        self.assertEqual(cost_of("routing", "premium"), 3500)

    def test_plan_is_case_insensitive(self):
        self.assertEqual(cost_of("heatmap", "Premium"), 4220)

    def test_premium_only_endpoint_is_refused_on_basic(self):
        with self.assertRaises(ValueError):
            cost_of("satellite", "basic")

    def test_unknown_endpoint_and_plan_are_refused(self):
        with self.assertRaises(ValueError):
            cost_of("heatmap_v2", "premium")
        with self.assertRaises(ValueError):
            cost_of("heatmap", "enterprise")


class LedgerTests(unittest.TestCase):
    def test_completed_job_is_charged_at_list_price(self):
        ledger = CreditLedger("premium")
        charge = ledger.record("heatmap", "Completed", activity_id="act-1")
        self.assertEqual(charge.charged, 4220)
        self.assertEqual(charge.avoided, 0)
        self.assertEqual(ledger.total_charged, 4220)

    def test_failed_job_is_free_and_recorded_as_avoided(self):
        ledger = CreditLedger("premium")
        charge = ledger.record("heatmap", "Failed", activity_id="act-2")
        self.assertEqual(charge.charged, 0)
        self.assertEqual(charge.avoided, 4220)
        self.assertEqual(ledger.total_charged, 0)
        self.assertEqual(ledger.total_avoided, 4220)

    def test_cache_hit_costs_nothing_and_is_not_counted_as_avoided(self):
        ledger = CreditLedger("premium")
        charge = ledger.record("heatmap", "Completed", from_cache=True)
        self.assertEqual(charge.charged, 0)
        self.assertEqual(charge.avoided, 0)
        self.assertEqual(charge.status, "Cached")

    def test_session_total_adds_every_job(self):
        ledger = CreditLedger("premium")
        ledger.record("heatmap", "Completed")
        ledger.record("env_params", "Completed")
        ledger.record("heatmap", "Failed")
        ledger.record("heatmap", "Completed", from_cache=True)
        self.assertEqual(ledger.jobs, 4)
        self.assertEqual(ledger.total_charged, 4220 + 2900)
        self.assertEqual(ledger.total_avoided, 4220)

    def test_ledger_follows_the_plan(self):
        ledger = CreditLedger("basic")
        charge = ledger.record("heatmap", "Completed")
        self.assertEqual(charge.charged, 3500)


if __name__ == "__main__":
    unittest.main()

