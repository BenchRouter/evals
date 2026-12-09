"""Compare per-call learned routing with the archived R4b arms on matched jobs."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from math import fsum
from pathlib import Path

from summarize_r4 import ARMS as BASELINE_ARMS
from summarize_r4 import ROOT, mcnemar_exact, wilson

sys.path.insert(0, str(ROOT))
from router_bench.decision_costs import answer_call_cost, decision_cost_parts
from router_bench.learned_runs import CLEF_PRICE_PER_M

BASELINE = ROOT / "holdout/r4b/results/r4b_20261105T172419Z.jsonl"
ROUTER_ARMS = ("router:jev", "router:clef", "router:clef-flash")
ROUTER_FAILURES = {"router_error", "router_invalid_choice"}
BASELINE_FINAL = {"ok", "unavailable"}
ROUTER_FINAL = ("ok", "router_error", "router_invalid_choice", "unavailable")


def read_jobs(path, arms, valid_final):
    jobs = defaultdict(lambda: defaultdict(list))
    with path.open() as src:
        for line in src:
            if line.strip():
                row = json.loads(line)
                if row["arm"] in arms:
                    jobs[row["arm"]][row["route"], row["run_index"]].append(row)
    by_variant = {}
    for arm, slots in jobs.items():
        by_variant[arm] = {}
        for (route, i), attempts in slots.items():
            final = attempts[-1]
            status, variant = final.get("status"), final["variant_id"]
            if status not in valid_final:
                sys.exit(f"FAIL premise: {path}: {arm}, {route}, run {i}: final status {status!r}")
            if any(row["variant_id"] != variant for row in attempts):
                sys.exit(f"FAIL premise: {path}: {arm}, {route}, run {i}: variant changed between attempts")
            by_variant[arm][route, i, variant] = attempts
    return by_variant


def cost_totals(jobs, learned):
    reported_router_costs, estimated_router_costs, call_costs = [], [], []
    unknown_router = unknown_call = 0
    for attempts in jobs:
        for row in attempts:
            status = row["status"]
            estimate = None
            if learned:
                router, estimate = decision_cost_parts(row)
                call = answer_call_cost(row)
                # Transport retries are not logged as rows in any arm, so they are treated alike.
            else:
                router = row.get("router_fee_usd") or 0.0
                total = row.get("cost_usd")
                call = total - router if total is not None else None
                if call is None and status in {"unavailable", "budget_abort"}:
                    call = 0.0
            unknown_router += router is None and estimate is None
            unknown_call += call is None
            if estimate is not None:
                estimated_router_costs.append(estimate)
            else:
                reported_router_costs.append(router if router is not None else row.get("router_known_cost_usd") or 0.0)
            call_costs.append(call if call is not None else 0.0)
    reported_router, estimated_router, call = map(fsum, (reported_router_costs, estimated_router_costs, call_costs))
    router = reported_router + estimated_router
    return {
        "reported_router_cost_usd": reported_router, "estimated_router_cost_usd": estimated_router,
        "estimated_router_cost_attempts": len(estimated_router_costs),
        "reported_call_cost_usd": call, "reported_total_cost_usd": reported_router + call,
        "accounted_total_cost_usd": router + call,
        "router_cost_usd": None if unknown_router else router,
        "call_cost_usd": None if unknown_call else call,
        "total_cost_usd": None if unknown_router or unknown_call else router + call,
        "unknown_router_cost_attempts": unknown_router, "unknown_call_cost_attempts": unknown_call,
    }


def metrics(jobs, learned):
    final = [attempts[-1] for attempts in jobs]
    n = len(final)
    passed = sum(row["status"] == "ok" and bool(row["passed"]) for row in final)
    cost = cost_totals(jobs, learned)
    total, call = cost["total_cost_usd"], cost["call_cost_usd"]
    return {
        "jobs": n, "passed": passed, "pass_rate": passed / n, "wilson95": wilson(passed, n), **cost,
        "cost_per_pass_usd": total / passed if total is not None and passed else None,
        "call_cost_per_pass_usd": call / passed if call is not None and passed else None,
        "final_statuses": dict(Counter(row["status"] for row in final)),
        "most_chosen_models": Counter(
            row["routed_model"] for row in final
            if learned and row.get("routed_model") and row["status"] != "router_invalid_choice"
        ).most_common(),
    }


def compare(routes, arm):
    bench_more, bench_fewer, bench_cheaper, other_cheaper, cost_comparable = [], [], [], [], []
    bench_call_cheaper, other_call_cheaper, call_cost_comparable = [], [], []
    for route, arms in routes.items():
        bench, other = arms["benchrouter"], arms[arm]
        if bench["passed"] > other["passed"]:
            bench_more.append(route)
        elif bench["passed"] < other["passed"]:
            bench_fewer.append(route)
        for field, br, op, comparable in (
            ("cost_per_pass_usd", bench_cheaper, other_cheaper, cost_comparable),
            ("call_cost_per_pass_usd", bench_call_cheaper, other_call_cheaper, call_cost_comparable),
        ):
            b, o = bench[field], other[field]
            if b is not None and o is not None:
                comparable.append(route)
                if b < o:
                    br.append(route)
                elif o < b:
                    op.append(route)
    return {
        "benchrouter_more_passes_routes": bench_more, "benchrouter_fewer_passes_routes": bench_fewer,
        "exact_route_sign_test_p": mcnemar_exact(len(bench_more), len(bench_fewer)),
        "benchrouter_cheaper_per_pass_routes": bench_cheaper, "other_cheaper_per_pass_routes": other_cheaper,
        "comparable_cost_per_pass_routes": cost_comparable,
        "benchrouter_cheaper_call_cost_per_pass_routes": bench_call_cheaper,
        "other_cheaper_call_cost_per_pass_routes": other_call_cheaper,
        "comparable_call_cost_per_pass_routes": call_cost_comparable,
    }


def summarize(src, baseline=BASELINE):
    header_path = src.with_name(f"{src.stem}_run.json")
    header = json.loads(header_path.read_text())
    routers = read_jobs(src, ROUTER_ARMS, ROUTER_FINAL)
    archived = read_jobs(baseline, BASELINE_ARMS, BASELINE_FINAL)
    eligible = {
        arm: {key: attempts for key, attempts in slots.items() if attempts[-1]["status"] != "unavailable"}
        for arm, slots in (routers | archived).items()
    }
    active = [arm for arm in ROUTER_ARMS if eligible.get(arm)]
    if not active or any(not eligible.get(arm) for arm in BASELINE_ARMS):
        sys.exit("FAIL premise: need a measured router and all three archived arms")
    archived_pairs = set.intersection(*(set(eligible[arm]) for arm in BASELINE_ARMS))
    for arm in active:
        if missing := sorted(eligible[arm].keys() - archived_pairs):
            route, i, variant = missing[0]
            sys.exit(f"FAIL premise: {arm}, {route}, run {i}: no matching archived variant {variant!r} in all baselines")
    jobs = {arm: eligible[arm] for arm in [*active, *BASELINE_ARMS]}
    paired = sorted(set.intersection(*(set(slots) for slots in jobs.values())))
    if not paired:
        sys.exit("FAIL premise: no common route, run index and variant across all measured arms")
    by_route = defaultdict(list)
    for slot in paired:
        by_route[slot[0]].append(slot)
    arms = {arm: metrics([slots[k] for k in paired], arm in active) for arm, slots in jobs.items()}
    routes = {
        route: {arm: metrics([slots[k] for k in keys], arm in active) for arm, slots in jobs.items()}
        for route, keys in by_route.items()
    }
    final_statuses = {}
    for arm, slots in routers.items():
        counts = Counter(attempts[-1]["status"] for attempts in slots.values())
        final_statuses[arm] = {status: counts[status] for status in ROUTER_FINAL}
    return {
        "source": src.name, "baseline": baseline.name, "run": header,
        "paired_jobs": len(paired), "paired_routes": len(routes),
        "unpaired_eligible_jobs": {arm: len(slots) - len(paired) for arm, slots in jobs.items()},
        "unavailable_jobs": {arm: len(slots) - len(eligible[arm]) for arm, slots in routers.items()},
        "router_final_statuses": final_statuses,
        "router_list_prices_usd_per_million_input_tokens": {
            arm: CLEF_PRICE_PER_M[arm] for arm in active if arm in CLEF_PRICE_PER_M
        },
        "arms": arms, "routes": routes,
        "paired_vs_benchrouter": {arm: compare(routes, arm) for arm in arms if arm != "benchrouter"},
        "run_spend": cost_totals([attempts for slots in routers.values() for attempts in slots.values()], learned=True),
    }


def display_cost(value):
    return "n/a" if value is None else f"${value:.8f}"


def markdown(result):
    lines = [
        "# R4b learned routers, per call", "",
        f"Source `{result['source']}` compared with `{result['baseline']}`.",
        f"All measured arms share {result['paired_jobs']} jobs on {result['paired_routes']} routes. "
        "Jobs match by route, run index and variant. The final attempt determines the score. "
        "Router errors and invalid choices count as failures. Unavailable jobs are excluded.", "",
        "| Arm | Passed / jobs | Pass rate (95% Wilson) | Router cost | Call cost | Cost per pass | Call-only cost per pass |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, a in result["arms"].items():
        lo, hi = a["wilson95"]
        amounts = " | ".join(display_cost(a[key]) for key in (
            "router_cost_usd", "call_cost_usd", "cost_per_pass_usd", "call_cost_per_pass_usd"
        ))
        label = f"{arm} (router cost estimated)" if a["estimated_router_cost_attempts"] else arm
        lines.append(f"| {label} | {a['passed']}/{a['jobs']} | {a['pass_rate']:.1%} ({lo:.1%}–{hi:.1%}) | {amounts} |")
    spend = result["run_spend"]
    omitted = [f"{arm} ({n})" for arm, n in result["unpaired_eligible_jobs"].items() if n]
    if omitted:
        lines.extend(["", "Jobs outside the common comparison: " + ", ".join(omitted) + "."])
    lines.extend(["", f"Total cost for the learned-router jobs, excluding preflight, is "
                  f"{display_cost(spend['total_cost_usd'])}. "
                  f"Reported charges were {display_cost(spend['reported_total_cost_usd'])}."])
    if spend["estimated_router_cost_attempts"]:
        rates = ", ".join(
            f"${price:g} per million input tokens for {arm}"
            for arm, price in result["router_list_prices_usd_per_million_input_tokens"].items()
        )
        lines.append(f"Estimated decision charges were {display_cost(spend['estimated_router_cost_usd'])}, "
                     f"based on reported input tokens and list prices of {rates}. "
                     "The total and cost per pass include these estimates.")
    if spend["unknown_router_cost_attempts"] or spend["unknown_call_cost_attempts"]:
        lines.append(f"Decision cost is unknown on {spend['unknown_router_cost_attempts']} attempts and call cost on "
                     f"{spend['unknown_call_cost_attempts']} attempts. "
                     f"The accounted subtotal is {display_cost(spend['accounted_total_cost_usd'])}.")
    if (probe := result["run"].get("clef_probe")) and not result["run"].get("clef_probe_reused"):
        if probe.get("cost_usd") is None:
            lines.append("Workers AI did not report a charge for the separate preflight request.")
        else:
            lines.append(f"The separate Workers AI preflight cost {display_cost(probe['cost_usd'])}.")
    lines.extend([
        "",
        "Cost comparisons use routes with a defined cost per pass in both arms. "
        "The exact two-sided sign test uses routes where the pass counts differ.", "",
        "| Compared with BenchRouter | BenchRouter passed more | BenchRouter passed fewer | Sign test p | BenchRouter cheaper | Other cheaper | Comparable costs |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for arm, p in result["paired_vs_benchrouter"].items():
        lines.append(
            f"| {arm} | {len(p['benchrouter_more_passes_routes'])} | {len(p['benchrouter_fewer_passes_routes'])} | "
            f"{p['exact_route_sign_test_p']:.4g} | {len(p['benchrouter_cheaper_per_pass_routes'])} | "
            f"{len(p['other_cheaper_per_pass_routes'])} | {len(p['comparable_cost_per_pass_routes'])} |"
        )
    lines.extend(["", "## Router job outcomes", "",
                  "| Arm | OK | Router error | Invalid choice | Unavailable |",
                  "|---|---:|---:|---:|---:|"])
    for arm, counts in result["router_final_statuses"].items():
        lines.append(f"| {arm} | " + " | ".join(str(counts[status]) for status in ROUTER_FINAL) + " |")
    lines.extend(["", "## Most-chosen models", ""])
    for arm in ROUTER_ARMS:
        if arm in result["arms"]:
            a = result["arms"][arm]
            choices = ", ".join(f"`{model}` ({n})" for model, n in a["most_chosen_models"][:10]) or "none"
            statuses = ", ".join(f"{status} ({n})" for status, n in a["final_statuses"].items())
            lines.append(f"- {arm} chose {choices}. Final status counts were {statuses}.")
    header = result["run"]
    pinned = header.get("router_models", {})
    if pinned:
        lines.extend(["", "## Run settings", ""])
        lines.extend(f"- {arm} requested `{model}` for routing." for arm, model in pinned.items())
    for arm, reason in header.get("skipped", {}).items():
        lines.append(f"- {arm} was skipped. {reason}")
    prices = header.get("price_sources", {})
    if source := prices.get("default"):
        fallbacks = prices.get("sep29_fallbacks", {})
        detail = ("The recorded September 29 fallback prices applied." if fallbacks
                  else "Every candidate price came from the pool file.")
        lines.append(f"- The candidate pool file was `{source}`. {detail}")
    drops = {route: ids for route, ids in header.get("dropped_models", {}).items() if ids}
    lines.extend(["", "## Models dropped before routing", ""])
    if drops:
        unique = {model for ids in drops.values() for model in ids}
        lines.extend([f"{len(unique)} model IDs were removed from {sum(map(len, drops.values()))} route entries.", ""])
    lines.extend(f"- {route} dropped " + ", ".join(f"`{model}`" for model in ids) for route, ids in sorted(drops.items()))
    if not drops:
        lines.append("- None.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    args = parser.parse_args()
    result = summarize(args.source, args.baseline)
    stem = f"{args.source.stem}_summary"
    args.source.with_name(f"{stem}.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    args.source.with_name(f"{stem}.md").write_text(markdown(result))


if __name__ == "__main__":
    main()
