"""R2: the same test as R1 (r1.py) on the random held-out split, with one pick per template.

The pick is the best model of the single search run on the selection cases
(paper/analysis/parsed.json, built from the results snapshot). Roles: the three cheap fixed
models, the pick and the incumbent, on all held-out cases, three reps each. Output in r2/.

    python3 r2.py plan | call | score | summary      # same commands and flags as r1.py
    R2_NO_PICK=1 python3 r2.py call                  # only the fixed models and the incumbent
"""
import json
import os
import sys
from collections import defaultdict

import r1

r1.OUT = r1.HERE / "r2"
r1.CALLS, r1.JUDGEMENTS, r1.SCORES = r1.OUT / "calls.jsonl", r1.OUT / "judgements.jsonl", r1.OUT / "scores.jsonl"
r1.PICK_ROLES = ["pick"]
r1.TITLE = "# R2: cheap fixed models vs the per-task pick on the random held-out set"


PICK = "#pick:"  # a pick's key is <model>#pick:<template>, so it never shares calls with a fixed model
EXTRA: dict = {}


def pick_fields(top: dict) -> dict:
    """What the product adds to a served call of this pick: its reasoning fields and its provider rules."""
    seen = [e.get("served_endpoint_slug") for e in top["served_endpoints"] or []]
    provider = {"require_parameters": True, "data_collection": "deny"}
    if seen and all(seen):  # pin the endpoints only when the search recorded one for every call
        slugs = sorted(set(seen))
        provider |= {"only": slugs, "allow_fallbacks": len(slugs) > 1}
    return {**(top["request_reasoning_fields"] or {}), "provider": provider}


_call = r1.call


def call(model: str, body: dict, bearer: str) -> dict:
    if PICK in model:
        model, t = model.split(PICK)
        body = {**body, **EXTRA[t]}
    return _call(model, body, bearer)


r1.call = call


def load_inputs():
    cases = {p.stem: [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
             for p in sorted((r1.REPO / "heldout").glob("*.jsonl"))}
    scorers = {t: json.loads((r1.REPO / "templates" / t / "scorer.json").read_text()) for t in cases}
    parsed = json.loads((r1.REPO / "paper/analysis/parsed.json").read_text())
    picks = {t: r["chain"][0]["model"] for t, r in parsed.items()}
    for t, r in parsed.items():
        EXTRA[t] = pick_fields(r["chain"][0])
    roles = {}
    for t in cases:
        r = defaultdict(list)
        for name, m in r1.FIXED.items():
            r[m].append(f"fixed:{name}")
        if t not in picks:
            print(f"no pick yet for {t}: its search has not been exported", file=sys.stderr)
        elif not os.environ.get("R2_NO_PICK"):  # set to call the pick-independent roles before the search has ended
            r[f"{picks[t]}{PICK}{t}"].append("pick")  # its own calls: the pick is served with the product's request fields
        r[r1.INCUMBENT].append("incumbent")
        roles[t] = dict(r)
    return cases, scorers, roles


r1.load_inputs = load_inputs

if __name__ == "__main__":
    r1.main()
