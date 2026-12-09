"""Regenerate the selection and R2 statistics offline with the standard library.

    python3 stats_v4.py > stats_v4-out.txt
"""
import json
import math
import statistics as st
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, groupby
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
R2 = REPO / "paper/heldout/r2"
SNAPSHOT = REPO / "gallery/snapshot-2026-11-18"
INC = "google/gemini-3.8-flash"
FIXED = {
    "fixed:glm-5.3-flash": "z-ai/glm-5.3-flash",
    "fixed:mimo-v2.6-flash": "xiaomi/mimo-v2.6-flash",
    "fixed:gemini-3.5-flash-lite": "google/gemini-3.5-flash-lite",
}
ROLES = ["incumbent", *FIXED, "pick"]
SCORED = {"pass", "fail"}


def load_json(path):
    return json.loads(path.read_text())


def jsonl(path):
    with path.open() as lines:
        return [json.loads(line) for line in lines if line.strip()]


def section(title):
    print(f"\n{'=' * 100}\n{title}\n{'=' * 100}")


def scored_rows(template):
    return template["chain"] + template["other"]


def main_matrix(parsed):
    return {
        template: {row["model"]: row for row in scored_rows(record) if row["main"]}
        for template, record in parsed.items()
    }


def incumbent(record):
    baseline, = (row for row in record["chain"] if row["model"] == INC and row["status"] == "baseline")
    return baseline


def full_pass(row):
    return row["k"] == row["n"]


def scope(parsed, matrix, manifest):
    section("[2] Selection search scope")
    cases = {t: len(jsonl(REPO / "templates" / t / "cases.jsonl")) for t in parsed}
    assert cases == {t: r["cases"] for t, r in parsed.items()}, "Selection case counts disagree with parsed.json"
    coverage = sorted(len(rows) for rows in matrix.values())
    rows = [row for record in parsed.values() for row in scored_rows(record)]
    failed = Counter(row["reason"] for record in parsed.values() for row in record["unmeasured"])
    judged = [t for t in parsed if load_json(REPO / "templates" / t / "scorer.json")["builtin"] == "judge_compare@1"]
    judge_cost = sum(row["ledger_cost"] - row["cost"] for t in judged for row in scored_rows(parsed[t]))
    run_range = manifest["run_time_range"]
    counts = manifest["counts"]
    print(f"{len(parsed)} templates; selection cases per template min/median/max/total "
          f"{min(cases.values())}/{st.median(cases.values()):g}/{max(cases.values())}/{sum(cases.values())}")
    print(f"{sum(coverage)} main-pass model-template pairs; {len({row['model'] for row in rows})} distinct models "
          f"measured; {len(rows)} scored rows, including {sum(not row['main'] for row in rows)} extra-profile rows")
    print(f"Main-pass models measured per template min/median/max {coverage[0]}/{st.median(coverage):g}/{coverage[-1]}")
    print(f"Sorted counts per template: {coverage}")
    print(f"Failed non-probe runs ({sum(failed.values())}) by reason: {dict(failed.most_common())}")
    print(f"Search run time (UTC): {run_range['min_started_at']} to {run_range['max_uploaded_at']}")
    print(f"Manifest model runs by status: {counts['model_runs_by_status']}")
    print(f"Manifest model runs by stage: {counts['model_runs_by_extra_stage']}")
    print(f"Search billed cost: ${counts['billed_cost_usd_total']:.6f}")
    print(f"Judge cost (ledger minus model-only cost on scored rows): ${judge_cost:.6f} across {len(judged)} templates")
    print(f"Manifest anomalies by type: {dict(Counter(a['type'] for a in manifest['anomalies']))}")
    for t, record in parsed.items():
        for row in scored_rows(record):
            if row.get("billing_gap"):
                print(f"Billing gap: {t} / {row['model']} / {row['profile']}, "
                      f"ledger ${row['ledger_cost']:.6f}, model cost ${row['cost']:.6f}")


