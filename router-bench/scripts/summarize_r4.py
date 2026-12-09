"""Summarise an R4 or R4b holdout run: every arm on the same out-of-sample prompts.

    python3 scripts/summarize_r4.py results/router_bench/r4_<stamp>.jsonl          # -> holdout/r4/results/summary.{json,md}
    python3 scripts/summarize_r4.py holdout/r4b/results/r4b_<stamp>.jsonl r4b     # -> holdout/r4b/results/summary.{json,md}

A job is (arm, route, run_index). The latest row per job is its result; earlier rows for the same job are attempts that
ended in an error and were re-run with --resume. Every row is counted in the attempt log, none is dropped. Both sets
use the R4 pool file (holdout/r4/pools.json).
"""
from __future__ import annotations

import collections
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARMS = ["benchrouter", "openrouter-auto:low", "openrouter-auto:max"]
SETS = {
    "r4": ("# R4: fresh out-of-sample prompts, all arms", "fresh variants (in no eval)"),
    "r4b": ("# R4b: data-only holdout (eval instructions word for word, new data), all arms",
            "data-only variants (an eval instruction word for word with new slot values and files; in no eval)"),
}


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if not n:
        return (math.nan, math.nan)
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def main() -> int:
    src = Path(sys.argv[1])
    name = sys.argv[2] if len(sys.argv) > 2 else "r4"
    title, what = SETS[name]
    out = ROOT / "holdout" / name / "results"
    rows = [json.loads(l) for l in src.read_text().splitlines() if l.strip()]
    final: dict[tuple, dict] = {}
    for r in rows:
        final[(r["arm"], r["route"], r["run_index"])] = r
    pools = json.loads((ROOT / "holdout" / "r4" / "pools.json").read_text())
    res: dict = {"source": src.name, "rows": len(rows), "jobs": len(final), "arms": {}, "paired": {}, "routes": {}}
    for arm in ARMS:
        rs = [r for k, r in final.items() if k[0] == arm]
        ok = [r for r in rs if r["status"] == "ok"]
        k = sum(bool(r.get("passed")) for r in rs)
        cost = sum(r.get("cost_usd") or 0 for r in rows if r["arm"] == arm)
        lo, hi = wilson(k, len(rs))
        res["arms"][arm] = {
            "jobs": len(rs), "passed": k, "pass_rate": k / len(rs) if rs else None, "wilson95": [lo, hi],
            "final_errors": dict(collections.Counter(r["status"] for r in rs if r["status"] != "ok")),
            "error_rows_in_log": sum(1 for r in rows if r["arm"] == arm and r["status"] != "ok"),
            "transport_retries": sum(r.get("transport_retries") or 0 for r in rows if r["arm"] == arm),
            "total_cost_usd": cost, "cost_per_job_usd": cost / len(rs) if rs else None,
            "cost_per_pass_usd": cost / k if k else None,
            "out_of_pool": collections.Counter(r.get("served_model") for r in ok if not r.get("in_pool")).most_common(),
            "served": collections.Counter(r.get("served_model") for r in ok).most_common(),
            "fail_reasons": collections.Counter(r.get("reason_code") for r in ok if not r.get("passed")).most_common()}
    res["non_ok_rows"] = dict(collections.Counter(r["status"] for r in rows if r["status"] != "ok"))
    res["non_ok_rows_cost_usd"] = sum(r.get("cost_usd") or 0 for r in rows if r["status"] != "ok")
    empty = [r for r in final.values() if r.get("reason_code") == "empty_output"]
    res["empty_output"] = {"jobs": len(empty), "finish_length": sum(r.get("finish_reason") == "length" for r in empty),
                           "by_arm": dict(collections.Counter(r["arm"] for r in empty))}
    res["paired_answered"] = {}
    for other in ARMS[1:]:
        for key, answered_only in (("paired", False), ("paired_answered", True)):
            b = c = n = 0
            for (arm, route, i), r in final.items():
                if arm != "benchrouter" or (other, route, i) not in final:
                    continue
                o = final[(other, route, i)]
                if answered_only and "empty_output" in (r.get("reason_code"), o.get("reason_code")):
                    continue
                x, y = bool(r.get("passed")), bool(o.get("passed"))
                n += 1
                b += x and not y
                c += y and not x
            res[key][f"benchrouter vs {other}"] = {"pairs": n, "only_benchrouter": b, f"only_{other}": c,
                                                  "mcnemar_exact_p": mcnemar_exact(b, c)}
    for route in sorted({k[1] for k in final}):
        cell = {}
        for arm in ARMS:
            rs = [r for k, r in final.items() if k[0] == arm and k[1] == route]
            cell[arm] = {"passed": sum(bool(r.get("passed")) for r in rs), "jobs": len(rs),
                         "cost_usd": sum(r.get("cost_usd") or 0 for r in rows if r["arm"] == arm and r["route"] == route),
                         "served": collections.Counter(r.get("served_model") for r in rs if r["status"] == "ok").most_common(3)}
        res["routes"][route] = {"benchrouter_best": pools["routes"].get(route, {}).get("benchrouter_best"), **cell}
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(res, indent=1) + "\n")

    L = [title, "",
         f"Source `{src.name}`: {res['jobs']} jobs, {res['rows']} rows in the attempt log. Each of the 20 routes ran 10 {what} "
         "3 times per arm. A job that never returned an answer counts as a fail for its arm.", "",
         "| Arm | Pass / jobs | Pass rate (95% Wilson) | Total cost | Cost per pass | Out-of-pool serves | Final errors | Error rows in log | Transport retries |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in ARMS:
        a = res["arms"][arm]
        oop = sum(n for _, n in a["out_of_pool"])
        L.append(f"| {arm} | {a['passed']} / {a['jobs']} | {a['pass_rate']:.1%} ({a['wilson95'][0]:.1%}–{a['wilson95'][1]:.1%}) | "
                 f"${a['total_cost_usd']:.4f} | ${(a['cost_per_pass_usd'] or 0):.6f} | {oop} | {sum(a['final_errors'].values())} | "
                 f"{a['error_rows_in_log']} | {a['transport_retries']} |")
    L += ["", "Paired on the same route, run and prompt (exact McNemar):", "",
          "| Comparison | Pairs | Only BenchRouter passes | Only other passes | p |", "|---|---:|---:|---:|---:|"]
    for name, p in res["paired"].items():
        other = name.split(" vs ")[1]
        L.append(f"| {name} | {p['pairs']} | {p['only_benchrouter']} | {p[f'only_{other}']} | {p['mcnemar_exact_p']:.3g} |")
    e = res["empty_output"]
    L += ["", f"The same comparison without pairs where either side returned no answer (`empty_output`: {e['jobs']} jobs, "
          + ", ".join(f"{a} ×{n}" for a, n in e["by_arm"].items()) + f"; {e['finish_length']} of them stopped on length "
          "at the route's `max_tokens`). Every arm gets the same `max_tokens`, so an empty answer is a real fail on the "
          "route; this table shows how much of the gap it explains:", "",
          "| Comparison | Pairs | Only BenchRouter passes | Only other passes | p |", "|---|---:|---:|---:|---:|"]
    for name, p in res["paired_answered"].items():
        other = name.split(" vs ")[1]
        L.append(f"| {name} | {p['pairs']} | {p['only_benchrouter']} | {p[f'only_{other}']} | {p['mcnemar_exact_p']:.3g} |")
    if res["non_ok_rows"]:
        L += ["", "Non-ok rows in the attempt log, by status: " +
              ", ".join(f"{s} ×{n}" for s, n in res["non_ok_rows"].items()) +
              f" (cost ${res['non_ok_rows_cost_usd']:.4f}). Each was re-run with --resume; the latest row per job is its result."]
    L += ["", "Per route, passes out of 30 and cost:", "",
          "| Route | BenchRouter best (pool) | " + " | ".join(ARMS) + " |", "|---|---|" + "---:|" * len(ARMS)]
    for route, r in res["routes"].items():
        L.append(f"| {route} | {r['benchrouter_best']} | " + " | ".join(
            f"{r[a]['passed']}/{r[a]['jobs']} (${r[a]['cost_usd']:.4f})" for a in ARMS) + " |")
    L += ["", "Most-served models and fail reasons per arm:", ""]
    for arm in ARMS:
        a = res["arms"][arm]
        L.append(f"- **{arm}** served: " + ", ".join(f"{m} ×{n}" for m, n in a["served"][:6]) +
                 ". Fail reasons: " + (", ".join(f"{m} ×{n}" for m, n in a["fail_reasons"][:6]) or "none") +
                 (". Out of pool: " + ", ".join(f"{m} ×{n}" for m, n in a["out_of_pool"]) if a["out_of_pool"] else "") + ".")
    (out / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:14]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
