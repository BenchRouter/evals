"""Audit the claims in paper.md against local results."""

import json
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime
from difflib import SequenceMatcher
from fractions import Fraction
from itertools import combinations
from math import comb
from string import Formatter
from xml.etree import ElementTree

# The audit only reads its inputs, even when invoked without Python's -B flag.
sys.dont_write_bytecode = True
import live_results as live
import stats_v4 as stats

PAPER = stats.HERE.parent
R3 = PAPER / "heldout" / "r3"
PICK = "pick"
BASE = "incumbent"
GLM = "fixed:glm-5.3-flash"
MIMO = "fixed:mimo-v2.6-flash"
LITE = "fixed:gemini-3.5-flash-lite"
MINIMAL = "fixed:gemini-3.8-flash-minimal"
PARTICLE_MODEL = "particle-ai/particle-1"
HY4_MODEL = "tencent/hy4-flash"
RELEASE = "release-notes-summary"
CART = "cart-total"
PPF_ROUTE = "pii-detection"

R4_LABEL_SKIPS = (
    "Section 7: PR #16's R4 instruction-split labels are missing. Count of 59 prompts.",
    "Abstract and Section 7: PR #16's R4 instruction-split labels are missing. BenchRouter pass rate of 89.8%.",
)

SKIPS = (
    "Figure, table, section and panel identifiers, model names and item labels are references.",
    "One model per policy and one pass over the cases define the comparison and cost unit. "
    "Figure 3's one route and Figure 4's −k are a plot example and notation.",
    "Section 2.3's 80% and 95% cutoffs and the 95% interval levels specify the analysis. "
    "AUC 0.5 and 1 are theoretical reference values.",
    "Section 2.4's two kinds of misses are prose categories. Section 5's one author is an attribution.",
    "The batch size and stopping threshold of four in Table 1 and Sections 5 and 7 "
    "describe the search policy. A snapshot of its measurements does not specify those settings.",
    "Section 7's one case in 40 is an illustrative denominator. The resulting 2.5 points are checked.",
)


def percentile(values, q):
    """Linear-interpolation percentile matching numpy.percentile."""
    xs = sorted(values)
    premise(bool(xs), "percentile requires at least one value")
    pos = (len(xs) - 1) * (q / 100.0)
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    frac = pos - lo
    return xs[lo] + frac * (xs[hi] - xs[lo])


def latency_p50_p95(rows, field="latency_s", scale=1.0):
    vals = [row[field] / scale for row in rows if row.get(field) is not None]
    premise(len(vals) == len(rows), f"every call has a recorded {field}")
    return percentile(vals, 50), percentile(vals, 95)


def common(values):
    """Return the count shared by all groups, or a printable range on disagreement."""
    lo, hi = min(values), max(values)
    return lo if lo == hi else f"{lo}–{hi}"


def selection_signal(matrix, by_model):
    """Use the same exact pass rates, ranked correlation and AUC as stats_v4."""
    rates = {t: {m: Fraction(r["k"], r["n"]) for m, r in rows.items()} for t, rows in matrix.items()}
    correlations = []
    for a, b in combinations(rates.values(), 2):
        shared = sorted(a.keys() & b.keys())
        x, y = [a[m] for m in shared], [b[m] for m in shared]
        if len(shared) >= 5 and len(set(x)) > 1 and len(set(y)) > 1:
            correlations.append(st.correlation(stats.ranks(x), stats.ranks(y)))

    loo = []
    for model, rows in by_model.items():
        if len(rows) > 1:
            total = sum(rates[t][model] for t in rows)
            for t, row in rows.items():
                loo.append((stats.full_pass(row), (total - rates[t][model]) / (len(rows) - 1)))
    strong = [(passed, mean) for passed, mean in loo if mean >= Fraction(95, 100)]
    return loo, strong, st.fmean(correlations)


def r3_additions(expected_slots):
    """Load the minimal-reasoning results."""
    slots = {MINIMAL: set()}
    calls = {row["key"]: row for row in stats.jsonl(R3 / "calls.jsonl")}
    minimal = {}
    fields = ("template", "case_id", "rep")
    for score in stats.jsonl(R3 / "scores.jsonl"):
        roles = slots.keys() & set(score["roles"])
        if not roles:
            continue
        call = calls[score["key"]]
        slot = tuple(score[field] for field in fields)
        premise(slot == tuple(call[field] for field in fields) and call["model"] == score["model"],
                "R3 call and score differ")
        for role in roles:
            premise(slot not in slots[role], "Duplicate R3 call slot")
            slots[role].add(slot)
        if MINIMAL in roles:
            minimal[slot] = call | {"status": score["status"]}
    premise(minimal.keys() == expected_slots, "Minimal-reasoning call slots differ from R2")
    return minimal


def check(condition, value):
    """Return value if condition holds, else a sentinel that cannot match the paper text."""
    return value if condition else "<claim premise failed>"


def _reject_constant(name):
    raise ValueError(f"non-standard JSON constant {name}")


def json_object(text):
    """Strict JSON: NaN and Infinity are not valid JSON."""
    try:
        return json.loads(text or "", parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError):
        return None


def premise(condition, message):
    """Fail the audit (exit 1) when a sentence's premise does not hold; unlike assert, this survives python -O."""
    if not condition:
        sys.exit(f"FAIL premise: {message}")


def cart_errors(cases, rows):
    """Compare each failed numeric answer with its nearest accepted total."""
    references = {
        case["id"]: [case["reference_output"]["total"]]
        + [alternative["total"] for alternative in case.get("accepted_alternatives") or []]
        for case in cases
    }
    errors = []
    for (template, case_id, _), row in rows.items():
        if template != CART or row["status"] != "fail":
            continue
        try:
            answer = json.loads(row["output"] or "")
        except json.JSONDecodeError:
            continue
        if isinstance(answer, dict) and set(answer) == {"total"} and type(answer["total"]) in (int, float):
            errors.append(min(abs(answer["total"] - total) for total in references[case_id]))
    return errors


def figure_model_count():
    # The heatmap axis lists one tick per model plus the bottom row for other picks.
    svg = ElementTree.parse(PAPER / "fig2_cost_pass.svg")
    axis = next(node for node in svg.iter() if node.get("id") == "matplotlib.axis_4")
    return sum(node.text != "Best model is another model" for node in axis.iterfind(".//{*}text"))


def route_sign(diffs):
    better, worse = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    n = better + worse
    p = min(1.0, 2 * sum(comb(n, i) for i in range(min(better, worse) + 1)) / 2 ** n)
    return better, worse, p


def compare_routes(bench, other, measure):
    a, b = live.by_route(bench), live.by_route(other)
    return route_sign([measure(live.totals(a[route]), live.totals(b[route])) for route in b])


def prompt_checks(catalog, tasks):
    """Check the new-input prompts against the evals."""
    from r4b_frames import FRAMES, fill
    from runner.task_eval import build_variant_messages, variant_fixtures

    variants = {folder: live.load_json(live.BENCH / "tasks" / folder / "variants.json") for folder in catalog.values()}
    variants = {folder: rows["variants"] if isinstance(rows, dict) else rows for folder, rows in variants.items()}
    prompts, near_copies = set(), set()
    reuse = set()

    def signature(messages):
        return tuple((m["role"], m["content"]) for m in messages)

    for rt, folder in catalog.items():
        task, directory = tasks[rt], live.BENCH / "tasks" / folder
        evals = {v["id"]: v for v in variants[folder]}
        exported = {
            signature(c["input"]["messages"])
            for c in live.load_json(live.BENCH / ".benchrouter" / f"cases.{rt}.json")
        }
        fixtures = {item for v in evals.values() for item in variant_fixtures(task, directory, v).items()}
        eval_messages = [
            (v, build_variant_messages(task, directory, v)[-1]["content"].split()) for v in evals.values()
        ]
        rows = live.load_json(live.R4B / f"{folder}.json")["variants"]
        for v in rows:
            key = rt, v["id"]
            prompts.add(key)
            instruction = v.get("user_prompt") or task["user_prompt"]
            system = v.get("system_prompt") or task["system_prompt"]
            ref = v["frame"]["eval_variant"]
            ev = evals[ref]
            frame, original_slots = FRAMES[folder][ref]
            premise(fill(frame, original_slots) == (ev.get("user_prompt") or task["user_prompt"])
                    and fill(frame, v["frame"]["slots"]) == instruction
                    and system == (ev.get("system_prompt") or task["system_prompt"]),
                    f"{v['id']} reuses the eval instruction frame and system prompt")
            if fixtures.intersection(variant_fixtures(task, directory, v).items()):
                reuse.add(rt)
            messages = build_variant_messages(task, directory, v)
            premise(signature(messages) not in exported, f"{rt}/{v['id']} is outside the exported eval inputs")
            text = messages[-1]["content"].split()
            # A near-copy shares instructions and answers and has at least 95% token similarity,
            # including attachments.
            if any(instruction == (ev.get("user_prompt") or task["user_prompt"])
                   and system == (ev.get("system_prompt") or task["system_prompt"])
                   and v["reference_output"] == ev["reference_output"]
                   and SequenceMatcher(None, text, original, autojunk=False).ratio() >= .95
                   for ev, original in eval_messages):
                near_copies.add(key)
    return prompts, near_copies, reuse