def selection_comparison(picks, baselines):
    section("[2.1] Pick vs incumbent on selection cases")
    n = len(picks)
    print(f"Pick is another model: {sum(row['model'] != INC for row in picks.values())}/{n}")
    print(f"Pick costs less: {sum(row['cost'] < baselines[t]['cost'] for t, row in picks.items())}/{n}")
    print(f"Pick fully passes: {sum(map(full_pass, picks.values()))}/{n}")
    print(f"Pick passes at least as many: {sum(row['k'] >= baselines[t]['k'] for t, row in picks.items())}/{n}")
    for label, rows in (("Pick", picks), ("Incumbent", baselines)):
        misses = [f"{t} (pick {picks[t]['k']}/{picks[t]['n']}, incumbent {baselines[t]['k']}/{baselines[t]['n']})"
                  for t, row in rows.items() if not full_pass(row)]
        print(f"{label} misses a selection case on {len(misses)} templates: {', '.join(misses) or 'none'}")

    shares = {t: row["cost"] / baselines[t]["cost"] for t, row in picks.items()}
    ratios = {t: baselines[t]["cost"] / row["cost"] for t, row in picks.items()}
    for label, values, fmt in (("Pick cost as % of incumbent", shares, ".4%"),
                               ("Incumbent / pick cost ratio", ratios, ".4f")):
        ordered = sorted(values, key=values.get)
        lo, hi = ordered[0], ordered[-1]
        # NumPy percentile's default linear interpolation, as in stats_gallery.py.
        q1, median, q3 = st.quantiles(values.values(), method="inclusive")
        print(f"{label}: min {values[lo]:{fmt}} ({lo}), Q1 {q1:{fmt}}, median {median:{fmt}}, "
              f"Q3 {q3:{fmt}}, max {values[hi]:{fmt}} ({hi})")

    pick_cost = sum(row["cost"] for row in picks.values())
    inc_cost = sum(row["cost"] for row in baselines.values())
    print(f"Pooled costs: pick ${pick_cost:.6f}, incumbent ${inc_cost:.6f}, "
          f"pick share {pick_cost / inc_cost:.4%}, incumbent / pick {inc_cost / pick_cost:.4f}x")
    model, count = Counter(row["model"] for row in picks.values()).most_common(1)[0]
    median = st.median(ratios[t] for t, row in picks.items() if row["model"] == model)
    print(f"Most frequent pick: {model}, {count} templates, median incumbent / pick ratio {median:.4f}x")


def selection_models(picks, by_model):
    section("[2.2] Selection picks and single-model policies")
    counts = Counter(row["model"] for row in picks.values())
    profiles = Counter((row["model"], row["profile"]) for row in picks.values())
    print(f"Distinct pick models: {len(counts)}")
    print("Picks by model:")
    for model, count in counts.most_common():
        print(f"  {model}: {count}")
    print("Picks by model and profile:")
    for (model, profile), count in profiles.most_common():
        print(f"  {model} / {profile}: {count}")

    def model_line(model):
        rows = by_model.get(model, {}).values()
        mean = f"{st.fmean(row['k'] / row['n'] for row in rows):.4%}" if rows else "n/a"
        print(f"  {model}: {len(rows)} measured, {sum(map(full_pass, rows))} fully passed, "
              f"mean pass rate {mean}, picked {counts[model]}")

    print("Incumbent and models with main-pass coverage >= 80%:")
    model_line(INC)
    for model in sorted(by_model):
        if model != INC and len(by_model[model]) * 5 >= len(picks) * 4:
            model_line(model)
    print("Three fixed cheap models at any coverage:")
    for model in FIXED.values():
        model_line(model)

    cheap_measured = set().union(*(by_model.get(model, {}) for model in FIXED.values()))
    cheap_full = {t for model in FIXED.values() for t, row in by_model.get(model, {}).items() if full_pass(row)}
    none_measured = sorted(picks.keys() - cheap_measured)
    print(f"Best of three cheap models: {len(cheap_full)}/{len(picks)} templates with a full pass; "
          f"{len(none_measured)} with none measured: {', '.join(none_measured) or 'none'}")
    print(f"  Templates with a full pass by a cheap model: {', '.join(sorted(cheap_full)) or 'none'}")
    challengers = Counter(t for model, rows in by_model.items() if model != INC
                          for t, row in rows.items() if full_pass(row))
    per_template = [challengers[t] for t in picks]
    print(f"Fully passing non-incumbent main-pass models per template: median {st.median(per_template):g}; "
          f"distribution (models: templates) {dict(sorted(Counter(per_template).items()))}")
    return len(cheap_measured), len(cheap_full)


