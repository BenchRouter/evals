"""Build parsed.json from the snapshot of the one full-refresh search per template (November 18-19, 2026).

    python3 build_parsed.py [snapshot dir]     # default ../../gallery/snapshot-2026-11-18

Inputs in the snapshot directory:
  dryrun-out.json           per template, one row per full run of the search: model, reasoning profile,
                            status, pass count, cases, billed cost, run time, the product's verdict
  single-date-chains.json   the ranked chain of the search's decision (model + reasoning profile)
  manifest.json             which result set was exported per template, and the run time range

A search can measure one model at more than one reasoning profile: once in its main pass and again in
its reasoning-level pass (extra_stage "full"). Rows are keyed by model and profile. `main` marks the
main-pass row, which is the model's measurement in the model-by-template matrix. Probe runs (partial
case sets) are not in these files. A failed row is a run that ended without a measurement.

Two costs per run. `cost` is what the model's own calls were billed and is used for every comparison here.
`status` is the verdict in the stored decision at snapshot time, which for 61 scored rows rests on a re-priced
cost (see the paper, Section 6); the pick and chain here are those first published when the search ended. `ledger_cost` is the ledger total, which on the four judge templates also holds
the judge calls. One run has a missing ledger row (`billing_gap`), so its ledger total is short.
Replaces parse.py, which read the get_results export used up to v3 (kept as parsed-v3.json).
"""
import json
import sys
from pathlib import Path

SNAP = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "gallery/snapshot-2026-11-18"
page = {p["slug"]: p for p in json.loads((SNAP / "dryrun-out.json").read_text())["templates"]}
chains = json.loads((SNAP / "single-date-chains.json").read_text())
manifest = json.loads((SNAP / "manifest.json").read_text())
sets = {s["slug"]: s for s in manifest["exported_sets"]}
# a run with a missing ledger row: its billed cost is short, so its measured cost is used and it is flagged
judged = {t: json.loads((Path(__file__).resolve().parents[2] / "templates" / t / "scorer.json").read_text())["builtin"]
          == "judge_compare@1" for t in page}
gaps = {g["model_run_id"] for g in manifest.get("billing_gaps", [])}

out = {}
for t in sorted(page):
    p = page[t]
    rows = p["payload"]["models"]
    assert {r["result_set_id"] for r in rows} == {sets[t]["result_set_id"]}, t
    scored = {(r["model"], r["reasoning_profile"]): r for r in rows if r["status"] == "scored"}
    assert len(scored) == sum(r["status"] == "scored" for r in rows), f"duplicate model and profile on {t}"
    inc = [k for k, r in scored.items() if r["incumbent"]]
    best = [k for k, r in scored.items() if r["best"]]
    assert len(inc) == 1 and len(best) == 1, t
    # The pick is the first chain the product published from this search (stored in its publication log). After a
    # list-price update at 2026-11-19T00:17Z the product re-ranked finished searches with re-priced costs and
    # published again; `latest` keeps that later pick where it differs.
    ch = chains[t]
    order = [(c["model"], c["profile"]) for c in ch["chain_at_search_end"]]
    assert best[0] == (ch["chain_latest"][0]["model"], ch["chain_latest"][0]["profile"]), t
    assert (order[0] != best[0]) == ch["chain_changed_after_search_end"] or order[0] == best[0], t
    if inc[0] not in order:
        order.append(inc[0])  # the incumbent is the last fallback
    rec = {"cases": p["payload"]["cases"], "decided_at": p["published_at"], "result_set_id": sets[t]["result_set_id"],
           "chain": [], "other": [], "unmeasured": [], "best": order[0][0], "best_profile": order[0][1],
           "published_at": ch["chain_at_search_end_published_at"],
           **({"latest_best": list(best[0])} if best[0] != order[0] else {})}

    def row(r):
        assert r["cases"] == rec["cases"], (t, r["model"])
        return {"model": r["model"], "profile": r["reasoning_profile"], "main": r["extra_stage"] is None,
                "k": r["pass_count"], "n": r["cases"], "pct": round(100 * r["pass_count"] / r["cases"], 1),
                "cost": r["cost_usd"], "ledger_cost": r["billed_cost_usd"],
                **({"billing_gap": True} if r["model_run_id"] in gaps else {}),
                "status": r["policy_code"], "run_at": r["run_at"], "run_id": r["model_run_id"],
                "request_reasoning_fields": r["request_reasoning_fields"], "served_endpoints": r["served_endpoints"]}

    for rank, k in enumerate(order, 1):
        rec["chain"].append({"rank": rank, **row(scored[k])})
    rec["other"] = [row(r) for k, r in scored.items() if k not in order]
    for r in rows:
        if r["status"] != "scored":
            assert r["status"] == "failed", (t, r)
            rec["unmeasured"].append({"model": r["model"], "profile": r["reasoning_profile"], "reason": r["reason_code"],
                                      "counts": r["counts_toward_attempt_limit"], "cost": r["billed_cost_usd"]})
    # cross-check: the first published pick is the pick the written rule gives on billed cost
    bc = ch["pick_at_billed_cost"]
    if (bc["model"], bc["profile"]) != order[0]:
        print("PICK MISMATCH", t, "first publication", order[0], "billed-cost rule", (bc["model"], bc["profile"]), file=sys.stderr)
    main = [x["model"] for x in rec["chain"] + rec["other"] if x["main"]]
    assert len(main) == len(set(main)), f"two main-pass rows for one model on {t}"
    # a platform failure is not a model result: the search must hold a later measurement of the same model
    # unless the search's retry bound left that model unmeasured (listed in the manifest)
    left = {(a["model"], a["profile"]) for a in manifest["anomalies"]
            if a["type"] == "platform_failed_no_later_measured_row" and a["slug"] == t}
    for u in rec["unmeasured"]:
        if u["reason"] == "platform_failure":
            assert (u["model"], u["profile"]) in scored or (u["model"], u["profile"]) in left, (t, u)
    for x in rec["chain"] + rec["other"]:  # outside the judge templates the two costs are the same number
        if not judged[t] and not x.get("billing_gap"):
            assert abs(x["cost"] - x["ledger_cost"]) < 1e-6, (t, x)
    out[t] = rec

Path(__file__).with_name("parsed.json").write_text(json.dumps(out, indent=1) + "\n")
rng = manifest["run_time_range"]
print(len(out), "templates;", sum(len(r["chain"]) + len(r["other"]) for r in out.values()), "scored rows;",
      sum(x["main"] for r in out.values() for x in r["chain"] + r["other"]), "main-pass model-template pairs;",
      sum(len(r["unmeasured"]) for r in out.values()), "failed runs;",
      len({x["model"] for r in out.values() for x in r["chain"] + r["other"]}), "models;",
      "runs", rng["min_started_at"], "to", rng["max_uploaded_at"], "; billed $%.2f" % manifest["counts"]["billed_cost_usd_total"])
