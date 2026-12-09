"""Summarize a stress-run JSONL into per-task variance statistics (JSON + Markdown).

    python3 -m runner.stress_summary results/stress_30x_<stamp>.jsonl [--out-dir DIR]

Per task: runs, passes, pass rate with Wilson 95% CI, mean score, score stddev
(population), distinct normalized answers (answer_key) and distinct final answers,
failure-reason histogram, served-model mix (with per-model pass rate), latency
mean/p50/p95, mean tokens, cost, per-variant pass rates, and every failure attributed to
its served model with variant, reason code and a short output excerpt (to separate eval
bugs from model failures).  Served models with any failure on a task are listed as
disqualified for that task, pending a check that the failure is not an eval bug.  Transport/HTTP/runner
errors are reported separately and excluded from model pass-rate denominators.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


EXCERPT_CHARS = 160


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    i = min(len(s) - 1, max(0, int(math.ceil(q * len(s))) - 1))
    return s[i]


def excerpt(text: Any, limit: int = EXCERPT_CHARS) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[: limit - 1] + "…"


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_task[r["task_id"]].append(r)
    tasks = []
    for tid, rs in sorted(by_task.items(), key=lambda kv: kv[1][0]["complexity_level"]):
        ok = [r for r in rs if r.get("status") == "ok"]
        errs = Counter(r.get("reason_code") for r in rs if r.get("status") != "ok")
        k = sum(1 for r in ok if r["passed"])
        n = len(ok)
        lo, hi = wilson(k, n)
        scores = [float(r.get("score") or 0) for r in ok]
        lat = [float(r["latency_s"]) for r in ok if r.get("latency_s") is not None]
        models = Counter(r.get("served_model") or "unknown" for r in ok)
        model_pass = {m: sum(1 for r in ok if (r.get("served_model") or "unknown") == m and r["passed"]) for m in models}
        variants: dict[str, dict[str, int]] = defaultdict(lambda: {"n": 0, "passed": 0})
        for r in ok:
            variants[r["variant_id"]]["n"] += 1
            variants[r["variant_id"]]["passed"] += int(r["passed"])
        fails = Counter(r["reason_code"] for r in ok if not r["passed"])
        costs = [float(r["cost_usd"]) for r in rs if isinstance(r.get("cost_usd"), (int, float))]
        failures = [{"served_model": r.get("served_model") or "unknown", "variant_id": r["variant_id"], "run_index": r.get("run_index"),
                     "reason_code": r.get("reason_code"), "reason": (r.get("reason") or "")[:200], "finish_reason": r.get("finish_reason"),
                     "completion_tokens": r.get("completion_tokens"), "excerpt": excerpt(r.get("output_head"))}
                    for r in sorted(ok, key=lambda r: r.get("run_index") or 0) if not r["passed"]]
        tasks.append({
            "task_id": tid,
            "complexity_level": rs[0]["complexity_level"],
            "complexity_tier": rs[0].get("complexity_tier"),
            "route_id": rs[0].get("route_id"),
            "runs": len(rs),
            "model_runs": n,
            "passed": k,
            "pass_rate": round(k / n, 4) if n else None,
            "ci95": [round(lo, 4), round(hi, 4)],
            "mean_score": round(statistics.fmean(scores), 4) if scores else None,
            "score_stddev": round(statistics.pstdev(scores), 4) if len(scores) > 1 else 0.0,
            "distinct_answers": len({r.get("answer_key") for r in ok}),
            "distinct_answers_per_variant_mean": round(statistics.fmean([len({r.get("answer_key") for r in ok if r["variant_id"] == v}) for v in variants]), 2) if variants else None,
            "distinct_final_answers": len({json.dumps(r.get("final_answer"), sort_keys=True) for r in ok}),
            "failure_reasons": dict(fails.most_common()),
            "errors": dict(errs),
            "served_models": dict(models.most_common()),
            "served_model_pass_rate": {m: round(model_pass[m] / c, 4) for m, c in models.items()},
            "served_model_failures": {m: c - model_pass[m] for m, c in models.items()},
            "disqualified_models": sorted(m for m, c in models.items() if model_pass[m] < c),
            "failures": failures,
            "truncated_failures": sum(1 for f in failures if f["finish_reason"] == "length"),
            "latency_mean_s": round(statistics.fmean(lat), 3) if lat else None,
            "latency_p50_s": pct(lat, 0.5),
            "latency_p95_s": pct(lat, 0.95),
            "mean_prompt_tokens": round(statistics.fmean([r["prompt_tokens"] for r in ok if r.get("prompt_tokens") is not None]), 1) if any(r.get("prompt_tokens") is not None for r in ok) else None,
            "mean_completion_tokens": round(statistics.fmean([r["completion_tokens"] for r in ok if r.get("completion_tokens") is not None]), 1) if any(r.get("completion_tokens") is not None for r in ok) else None,
            "cost_usd": round(sum(costs), 6),
            "cost_sources": dict(Counter(r.get("cost_source") for r in ok)),
            "variants": {v: {**c, "pass_rate": round(c["passed"] / c["n"], 4)} for v, c in sorted(variants.items())},
        })
    ok_all = [r for r in rows if r.get("status") == "ok"]
    k_all = sum(1 for r in ok_all if r["passed"])
    return {
        "total_runs": len(rows),
        "model_runs": len(ok_all),
        "passed": k_all,
        "pass_rate": round(k_all / len(ok_all), 4) if ok_all else None,
        "errors": dict(Counter(r.get("reason_code") for r in rows if r.get("status") != "ok")),
        "total_cost_usd": round(sum(float(r.get("cost_usd") or 0) for r in rows), 4),
        "total_prompt_tokens": sum(int(r.get("prompt_tokens") or 0) for r in rows),
        "total_completion_tokens": sum(int(r.get("completion_tokens") or 0) for r in rows),
        "served_models": dict(Counter(r.get("served_model") or "unknown" for r in ok_all).most_common()),
        "first_ts": min((r["ts"] for r in rows if r.get("ts")), default=None),
        "last_ts": max((r["ts"] for r in rows if r.get("ts")), default=None),
        "tasks": tasks,
    }


def to_markdown(s: dict[str, Any], title: str) -> str:
    L = [f"# {title}", "",
         f"- Runs: **{s['total_runs']}** ({s['model_runs']} with a model response; errors: {s['errors'] or 'none'})",
         f"- Passed: **{s['passed']} / {s['model_runs']}** ({(s['pass_rate'] or 0) * 100:.1f}%)",
         f"- Cost: **${s['total_cost_usd']:.4f}** ({s['total_prompt_tokens']:,} prompt + {s['total_completion_tokens']:,} completion tokens)",
         f"- Window (UTC): {s['first_ts']} → {s['last_ts']}", "",
         "| L | tier | task | pass | 95% CI | mean score | score σ | distinct answers (all / per-variant avg) | distinct finals | top failure reasons | served models | mean latency s (p95) | cost $ |",
         "|---|------|------|------|--------|-----------|---------|------|------|------|------|------|------|"]
    for t in s["tasks"]:
        fails = ", ".join(f"{k}×{v}" for k, v in list(t["failure_reasons"].items())[:3]) or "—"
        if t["errors"]:
            fails += " · errors: " + ", ".join(f"{k}×{v}" for k, v in t["errors"].items())
        models = ", ".join(f"{m} ({c}, {t['served_model_pass_rate'][m] * 100:.0f}% pass)" for m, c in list(t["served_models"].items())[:3])
        L.append(f"| {t['complexity_level']} | {t['complexity_tier']} | `{t['task_id']}` | {t['passed']}/{t['model_runs']} ({(t['pass_rate'] or 0) * 100:.0f}%) | "
                 f"{t['ci95'][0] * 100:.0f}–{t['ci95'][1] * 100:.0f}% | {t['mean_score']} | {t['score_stddev']} | {t['distinct_answers']} / {t['distinct_answers_per_variant_mean']} | "
                 f"{t['distinct_final_answers']} | {fails} | {models} | {t['latency_mean_s']} ({t['latency_p95_s']}) | {t['cost_usd']:.4f} |")
    L += ["", "## Per-variant pass rates", ""]
    for t in s["tasks"]:
        parts = ", ".join(f"{v} {c['passed']}/{c['n']}" for v, c in t["variants"].items())
        L.append(f"- L{t['complexity_level']} `{t['task_id']}`: {parts}")
    L += ["", "## Failures (attributed to the served model)", "",
          "Any failure disqualifies that served model for that task, unless review shows the eval was wrong.", ""]
    any_fail = False
    for t in s["tasks"]:
        if not t["failures"]:
            continue
        any_fail = True
        dq = ", ".join(f"{m} ({t['served_model_failures'][m]} fail)" for m in t["disqualified_models"])
        L += [f"### L{t['complexity_level']} `{t['task_id']}`: {len(t['failures'])} failure(s); disqualified: {dq}", "",
              "| run | variant | served model | reason code | finish | output excerpt |", "|---|---|---|---|---|---|"]
        for f in t["failures"]:
            ex = f["excerpt"].replace("|", "\\|")
            L.append(f"| {f['run_index']} | {f['variant_id']} | {f['served_model']} | `{f['reason_code']}` | {f['finish_reason'] or '-'} | `{ex}` |")
        L.append("")
    if not any_fail:
        L += ["None.", ""]
    L += ["", "Pass-rate CI is the Wilson score interval. Score σ is the population standard deviation of the per-run partial-credit score (0..1). "
          "`distinct answers` counts distinct normalized outputs (formatting-insensitive answer_key); `distinct finals` counts distinct values of the task's final-answer field.", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--title", default="Task-complexity stress run")
    args = ap.parse_args(argv)
    p = Path(args.jsonl)
    rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    s = summarize(rows)
    out = Path(args.out_dir) if args.out_dir else p.parent
    out.mkdir(parents=True, exist_ok=True)
    stem = p.stem
    (out / f"{stem}.summary.json").write_text(json.dumps(s, indent=2) + "\n", encoding="utf-8")
    (out / f"{stem}.summary.md").write_text(to_markdown(s, args.title) + "\n", encoding="utf-8")
    print(to_markdown(s, args.title))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
