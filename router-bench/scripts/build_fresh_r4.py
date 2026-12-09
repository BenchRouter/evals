#!/usr/bin/env python3
"""Write holdout/r4/<task_dir>.json (fresh out-of-sample variants) and check them.

    python3 scripts/build_fresh_r4.py

Checks, all offline: every reference and formatting-only rewrite passes, every must-fail output fails with its
expected reason, no fresh prompt equals any route eval case (tasks/*/variants.json, including eval-only clones,
and .benchrouter/cases.<route>.json), and the closest word overlap with an eval prompt is reported per route.
The holdout files are never read by build_variants.py or gen_benchrouter_kit.py, so they stay out of every eval.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from build_variants import SLUGS, generic_outputs  # noqa: E402
from fresh_r4_01_10 import TASKS as T1  # noqa: E402
from fresh_r4_11_20 import TASKS as T2  # noqa: E402
from runner.task_eval import build_variant_messages, evaluate_variant, load_variants  # noqa: E402

OUT = ROOT / "holdout" / "r4"
PURPOSE = ("R4 out-of-sample live run: newly authored prompts for the same task contract. Not part of any route "
           "eval; do not add these to tasks/*/variants.json or upload them as eval cases.")


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def user_text(task: dict, tdir: Path, v: dict) -> str:
    return "\n".join(m["content"] for m in build_variant_messages(task, tdir, v) if m["role"] == "user")


def main() -> int:
    catalog = json.loads((ROOT / "tasks" / "catalog.json").read_text(encoding="utf-8"))
    builders = {**T1, **T2}
    OUT.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []
    rows = []
    for entry in catalog["tasks"]:
        d, tid = entry["dir"], entry["id"]
        tdir = ROOT / "tasks" / d
        task = json.loads((tdir / "task.json").read_text(encoding="utf-8"))
        if d not in builders:
            failures.append(f"{tid}: no fresh variants")
            continue
        variants = builders[d]()
        ids = [v["id"] for v in variants]
        if len(set(ids)) != len(ids) or len(ids) < 10:
            failures.append(f"{tid}: need >=10 unique variant ids, got {ids}")
        for v in variants:
            good, bad = generic_outputs(v)
            v["good_outputs"] = good
            v["bad_outputs"] = v["bad_outputs"] + bad
            v["holdout"] = "r4"
        eval_texts = [user_text(task, tdir, ev) for ev in load_variants(tdir)]
        cases_path = ROOT / ".benchrouter" / f"cases.{SLUGS[tid]}.json"
        for c in json.loads(cases_path.read_text(encoding="utf-8")):
            msgs = (c.get("input") or {}).get("messages") or c.get("messages") or []
            eval_texts.append("\n".join(m["content"] for m in msgs if m.get("role") == "user"))
        eval_words = [words(t) for t in eval_texts]
        max_jac = 0.0
        for v in variants:
            text = user_text(task, tdir, v)
            if text in eval_texts:
                failures.append(f"{tid}/{v['id']}: prompt is identical to an existing eval case")
            w = words(text)
            jac = max(len(w & e) / len(w | e) for e in eval_words)
            v["max_word_jaccard_vs_eval"] = round(jac, 3)
            max_jac = max(max_jac, jac)
            for g in [{"id": "reference", "output": v["reference_output"]}] + v["good_outputs"]:
                r = evaluate_variant(g["output"], task, tdir, v)
                if not r["passed"]:
                    failures.append(f"{tid}/{v['id']}/{g['id']}: expected PASS got {r['reason_code']} ({r['reason'][:160]})")
            for b in v["bad_outputs"]:
                r = evaluate_variant(b["output"], task, tdir, v)
                want = b.get("expect_reason")
                if r["passed"]:
                    failures.append(f"{tid}/{v['id']}/{b['id']}: expected FAIL but passed")
                elif want and r["reason_code"] != want:
                    failures.append(f"{tid}/{v['id']}/{b['id']}: expected reason {want} got {r['reason_code']} ({r['reason'][:120]})")
        (OUT / f"{d}.json").write_text(json.dumps({"task_id": tid, "route_id": entry["route_id"], "purpose": PURPOSE, "variants": variants},
                                                  indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        rows.append((tid, len(variants), sum(1 + len(v["good_outputs"]) for v in variants), sum(len(v["bad_outputs"]) for v in variants), max_jac))
    for tid, n, g, b, j in rows:
        print(f"{tid:32s} variants={n:2d} must-pass={g:3d} must-fail={b:3d} max-word-jaccard-vs-eval={j:.2f}")
    for f in failures:
        print("FAIL", f)
    print(f"\n{len(rows)} tasks, {sum(r[1] for r in rows)} fresh variants, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
