"""Python (runner/scoring.py) and JS (benchmark/scorer_lib.js) must agree on every fixture.

Python-only hidden-test execution (py_exec) is outside the shared spec, so fixtures whose
expected reason is `hidden_tests_failed` are compared on the static spec only.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from runner.scoring import score_output

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(shutil.which("node") is None, "node not installed")
class ScorerParityTest(unittest.TestCase):
    def test_python_and_js_agree(self):
        items, labels = [], []
        for vf in sorted((ROOT / "tasks").glob("*/variants.json")):
            data = json.loads(vf.read_text(encoding="utf-8"))
            for v in data["variants"]:
                outs = [("reference", v["reference_output"])]
                outs += [(g["id"], g["output"]) for g in v.get("good_outputs", [])]
                outs += [(b["id"], b["output"]) for b in v.get("bad_outputs", [])]
                for oid, o in outs:
                    items.append({"output": o, "spec": v["spec"]})
                    labels.append(f"{data['task_id']}/{v['id']}/{oid}")
        self.assertGreater(len(items), 1000)
        proc = subprocess.run(["node", str(ROOT / "tests" / "parity_harness.js")], input=json.dumps(items),
                              capture_output=True, text=True, check=True, cwd=ROOT)
        js = json.loads(proc.stdout)
        mismatches = []
        for label, it, j in zip(labels, items, js):
            p = score_output(it["output"], it["spec"])
            if bool(p["passed"]) != j["pass"] or (not p["passed"] and p["reason_code"] != j["reason_code"]):
                mismatches.append(f"{label}: py={p['passed']}/{p['reason_code']} js={j['pass']}/{j['reason_code']}")
        self.assertEqual(mismatches, [], "\n".join(mismatches[:30]))


if __name__ == "__main__":
    unittest.main()