def prompt_key(row):
    return row["route"], row["variant_id"]


def subset(jobs, prompts, *, exclude=False):
    return {slot: rows for slot, rows in jobs.items() if (prompt_key(rows[-1]) in prompts) != exclude}


def final_rows(jobs):
    return (attempts[-1] for attempts in jobs.values())


def reworded_tally(jobs, split_path):
    split = live.load_json(split_path)
    labels = {tuple(key.split("|", 1)): label for key, label in split["labels"].items()}
    premise(split["source"] == live.REWORDED.name
            and labels.keys() == {prompt_key(row) for row in final_rows(jobs)},
            "the instruction split labels every prompt in the archived R4 run")
    premise(set(labels.values()) <= {"same-instruction", "close", "reworded"},
            "the instruction split has known labels")
    # The paper groups both levels of changes to the eval instruction.
    prompts = {key for key, label in labels.items() if label in ("close", "reworded")}
    selected = subset(jobs, prompts)
    premise(prompts and Counter(prompt_key(row) for row in final_rows(selected)) == dict.fromkeys(prompts, 3)
            and all(row["status"] == "ok" for row in final_rows(selected)),
            "the reworded prompts each have three completed BenchRouter calls")
    return len(prompts), live.totals(selected)


def archived_route_lists(catalog, pool_path):
    benchmark_path = live.REPORTS / "2026-10-25-router-bench-final/data/fair/current_pools.json"
    benchmark = live.load_json(benchmark_path)["routes"]
    snapshot = live.load_json(live.R4 / "routes_snapshot.json")["data"]
    picks = {row["id"].split("/", 1)[1]: row["model"] for row in snapshot}
    archive = live.load_json(pool_path)
    derivation = re.match(r"(\d{4}-\d{2}-\d{2}) pool \(([^)]+)\) UNION .*?/v1/routes on (\d{4}-\d{2}-\d{2})",
                          archive["derivation"])
    premise(derivation is not None and derivation[2] == benchmark_path.relative_to(live.BENCH).as_posix()
            and benchmark_path.relative_to(live.REPORTS).parts[0].startswith(derivation[1] + "-"),
            "the route-list derivation names its source report and dated pick snapshot")
    pool_date, pick_date = derivation[1], datetime.fromisoformat(derivation[3]).date()
    routes = archive["routes"]
    dropped = archive["dropped_not_listed"]
    premise(benchmark.keys() == picks.keys() == routes.keys() == catalog.keys()
            and dropped.keys() <= routes.keys(), "the benchmark pools, pick snapshot and archived lists cover the same routes")

    benchmark_pools = {route: {row["model"] for row in spec["models"]} for route, spec in benchmark.items()}
    added = {route: pick for route, pick in picks.items() if pick not in benchmark_pools[route]}
    premise(archive["added_benchrouter_best"] == added, "the archive records each new November 5 pick")
    route_lists = {}
    # Historical availability comes from the archive's recorded removals.
    for route, spec in routes.items():
        candidates = benchmark_pools[route] | {picks[route]}
        removed = set(dropped.get(route, ()))
        sources = {row["model"]: row["source"] for row in spec["models"]}
        premise(spec["benchrouter_best"] == picks[route] and removed <= candidates
                and sources.keys() == candidates - removed and len(sources) == len(spec["models"])
                and all(source == (f"benchrouter_best_{pick_date}" if added.get(route) == model else f"pool_{pool_date}")
                        for model, source in sources.items()),
                f"{route}: the archive matches the benchmark candidate pool plus the snapshot pick, less recorded removals")
        route_lists[route] = set(sources)
    return route_lists, pick_date


def check_live_payloads(tasks, pool_path, comparisons):
    from router_bench.adapters import chat_payload, tier_arms
    from router_bench.pools import apply_pool_file, load_pools

    class CapturedPayload(Exception):
        pass

    class OfflineTransport:
        def post(self, url, payload, *_args):
            raise CapturedPayload(url, payload)

    def capture(arm, pool, messages, task):
        try:
            arm.run(pool, messages, task, {}, OfflineTransport())
        except CapturedPayload as request:
            return request.args
        premise(False, f"{arm.name} did not construct an OpenRouter request")

    pools = apply_pool_file(load_pools(), pool_path)
    available = {model for pool in pools.values() for model in pool.models}
    archived_arms = {row["arm"] for jobs in comparisons.values() for row in final_rows(jobs)}
    expected = {
        arm: ("typesafe/jev-router", {"plugins": [{"id": "jev-router", "cost_tier": tier}]})
        for arm, tier in zip(live.JEV_NO_LIST_ARMS, live.JEV_TIERS, strict=True)
    }
    expected[live.GROK_46_ARM] = (live.GROK_46_MODEL, {})
    premise(archived_arms == expected.keys(), "the archived payload audit covers the three Jev tiers and direct Grok")
    arms = tier_arms(archived_arms, lambda: available)
    premise(len(arms) == len(archived_arms) and {arm.name for arm in arms} == archived_arms,
            "the adapter factory returns one arm with each archived name")
    for route, task in tasks.items():
        for arm in arms:
            model, extra = expected[arm.name]
            messages = [{"role": "user", "content": "Offline request audit."}]
            wanted = deepcopy(chat_payload(model, messages, task)) | {"usage": {"include": True}} | extra
            url, payload = capture(arm, pools[route], messages, task)
            premise(url == "https://openrouter.ai/api/v1/chat/completions" and payload == wanted,
                    f"{route}: {arm.name} posts the exact expected payload to OpenRouter chat/completions")


