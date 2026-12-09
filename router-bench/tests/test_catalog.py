import json
import unittest
from pathlib import Path

from runner.run_suite import check_catalog

ROOT = Path(__file__).resolve().parents[1]
NS = "benchrouter-task-complexity-benchmark/"


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((ROOT / "tasks" / "catalog.json").read_text(encoding="utf-8"))

    def test_catalog_valid(self):
        self.assertEqual(check_catalog(self.catalog), [])

    def test_levels_tiers_and_routes(self):
        tasks = self.catalog["tasks"]
        self.assertEqual([t["complexity_level"] for t in tasks], list(range(1, 21)))
        for t in tasks:
            self.assertEqual(t["complexity_tier"], f"T{(t['complexity_level'] - 1) // 4 + 1}")
            self.assertTrue(t["route_id"].startswith(NS), t["route_id"])
            task = json.loads((ROOT / "tasks" / t["dir"] / "task.json").read_text(encoding="utf-8"))
            self.assertNotIn("elo", task)
            self.assertEqual(task["route_id"], t["route_id"])

    def test_reasoning_headroom(self):
        # grok-4.6 spends reasoning tokens that some upstreams count against max_tokens
        for t in self.catalog["tasks"]:
            task = json.loads((ROOT / "tasks" / t["dir"] / "task.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(task["max_tokens"], 2048, t["id"])

    def test_kit_manifest_matches_catalog(self):
        yml = (ROOT / ".benchrouter" / "benchrouter.yml").read_text(encoding="utf-8")
        for t in self.catalog["tasks"]:
            self.assertIn(t["route_id"], yml)
            slug = t["route_id"].split("/", 1)[1]
            for f in (f"cases.{slug}.json", f"scorer.{slug}.js", f"calibration.{slug}.json"):
                self.assertTrue((ROOT / ".benchrouter" / f).is_file(), f)


class NoEloWordingTest(unittest.TestCase):
    # COMPLEXITY.md documents the legacy mapping; run_task.py rejects the legacy field.
    ALLOW = {Path("docs/COMPLEXITY.md"), Path("tests/test_catalog.py"), Path("runner/run_task.py")}

    def test_no_elo_left(self):
        import re
        pat = re.compile(r"\belo\b|\bElo\b|\bELO\b")
        hits = []
        for p in ROOT.rglob("*"):
            rel = p.relative_to(ROOT)
            if not p.is_file() or rel.parts[0] in {".git", "node_modules", "results"} or "__pycache__" in rel.parts or rel in self.ALLOW:
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for n, line in enumerate(text.splitlines(), 1):
                if pat.search(line) and "benchrouter-skills-elo" not in line:
                    hits.append(f"{rel}:{n}: {line.strip()[:100]}")
        self.assertEqual(hits, [], "\n".join(hits[:40]))


if __name__ == "__main__":
    unittest.main()
