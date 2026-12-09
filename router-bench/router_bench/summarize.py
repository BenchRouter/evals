"""Summarise a router-bench JSONL into the report's metrics table.

    python3 -m router_bench.summarize results/router_bench/live_<stamp>.jsonl > reports/2026-10-23-router-bench/results.md
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path
from typing import Any

from runner.stress_summary import pct, wilson


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in rows:
        by[r["arm"]].append(r)
    out = {}
    for arm, rs in by.items():
        n = len(rs)
        k = sum(bool(r.get("passed")) for r in rs)
        lo, hi = wilson(k, n)
        costs = [r["cost_usd"] for r in rs if isinstance(r.get("cost_usd"), (int, float))]
        lat = [r["latency_s"] for r in rs if isinstance(r.get("latency_s"), (int, float))]
        ok = [r for r in rs if r.get("status") == "ok"]
        picks = collections.Counter(r.get("served_model") for r in ok)
        out[arm] = {"n": n, "passed": k, "pass_rate": k / n if n else None, "wilson95": [lo, hi],
                    "total_cost_usd": sum(costs), "cost_unknown_runs": n - len(costs),
                    "cost_per_run_usd": (sum(costs) / len(costs)) if costs else None,
                    "cost_per_passing_run_usd": (sum(costs) / k) if (k and costs) else None,
                    "p50_latency_s": pct(lat, 0.50), "p95_latency_s": pct(lat, 0.95),
                    "oracle_hit_rate": (sum(bool(r.get("oracle_hit")) for r in ok) / len(ok)) if ok else None,
                    "out_of_pool": sum(1 for r in ok if not r.get("in_pool")),
                    "errors": dict(collections.Counter(r["status"] for r in rs if r.get("status") != "ok")),
                    "top_picks": picks.most_common(5), "footnote": next((r.get("footnote") for r in rs if r.get("footnote")), None),
                    "simulated": any(r.get("simulated") for r in rs)}
    return out


def f(x: Any, spec: str) -> str:
    return "—" if x is None else format(x, spec)


def to_markdown(s: dict[str, Any]) -> str:
    sim = any(v["simulated"] for v in s.values())
    lines = []
    if sim:
        lines.append("> **SIMULATED (dry run): no network, answers synthesised from the snapshot. Not results.**\n")
    lines += ["| Arm | Pass (k/n) | Pass rate [95% Wilson] | Cost per run (USD) | Cost per passing run (USD) | p50 latency (s) | p95 latency (s) | Oracle-hit rate | Out of pool | Errors | Note |",
              "|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for arm, v in s.items():
        lines.append(f"| `{arm}` | {v['passed']}/{v['n']} | {f(v['pass_rate'], '.1%')} [{v['wilson95'][0]:.1%}, {v['wilson95'][1]:.1%}] | "
                     f"{f(v['cost_per_run_usd'], '.6f')} | {f(v['cost_per_passing_run_usd'], '.6f')} | {f(v['p50_latency_s'], '.2f')} | "
                     f"{f(v['p95_latency_s'], '.2f')} | {f(v['oracle_hit_rate'], '.1%')} | {v['out_of_pool']} | "
                     f"{', '.join(f'{k}:{c}' for k, c in v['errors'].items()) or '—'} | {v['footnote'] or ''} |")
    lines += ["", "**Top picks per arm**", ""]
    for arm, v in s.items():
        lines.append(f"- `{arm}`: " + ", ".join(f"{m} ×{c}" for m, c in v["top_picks"]))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl", type=Path)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rows = [json.loads(l) for l in a.jsonl.read_text().splitlines() if l.strip()]
    s = summarize(rows)
    print(json.dumps(s, indent=1) if a.json else to_markdown(s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
