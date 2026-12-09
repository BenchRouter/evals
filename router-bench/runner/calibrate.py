"""Local scorer calibration for every task variant (no network).

For each variant: the known-good reference and formatting-only rewrites must PASS;
every deliberately broken output must FAIL (with the expected reason code when one
is declared).  Usage:  python3 -m runner.calibrate [--task ID] [--verbose]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from runner.task_eval import TASKS_DIR, evaluate_variant, load_variants


def load_catalog() -> dict:
    return json.loads((TASKS_DIR / "catalog.json").read_text(encoding="utf-8"))


def calibrate(task_filter: str | None = None, verbose: bool = False) -> dict:
    report = {"tasks": [], "failures": []}
    for entry in load_catalog()["tasks"]:
        if task_filter and task_filter not in (entry["id"], entry["dir"]):
            continue
        tdir = TASKS_DIR / entry["dir"]
        task = json.loads((tdir / "task.json").read_text(encoding="utf-8"))
        counts = {"variants": 0, "good": 0, "bad": 0}
        for v in load_variants(tdir):
            counts["variants"] += 1
            goods = [{"id": "reference", "output": v["reference_output"]}] + v.get("good_outputs", [])
            for g in goods:
                counts["good"] += 1
                r = evaluate_variant(g["output"], task, tdir, v)
                if not r["passed"]:
                    report["failures"].append(f"{entry['id']}/{v['id']}/{g['id']}: expected PASS got {r['reason_code']} ({r['reason'][:160]})")
                elif verbose:
                    print(f"ok   {entry['id']}/{v['id']}/{g['id']} pass")
            for b in v.get("bad_outputs", []):
                counts["bad"] += 1
                r = evaluate_variant(b["output"], task, tdir, v)
                want = b.get("expect_reason")
                if r["passed"]:
                    report["failures"].append(f"{entry['id']}/{v['id']}/{b['id']}: expected FAIL but passed")
                elif want and r["reason_code"] != want:
                    report["failures"].append(f"{entry['id']}/{v['id']}/{b['id']}: expected reason {want} got {r['reason_code']} ({r['reason'][:120]})")
                elif verbose:
                    print(f"ok   {entry['id']}/{v['id']}/{b['id']} fail:{r['reason_code']} score={r['score']}")
        report["tasks"].append({"id": entry["id"], **counts})
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    rep = calibrate(args.task, args.verbose)
    for t in rep["tasks"]:
        print(f"{t['id']:32s} variants={t['variants']:2d} must-pass={t['good']:3d} must-fail={t['bad']:3d}")
    for f in rep["failures"]:
        print("FAIL", f)
    total_good = sum(t["good"] for t in rep["tasks"])
    total_bad = sum(t["bad"] for t in rep["tasks"])
    print(f"\n{len(rep['tasks'])} tasks, {sum(t['variants'] for t in rep['tasks'])} variants, {total_good} must-pass + {total_bad} must-fail fixtures, {len(rep['failures'])} calibration failures")
    return 1 if rep["failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