def ranks(values):
    """Average the one-based ranks of tied values."""
    result = [0.0] * len(values)
    ordered = sorted(enumerate(values), key=lambda item: item[1])
    start = 1
    for _, group in groupby(ordered, key=lambda item: item[1]):
        indices = [i for i, _ in group]
        stop = start + len(indices)
        for i in indices:
            result[i] = (start + stop - 1) / 2
        start = stop
    return result


def auc(pairs):
    """Rank-sum ROC AUC, with half credit for tied scores (auc.py)."""
    labels, values = zip(*pairs) if pairs else ((), ())
    positive = sum(labels)
    negative = len(labels) - positive
    if not positive or not negative:
        return "n/a"
    rank_sum = sum(rank for label, rank in zip(labels, ranks(values)) if label)
    return f"{(rank_sum - positive * (positive + 1) / 2) / (positive * negative):.3f}"


def selection_signal(matrix, by_model):
    section("[2.3] Main-pass matrix: Spearman and leave-one-out AUC")
    rates = {t: {m: Fraction(row["k"], row["n"]) for m, row in rows.items()} for t, rows in matrix.items()}
    rhos = []
    for a, b in combinations(rates.values(), 2):
        common = sorted(a.keys() & b.keys())
        x, y = [a[m] for m in common], [b[m] for m in common]
        if len(common) >= 5 and len(set(x)) > 1 and len(set(y)) > 1:
            rhos.append(st.correlation(ranks(x), ranks(y)))
    rho = f"{st.fmean(rhos):.3f}" if rhos else "n/a"
    print(f"Mean Spearman: {rho} across {len(rhos)}/{math.comb(len(matrix), 2)} template pairs "
          f"(at least 5 common models and non-constant pass rates on both templates)")

    loo = []
    for model, rows in by_model.items():
        if len(rows) > 1:
            total = sum(rates[t][model] for t in rows)
            for t, row in rows.items():
                loo.append((full_pass(row), (total - rates[t][model]) / (len(rows) - 1)))
    strong = [(passed, mean) for passed, mean in loo if mean >= Fraction(95, 100)]
    missed = sum(not passed for passed, _ in strong)
    miss_share = f"{missed / len(strong):.4%}" if strong else "n/a"
    print(f"LOO mean predicting full pass: AUC {auc(loo)} on {len(loo)} model-template pairs "
          f"(at least one other measurement for the model)")
    print(f"Strong pairs (LOO mean >= 95%): {len(strong)}, missed a case {missed} ({miss_share}), AUC {auc(strong)}")


def heldout_inputs(parsed, manifest, summary):
    cases = {path.stem: jsonl(path) for path in sorted((REPO / "heldout").glob("*.jsonl"))}
    calls = {row["key"]: row for row in jsonl(R2 / "calls.jsonl")}  # latest attempt wins, as in r1.py
    scores = jsonl(R2 / "scores.jsonl")
    score_keys = {row["key"] for row in scores}
    assert len(score_keys) == len(scores) and score_keys == calls.keys(), "R2 calls and scores do not match"
    pick_templates = {row["template"] for row in calls.values() if "pick" in row["roles"]}
    templates = cases.keys() & parsed.keys() & pick_templates
    excluded = {}
    pending = {r["slug"]: r["status"] for r in manifest.get("templates_not_decided", [])}
    for t in sorted((cases.keys() | parsed.keys() | pick_templates) - templates):
        reasons = []
        if t not in parsed:
            status = f" (search {pending[t]})" if t in pending else ""
            reasons.append(f"no pick in parsed.json{status}")
        if t not in pick_templates:
            reasons.append("no R2 pick calls")
        if t not in cases:
            reasons.append("no held-out cases")
        excluded[t] = ", ".join(reasons)

    slots = {(t, case["id"], rep) for t in templates for case in cases[t] for rep in range(summary["reps"])}
    by_role = {role: {} for role in ROLES}
    by_model_case = defaultdict(list)
    for score in scores:
        t = score["template"]
        if t not in templates:
            continue
        if not score["roles"]:
            continue  # calls of a model that is no longer the template's pick; scores.jsonl carries today's roles
        call = calls[score["key"]]
        assert all(score[field] == call[field] for field in ("template", "case_id", "rep", "model")), score["key"]
        assert score["status"] in SCORED | {"error", "judge_error"}, score["key"]
        slot = (t, score["case_id"], score["rep"])
        for role in score["roles"]:
            model = parsed[t]["chain"][0]["model"] + f"#pick:{t}" if role == "pick" else FIXED.get(role, INC)
            assert score["model"] == model and slot not in by_role[role], score["key"]
            by_role[role][slot] = call | {"status": score["status"]}
        if score["status"] in SCORED:
            by_model_case[(t, score["model"], score["case_id"])].append(score["status"])
    for role, rows in by_role.items():
        assert rows.keys() == slots, f"R2 call slots differ for {role}"
    return cases, templates, excluded, by_role, by_model_case