def live_claims(instruction_split):
    sys.path[:0] = [str(live.BENCH), str(live.BENCH / "scripts")]
    bench, auto = live.BENCHROUTER, live.AUTO_LOW
    no_list = live.JEV_NO_LIST_ARMS
    new = live.load_jobs(live.NEW_INPUTS, (bench, auto))
    bench_jobs, auto_nov5 = new[bench], new[auto]
    reworded = live.load_jobs(live.REWORDED, (bench,))[bench]
    jev = live.load_jobs(live.JEV_NO_LIST, no_list)
    grok = live.load_jobs(live.GROK_46, (live.GROK_46_ARM,))[live.GROK_46_ARM]
    auto_nov22 = live.load_jobs(live.AUTO_LOW_NOV22, (auto,))[auto]
    premise(jev.keys() == set(no_list), "the Jev run includes all three no-list tiers")

    catalog, tasks = live.task_catalog(), live.task_specs()
    route_cards = live.load_json(live.REPORTS / "2026-09-29-route-cards/data/routes_data.json")
    premise({card["route"] for card in route_cards} == catalog.keys(),
            "live runs and route cards cover the same task catalog")

    def route_counts(jobs):
        return Counter(route for route, _ in jobs)

    def pairs_with(jobs, reference):
        return jobs.keys() == reference.keys() and all(
            attempts[-1]["variant_id"] == reference[slot][-1]["variant_id"] for slot, attempts in jobs.items()
        )

    prompts, near, reused = prompt_checks(catalog, tasks)
    premise(route_counts(bench_jobs).keys() == catalog.keys(), "BenchRouter covers the task catalog")
    premise({prompt_key(row) for row in final_rows(bench_jobs)} == prompts, "BenchRouter covers every new-input prompt")
    comparisons = {live.GROK_46_ARM: grok} | jev
    new_input_jobs = (bench_jobs, *comparisons.values())
    for arm, jobs in ({bench: bench_jobs} | comparisons).items():
        premise(pairs_with(jobs, bench_jobs), f"{arm} pairs with every archived new-input job")
        premise(all(row["status"] == "ok" and not row.get("simulated") and row["cost_source"] == "reported"
                    and type(row.get("cost_usd")) in (float, int) for row in final_rows(jobs)),
                f"{arm} records a completed live call and reported cost for each job")
    retries = [row for attempts in grok.values() for row in attempts[:-1]]
    premise(len(retries) == 200 and len(grok) + len(retries) == 800
            and all(row["status"] == "http_error" and row["reason_code"] == "http_403"
                    and not row.get("cost_usd") for row in retries),
            "the Grok archive contains 800 attempts, including 200 unbilled 403s superseded by final rows")
    premise(all(row["served_model"] == live.GROK_46_MODEL for row in final_rows(grok)),
            "Grok 4.6 served every final call in the incumbent arm")
    premise(len(auto_nov5) == 600 and pairs_with(auto_nov5, bench_jobs) and pairs_with(auto_nov22, auto_nov5),
            "Auto low's November 5 and 22 runs use the same 600 jobs and prompt variants")
    premise(all(row["status"] == "ok" and not row.get("simulated")
                for jobs in (auto_nov5, auto_nov22) for row in final_rows(jobs)),
            "both Auto low runs completed every live job")

    bench_total = live.totals(bench_jobs)
    grok_total = live.totals(grok)
    jev_totals = {arm: live.totals(jev[arm]) for arm in no_list}
    premise(all(tally.passed for tally in (bench_total, grok_total, *jev_totals.values())),
            "each Table 2 arm has at least one pass for the cost-per-pass comparison")

    def pass_diffs(b, a):
        return b.passed - a.passed

    def cost_diffs(b, a):
        # A route with zero passes in either arm has no comparable cost per pass.
        return a.cost_per_pass - b.cost_per_pass if a.passed and b.passed else 0

    jev_pass = {arm: compare_routes(bench_jobs, jev[arm], pass_diffs) for arm in no_list}
    jev_cost = {arm: compare_routes(bench_jobs, jev[arm], cost_diffs) for arm in no_list}
    grok_pass = compare_routes(bench_jobs, grok, pass_diffs)
    grok_cost = compare_routes(bench_jobs, grok, cost_diffs)
    grok_ratio = grok_total.cost / bench_total.cost
    ratios = tuple(jev_totals[arm].cost / bench_total.cost for arm in no_list)
    served = {arm: Counter(row["served_model"] for row in final_rows(jobs))
              for arm, jobs in (jev | {bench: bench_jobs}).items()}
    def discordant(other):
        pairs = Counter((attempts[-1]["passed"], bench_jobs[slot][-1]["passed"]) for slot, attempts in other.items())
        return pairs[True, False], pairs[False, True]

    def route_conclusion(reference, other, measure):
        better, worse, p = compare_routes(reference, other, measure)
        return (better > worse) - (worse > better) if p < .05 else 0

    without_copy = subset(bench_jobs, near, exclude=True)
    same_comparisons = all(
        route_conclusion(without_copy, subset(other, near, exclude=True), measure)
        == route_conclusion(bench_jobs, other, measure)
        for other in comparisons.values() for measure in (pass_diffs, cost_diffs)
    )

    def dates(jobs):
        return {datetime.fromisoformat(row["ts"]).date() for row in final_rows(jobs)}

    dates_by_run = [dates(jobs) for jobs in (bench_jobs, auto_nov5, auto_nov22, reworded, grok, *jev.values())]
    days_per_run = common([len(days) for days in dates_by_run])
    premise(days_per_run == 1, "each live run took place on a single day")
    bench_date, auto_date, auto_rerun_date, _, grok_date, *jev_dates = [next(iter(days)) for days in dates_by_run]
    premise(len(set(jev_dates)) == 1 and
            all(day.strftime("%Y-%m") == "2026-11" for day in (bench_date, auto_date, auto_rerun_date, grok_date, *jev_dates)),
            "the compared new-input runs took place on their respective days in November 2026")
    jev_date = jev_dates[0]

    from router_bench.adapters import chat_payload

    payloads = [chat_payload(rt, [], task) for rt, task in tasks.items()]
    limits = Counter(p["max_tokens"] for p in payloads)
    usual, _ = limits.most_common(1)[0]
    exceptions = [p["max_tokens"] for p in payloads if p["max_tokens"] != usual]
    adapted = [(row["served_model"], row["meta"].get("resp_headers", {}).get("x-benchrouter-adapted"))
               for row in final_rows(bench_jobs)]
    luna = "openai/gpt-6-luna"
    drops_luna = any(model == luna for model, _ in adapted) and all(
        (header == "drop=temperature") == (model == luna) for model, header in adapted
    )
    pool_path = live.R4 / "pools.json"
    route_lists, pick_date = archived_route_lists(catalog, pool_path)
    premise(pick_date == bench_date, "the archived lists use picks from the day BenchRouter ran")
    header = live.load_json(live.AUTO_LOW_NOV22.with_name(f"{live.AUTO_LOW_NOV22.stem}_run.json"))
    premise(header["pool_file"] == pool_path.relative_to(live.BENCH).as_posix()
            and header["holdout"] == live.R4B.relative_to(live.BENCH).as_posix()
            and set(header["routes"]) == catalog.keys() and auto in header["active_arms"] and not header["simulated"]
            and route_counts(auto_nov22) == dict.fromkeys(catalog, header["runs_per_route"]),
            "the November 22 Auto header names the archived route lists and the matched live run")
    dropped = {route: set(models) for route, models in header["dropped_models"].items()}
    premise(dropped.keys() <= route_lists.keys() and all(models <= route_lists[route] for route, models in dropped.items()),
            "the November 22 header drops only models from the archived route lists")
    nov22_lists = {route: models - dropped.get(route, set()) for route, models in route_lists.items()}
    for jobs, lists, day in ((auto_nov5, route_lists, auto_date.day), (auto_nov22, nov22_lists, auto_rerun_date.day)):
        premise(all(row["in_pool"] is True and row["served_model"] in lists[row["route"]] for row in final_rows(jobs)),
                f"November {day} Auto low served an in-list model on each of the 600 jobs")
    check_live_payloads(tasks, pool_path, comparisons)
    outside = []
    for arm in no_list:
        rows = list(final_rows(jev[arm]))
        in_list = [row["served_model"] in route_lists[row["route"]] for row in rows]
        premise(all(row["in_pool"] is listed for row, listed in zip(rows, in_list, strict=True)),
                f"{arm} records pool membership against the archived route lists")
        outside.append(len(rows) - sum(in_list))

    claims = []

    def add(template, value, *specs):
        claims.append((template, lambda value=value: value, specs[0] if len(specs) == 1 else specs))

    n_routes = len(catalog)
    n_prompts = len(prompts)

    def bounds(values):
        return min(values), max(values)

    bench_lat = latency_p50_p95(list(final_rows(bench_jobs)))
    grok_lat = latency_p50_p95(list(final_rows(grok)))
    jev_lats = {arm: latency_p50_p95(list(final_rows(jev[arm]))) for arm in no_list}

    no_list_rates = [jev_totals[arm].rate for arm in no_list]
    no_list_insignificant = all(jev_pass[arm][2] >= .05 for arm in no_list)
    add("In live calls on {} agent tasks, BenchRouter passed {} of calls against {} for the incumbent (Grok 4.6) "
        "at 1/{} of the cost, and against {}–{} for TypeSafe's Jev Router at 1/{} to 1/{} of the cost, "
        "with no significant pass-rate difference by task.",
        # The ranges pair in order: the lowest pass rate goes with the largest cost ratio, and the reverse.
        check(grok_pass[2] >= .05 and no_list_insignificant
              and no_list_rates.index(min(no_list_rates)) == ratios.index(max(ratios))
              and no_list_rates.index(max(no_list_rates)) == ratios.index(min(ratios)),
              (n_routes, bench_total.rate, grok_total.rate, grok_ratio,
               *bounds(no_list_rates), *reversed(bounds(ratios)))),
        "d", ".1%", ".1%", ".0f", ".1%", ".1%", ".0f", ".0f")
    if instruction_split is not None:
        n_reworded, reworded_result = reworded_tally(reworded, instruction_split)
        add("All tasks are synthetic, and the method targets version-locked prompts: on prompts with a reworded "
            "instruction BenchRouter passed {} of calls.",
            reworded_result.rate, ".1%")

    # Section 4, Table 2 and Figure 5
    candidates = {model["model"] for card in route_cards for model in card["models"]}
    add("We ran live API calls on synthetic prompts for {} agentic routes, a separate benchmark of {} route–model "
        "pairs over {} models with incumbent Grok 4.6.",
        check({card["incumbent"] for card in route_cards} == {live.GROK_46_MODEL},
              (n_routes, sum(len(card["models"]) for card in route_cards), len(candidates))), "d", "d", "d")
    add("{}", "We also called the incumbent, Grok 4.6, on every call, as a team without BenchRouter would.", "")
    add("Each run made {} calls per arm, {} per route.",
        (common([len(jobs) for jobs in new_input_jobs]),
         common([n for jobs in new_input_jobs for n in route_counts(jobs).values()])), "d", "d")
    add("each of {} prompts, {} per route, uses one of the route's eval instructions word for word",
        (n_prompts, common(Counter(rt for rt, _ in prompts).values())), "d", "d")
    add("with the same system prompt and new data ({} routes reuse an eval's attached file).", len(reused), "d")
    add("{} prompt turned out to nearly repeat an eval case; dropping it changes no conclusion.",
        check(same_comparisons, len(near)), "Word")
    repeats = common([n for jobs in new_input_jobs for n in
                      Counter(prompt_key(row) for row in final_rows(jobs)).values()])
    add("Each arm ran each prompt {} times.", repeats, "d")
    run_dates = (bench_date.day, jev_date.day, grok_date.day)
    add("BenchRouter's calls ran on November {}, Jev Router's on November {} and Grok 4.6's on November {} (Section 7).",
        check(len(set(run_dates)) == 3, run_dates), "d", "d", "d")
    table_header = ("| Arm | Calls passed | Cost per pass | Latency (p50 / p95) | "
                    "Routes where BenchRouter passed more / fewer | Routes where BenchRouter cost less per pass |")
    add("{}", table_header, "")
    add("| **BenchRouter** | **{}** | **${}** | **{} s / {} s** | — | — |",
        (bench_total.rate, bench_total.cost_per_pass, *bench_lat), ".1%", ".6f", ".1f", ".1f")
    add("| Grok 4.6 (incumbent), every call | {} | ${} | {} s / {} s | {} / {} (p = {}) | {} of {} |",
        (grok_total.rate, grok_total.cost_per_pass, *grok_lat, *grok_pass, grok_cost[0], n_routes),
        ".1%", ".5f", ".1f", ".1f", "d", "d", ".2g", "d", "d")
    for arm, tier in zip(no_list, live.JEV_TIERS, strict=True):
        tally = jev_totals[arm]
        add(f"| Jev Router, {tier} | {{}} | ${{}} | {{}} s / {{}} s | {{}} / {{}} (p = {{}}) | {{}} of {{}} |",
            (tally.rate, tally.cost_per_pass, *jev_lats[arm], *jev_pass[arm], jev_cost[arm][0], n_routes),
            ".1%", ".5f", ".1f", ".1f", "d", "d", ".2g", "d", "d")
    p_bound = 0.0001
    premise(max(signs[2] for signs in (grok_cost, *jev_cost.values())) < p_bound,
            "every Table 2 cost sign test has p < 0.0001")
    add("*Table 2. The {} new-input prompts, {} runs each, the same {} calls for every arm. "
        "Cost per pass is reported cost divided by calls passed; latency is p50 / p95 per call. "
        "p: exact sign test over routes; every cost difference has p < {}.*",
        (n_prompts, repeats, common([len(jobs) for jobs in new_input_jobs]), p_bound), "d", "d", "d", ".4f")

    add("BenchRouter passed about as many calls as the incumbent it replaced: Grok 4.6 passed {} calls that BenchRouter "
        "failed, against {} the other way, and by route BenchRouter passed more on {} and fewer on {}.",
        check(grok_pass[2] >= .05, (*discordant(grok), *grok_pass[:2])), "d", "d", "d", "d")
    add("Grok 4.6 cost {}× as much in total and more per pass on every route.",
        check(grok_cost[0] == n_routes, grok_ratio), ".0f")
    add("BenchRouter was also faster at median and p95 latency than Grok 4.6 ({} s against {} s; p95 {} s against {} s) "
        "and every Jev Router tier ({}–{} s; p95 {}–{} s).",
        (bench_lat[0], grok_lat[0], bench_lat[1], grok_lat[1],
         *bounds([v[0] for v in jev_lats.values()]), *bounds([v[1] for v in jev_lats.values()])),
        *(".1f",) * 8)
    add("Jev Router passed more calls than BenchRouter at every tier: at the low tier, "
        "{} calls that BenchRouter failed against {} the other way.",
        check(min(no_list_rates) > bench_total.rate, discordant(jev[no_list[0]])), "d", "d")
    sentence = "By route, no tier differed significantly."
    add("{}", check(no_list_insignificant, sentence), "")
    add("It cost {}×, {}× and {}× as much in total and more per pass on every route.",
        check(all(jev_cost[arm][0] == n_routes for arm in no_list), ratios), ".0f", ".0f", ".0f")

    muse, gemini = "meta/muse-spark-1.2", "google/gemini-4-hydrogen"
    muse_counts = [served[arm][muse] for arm in no_list]
    other_models = (luna, luna, gemini)
    other_models_majority = all(2 * served[arm][model] > jev_totals[arm].calls - served[arm][muse]
                                for arm, model in zip(no_list, other_models, strict=True))
    claude_count = sum(count for model, count in served[no_list[-1]].items() if model.startswith("anthropic/"))
    add("It sent {} to {} of each tier's {} calls to models outside the route's list: Muse Spark 1.2, on no route's list, "
        "took {} to {}, GPT-6 Luna most of the rest at low and medium, and Gemini 4 Hydrogen at high, which also sent {} "
        "calls to Claude models.",
        check(all(muse not in models for models in route_lists.values()) and other_models_majority,
              (*bounds(outside), common([jev_totals[arm].calls for arm in no_list]), *bounds(muse_counts), claude_count)),
        *("d",) * 6)
    small_calls = sum(served[bench][model] for model in ("google/gemma-4-26b-a4b-it", "mistralai/mistral-nemo"))
    add("Gemma 4 26B and Mistral Nemo took {} of its {} calls.",
        check(2 * small_calls > bench_total.calls, (small_calls, bench_total.calls)), "d", "d")
    gains = [100 * (jev_totals[arm].passed - bench_total.passed) / bench_total.calls for arm in no_list]
    add("Jev Router's extra {} to {} points cost about {} to {} times as much.",
        (*bounds(gains), *bounds(ratios)), ".1f", ".1f", ".0f", ".0f")
    add("Missed calls out of {} on new inputs, by route complexity.",
        common([n for jobs in new_input_jobs for n in route_counts(jobs).values()]), "d")

    rule = live.R4B / "RULE.md"
    posted = datetime.fromisoformat(rule.read_text().split("Posted at ", 1)[1].split()[0].replace("Z", "+00:00"))
    first_call = min(datetime.fromisoformat(json.loads(line)["ts"]) for line in live.NEW_INPUTS.open())
    add("{}", check(posted < first_call, "The rule was posted before any call but not committed or hashed"), "")
    # Sections 5 and 7
    add("temperature {} (dropped by BenchRouter for GPT-6 Luna), `max_tokens` {} ({} to {} on {} routes)",
        check(drops_luna, (common([p["temperature"] for p in payloads]), usual,
              min(exceptions), max(exceptions), len(exceptions))), ".0f", ",d", ",d", ",d", "word")
    add("and no reasoning parameter.", check(all("reasoning" not in p for p in payloads), "and no reasoning parameter."), "")
    add("**Live routes.** The {} agentic routes", n_routes, "d")
    add("A route's list is the route's candidate pool in the benchmark, plus its November {} pick, "
        "less models no longer offered.", pick_date.day, "d")
    add("{}", "Jev Router calls sent only the cost tier, with no model list or price cap.", "")
    add("**Live comparison.** The live runs use {} synthetic routes and {} day of calls each.",
        (n_routes, days_per_run), "d", "word")
    if instruction_split is not None:
        add("In an earlier run, on {} prompts that reworded the route's instruction, BenchRouter passed {} of calls;",
            (n_reworded, reworded_result.rate), "d", ".1%")
    add("BenchRouter's new-input calls ran on November {}, Jev Router's on November {} and Grok 4.6's on November {}.",
        run_dates, "d", "d", "d")
    add("As a check on drift, OpenRouter's Auto Router at its low tier, limited to each route's list, passed {} of the "
        "same calls on November {} and {} on November {}.",
        (live.totals(auto_nov5).rate, auto_date.day, live.totals(auto_nov22).rate, auto_rerun_date.day),
        ".1%", "d", ".1%", "d")
    sentence = "With no list, Jev Router chose models outside BenchRouter's lists."
    add("{}", check(all(outside), sentence), "")
    return claims


