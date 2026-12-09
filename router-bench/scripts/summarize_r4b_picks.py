"""Compare fixed zero-shot picks with the matching November 5 R4b jobs."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from summarize_r4 import ROOT, mcnemar_exact

sys.path.insert(0, str(ROOT))
from router_bench.pick_arms import PICK_ARMS, UNAVAILABLE_PICKS

BASELINE = ROOT / "holdout/r4b/results/r4b_20261105T172419Z.jsonl"


def read_jobs(path, arms):
    jobs = defaultdict(lambda: defaultdict(list))
    with path.open() as src:
        for line in src:
            if line.strip():
                row = json.loads(line)
                if row["arm"] in arms:
                    jobs[row["arm"]][row["route"], row["run_index"]].append(row)
    for arm, slots in jobs.items():
        for (route, i), attempts in slots.items():
            status = attempts[-1].get("status")
            if status not in ("ok", "unavailable"):
                sys.exit(f"FAIL premise: {path}: {arm}, {route}, run {i}: final status {status!r}")
    return jobs


def metrics(jobs):
    passed = sum(bool(attempts[-1].get("passed")) for attempts in jobs)
    cost = sum(row.get("cost_usd") or 0.0 for attempts in jobs for row in attempts)
    return {
        "jobs": len(jobs), "passed": passed, "total_cost_usd": cost,
        "cost_per_pass_usd": cost / passed if passed else None,
    }


def summarize(src, baseline):
    picks = read_jobs(src, PICK_ARMS)
    if not picks:
        raise ValueError(f"No fixed-pick jobs in {src}")
    bench = read_jobs(baseline, ("benchrouter",))["benchrouter"]
    result = {"source": src.name, "baseline": baseline.name, "arms": {}, "routes": {}}
    result["unavailable"] = [
        {"arm": arm, "route": route, "model": model, "status": "not measured"}
        for (arm, route), model in UNAVAILABLE_PICKS.items()
    ]
    for arm, jobs in picks.items():
        measured = defaultdict(list)
        for (route, i), attempts in sorted(jobs.items()):
            cell = result["routes"].setdefault(route, {})
            row = attempts[-1]
            if row["status"] == "unavailable":
                cell[arm] = {"status": "not measured", "model": row["routed_model"]}
                continue
            counterpart = bench.get((route, i))
            if not counterpart or counterpart[-1]["variant_id"] != row["variant_id"]:
                raise ValueError(f"No matching BenchRouter variant for {arm}, {route}, run {i}: {row['variant_id']}")
            measured[route].append((attempts, counterpart))

        cheaper, better = [], []
        for route, pairs in measured.items():
            arm_jobs, bench_jobs = zip(*pairs)
            a, b = metrics(arm_jobs), metrics(bench_jobs)
            only_pick = only_bench = 0
            for x, y in pairs:
                x_passed, y_passed = bool(x[-1].get("passed")), bool(y[-1].get("passed"))
                only_pick += x_passed and not y_passed
                only_bench += y_passed and not x_passed
            ac, bc = a["cost_per_pass_usd"], b["cost_per_pass_usd"]
            if ac is not None and bc is not None and ac < bc:
                cheaper.append(route)
            if a["passed"] > b["passed"]:
                better.append(route)
            result["routes"][route][arm] = {
                "status": "measured", "pick": a, "benchrouter": b,
                "pairs": len(pairs), "only_pick": only_pick, "only_benchrouter": only_bench,
                "mcnemar_exact_p": mcnemar_exact(only_bench, only_pick),
            }
        pairs = [pair for route_pairs in measured.values() for pair in route_pairs]
        result["arms"][arm] = {
            "pick": metrics([x for x, _ in pairs]),
            "benchrouter": metrics([y for _, y in pairs]),
            "routes_cheaper": cheaper,
            "routes_better": better,
        }
    return result


def display_cost(metrics):
    cost = metrics["cost_per_pass_usd"]
    return f"${cost:.8f}" if cost is not None else "n/a"


def display_passes(metrics):
    return f"{metrics['passed']}/{metrics['jobs']}"


def markdown(result):
    lines = [
        "# R4b fixed zero-shot picks", "",
        f"Sources are `{result['source']}` and `{result['baseline']}`. "
        "Each row uses matching routes, run indices, and variant IDs. "
        "The latest attempt determines pass or fail. Costs include all logged attempts for those jobs.", "",
        "| Pick arm | Pick passes | BenchRouter passes | Pick cost per pass | BenchRouter cost per pass | Cheaper routes | Better routes |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, row in result["arms"].items():
        a, b = row["pick"], row["benchrouter"]
        lines.append(f"| {arm} | {display_passes(a)} | {display_passes(b)} | {display_cost(a)} | "
                     f"{display_cost(b)} | {len(row['routes_cheaper'])} | {len(row['routes_better'])} |")
    lines += [
        "", "Cheaper means lower cost per pass when both arms have a pass. Better means more passes.", "",
        "| Route | Pick arm | Pick passes | BenchRouter passes | Pick cost per pass | BenchRouter cost per pass | Pairs | Only pick passes | Only BenchRouter passes | Exact sign test p |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for route, arms in sorted(result["routes"].items()):
        for arm, cell in arms.items():
            if cell["status"] == "not measured":
                lines.append(f"| {route} | {arm} | Not measured | | | | | | | |")
                continue
            a, b = cell["pick"], cell["benchrouter"]
            lines.append(f"| {route} | {arm} | {display_passes(a)} | {display_passes(b)} | {display_cost(a)} | "
                         f"{display_cost(b)} | {cell['pairs']} | {cell['only_pick']} | {cell['only_benchrouter']} | "
                         f"{cell['mcnemar_exact_p']:.3g} |")
    lines.append("")
    lines.extend(["Unavailable picks in the experiment configuration.", ""])
    for item in result["unavailable"]:
        lines.append(f"- {item['arm']} on {item['route']} was not measured. "
                     f"`{item['model']}` is unavailable on OpenRouter.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    args = parser.parse_args()
    result = summarize(args.source, args.baseline)
    stem = f"{args.source.stem}_summary"
    args.source.with_name(f"{stem}.json").write_text(json.dumps(result, indent=2) + "\n")
    args.source.with_name(f"{stem}.md").write_text(markdown(result))


if __name__ == "__main__":
    main()
