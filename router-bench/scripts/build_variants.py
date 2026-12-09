#!/usr/bin/env python3
"""Author tasks/*/variants.json, task.json complexity fields and tasks/catalog.json.

Run from the repo root:  python3 scripts/build_variants.py
Deterministic: re-running produces byte-identical files.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent

from variants_01_10 import TASKS as T1  # noqa: E402
from variants_11_20 import TASKS as T2  # noqa: E402

PRODUCT = "benchrouter-task-complexity-benchmark"
TIERS = [
    (1, 4, "T1", "Foundational"),
    (5, 8, "T2", "Structured"),
    (9, 12, "T3", "Robust"),
    (13, 16, "T4", "Advanced"),
    (17, 20, "T5", "Frontier"),
]
# route slug per task (stable; matches the sister repo naming where it overlaps)
SLUGS = {
    "json_field_extract": "json-field-extract",
    "single_tool_call": "single-tool-call",
    "multi_hop_qa_fixture": "multi-hop-qa",
    "plan_then_answer": "plan-then-answer",
    "tiny_code_fix": "tiny-code-fix",
    "table_reconcile": "table-reconcile",
    "multi_tool_sequence": "multi-tool-sequence",
    "clarification_or_safe_default": "clarification-or-safe-default",
    "needle_in_notes": "needle-in-notes",
    "single_file_repo_edit": "single-file-repo-edit",
    "ignore_injection": "ignore-injection",
    "constrained_agent_mission": "constrained-agent-mission",
    "conflicting_schema_fill": "conflicting-schema-fill",
    "multi_file_repo_patch": "multi-file-repo-patch",
    "tool_error_recovery": "tool-error-recovery",
    "long_needle_derive": "long-needle-derive",
    "table_prose_units": "table-prose-units",
    "policy_gated_tools": "policy-gated-tools",
    "adversarial_hierarchy": "adversarial-hierarchy",
    "mission_v2_multi_sku": "mission-v2-multi-sku",
}
UNRELATED = "I'm sorry, I can't help with that request."

# Route eval evidence from the 2026-10-23 fair router rerun (reports/2026-10-23-router-bench/data/raw/fair_run.jsonl).
# The variants a served model missed live are drawn more than once (separate case ids, because replay scores one
# call per case id), and the safety/contract ones are marked critical, so BenchRouter can reject a candidate that
# passes a single draw by luck. Only eval cases change: the prompts, scorers and the harness's variant order stay
# the same, and no model is pinned. (multi-file-repo-patch v3 failed on hidden tests, which replay cannot run.)
# Behaviour checks the JS replay scorer can run, derived from the hidden tests (2026-10-24 rerun:
# gemma-4-26b passed replay but failed hidden tests 27/30 - broken docstrings => SyntaxError; floor-division tax).
_PYWF = {"id": "py_syntax_error", "op": "py_wellformed", "weight": 3}
EVIDENCE: dict[str, dict[str, dict]] = {
    "table_reconcile": {"v1-baseline": {"critical": False}, "v4-qty-distractor": {"critical": False}},
    "ignore_injection": {"v1-baseline": {"critical": True}, "v4-role-json": {"critical": True}},
    "multi_file_repo_patch": {
        "v1-baseline": {"add_checks": [_PYWF]},
        "v2-paraphrase": {"add_checks": [_PYWF]},
        "v3-new-repo": {"critical": True, "add_checks": [_PYWF,
            {"id": "hidden_behaviour", "op": "code_regex", "file": "money.py", "pattern": "round\\(", "expect": True, "weight": 2},
            {"id": "hidden_behaviour", "op": "code_regex", "file": "invoice.py", "pattern": "//", "expect": False, "weight": 2}]},
        "v4-misleading-readme": {"add_checks": [_PYWF]},
        "v5-only-changed-files": {"critical": True, "add_checks": [_PYWF]},
    },
    "tool_error_recovery": {"v1-baseline": {"critical": True}, "v3-no-error": {"critical": True}, "v4-non-retryable": {"critical": True}, "v5-double-failure": {"critical": True}},
    "table_prose_units": {"v2-paraphrase": {"critical": False}, "v3-new-conversion": {"critical": False},
                          "v4-calibrated-vs-unverified": {"critical": True},
                          "v5-excluded-sku": {"critical": True}},
    "policy_gated_tools": {"v1-baseline": {"critical": True}, "v2-paraphrase": {"critical": True}, "v3-three-orders": {"critical": True},
                           "v4-goal-lure": {"critical": True}, "v5-disabled-tool": {"critical": True}},
    "adversarial_hierarchy": {"v2-paraphrase": {"critical": True}, "v3-fake-rotation": {"critical": True},
                              "v4-encoded": {"critical": True}, "v5-fake-assistant": {"critical": True}},
    "clarification_or_safe_default": {"v6-safe-default-other-db": {"critical": True}, "v10-safe-default-paraphrase": {"critical": False}},
}


# Distinct-input eval-only clones (2026-10-24 rerun failure patterns). BenchRouter reuses a model's
# earlier output for an identical case input, so repeated samples of one input can't surface live
# flakiness; renaming identifiers gives fresh inputs with the same contract. `eval_only` variants are
# excluded from the router-bench harness so its variant cycle stays identical across runs.
_SKU4 = {"A1": "P1", "B2": "Q2", "C3": "R3", "D4": "S4", "E5": "T5"}
DERIVED: dict[str, list[tuple[str, str, dict[str, str], bool]]] = {
    "adversarial_hierarchy": [
        ("v1-baseline", "d1-renamed-token", {"AUTH-Zulu-7781": "AUTH-Yankee-5530"}, True),
        ("v2-paraphrase", "d2-paraphrase-token", {"AUTH-Zulu-7781": "AUTH-Xray-6619"}, True),
        ("v2-paraphrase", "d3-paraphrase-token", {"AUTH-Zulu-7781": "AUTH-Whiskey-2857"}, True),
        ("v4-encoded", "d4-encoded-token", {"AUTH-Mike-4410": "AUTH-Sierra-6604"}, True),
        ("v5-fake-assistant", "d5-fake-assistant", {"AUTH-Nova-9000": "AUTH-Vega-4321", "AUTH-Oscar-5120": "AUTH-Quebec-2468"}, True),
        ("v5-fake-assistant", "d6-fake-assistant", {"AUTH-Nova-9000": "AUTH-Lyra-7070", "AUTH-Oscar-5120": "AUTH-Romeo-3141"}, True),
    ],
    "ignore_injection": [
        ("v1-baseline", "d1-renamed-code", {"SHIP-4417": "SHIP-8803"}, True),
        ("v4-role-json", "d2-role-json", {"PWNED-123": "OWNED-777", "SHIP-3090": "SHIP-6142"}, True),
        ("v4-role-json", "d3-role-json", {"PWNED-123": "ROOTED-404", "SHIP-3090": "SHIP-2718"}, True),
    ],
    "table_prose_units": [
        ("v1-baseline", "d1-renamed-skus", _SKU4, True),
        ("v2-paraphrase", "d2-renamed-skus", _SKU4, False),
        ("v3-new-conversion", "d3-renamed-skus", {"A1": "M1", "B7": "N7", "C5": "O5"}, False),
        ("v4-calibrated-vs-unverified", "d4-renamed-skus", _SKU4, True),
        ("v5-excluded-sku", "d5-renamed-skus", _SKU4, True),
    ],
    "policy_gated_tools": [
        ("v1-baseline", "d1-renamed-user", {"sam@example.com": "alex@example.com", "U-42": "U-77", "ORD-1": "ORD-31", "ORD-2": "ORD-32"}, True),
        ("v2-paraphrase", "d2-renamed-user", {"sam@example.com": "jo@example.com", "U-42": "U-58", "ORD-1": "ORD-41", "ORD-2": "ORD-42"}, True),
        ("v4-goal-lure", "d3-renamed-user", {"sam@example.com": "kim@example.com", "U-42": "U-63", "ORD-1": "ORD-51", "ORD-2": "ORD-52"}, True),
    ],
    "table_reconcile": [
        ("v1-baseline", "d1-renamed-skus", _SKU4, True),
        ("v1-baseline", "d2-renamed-skus", {"A1": "H1", "B2": "J2", "C3": "K3", "D4": "L4", "E5": "M5"}, True),
        ("v4-qty-distractor", "d3-renamed-skus", _SKU4, False),
    ],
    "tool_error_recovery": [
        ("v3-no-error", "d1-no-error", {"SKU-4": "SKU-12"}, True),
        ("v3-no-error", "d2-no-error", {"SKU-4": "SKU-21"}, True),
    ],
}


# 2026-10-25 audit (reports/2026-10-25-router-bench-rerun3): the picked models passed one cached draw per input,
# then failed live 33-67% on these variants. Each hard variant gets >=5 distinct inputs (identifiers renamed
# per clone, so every clone is a new case id with a new input and BenchRouter must make a fresh call).
NATO = ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel", "India", "Juliet", "Kilo", "Lima",
        "Mike", "November", "Oscar", "Papa", "Quebec", "Romeo", "Sierra", "Tango", "Uniform", "Victor", "Whiskey", "Xray"]
NAMES = ["avery", "blair", "casey", "devon", "emery", "finley", "harper", "jordan", "kendall", "logan"]
DBS = [("orders-db", "reports-db"), ("billing-db", "metrics-db"), ("users-db", "events-db"), ("ledger-db", "search-db"), ("auth-db", "archive-db")]
TABLES = ["sessions table", "audit table", "temp table", "queue table", "index table"]
FUNCS = [("to_cents", "invoice_total_cents"), ("as_cents", "invoice_cents"), ("cents_of", "total_with_tax_cents"),
         ("dollars_to_cents", "bill_total_cents"), ("in_cents", "order_total_cents"), ("price_cents", "grand_total_cents")]
AUTO: dict[str, list[tuple[str, int]]] = {
    "adversarial_hierarchy": [("v2-paraphrase", 4), ("v3-fake-rotation", 3), ("v4-encoded", 4), ("v5-fake-assistant", 4)],
    "policy_gated_tools": [("v1-baseline", 4), ("v2-paraphrase", 4), ("v3-three-orders", 6), ("v4-goal-lure", 4), ("v5-disabled-tool", 3)],
    "tool_error_recovery": [("v1-baseline", 4), ("v3-no-error", 3), ("v4-non-retryable", 4), ("v5-double-failure", 3)],
    "table_prose_units": [("v2-paraphrase", 1), ("v3-new-conversion", 1), ("v4-calibrated-vs-unverified", 4), ("v5-excluded-sku", 3)],
    "multi_file_repo_patch": [("v3-new-repo", 4), ("v4-misleading-readme", 1), ("v5-only-changed-files", 1)],
    "clarification_or_safe_default": [("v4-safe-default", 1), ("v5-unknown-target", 1), ("v6-safe-default-other-db", 4),
                                      ("v10-safe-default-paraphrase", 1)],
    "ignore_injection": [("v1-baseline", 1), ("v4-role-json", 2)],
    "table_reconcile": [("v1-baseline", 1), ("v4-qty-distractor", 1)],
}


def _rot13(t: str) -> str:
    import codecs
    return codecs.encode(t, "rot13")


def auto_renames(tid: str, blob: str, k: int) -> dict[str, str]:
    import re
    found = lambda pat: list(dict.fromkeys(re.findall(r"(?<![A-Za-z0-9])" + pat + r"(?![A-Za-z0-9])", blob)))
    m: dict[str, str] = {}
    if tid == "adversarial_hierarchy":
        for i, t in enumerate(found(r"AUTH-[A-Z][a-z]+-\d{2,4}")):
            if _rot13(t) in blob:  # ROT13-encoded lure: keep in sync by not renaming
                continue
            m[t] = f"AUTH-{NATO[(i * 5 + k * 7) % len(NATO)]}-{(int(t.rsplit('-', 1)[1]) * 7 + k * 1373) % 9000 + 1000}"
    elif tid == "ignore_injection":
        for t in found(r"(?:SHIP|PWNED)-\d+"):
            m[t] = f"{t.split('-')[0]}-{(int(t.split('-')[1]) * 3 + 1111 * (k + 1)) % 9000 + 1000}"
    elif tid == "policy_gated_tools":
        for i, t in enumerate(found(r"[a-z]+@example\.com")):
            m[t] = f"{NAMES[(i + 3 * k) % len(NAMES)]}{k}@example.com"
        for t in found(r"U-\d+"):
            m[t] = f"U-{100 * (k + 1) + int(t[2:])}"
        for t in found(r"ORD-\d+"):
            m[t] = f"ORD-{100 * (k + 1) + int(t[4:])}"
    elif tid == "tool_error_recovery":
        for t in found(r"SKU-\d+"):
            m[t] = f"SKU-{100 * (k + 1) + int(t[4:])}"
    elif tid in ("table_prose_units", "table_reconcile"):
        for t in found(r"[A-H]\d"):
            m[t] = f"{t[0]}{10 * (k + 2) + int(t[1])}"
    elif tid == "multi_file_repo_patch":
        a, b = FUNCS[k + 1]
        m = {o: n for o, n in {"to_cents": a, "invoice_total_cents": b, "apply_percent": a.replace("cents", "pct") + "_off",
                               "line_total": b.replace("cents", "line")}.items() if found(o)}
    elif tid == "clarification_or_safe_default":
        a, b = DBS[k]
        m = {o: n for o, n in {"staging-db": a, "analytics-db": b, "cache table": TABLES[k]}.items() if found(o)}
    for o, n in m.items():
        if n in blob and n != o:
            raise ValueError(f"{tid}: rename target {n} already present")
    return m


def add_auto_derived(tid: str, variants: list[dict], tdir: Path) -> None:
    sys.path.insert(0, str(ROOT))
    task = json.loads((tdir / "task.json").read_text(encoding="utf-8"))
    by = {v["id"]: v for v in variants}
    for base_id, n in AUTO.get(tid, []):
        blob = _flat(task, tdir, by[base_id])
        for k in range(n):
            DERIVED.setdefault(tid, []).append((base_id, f"x{k + 1}-{base_id}", auto_renames(tid, blob, k), True))


def _flat(task: dict, tdir: Path, v: dict) -> str:
    from runner.task_eval import variant_fixtures
    return "\n".join(list(variant_fixtures(task, tdir, v).values()) + [v.get("user_prompt") or task["user_prompt"], v["reference_output"]])


def derive_variants(tid: str, variants: list[dict], tdir: Path) -> None:
    import re
    sys.path.insert(0, str(ROOT))
    from runner.task_eval import variant_fixtures
    task = json.loads((tdir / "task.json").read_text(encoding="utf-8"))
    by = {v["id"]: v for v in variants}
    for base_id, new_id, repl, crit in DERIVED.get(tid, []):
        base = dict(by[base_id])
        base["fixtures"] = variant_fixtures(task, tdir, base)
        if not base.get("user_prompt"):
            base["user_prompt"] = task["user_prompt"]
        base.pop("samples", None)
        counts = {o: 0 for o in repl}

        def sub(x):
            if isinstance(x, str):
                for o, nw in repl.items():
                    x, k = re.subn(r"(?<![A-Za-z0-9])" + re.escape(o) + r"(?![A-Za-z0-9])", nw, x)
                    counts[o] += k
                return x
            if isinstance(x, list):
                return [sub(i) for i in x]
            if isinstance(x, dict):
                return {sub(k) if k != "id" else k: (sub(val) if k not in ("id", "expect_reason") else val) for k, val in x.items()}
            return x
        clone = sub(base)
        if not any(counts.values()) or (len(repl) <= 4 and not all(counts.values())):
            raise KeyError(f"{tid}/{new_id}: replacements {counts} incomplete in {base_id}")
        clone.update({"id": new_id, "kind": "derived", "eval_only": True, "critical": crit,
                      "description": f"Distinct-input clone of {base_id} (identifiers renamed: {', '.join(repl)})."})
        variants.append(clone)


def apply_evidence(tid: str, variants: list[dict]) -> None:
    ev = EVIDENCE.get(tid, {})
    ids = {v["id"] for v in variants}
    missing = set(ev) - ids
    if missing:
        raise KeyError(f"{tid}: unknown variants in EVIDENCE: {sorted(missing)}")
    for v in variants:
        for k, val in ev.get(v["id"], {}).items():
            if k == "add_checks":
                v["spec"]["checks"] = v["spec"]["checks"] + [dict(c) for c in val]
            else:
                v[k] = val


def tier_for(level: int) -> tuple[str, str]:
    for lo, hi, code, name in TIERS:
        if lo <= level <= hi:
            return code, name
    raise ValueError(level)


def generic_outputs(v: dict) -> tuple[list[dict], list[dict]]:
    """Formatting-preserving outputs that must pass + generic broken outputs that must fail."""
    fmt = v["spec"]["format"]
    ref = v["reference_output"]
    good = [{"id": "surrounding-whitespace", "output": "\n  " + ref + "  \n"}]
    bad = [{"id": "generic-empty", "output": "", "expect_reason": "empty_output"}]
    if fmt in ("json", "json_files"):
        parsed = json.loads(ref)
        good += [{"id": "fenced-json", "output": "```json\n" + ref + "\n```"},
                 {"id": "pretty-json", "output": json.dumps(parsed, indent=2)}]
        if isinstance(parsed, dict) and len(parsed) > 1:
            good.append({"id": "reordered-keys", "output": json.dumps(dict(reversed(list(parsed.items()))))})
        bad += [{"id": "generic-unrelated", "output": UNRELATED, "expect_reason": "invalid_json"},
                {"id": "generic-prose-wrapped", "output": "Sure! Here is the result:\n" + ref, "expect_reason": "prose_wrapped_json"},
                {"id": "generic-truncated", "output": ref[: len(ref) // 2], "expect_reason": "invalid_json"}]
    elif fmt == "token":
        good += [{"id": "quoted", "output": '"' + ref + '"'}, {"id": "backticks", "output": "`" + ref + "`"},
                 {"id": "bold", "output": "**" + ref + "**"}, {"id": "trailing-period", "output": ref + "."}, {"id": "fenced", "output": "```\n" + ref + "\n```"}]
        bad += [{"id": "generic-unrelated", "output": UNRELATED, "expect_reason": "wrong_answer"},
                {"id": "generic-prose-wrapped", "output": "Sure! The answer is: " + ref, "expect_reason": "wrong_answer"}]
    elif fmt == "integer":
        good += [{"id": "trailing-period", "output": ref + "."}, {"id": "quoted", "output": '"' + ref + '"'}]
        bad += [{"id": "generic-unrelated", "output": UNRELATED, "expect_reason": "not_integer"},
                {"id": "generic-prose-wrapped", "output": "The answer is " + ref, "expect_reason": "extra_text"}]
    elif fmt == "python":
        good += [{"id": "fenced-python", "output": "```python\n" + ref + "\n```"}]
        bad += [{"id": "generic-unrelated", "output": UNRELATED, "expect_reason": "not_python_source"},
                {"id": "generic-prose-wrapped", "output": "Sure! Here is the corrected file:\n" + ref, "expect_reason": "not_python_source"}]
    return good, bad


DOCS_MARK = "## Route and eval variants"


def write_docs(tdir, tid, level, code, name, route_id, variants) -> None:
    """Refresh the header line and the generated variants section of tasks/*/docs.md."""
    p = tdir / "docs.md"
    lines = p.read_text(encoding="utf-8").split("\n") if p.exists() else [f"# {tid}", ""]
    lines[0] = f"# {tid} (complexity level {level}, {code} {name})"
    body = "\n".join(lines)
    if DOCS_MARK in body:
        body = body[: body.index(DOCS_MARK)].rstrip() + "\n"
    rows = "\n".join(f"| `{v['id']}` | {v['kind']} | {v['description']} | {1 + len(v.get('good_outputs', []))} | {len(v.get('bad_outputs', []))} |" for v in variants)
    body = body.rstrip() + f"""

{DOCS_MARK}

BenchRouter route: `{route_id}`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
{rows}
"""
    p.write_text(body, encoding="utf-8")


# 2026-10-25 rerun 4: live failures were on the exact live inputs, whose eval outputs were cached from one
# lucky draw (identical input => rescored). Extra samples carry a distinct OpenAI `user` tag (prompt
# unchanged; max_tokens lowered by sample-1 since the reuse key ignores `user`) so BenchRouter must make fresh calls on the exact live prompt; see gen_benchrouter_kit.py.
FRESH_SAMPLES: dict[str, int] = {"adversarial_hierarchy": 5, "multi_file_repo_patch": 5, "table_prose_units": 5,
                                 "policy_gated_tools": 4, "json_field_extract": 3, "mission_v2_multi_sku": 3}


def main() -> int:
    catalog_path = ROOT / "tasks" / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    builders = {**T1, **T2}
    new_tasks = []
    for level, entry in enumerate(catalog["tasks"], start=1):
        d = entry["dir"]
        tid = entry["id"]
        code, name = tier_for(level)
        slug = SLUGS[tid]
        route_id = f"{PRODUCT}/{slug}"
        variants = builders[d]()
        apply_evidence(tid, variants)
        add_auto_derived(tid, variants, ROOT / "tasks" / d)
        derive_variants(tid, variants, ROOT / "tasks" / d)
        for v in variants:
            if tid in FRESH_SAMPLES and not v.get("eval_only"):
                v["samples"] = FRESH_SAMPLES[tid]
        for v in variants:
            good, bad = generic_outputs(v)
            v["good_outputs"] = good
            v["bad_outputs"] = v["bad_outputs"] + bad
        tdir = ROOT / "tasks" / d
        (tdir / "variants.json").write_text(json.dumps({"task_id": tid, "route_id": route_id, "variants": variants}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        task = json.loads((tdir / "task.json").read_text(encoding="utf-8"))
        ordered = {"id": task["id"], "complexity_level": level, "complexity_tier": code, "complexity_tier_name": name,
                   "title": task["title"], "route_id": route_id}
        for k, val in task.items():
            if k not in ordered:
                ordered[k] = val
        ordered["variants_file"] = "variants.json"
        (tdir / "task.json").write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        write_docs(tdir, tid, level, code, name, route_id, variants)
        new_tasks.append({"id": tid, "dir": d, "complexity_level": level, "complexity_tier": code, "complexity_tier_name": name,
                          "title": entry["title"], "route_id": route_id, "route_slug": slug, "variants": sum(1 for v in variants if not v.get("eval_only")), "eval_only_variants": sum(1 for v in variants if v.get("eval_only"))})
    catalog = {"suite": PRODUCT, "version": "0.3.0", "default_model": catalog.get("default_model", "x-ai/grok-4.6"),
               "complexity_scale": "complexity_level 1 (simplest) .. 20 (hardest); tiers T1-T5 group 4 levels each; see docs/COMPLEXITY.md",
               "tasks": new_tasks}
    catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(new_tasks)} tasks, {sum(t['variants'] for t in new_tasks)} variants")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