def role_metrics(rows):
    per_template = defaultdict(lambda: dict(pass_count=0, scored=0, errors=0))
    costs = []
    for (t, _, _), row in rows.items():
        status = row["status"]
        cell = per_template[t]
        cell["pass_count"] += status == "pass"
        cell["scored"] += status in SCORED
        cell["errors"] += status not in SCORED
        if status in SCORED:
            costs.append(row["cost_usd"] or 0)
    passed = sum(cell["pass_count"] for cell in per_template.values())
    full = sum(0 < cell["scored"] == cell["pass_count"] for cell in per_template.values())
    return per_template, passed, len(costs), full, st.fmean(costs)


def table_one(picks, by_model, cheap, metrics, summary):
    section("[Table 1] Selection and R2 results by policy")
    inc_cost = metrics["incumbent"][-1]
    print("Policy | selection measured / fully passed | R2 calls passed | R2 templates at 100% | R2 cost vs incumbent")
    policies = [INC, *FIXED.values(), "Best of three cheap models", "Pick"]
    selection = {model: (len(rows), sum(map(full_pass, rows.values()))) for model, rows in by_model.items()}
    selection.update({"Pick": (len(picks), sum(map(full_pass, picks.values()))), "Best of three cheap models": cheap})
    heldout_roles = {INC: "incumbent", "Pick": "pick"} | {model: role for role, model in FIXED.items()}
    # The paper also lists a selection-only model (its v3 best-average row).
    if "deepseek/deepseek-v4.1-flash-1017" in selection:
        policies.insert(1, "deepseek/deepseek-v4.1-flash-1017")
    for model in policies:
        measured, full = selection.get(model, (0, 0))
        role = heldout_roles.get(model)
        values = "n/a | n/a | n/a"
        if role:
            cells, k, n, full_r2, cost = metrics[role]
            templates_scored = sum(cell["scored"] > 0 for cell in cells.values())
            values = f"{k / n:.4%} | {full_r2}/{templates_scored} | {cost / inc_cost:.4%}"
        print(f"  {model} | {measured}/{full} | {values}")

    print("Cross-check against R2 summary.json:")
    for role, (cells, k, n, full, cost) in metrics.items():
        saved = summary["roles"][role]
        saved_cells = saved["per_template"]
        for t in cells.keys() & saved_cells.keys():
            cell = cells[t]
            assert saved_cells[t] == {"pass": cell["pass_count"], "scored": cell["scored"], "errors": cell["errors"]}, (role, t)
        if cells.keys() == saved_cells.keys():
            assert (k, n, full) == (saved["pass"], saved["scored"], saved["templates_all_pass"]), role
            assert saved["templates_scored"] == sum(cell["scored"] > 0 for cell in cells.values()), role
            assert saved["errors"] == sum(cell["errors"] for cell in cells.values()), role
            assert math.isclose(k / n, saved["pass_rate"]) and math.isclose(cost, saved["mean_cost_per_call_usd"]), role
            print(f"  {role}: counts, pass rate and mean cost match on {len(cells)} templates")
        else:
            saved_share = saved["mean_cost_per_call_usd"] / summary["roles"]["incumbent"]["mean_cost_per_call_usd"]
            print(f"  {role}: shared template counts match. Summary-only: {sorted(saved_cells.keys() - cells.keys())}; "
                  f"report-only: {sorted(cells.keys() - saved_cells.keys())}")
            print(f"    report {k}/{n} ({k/n:.4%}), {full} full templates, ${cost:.9f}/call ({cost/inc_cost:.4%}); "
                  f"summary {saved['pass']}/{saved['scored']} ({saved['pass_rate']:.4%}), "
                  f"{saved['templates_all_pass']} full templates, ${saved['mean_cost_per_call_usd']:.9f}/call ({saved_share:.4%})")


