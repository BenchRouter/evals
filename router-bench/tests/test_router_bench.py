import json
import tempfile
import unittest
from pathlib import Path

from router_bench import classifier
from router_bench.keys import Keys
from router_bench.pools import load_pools
from router_bench.spend import BudgetExceeded, SpendGuard


class SpendGuardTest(unittest.TestCase):
    def test_aborts_at_cap(self):
        g = SpendGuard(cap_usd=1.0)
        r = g.reserve(0.6)
        g.settle(r, 0.5)
        with self.assertRaises(BudgetExceeded):
            g.reserve(0.6)
        self.assertTrue(g.snapshot()["aborted"])

    def test_unknown_cost_keeps_reservation(self):
        g = SpendGuard(cap_usd=1.0)
        g.settle(g.reserve(0.3), None)
        self.assertAlmostEqual(g.snapshot()["spent_usd"], 0.3)


class KeysTest(unittest.TestCase):
    def test_missing_and_repr(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.env"
            p.write_text("OPENROUTER_API_KEY=sk-secret-value\nUNRELATED=1\n")
            k = Keys(files=(p,), use_process_env=False)
            self.assertTrue(k.has("OPENROUTER_API_KEY"))
            self.assertFalse(k.has("MARTIAN_API_KEY"))
            self.assertNotIn("sk-secret-value", repr(k))
            self.assertNotIn("sk-secret-value", json.dumps(k.presence()))

    def test_live_arms_skip_without_keys(self):
        from router_bench.adapters import default_arms
        k = Keys(files=(), use_process_env=False)
        for arm in default_arms([], 0.5, {}):
            ok, why = arm.available(k)
            self.assertFalse(ok, arm.name)
            self.assertTrue(why)


class PoolsAndBaselineTest(unittest.TestCase):
    def test_pools(self):
        pools = load_pools()
        self.assertEqual(len(pools), 20)
        for p in pools.values():
            self.assertIn(p.oracle, p.models)
            strong, weak = p.strong_weak()
            self.assertIn(strong, p.models)
            self.assertIn(weak, p.models)

    def test_loo_rule_reproduces_audit_priors_and_oracle(self):
        res = classifier.run()
        arms = res["arms"]
        self.assertEqual(arms["ref:oracle(benchrouter-snapshot)"]["passed"], 20)
        self.assertEqual(arms["ref:always-incumbent"]["passed"], 20)
        self.assertEqual(arms["loo-rule@0.5"]["passed"], 16)


class DryRunTest(unittest.TestCase):
    def test_end_to_end_zero_spend(self):
        from router_bench import harness
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "dry.jsonl"
            rc = harness.main(["--dry-run", "--n", "1", "--routes", "tiny-code-fix,json-field-extract", "--out", str(out)])
            self.assertEqual(rc, 0)
            rows = [json.loads(l) for l in out.read_text().splitlines()]
            self.assertTrue(rows)
            self.assertTrue(all(r["status"] == "ok" and r["simulated"] for r in rows))
            self.assertEqual(sum(r["cost_usd"] or 0 for r in rows), 0)


if __name__ == "__main__":
    unittest.main()
