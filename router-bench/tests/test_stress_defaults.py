import json
import unittest
from pathlib import Path

from runner.run_stress import DEFAULT_N, build_parser

ROOT = Path(__file__).resolve().parents[1]
DESCRIPTION = ("Benchmark of 20 agentic LLM tasks ranked by complexity, from JSON field extraction up to multi-step "
               "tool missions. Each task is its own BenchRouter route with strict automated evals and is run 30 times, "
               "to measure pass rate and how much responses vary across the models that serve it.")


class StressDefaultsTest(unittest.TestCase):
    def test_default_runs_per_task(self):
        self.assertEqual(DEFAULT_N, 30)
        self.assertEqual(build_parser().parse_args([]).n, 30)
        self.assertEqual(build_parser().parse_args(["--runs", "7"]).n, 7)
        self.assertEqual(build_parser().parse_args(["--n", "7"]).n, 7)

    def test_six_runs_per_variant(self):
        catalog = json.loads((ROOT / "tasks" / "catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(DEFAULT_N for _ in catalog["tasks"]), 600)
        for t in catalog["tasks"]:
            self.assertEqual(DEFAULT_N % t["variants"], 0, t["id"])

    def test_readme_opens_with_description(self):
        lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        first_paragraph = next(line for line in lines[1:] if line.strip())
        self.assertEqual(first_paragraph, DESCRIPTION)


if __name__ == "__main__":
    unittest.main()