def build_claims():
    parsed = stats.load_json(stats.HERE / "parsed.json")
    manifest = stats.load_json(stats.SNAPSHOT / "manifest.json")
    matrix = stats.main_matrix(parsed)
    picks = {t: r["chain"][0] for t, r in parsed.items()}
    baselines = {t: stats.incumbent(r) for t, r in parsed.items()}
    by_model = defaultdict(dict)
    for t, rows in matrix.items():
        for model, row in rows.items():
            by_model[model][t] = row

    selection = {t: stats.jsonl(stats.REPO / "templates" / t / "cases.jsonl") for t in parsed}
    selection_sizes = [len(cases) for cases in selection.values()]
    scorer_by_template = {t: stats.load_json(stats.REPO / "templates" / t / "scorer.json")["builtin"]
                          for t in parsed}
    scorers = Counter(scorer_by_template.values())
    search_counts = Counter(row["slug"] for row in manifest["exported_sets"])
    start, end = (datetime.fromisoformat(manifest["run_time_range"][field].replace("Z", "+00:00"))
                  for field in ("min_started_at", "max_uploaded_at"))
    hours = (end - start).total_seconds() / 3600
    scored = [row for record in parsed.values() for row in stats.scored_rows(record)]
    runs_per_measurement = Counter((t, row["model"], row["profile"]) for t, record in parsed.items()
                                   for row in stats.scored_rows(record))
    coverage = sorted(map(len, matrix.values()))
    # Keep the low-coverage group separate from searches that measured dozens of models.
    core_coverage = [n for n in coverage if n < 20]
    extended_coverage = [n for n in coverage if n >= 20]
    pick_counts = Counter(p["model"] for p in picks.values())
    n_figure_models = figure_model_count()
    shown = Counter(model for rows in matrix.values() for model in rows)
    displayed = sorted(shown, key=lambda model: (-shown[model], model))[:n_figure_models]
    other_picks = Counter(p["model"] for p in picks.values() if p["model"] not in displayed)

    shares = {t: p["cost"] / baselines[t]["cost"] for t, p in picks.items()}
    ppf_front = []  # Figure 3's frontier steps, built the same way as figs.py
    for row in sorted(stats.scored_rows(parsed[PPF_ROUTE]), key=lambda row: (row["cost"], -row["k"])):
        if not ppf_front or row["k"] > ppf_front[-1][1]:
            ppf_front.append((row["cost"], row["k"]))
    premise(len(ppf_front) == 3, "Figure 3's frontier has three steps")
    ratios = {t: 1 / share for t, share in shares.items()}
    pick_cost = sum(p["cost"] for p in picks.values())
    incumbent_cost = sum(b["cost"] for b in baselines.values())
    fewer_cost = sum(share < 1 for share in shares.values())
    equal_or_better = sum(p["k"] >= baselines[t]["k"] for t, p in picks.items())
    missed = {t: p for t, p in picks.items() if not stats.full_pass(p)}
    cheaper_full = [sum(stats.full_pass(row) and row["cost"] < baselines[t]["cost"]
                        for row in rows.values()) for t, rows in matrix.items()]
    loo, strong, rho = selection_signal(matrix, by_model)
    excluded_full = Counter(r["status"] for r in scored if stats.full_pass(r))

    r2_summary = stats.load_json(stats.R2 / "summary.json")
    cases, templates, _, r2, groups = stats.heldout_inputs(parsed, manifest, r2_summary)
    call_errors = sum(row["error"] is not None for row in stats.jsonl(stats.R2 / "calls.jsonl"))
    minimal = r3_additions(r2[PICK].keys())
    heldout_rows = r2 | {MINIMAL: minimal}
    metrics = {role: stats.role_metrics(rows) for role, rows in heldout_rows.items()}
    latencies = {role: latency_p50_p95(list(rows.values())) for role, rows in heldout_rows.items()}
    n_cases = sum(len(cases[t]) for t in templates)
    heldout_sizes = [len(cases[t]) for t in templates]
    reps = len({rep for _, _, rep in r2[PICK]})
    failures = [group for group in groups.values() if "fail" in group]
    flaky = sum("pass" in group for group in failures)

    def rate(role):
        _, passed, called, _, _ = metrics[role]
        return passed / called

    def cost(role):
        return metrics[role][-1]

    def share(role):
        return cost(role) / cost(BASE)

    def passed(role, template):
        return metrics[role][0][template]["pass_count"]

    def pair(ref):
        return (
            sum(row["status"] == "pass" and r2[ref][slot]["status"] == "fail" for slot, row in r2[PICK].items()),
            sum(row["status"] == "fail" and r2[ref][slot]["status"] == "pass" for slot, row in r2[PICK].items()),
        )

    def p_value(ref):
        result = (r2_summary["paired_vs_incumbent"][PICK] if ref == BASE else
                  r2_summary["paired_pick_vs_fixed"][f"pick vs {ref}"])
        return result["template_clustered_p"]

    differences = [passed(BASE, t) - passed(PICK, t) for t in templates]
    deficits = [d for d in differences if d > 0]
    interval = tuple(r2_summary["paired_vs_incumbent"][PICK]["template_bootstrap95_points"])
    cart_row = by_model[stats.FIXED[LITE]][CART]
    other_lite = [r["k"] / r["n"] for t, r in by_model[stats.FIXED[LITE]].items() if t != CART]
    small_failures = [(model, t) for model in stats.FIXED.values() for t, r in by_model[model].items()
                      if Fraction(r["k"], r["n"]) < Fraction(80, 100)]
    premise({model for model, _ in small_failures} == {stats.FIXED[LITE]}, f"all failures below 80% are Flash-Lite's: {small_failures}")
    premise(sorted(t for _, t in small_failures) == [CART, "timezone-conversion"], f"they are cart total and timezone conversion: {small_failures}")
    tz_row = by_model[stats.FIXED[LITE]]["timezone-conversion"]
    cart_calls = sum(t == CART for (t, _, _) in r2[LITE])
    tz_calls = sum(t == "timezone-conversion" for (t, _, _) in r2[LITE])
    cart_json = [json_object(row["output"]) for (t, _, _), row in r2[LITE].items() if t == CART]
    premise(all(isinstance(a, dict) and set(a) == {"total"} and type(a["total"]) in (int, float) for a in cart_json),
            "every Flash-Lite cart-total answer is valid JSON with a numeric total")
    cart_totals = defaultdict(set)
    for (t, case_id, _), row in r2[LITE].items():
        if t == CART:
            cart_totals[case_id].add(json_object(row["output"])["total"])
    premise(all(len(totals) > 1 for totals in cart_totals.values()),
            "Flash-Lite's cart total changed from run to run on every cart")
    errors = cart_errors(cases[CART], r2[LITE])

    escalate = {case["id"] for case in cases["escalation-decision"] if case["reference_output"]["escalate"] is True}
    false_escalations = Counter(
        case_id for (t, case_id, _), row in r2[MIMO].items()
        if t == "escalation-decision" and case_id in escalate
        and row["status"] == "fail" and object_answer(row).get("escalate") is False
    )
    missing_tier = sum("tier" not in object_answer(row) for (t, _, _), row in r2[GLM].items()
                       if t == "lead-scoring")
    empty_meeting = sum(not (row["output"] or "").strip() for (t, _, _), row in r2[GLM].items()
                        if t == "meeting-action-items")

    timeouts = Counter(
        row["model"] for row in stats.jsonl(stats.SNAPSHOT / "runs.jsonl")
        if row["slug"] == "timezone-conversion" and row["extra_stage"] is None and row["status"] == "failed"
        and (row["provider_outage_cause"] == "provider_timeout" or row["platform_failure_cause"] == "upstream_timeout")
    )
    timezone_measured = {r["model"] for r in stats.scored_rows(parsed["timezone-conversion"])}
    # "Kept timing out" means multiple timed-out non-probe runs and no successful measurement.
    unmeasured_timeouts = {model: n for model, n in timeouts.items() if model not in timezone_measured}
    repeated_timeouts = sum(n > 1 for n in unmeasured_timeouts.values())
    tokens = [row["reasoning_tokens"] or 0 for row in r2[BASE].values()]

    # Each entry is (literal paper fragment, computation, format specification).
    # Tuples of values and specs keep related operands within the same unique fragment.
    claims = [
        # Abstract
        ("Across {} synthetic tasks, per-task search found a cheaper model with an equal or better eval score on all {}, "
         "at a median {}× lower cost ({}× in total).",
         lambda: (len(parsed), check(fewer_cost == equal_or_better, equal_or_better),
                  st.median(ratios.values()), incumbent_cost / pick_cost),
         ("d", "d", ".0f", ".0f")),
        ("On {} held-out cases the search never saw, those picks passed {} of calls against {} for the incumbent—a "
         "difference we cannot tell from chance—at {} of the cost per call and {}× faster median latency, "
         "while single cheap models used everywhere dropped to {}–{} with large task-specific failures.",
         lambda: (n_cases, rate(PICK), rate(BASE), share(PICK), latencies[BASE][0] / latencies[PICK][0],
                  min(rate(r) for r in stats.FIXED), max(rate(r) for r in stats.FIXED)),
         ("d", ".1%", ".1%", ".1%", ".1f", ".1%", ".1%")),
        # Figure 1
        ("Filled marks: the {} held-out cases, {} runs each.", lambda: (n_cases, reps), ("d", "d")),
        ("Passing all {}–{} selection cases is harder than passing {} held-out cases",
         lambda: (min(selection_sizes), max(selection_sizes), common(heldout_sizes)), ("d", "d", "d")),
        # Figure 3 (PPF)
        ("Each dot is a model measured on the route's {}-case eval",
         lambda: len(selection[PPF_ROUTE]), "d"),
        ("on this route paying more buys more passes ({} of {} cases at ${}, {} at ${}, {} at ${})",
         lambda: (ppf_front[0][1], len(selection[PPF_ROUTE]), ppf_front[0][0], ppf_front[1][1], ppf_front[1][0],
                  ppf_front[2][1], ppf_front[2][0]),
         ("d", "d", ".4f", "d", ".4f", "d", ".4f")),
        ("BenchRouter selects DeepSeek V4.1 Flash, which passes all {} cases, one more than the incumbent, "
         "at {} of its cost",
         lambda: (check(picks[PPF_ROUTE]["model"] == "deepseek/deepseek-v4.1-flash"
                        and picks[PPF_ROUTE]["k"] == len(selection[PPF_ROUTE])
                        and picks[PPF_ROUTE]["k"] - baselines[PPF_ROUTE]["k"] == 1, picks[PPF_ROUTE]["k"]),
                  shares[PPF_ROUTE]), ("d", ".1%")),
        # Section 2 and Figure 4
        ("## 2. {} tasks, {} cheaper models", lambda: (len(parsed), fewer_cost), ("Word", "word")),
        ("The task gallery has {} synthetic templates", lambda: len(parsed), "d"),
        ("Each has {}–{} selection cases ({} in total)",
         lambda: (min(selection_sizes), max(selection_sizes), sum(selection_sizes)), ("d", "d", ",d")),
        ("Each template got {} BenchRouter search.", lambda: common(search_counts.values()), "word"),
        ("All {} searches ran in one {}-hour window in {}",
         lambda: (len(manifest["exported_sets"]), hours, start), ("d", ".0f", "%B %Y")),
        ("{}", lambda: manifest["counts"]["model_runs"]
         - manifest["counts"]["model_runs_by_action"].get("run", 0), "no reuse"),
        ("The searches measured {} models, {} template–model pairs in all, and cost ${}.",
         lambda: (len({r["model"] for r in scored}), sum(coverage), manifest["counts"]["billed_cost_usd_total"]),
         ("d", "d", ".2f")),
        ("Cost and pass pattern for all {} tasks on their selection cases", lambda: len(parsed), "d"),
        ("the dashed line is the median, {}.", lambda: st.median(shares.values()), ".2%"),
        ("Pass rate of the {} models the searches measured on the most tasks", lambda: n_figure_models, "word"),
        ("The bottom row marks the {} tasks whose pick is another model", lambda: other_picks.total(), "d"),
        ("Claude Haiku 5.5 and Ling 3.0 Flash on {} each", lambda: common(
            [other_picks["anthropic/claude-haiku-5.5"], other_picks["inclusionai/ling-3.0-flash"]]), "d"),
        ("GLM 5.3 Flash and Gemma 4 31B on {} each", lambda: common(
            [other_picks[stats.FIXED[GLM]], other_picks["google/gemma-4-31b-it"]]), "d"),
        ("Ling 3.0 Flash VL, MiMo V2.6 Flash, Gemini 3.5 Flash-Lite and GPT-6 Luna on {} each",
         lambda: common([other_picks[m] for m in ("inclusionai/ling-3.0-flash-vl", stats.FIXED[MIMO],
                                                 stats.FIXED[LITE], "openai/gpt-6-luna")]), "d"),
        # Section 2.1
        ("On {} templates the pick passed every selection case.", lambda: len(picks) - len(missed), "d"),
        ("On the other {}, {}, the pick missed {} case",
         lambda: (len(missed), sum(scorer_by_template[t] == "judge_compare@1" for t in missed),
                  common([r["n"] - r["k"] for r in missed.values()])), ("word", "both judges", "word")),
        ("release-notes summary ({} of {} against {})",
         lambda: (picks[RELEASE]["k"], picks[RELEASE]["n"], baselines[RELEASE]["k"]), ("d", "d", "d")),
        ("search-query rewrite ({} of {} against {})",
         lambda: (picks["search-query-rewrite"]["k"], picks["search-query-rewrite"]["n"],
                  baselines["search-query-rewrite"]["k"]), ("d", "d", "d")),
        ("The incumbent missed at least one case on {} templates.",
         lambda: sum(not stats.full_pass(b) for b in baselines.values()), "d"),
        ("The median pick cost {} as much as the incumbent, {}× less",
         lambda: (st.median(shares.values()), st.median(ratios.values())), (".2%", ".0f")),
        ("ranging from {}× less on IBAN extraction to {}× less on PII detection",
         lambda: (check(ratios["iban-extraction"] == max(ratios.values()) and ratios["pii-detection"] == min(ratios.values()),
                        ratios["iban-extraction"]), ratios["pii-detection"]), (".0f", ".1f")),
        ("Over all {} templates together, the picks cost ${} against ${}, {}× less.",
         lambda: (len(picks), pick_cost, incumbent_cost, incumbent_cost / pick_cost), ("d", ".3f", ".2f", ".1f")),
        # Section 2.2
        ("{} different models are picks (Figure 4b), led by Particle-1 on {} templates and Hy4 Flash on {}.",
         lambda: (len(pick_counts), check([m for m, _ in pick_counts.most_common(2)] == [PARTICLE_MODEL, HY4_MODEL],
                                          pick_counts[PARTICLE_MODEL]), pick_counts[HY4_MODEL]), ("Word", "d", "d")),
        ("Particle-1 passes every selection case on only {} of the {} templates where it was measured.",
         lambda: (sum(map(stats.full_pass, by_model[PARTICLE_MODEL].values())), len(by_model[PARTICLE_MODEL])), ("d", "d")),
        ("On a typical template {} cheaper models passed every case, but which {} changed",
         lambda: (st.median(cheaper_full), st.median(cheaper_full)), ("word", "word")),
        ("use the same {} cases, {} runs each, for every row; the incumbent at minimal reasoning was added after a review.",
         lambda: (n_cases, reps), ("d", "word")),
        # Section 2.3
        ("Gemini 3.5 Flash-Lite averages {} on the {} other templates where it was measured.",
         lambda: (st.fmean(other_lite), len(other_lite)), (".1%", "d")),
        ("it missed {} of the {} cart-total selection cases and all {} held-out cart-total calls.",
         lambda: (cart_row["n"] - cart_row["k"], cart_row["n"],
                  metrics[LITE][0][CART]["scored"] - passed(LITE, CART)), ("d", "d", "d")),
        ("off by ${} to ${}, and the total changed from run to run.",
         lambda: (min(errors), max(errors)), (".2f", ".2f")),
        ("It used {} reasoning tokens on a multi-step calculation",
         lambda: sum(row["reasoning_tokens"] or 0 for (t, _, _), row in r2[LITE].items() if t == CART), "word"),
        ("Among the {} cheap models, Flash-Lite had the only {} selection failures below 80%, cart total and timezone "
         "conversion ({} of {} cases), and both repeated on held-out cases ({} and {} of {} calls).",
         lambda: (len(stats.FIXED), len(small_failures), tz_row["k"], tz_row["n"],
                  passed(LITE, CART), passed(LITE, "timezone-conversion"),
                  check(cart_calls == tz_calls, cart_calls)), ("word", "word", "d", "d", "d", "d", "d")),
        ("of {} model–case pairs that failed at least once in {} held-out runs, {} passed on another run.",
         lambda: (len(failures), reps, flaky), ("d", "word", "d")),
        ("with an AUC of {} ({} pairs; 0.5 is chance and 1 is perfect).",
         lambda: (float(stats.auc(loo)), len(loo)), (".3f", "d")),
        ("those averaging at least 95% ({} pairs), {} of measurements still missed a case",
         lambda: (len(strong), sum(not passed for passed, _ in strong) / len(strong)), ("d", ".1%")),
        ("the average predicted which ones with an AUC of only {}, close to chance",
         lambda: float(stats.auc(strong)), ".3f"),
        ("Pass rates also barely correlate between templates (mean Spearman {}).", lambda: rho, ".3f"),
        ("the search measured a median of {} models per template", lambda: st.median(coverage), ".0f"),
        # Section 2.4
        ('answering "do not escalate" on all {} runs of a case that should escalate.',
         lambda: max(false_escalations.values(), default=0), "word"),
        ("left the required `tier` field out of {} lead-scoring answers", lambda: missing_tier, "word"),
        ("returned {} empty answer{} on meeting action items.",
         lambda: (empty_meeting, empty_meeting), ("word", "plural")),
        # Section 3
        ("each template has {} held-out cases, drawn at random before the search and never used by it: {} in total.",
         lambda: (common(heldout_sizes), n_cases), ("d", "d")),
        ("the incumbent and {} cheap models (GLM 5.3 Flash, MiMo V2.6 Flash and Gemini 3.5 Flash-Lite) "
         "on every held-out case, {} times each.", lambda: (len(stats.FIXED), reps), ("word", "word")),
        ("and {} Each pick used the settings from its search", lambda: call_errors, "no errors"),
        ("The picks passed {} of {} held-out calls and the incumbent {}.",
         lambda: (rate(PICK), metrics[PICK][2], rate(BASE)), (".1%", ",d", ".1%")),
        ("the incumbent alone passed {} calls and the pick alone {}", lambda: pair(BASE)[::-1], ("d", "d")),
        ("(p = {}; 95% interval of the difference, {} to {} points).",
         lambda: (p_value(BASE), *interval), (".2f", "+.1f", "+.1f")),
        ("The incumbent did better on {} templates, by {} or {} calls of {}, the pick on {}, and they tied on {}.",
         lambda: (len(deficits), min(deficits), max(deficits), common([n * reps for n in heldout_sizes]),
                  sum(d < 0 for d in differences), differences.count(0)), ("d", "d", "d", "d", "d", "d")),
        ("The picks cost {} as much per call (${} against ${}) and were {}× faster at median latency "
         "({} s against {} s; p95 {} s against {} s), while avoiding MiMo V2.6 Flash's {} s p95 tail (Table 1).",
         lambda: (share(PICK), cost(PICK), cost(BASE), latencies[BASE][0] / latencies[PICK][0],
                  latencies[PICK][0], latencies[BASE][0], latencies[PICK][1], latencies[BASE][1],
                  latencies[MIMO][1]),
         (".1%", ".6f", ".6f", ".1f", ".1f", ".1f", ".1f", ".1f", ".1f")),
        ("MiMo V2.6 Flash passed {}, GLM 5.3 Flash {} and Flash-Lite {}.",
         lambda: (rate(MIMO), rate(GLM), rate(LITE)), (".1%", ".1%", ".1%")),
        ("The picks beat GLM 5.3 Flash ({} calls to {}; p = {})",
         lambda: (*pair(GLM), p_value(GLM)), ("d", "d", ".3f")),
        ("and Flash-Lite ({} to {}; p = {}), and cost slightly less",
         lambda: (*pair(LITE), p_value(LITE)), ("d", "d", ".3f")),
        ("({} of the incumbent's cost against {}).", lambda: (share(PICK), share(GLM)), (".1%", ".1%")),
        ("They passed {} point more than MiMo V2.6 Flash, which is not significant ({} to {}; p = {}), "
         "and MiMo cost slightly less ({}).", lambda: (100 * (rate(PICK) - rate(MIMO)), *pair(MIMO), p_value(MIMO), share(MIMO)),
         (".1f", "d", "d", ".2f", ".1%")),
        ("Flash-Lite passed {} of {} calls on cart total, {} on lead scoring and {} each on ticket triage and "
         "timezone conversion, where the picks passed all {}.",
         lambda: (passed(LITE, CART), metrics[LITE][0][CART]["scored"], passed(LITE, "lead-scoring"),
                  common([passed(LITE, t) for t in ("ticket-triage", "timezone-conversion")]),
                  common([passed(PICK, t) for t in (CART, "lead-scoring", "ticket-triage", "timezone-conversion")])),
         ("d", "d", "d", "d", "d")),
        ("All {} cheap models also lost calls on release-notes summary ({} to {} of {}), "
         "a judge-scored template where the pick passed {} and the incumbent {}.",
         lambda: (sum(passed(role, RELEASE) < metrics[role][0][RELEASE]["scored"] for role in stats.FIXED),
                  min(passed(role, RELEASE) for role in stats.FIXED), max(passed(role, RELEASE) for role in stats.FIXED),
                  common([metrics[role][0][RELEASE]["scored"] for role in stats.FIXED]),
                  passed(PICK, RELEASE), passed(BASE, RELEASE)), ("word", "d", "d", "d", "d", "d")),
        ("on the same calls: it passed {} at {} of its default cost, and the picks cost {}× less than that.",
         lambda: (rate(MINIMAL), share(MINIMAL), cost(MINIMAL) / cost(PICK)), (".1%", "third", ".1f")),
        # Section 5
        ("An LLM agent drafted the {} templates, their cases and expected answers", lambda: len(selection), "d"),
        ("Each template's {} held-out cases were drawn at random with a fixed seed (`paper/heldout/split.py`), "
         "leaving {} selection cases and {} held-out cases.",
         lambda: (common(heldout_sizes), sum(selection_sizes), n_cases), ("d", ",d", "d")),
        ("{}", lambda: sum(bool(case.get("critical"))
         for dataset in (selection, cases) for rows in dataset.values() for case in rows), "no critical"),
        ("Each template got {} search, in which BenchRouter", lambda: common(search_counts.values()), "word"),
        ("The number of models measured is an outcome of the search: {} to {} on {} templates, "
         "and {} on {} where few models qualified.",
         lambda: (min(core_coverage), max(core_coverage), len(core_coverage), extended_coverage, len(extended_coverage)),
         ("d", "d", "d", "list", "word")),
        ("On timezone conversion {} challengers were left unmeasured because their providers timed out, {} of them repeatedly.",
         lambda: (len(unmeasured_timeouts), repeated_timeouts), ("word", "word")),
        ("**Scoring.** {} templates are scored by exact match on named JSON fields",
         lambda: scorers["field_match@1"], "d"),
        ("and {} by exact match of the whole object, including key order.",
         lambda: (scorers["json_exact@1"], scorer_by_template["json-repair"] == "json_exact@1"), "json repair"),
        ("The other {} (meeting action items, release-notes summary, search-query rewrite and "
         "support-reply summarization) use an LLM judge", lambda: scorers["judge_compare@1"], "d"),
        ("the incumbent and the {} cheap models were called at provider defaults",
         lambda: len(stats.FIXED), "word"),
        ("the incumbent reasoned on {} of {} held-out calls (median {} reasoning tokens) and Flash-Lite {} did.",
         lambda: (sum(n > 0 for n in tokens), len(tokens), st.median(tokens),
                  sum((row["reasoning_tokens"] or 0) > 0 for row in r2[LITE].values())), (",d", ",d", ".0f", "never")),
        # Section 7
        ("Each selection result is {} run over {}–{} cases; one case in 40 is {} points.",
         lambda: (common(runs_per_measurement.values()), min(selection_sizes), max(selection_sizes), 100 / 40),
         ("word", "d", "d", ".1f")),
        ("the held-out run's {} repeats ({} of {} pairs that failed at least once passed on another run)",
         lambda: (reps, flaky, len(failures)), ("word", "d", "d")),
        ("the held-out comparison with the incumbent ({} points behind; interval {} to {})",
         lambda: (100 * (rate(BASE) - rate(PICK)), *interval), (".1f", "+.1f", "+.1f")),
        ("{} full-pass measurements were excluded for latency", lambda: excluded_full["too_slow"], "d"),
        ("full-pass measurements were excluded for latency and {} for cost;",
         lambda: excluded_full["too_expensive"], "d"),
        ("At minimal reasoning it cost {} as much, so the picks' saving against it is {}×, not {}×.",
         lambda: (share(MINIMAL), cost(MINIMAL) / cost(PICK), cost(BASE) / cost(PICK)), ("third", ".1f", ".0f")),
    ]

    # Table 1. A row is the smallest fragment that identifies every cell's policy.
    for name, model, role in (
        ("Incumbent (Gemini 3.8 Flash)", stats.INC, BASE),
        ("Incumbent at minimal reasoning", None, MINIMAL),
        ("MiMo V2.6 Flash", stats.FIXED[MIMO], MIMO),
        ("GLM 5.3 Flash", stats.FIXED[GLM], GLM),
        ("Gemini 3.5 Flash-Lite", stats.FIXED[LITE], LITE),
        ("**BenchRouter per-task search**", None, PICK),
    ):
        if role == MINIMAL:
            cell, selection_values = "—", ()
        else:
            rows = picks if role == PICK else by_model[model]
            selection_values = (sum(map(stats.full_pass, rows.values())), len(rows))
            cell = "{} of {}" if role in (BASE, PICK) else "{} of {} measured"
        cells = (cell, "{}", "{} of {}", "{}", "{} s / {} s")
        if role == PICK:
            cells = tuple(f"**{cell}**" for cell in cells)
        values = (*selection_values, rate(role), metrics[role][3],
                  sum(cell["scored"] > 0 for cell in metrics[role][0].values()), share(role), *latencies[role])
        specs = ("d",) * len(selection_values) + (".1%", "d", "d", ".0%" if role == BASE else ".1%", ".1f", ".1f")
        claims.append(("| " + name + " | " + " | ".join(cells) + " |", lambda values=values: values, specs))
    return claims


