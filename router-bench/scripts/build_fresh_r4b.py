#!/usr/bin/env python3
"""Write holdout/r4b/<task_dir>.json (data-only holdout variants) and check them.

    python3 scripts/build_fresh_r4b.py

R4b tests the claim BenchRouter makes: a route's eval generalises to new inputs to the same prompt. Checks, all
offline: every variant's instruction is an eval instruction filled from its frame (r4b_frames.py), and the frame
filled with the eval's own slots reproduces that eval instruction; the system prompt and kind equal the eval
variant's; every eval instruction is used; no full user message equals any eval case or R4 prompt; every reference
and formatting-only rewrite passes; and every must-fail output fails with its expected reason.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

from build_fresh_r4 import user_text, words  # noqa: E402
from build_variants import SLUGS, generic_outputs  # noqa: E402
from fresh_r4b_01_10 import TASKS as T1  # noqa: E402
from fresh_r4b_11_20 import TASKS as T2  # noqa: E402
from r4b_frames import FRAMES, eval_variants, fill  # noqa: E402
from runner.task_eval import evaluate_variant, load_variants  # noqa: E402

OUT = ROOT / "holdout" / "r4b"
R4 = ROOT / "holdout" / "r4"
PURPOSE = ("R4b data-only holdout: each prompt is one of the route's eval instructions word for word, with new slot values "
           "and new attached files. Not part of any route eval; do not add these to tasks/*/variants.json or upload them as eval cases.")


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
        variants = builders[d]()
        ids = [v["id"] for v in variants]
        if len(set(ids)) != len(ids) or len(ids) != 10:
            failures.append(f"{tid}: need exactly 10 unique variant ids, got {ids}")
        evs = eval_variants(d)
        if set(FRAMES[d]) != set(evs):
            failures.append(f"{tid}: frames {sorted(FRAMES[d])} do not match eval variants {sorted(evs)}")
        for eid, (template, eval_slots) in FRAMES[d].items():
            if fill(template, eval_slots) != (evs[eid].get("user_prompt") or task["user_prompt"]):
                failures.append(f"{tid}/{eid}: frame does not reproduce the eval instruction")
        unused = set(evs) - {v["frame"]["eval_variant"] for v in variants}
        if unused:
            failures.append(f"{tid}: eval instructions with no R4b variant: {sorted(unused)}")
        eval_texts = [user_text(task, tdir, ev) for ev in load_variants(tdir)]
        cases_path = ROOT / ".benchrouter" / f"cases.{SLUGS[tid]}.json"
        for c in json.loads(cases_path.read_text(encoding="utf-8")):
            msgs = (c.get("input") or {}).get("messages") or c.get("messages") or []
            eval_texts.append("\n".join(m["content"] for m in msgs if m.get("role") == "user"))
        r4_texts = [user_text(task, tdir, v) for v in json.loads((R4 / f"{d}.json").read_text(encoding="utf-8"))["variants"]]
        eval_words = [words(t) for t in eval_texts]
        max_jac = 0.0
        for v in variants:
            good, bad = generic_outputs(v)
            v["good_outputs"] = good
            v["bad_outputs"] = v["bad_outputs"] + bad
            v["holdout"] = "r4b"
            ev = evs[v["frame"]["eval_variant"]]
            template, _ = FRAMES[d][ev["id"]]
            if (v.get("user_prompt") or task["user_prompt"]) != fill(template, v["frame"]["slots"]):
                failures.append(f"{tid}/{v['id']}: instruction is not its eval frame")
            if (v.get("system_prompt") or task["system_prompt"]) != (ev.get("system_prompt") or task["system_prompt"]):
                failures.append(f"{tid}/{v['id']}: system prompt differs from {ev['id']}")
            if v["kind"] != ev["kind"]:
                failures.append(f"{tid}/{v['id']}: kind {v['kind']} differs from {ev['id']} ({ev['kind']})")
            text = user_text(task, tdir, v)
            if text in eval_texts:
                failures.append(f"{tid}/{v['id']}: prompt is identical to an existing eval case")
            if text in r4_texts:
                failures.append(f"{tid}/{v['id']}: prompt is identical to an R4 prompt")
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
    print(f"\n{len(rows)} tasks, {sum(r[1] for r in rows)} R4b variants, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