def failures(by_model, metrics, groups, cases, templates, reps):
    section("[2.3] Fixed-model misses and R2 repeatability")
    print("Selection pass rate < 80%:")
    for role, model in FIXED.items():
        for t, row in by_model.get(model, {}).items():
            if row["k"] * 5 < row["n"] * 4:
                cell = metrics[role][0].get(t)
                heldout = f"{cell['pass_count']}/{cell['scored']}" if cell else "excluded (no matched pick)"
                print(f"  {model}, {t}: selection {row['k']}/{row['n']}, R2 {heldout}")
    print("Worst fixed-model R2 results (more than 4 of the scheduled calls did not pass):")
    for role, model in FIXED.items():
        cells = metrics[role][0]
        worst = sorted(t for t, cell in cells.items() if cell["pass_count"] < len(cases[t]) * reps - 4)
        print(f"  {model}: " + (", ".join(
            f"{t} {cells[t]['pass_count']}/{cells[t]['scored']} (pick "
            f"{metrics['pick'][0][t]['pass_count']}/{metrics['pick'][0][t]['scored']})" for t in worst) or "none"))
    failed = [statuses for statuses in groups.values() if "fail" in statuses]
    mixed = sum("pass" in statuses for statuses in failed)
    complete = sum(len(statuses) == reps for statuses in groups.values())
    print(f"R2 model-case pairs on {len(templates)} templates: {len(groups)} ({complete} with all {reps} reps scored); "
          f"{len(failed)} failed at least once, and {mixed} of those passed on another rep")


def cart_total(by_model, cases, by_role):
    """Recompute the cart-total example in stats_v3.py from R2 and the current labels."""
    template = "cart-total"
    role = "fixed:gemini-3.5-flash-lite"
    rows = [(case_id, row) for (t, case_id, _), row in by_role[role].items() if t == template]
    if not rows:
        return
    references = {
        case["id"]: [case["reference_output"]["total"]] + [a["total"] for a in case.get("accepted_alternatives") or []]
        for case in cases[template]
    }
    selection = by_model.get(FIXED[role], {})
    other_rates = [row["k"] / row["n"] for t, row in selection.items() if t != template]
    if other_rates:
        print(f"Flash-Lite selection mean without {template}: {st.fmean(other_rates):.4%} "
              f"on {len(other_rates)} measured templates")
    errors = []
    totals = defaultdict(set)
    numeric = 0
    for case_id, row in rows:
        try:
            output = json.loads(row["output"] or "")
        except json.JSONDecodeError:
            continue
        if isinstance(output, dict) and set(output) == {"total"} and type(output["total"]) in (int, float):
            total = output["total"]
            numeric += 1
            totals[case_id].add(total)
            if row["status"] == "fail":
                errors.append(min(abs(total - ref) for ref in references[case_id]))
    print(f"Flash-Lite on R2 {template}: {numeric}/{len(rows)} calls returned a bare numeric total; "
          f"{sum(len(values) > 1 for values in totals.values())}/{len(references)} cases returned different totals")
    if errors:
        print(f"  {len(errors)} failed numeric totals were ${min(errors):.2f} to ${max(errors):.2f} "
              f"from the nearest accepted label")