def object_answer(row):
    try:
        answer = json.loads(row["output"] or "")
    except json.JSONDecodeError:
        return {}
    return answer if isinstance(answer, dict) else {}


WORDS = dict(enumerate(("no", "one", "two", "three", "four", "five", "six", "seven", "eight",
                        "nine", "ten", "eleven", "twelve")))
WORDS[50] = "fifty"


def format_value(value, spec):
    if spec in ("word", "Word"):
        word = WORDS.get(value, str(value))
        return word.capitalize() if spec == "Word" else word
    if spec == "plural":
        return "" if value == 1 else "s"
    if spec == "both judges":
        return "both judge-scored" if value == 2 else f"{value} judge-scored"
    if spec == "list":
        names = [str(item) for item in value]
        return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else ", ".join(names)
    if spec == "third":
        return "a third" if round(value * 100) == 33 else format(value, ".1%")
    if spec == "never":
        return "never" if value == 0 else f"{value} times"
    if spec == "no errors":
        return "no call failed." if value == 0 else f"{value} calls failed."
    if spec == "no reuse":
        return "no stored result was reused." if value == 0 else f"{value} stored results were reused."
    if spec == "no critical":
        return "No case was marked critical." if value == 0 else f"{value} cases were marked critical."
    if spec == "json repair":
        count, is_json_repair = value
        return "JSON repair" if count == 1 and is_json_repair else f"{count} templates"
    if spec == "p at most .003":
        return "0.003" if value <= .003 else format(value, ".6f")
    if spec == "rounded range":
        return format_value(common([round(ratio) for ratio in value]), "word")
    if isinstance(value, str):
        return value
    rendered = format(value, spec)
    return "−" + rendered[1:] if rendered.startswith("-") else rendered


