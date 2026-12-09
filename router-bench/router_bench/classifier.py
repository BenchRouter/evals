"""Classifier-model router baseline, scored offline ($0) against BenchRouter's 2026-09-29 eval snapshot.

Arms:
- ``loo-rule@t``: cheapest list-price pool model whose pass rate on the *other* 19 tasks is >= t (leave-one-task-out,
  so the task being routed never informs its own pick). Falls back to the highest-prior model if none qualifies.
- Clef, Clef-flash and Jev picks from the Oct 1 audit (zero-shot, zero-shot without prices, few-shot leave-one-out,
  few-shot compact). The answer-in-context modes are excluded because they leak the answer.
- References: always-incumbent (grok-4.6), always-cheapest, and the oracle (BenchRouter's snapshot winner).

A pick "passes" when its snapshot pass_rate == 1 on that route (the audit definition).
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

from router_bench.pools import ROOT, RoutePool, load_pools

AUDIT_PICKS = ROOT / "reports" / "2026-10-01-clef-router-audit" / "data" / "picks_scored.json"
OUT_DIR = ROOT / "reports" / "2026-10-23-router-bench"
THRESHOLDS = (0.5, 0.6, 0.7, 0.8, 0.9)
AUDIT_MODES = ("zeroshot", "zeroshot_noprice", "fewshot_loo", "fewshot_compact")


def unit_price(pool: RoutePool, model: str) -> float:
    c = pool.cand(model)
    return (c.price_in + c.price_out) if c else float("inf")


def loo_priors(pools: dict[str, RoutePool]) -> dict[str, dict[str, float | None]]:
    """priors[route][model] = model's pass rate over the other routes it was evaluated on.

    A model never seen on another route gets the pooled pass rate of all 633 pairs (253/633), as in the Oct 1 audit
    (this reproduces its ``model_prior`` column exactly)."""
    out: dict[str, dict[str, float | None]] = {}
    all_pairs = [c.passed for o in pools.values() for c in o.candidates]
    fallback = sum(all_pairs) / len(all_pairs)
    for slug, pool in pools.items():
        out[slug] = {}
        for c in pool.candidates:
            others = [o.cand(c.model) for s, o in pools.items() if s != slug]
            seen = [x.passed for x in others if x is not None]
            out[slug][c.model] = (sum(seen) / len(seen)) if seen else fallback
    return out


def rule_pick(pool: RoutePool, prior: dict[str, float | None], t: float) -> str:
    ok = [m for m in pool.models if prior.get(m) is not None and prior[m] >= t]
    if ok:
        return min(ok, key=lambda m: (unit_price(pool, m), m))
    known = [m for m in pool.models if prior.get(m) is not None] or pool.models
    return max(known, key=lambda m: (prior.get(m) or 0.0, -unit_price(pool, m)))


def score_picks(pools: dict[str, RoutePool], picks: dict[str, str]) -> dict[str, Any]:
    rows, ratios, costs = [], [], []
    for slug, pool in sorted(pools.items(), key=lambda kv: kv[1].level):
        m = picks.get(slug)
        c = pool.cand(m) if m else None
        oc = pool.cand(pool.oracle)
        passed = bool(c and c.passed)
        ratio = (c.cost_call / oc.cost_call) if (c and oc and c.cost_call and oc.cost_call) else None
        if ratio is not None:
            ratios.append(ratio)
        if c and c.cost_call is not None:
            costs.append(c.cost_call)
        rows.append({"route": slug, "level": pool.level, "pick": m, "in_pool": c is not None, "passed": passed,
                     "oracle": pool.oracle, "oracle_hit": m == pool.oracle, "cost_call": c.cost_call if c else None,
                     "cost_ratio_vs_oracle": ratio})
    n = len(rows)
    passed = sum(r["passed"] for r in rows)
    mean_cost = statistics.mean(costs) if costs else None
    return {"n_routes": n, "passed": passed, "oracle_hits": sum(r["oracle_hit"] for r in rows),
            "not_in_pool": sum(not r["in_pool"] for r in rows),
            "median_cost_ratio_vs_oracle": statistics.median(ratios) if ratios else None,
            "mean_cost_per_call_usd": mean_cost,
            "cost_per_passing_route_usd": (sum(costs) / passed) if passed else None,
            "rows": rows}


def run(pools: dict[str, RoutePool] | None = None, audit_picks: Path = AUDIT_PICKS) -> dict[str, Any]:
    pools = pools or load_pools()
    pri = loo_priors(pools)
    arms: dict[str, dict[str, str]] = {}
    for t in THRESHOLDS:
        arms[f"loo-rule@{t:.1f}"] = {s: rule_pick(p, pri[s], t) for s, p in pools.items()}
    if audit_picks.is_file():
        for r in json.loads(audit_picks.read_text()):
            if r["mode"] in AUDIT_MODES:
                arms.setdefault(f"{r['model']}:{r['mode']}", {})[r["route"]] = r["pick"]
    arms["ref:always-incumbent"] = {s: p.incumbent for s, p in pools.items()}
    arms["ref:always-cheapest"] = {s: min(p.models, key=lambda m: (unit_price(p, m), m)) for s, p in pools.items()}
    arms["ref:oracle(benchrouter-snapshot)"] = {s: p.oracle for s, p in pools.items()}
    return {"source": "reports/2026-09-29-route-cards/data/routes_data.json (BenchRouter eval snapshot 2026-09-29) + "
                      "reports/2026-10-01-clef-router-audit/data/picks_scored.json",
            "pass_definition": "snapshot pass_rate == 1 for the picked model on that route",
            "arms": {name: score_picks(pools, picks) for name, picks in arms.items()}}


def fmt(x: float | None, spec: str) -> str:
    return "n/a" if x is None else format(x, spec)


def to_markdown(res: dict[str, Any]) -> str:
    lines = ["| Arm | Pick passed (of 20) | Oracle hit (of 20) | Median cost vs oracle | Mean cost per call (USD) | Cost per passing route (USD) | Picks outside pool |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, a in res["arms"].items():
        lines.append(f"| `{name}` | {a['passed']} | {a['oracle_hits']} | {fmt(a['median_cost_ratio_vs_oracle'], '.2f')}× | "
                     f"{fmt(a['mean_cost_per_call_usd'], '.6f')} | {fmt(a['cost_per_passing_route_usd'], '.6f')} | {a['not_in_pool']} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args(argv)
    res = run()
    (args.out_dir / "data").mkdir(parents=True, exist_ok=True)
    (args.out_dir / "data" / "offline_baseline.json").write_text(json.dumps(res, indent=1) + "\n")
    (args.out_dir / "offline_baseline.md").write_text("# Offline classifier baseline ($0, snapshot-scored)\n\n"
                                                       "Generated by `python3 -m router_bench.classifier`. Not a live run.\n\n" + to_markdown(res))
    print(to_markdown(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