def comparisons(cases, templates, excluded, by_role, metrics, summary):
    section("[3] R2 held-out comparisons on templates with a pick")
    print(f"{len(templates)} templates; {sum(len(cases[t]) for t in templates)} cases; "
          f"{summary['reps']} reps per case; summary generated {summary['generated']}")
    print("Excluded: " + ("; ".join(f"{t} ({why})" for t, why in excluded.items()) or "none"))
    dates = sorted(row["ts"] for rows in by_role.values() for row in rows.values())
    print(f"R2 call time (UTC): {dates[0]} to {dates[-1]}")
    inc_cost = metrics["incumbent"][-1]
    for role, (cells, k, n, _, cost) in metrics.items():
        saved = summary["roles"][role]
        lo, hi = saved["template_bootstrap95"]
        cohort = "same templates" if cells.keys() == saved["per_template"].keys() else f"{len(saved['per_template'])} summary templates"
        print(f"  {role}: {k}/{n} ({k / n:.4%}), {sum(cell['errors'] for cell in cells.values())} unscored; "
              f"${cost:.9f}/call, {cost / inc_cost:.4%} of incumbent, incumbent / role {inc_cost / cost:.4f}x; "
              f"summary template bootstrap 95% [{lo:.4%}, {hi:.4%}] ({cohort})")

    for ref in ["incumbent", *FIXED]:
        saved = (summary["paired_vs_incumbent"]["pick"] if ref == "incumbent"
                 else summary["paired_pick_vs_fixed"][f"pick vs {ref}"])
        differences = Counter()
        only_pick = only_ref = pairs = 0
        for slot, row in by_role["pick"].items():
            x, y = row["status"], by_role[ref][slot]["status"]
            if x in SCORED and y in SCORED:
                pairs += 1
                only_pick += x == "pass" and y == "fail"
                only_ref += x == "fail" and y == "pass"
                differences[slot[0]] += (x == "pass") - (y == "pass")
        better = sum(d > 0 for d in differences.values())
        worse = sum(d < 0 for d in differences.values())
        short = {t: -d for t, d in sorted(differences.items()) if d < 0}
        counts = dict(pairs=pairs, only_role_pass=only_pick, only_ref_pass=only_ref,
                      templates_better=better, templates_worse=worse)
        summary_templates = set.intersection(*(
            {t for t, cell in summary["roles"][role]["per_template"].items() if cell["scored"]}
            for role in ("pick", ref)
        ))
        print(f"Pick vs {ref}: {pairs} paired calls, only pick passed {only_pick}, only {ref} passed {only_ref}; "
              f"templates better/worse/tied {better}/{worse}/{len(differences) - better - worse}; "
              f"pass difference {(only_pick - only_ref) / pairs * 100:+.4f} points")
        print(f"  Pick shortfalls (calls): {short or 'none'}")
        if differences.keys() == summary_templates:
            assert all(saved[key] == value for key, value in counts.items()), ref
            print("  Paired counts match summary.json")
        else:
            print(f"  Summary-only: {sorted(summary_templates - differences.keys())}; "
                  f"report-only: {sorted(differences.keys() - summary_templates)}; "
                  f"summary counts: { {key: saved[key] for key in counts} }")
        print(f"  Summary inference ({len(summary_templates)} templates): case-clustered p = {saved['case_clustered_p']}, "
              f"template-clustered p = {saved['template_clustered_p']}, "
              f"template bootstrap 95% (points) {saved['template_bootstrap95_points']}")


def reasoning(picks, templates, by_role):
    section("[6] R2 reasoning fields, tokens and providers")
    for role, rows in by_role.items():
        tokens = [row["reasoning_tokens"] or 0 for row in rows.values()]
        providers = sorted({row["provider"] for row in rows.values() if row["provider"]})
        print(f"  {role}: {sum(n > 0 for n in tokens)}/{len(tokens)} calls used reasoning tokens, "
              f"median {st.median(tokens):g} over all calls; {len(providers)} providers: {', '.join(providers)}")
    reasoning_fields = sum(bool(picks[t]["request_reasoning_fields"]) for t in templates)
    endpoint_lists = [picks[t]["served_endpoints"] or [] for t in templates]
    pins = sum(bool(endpoints) and all(e.get("served_endpoint_slug") for e in endpoints) for endpoints in endpoint_lists)
    print(f"Picks with explicit reasoning fields: {reasoning_fields}/{len(templates)}; with provider pin: {pins}/{len(templates)}")


def main():
    parsed = dict(sorted(load_json(HERE / "parsed.json").items()))
    manifest = load_json(SNAPSHOT / "manifest.json")
    summary = load_json(R2 / "summary.json")
    matrix = main_matrix(parsed)
    picks = {t: record["chain"][0] for t, record in parsed.items()}
    baselines = {t: incumbent(record) for t, record in parsed.items()}
    by_model = defaultdict(dict)
    for t, rows in matrix.items():
        for model, row in rows.items():
            by_model[model][t] = row

    scope(parsed, matrix, manifest)
    selection_comparison(picks, baselines)
    cheap = selection_models(picks, by_model)
    cases, templates, excluded, by_role, groups = heldout_inputs(parsed, manifest, summary)
    metrics = {role: role_metrics(rows) for role, rows in by_role.items()}
    table_one(picks, by_model, cheap, metrics, summary)
    selection_signal(matrix, by_model)
    failures(by_model, metrics, groups, cases, templates, summary["reps"])
    cart_total(by_model, cases, by_role)
    comparisons(cases, templates, excluded, by_role, metrics, summary)
    reasoning(picks, templates, by_role)


if __name__ == "__main__":
    main()