def report_claims(claims, paper_text):
    failures = 0
    for template, compute, spec in claims:
        value = compute()
        if value == "<claim premise failed>":
            fragment = value
        else:
            values, specs = (value, spec) if isinstance(spec, tuple) else ((value,), (spec,))
            fragment = template.format(*(format_value(v, f) for v, f in zip(values, specs, strict=True)))
        matched = fragment in paper_text
        failures += not matched
        if matched:
            print(f"PASS | {fragment} | computed {value!s}")
        else:
            parts = list(Formatter().parse(template))
            pattern = "".join(
                re.escape(literal) + ((r"[^|\n]+" if i == len(parts) - 1 else r"[^|\n]+?")
                                      if field is not None else "")
                for i, (literal, field, _, _) in enumerate(parts)
            )
            found = re.search(pattern, paper_text) if re.sub(r"\{\}", "", template).strip() else None
            print(f"FAIL | paper: {found[0] if found else '(no matching fragment)'} | computed: {fragment} ({value!s})")
    return failures


def main():
    paper_text = (PAPER / "paper.md").read_text(encoding="utf-8")
    existing = build_claims()
    checked = len(existing)
    failures = report_claims(existing, paper_text)
    instruction_split = live.R4_INSTRUCTION_SPLIT if live.R4_INSTRUCTION_SPLIT.is_file() else None
    skips = SKIPS if instruction_split is not None else (*SKIPS, *R4_LABEL_SKIPS)
    try:
        additional = live_claims(instruction_split)
    except (OSError, ValueError, KeyError, ImportError, SystemExit) as error:
        print(f"FAIL | live benchmark inputs | {error}")
        checked += 1
        failures += 1
    else:
        checked += len(additional)
        failures += report_claims(additional, paper_text)
    for reason in skips:
        print(f"SKIP | {reason}")
    print(f"{checked} claims: {checked - failures} PASS, {failures} FAIL, {len(skips)} SKIP")
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
