"""R1: cheap fixed models vs per-task picks vs the incumbent on all 400 held-out cases, three reps each.

    python3 r1.py plan               # jobs per role and a price-sheet cost estimate; no answer calls
    python3 r1.py call [--limit N]   # answer calls -> r1/calls.jsonl (resumable; failed calls are kept and retried)
    python3 r1.py score              # field_match locally, judge templates via the judge -> r1/judgements.jsonl, r1/scores.jsonl
    python3 r1.py summary            # r1/summary.json and r1/summary.md

A call that still fails after retries (429, 5xx, timeout, provider 4xx) is an error, never a fail: it is stored with
its reason and left out of pass rates. Outputs are stored in full so a corrected label set can be re-scored for $0.
The key comes from OPENROUTER_API_KEY or the file named by OPENROUTER_ENV_FILE and is never printed.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import decimal
import hashlib
import json
import math
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / "r1"
CALLS, JUDGEMENTS, SCORES = OUT / "calls.jsonl", OUT / "judgements.jsonl", OUT / "scores.jsonl"
API = "https://openrouter.ai/api/v1"
REPS = 3
INCUMBENT = "google/gemini-3.8-flash"
FIXED = {"glm-5.3-flash": "z-ai/glm-5.3-flash", "mimo-v2.6-flash": "xiaomi/mimo-v2.6-flash",
         "gemini-3.5-flash-lite": "google/gemini-3.5-flash-lite"}
MAX_ATTEMPTS = 6
PER_MODEL_CONCURRENCY = 6
PICK_ROLES = ["pick:nov-2", "pick:late-oct"]
TITLE = "# R1: cheap fixed models vs per-task picks on the held-out set"


def key() -> str:
    if os.environ.get("OPENROUTER_API_KEY"):
        return os.environ["OPENROUTER_API_KEY"]
    path = os.environ.get("OPENROUTER_ENV_FILE")
    if path and Path(path).expanduser().is_file():
        for line in Path(path).expanduser().read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip().removeprefix("export ").strip() == "OPENROUTER_API_KEY" and v.strip():
                return v.strip().strip('"').strip("'")
    sys.exit("OPENROUTER_API_KEY is not set (env or OPENROUTER_ENV_FILE)")


def load_inputs() -> tuple[dict[str, list[dict]], dict[str, dict], dict[str, dict[str, list[str]]]]:
    cases = {p.stem: [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
             for p in sorted((REPO / "heldout").glob("*.jsonl"))}
    scorers = {t: json.loads((REPO / "templates" / t / "scorer.json").read_text()) for t in cases}
    nov = {t: r["chain"][0]["model"] for t, r in json.loads((REPO / "paper/analysis/parsed.json").read_text()).items()}
    oct_ = json.loads((HERE / "heldout-raw.json").read_text())["winners"]
    roles: dict[str, dict[str, list[str]]] = {}
    for t in cases:
        r: dict[str, list[str]] = defaultdict(list)
        for name, m in FIXED.items():
            r[m].append(f"fixed:{name}")
        r[nov[t]].append("pick:nov-2")
        r[oct_[t]].append("pick:late-oct")
        r[INCUMBENT].append("incumbent")
        roles[t] = dict(r)
    return cases, scorers, roles


def jobkey(t: str, m: str, cid: str, rep: int) -> str:
    return f"{t}|{m}|{cid}|{rep}"


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def latest(rows: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in rows:
        out[r["key"]] = r
    return out


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Spend:
    def __init__(self, cap: float, spent: float) -> None:
        self.cap, self.spent, self.lock = cap, spent, threading.Lock()

    def ok(self) -> bool:
        with self.lock:
            return self.spent < self.cap

    def add(self, c: float | None) -> None:
        with self.lock:
            self.spent += c or 0.0


def post(body: dict, bearer: str) -> tuple[dict | None, str | None, bool]:
    """(response, error, retryable)."""
    req = urllib.request.Request(f"{API}/chat/completions", json.dumps(body).encode(),
                                 {"Authorization": f"Bearer {bearer}", "Content-Type": "application/json",
                                  "HTTP-Referer": "https://benchrouter.com", "X-Title": "heldout-r1"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode(errors='replace')[:200]}", e.code == 429 or e.code >= 500
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {str(e)[:200]}", True
    if d.get("error") and not d.get("choices"):
        code = d["error"].get("code") if isinstance(d["error"], dict) else None
        return None, f"upstream {code}: {json.dumps(d['error'])[:200]}", not isinstance(code, int) or code == 429 or code >= 500
    return d, None, False


def call(model: str, body: dict, bearer: str) -> dict:
    b = {**body, "model": model, "usage": {"include": True}}
    t0, attempts, err = time.time(), 0, None
    for attempts in range(1, MAX_ATTEMPTS + 1):
        d, err, retry = post(b, bearer)
        if d is not None:
            ch = (d.get("choices") or [{}])[0]
            u = d.get("usage") or {}
            return {"output": (ch.get("message") or {}).get("content") or "", "finish_reason": ch.get("finish_reason"),
                    "served_model": d.get("model"), "provider": d.get("provider"), "error": None,
                    "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                    "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                    "cost_usd": u.get("cost"), "latency_s": round(time.time() - t0, 3), "attempts": attempts}
        if not retry:
            break
        time.sleep(min(60.0, 2.0 * 2 ** (attempts - 1)) + random.random())
    return {"output": None, "error": err, "cost_usd": 0.0, "latency_s": round(time.time() - t0, 3), "attempts": attempts}


def plan(_: argparse.Namespace) -> None:
    cases, _, roles = load_inputs()
    per_role: dict[str, int] = defaultdict(int)
    n = 0
    for t, rs in roles.items():
        for m, labels in rs.items():
            n += len(cases[t]) * REPS
            for lab in labels:
                per_role[lab] += len(cases[t]) * REPS
    with urllib.request.urlopen(f"{API}/models", timeout=60) as r:
        price = {m["id"]: (float(m["pricing"]["prompt"]), float(m["pricing"]["completion"])) for m in json.loads(r.read())["data"]}
    est = 0.0
    missing = set()
    for t, rs in roles.items():
        for m in rs:
            if m not in price:
                missing.add(m)
                continue
            for c in cases[t]:
                pin = len(json.dumps(c["input"]["messages"])) / 3.5
                pout = len(json.dumps(c["reference_output"])) / 3.5 * 3 + 200  # headroom for reasoning tokens
                est += (pin * price[m][0] + pout * price[m][1]) * REPS
    print(json.dumps({"answer_calls": n, "unique_models": sorted({m for rs in roles.values() for m in rs}),
                      "jobs_per_role": dict(per_role), "est_answer_cost_usd": round(est, 2),
                      "models_not_on_openrouter": sorted(missing)}, indent=1))


def run_calls(a: argparse.Namespace) -> None:
    cases, _, roles = load_inputs()
    OUT.mkdir(exist_ok=True)
    done = {k for k, r in latest(read_jsonl(CALLS)).items() if r["error"] is None}
    spend = Spend(a.budget, sum(r.get("cost_usd") or 0 for r in read_jsonl(CALLS) + read_jsonl(JUDGEMENTS)))
    jobs = [(t, m, c, rep) for rep in range(REPS) for t in cases for m in roles[t] for c in cases[t]
            if jobkey(t, m, c["id"], rep) not in done]
    random.Random(1).shuffle(jobs)  # spread each model's calls over the run instead of bursting one provider
    jobs = jobs[: a.limit] if a.limit else jobs
    print(f"{len(jobs)} calls to make, {len(done)} done, spent ${spend.spent:.4f} of ${a.budget:.2f}", file=sys.stderr)
    bearer, lock = key(), threading.Lock()
    sems: dict[str, threading.Semaphore] = defaultdict(lambda: threading.Semaphore(PER_MODEL_CONCURRENCY))
    stats = {"ok": 0, "error": 0, "skipped_budget": 0}

    def one(job: tuple) -> None:
        t, m, c, rep = job
        if not spend.ok():
            stats["skipped_budget"] += 1
            return
        with sems[m]:
            r = call(m, c["input"], bearer)
        spend.add(r.get("cost_usd"))
        row = {"key": jobkey(t, m, c["id"], rep), "template": t, "model": m, "case_id": c["id"], "rep": rep,
               "roles": roles[t][m], "ts": now(), **r}
        with lock:
            with CALLS.open("a") as f:
                f.write(json.dumps(row) + "\n")
            stats["ok" if r["error"] is None else "error"] += 1
            if (stats["ok"] + stats["error"]) % 250 == 0:
                print(f"  {stats} spent ${spend.spent:.4f}", file=sys.stderr)

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        list(ex.map(one, jobs))
    print(json.dumps({**stats, "spent_usd": round(spend.spent, 4)}), file=sys.stderr)


def judge_prompt(case: dict, crit: str, out: str) -> str:
    """Identical to score.py's judge prompt, so R1 judgements are comparable with the original held-out run. A case
    whose label audit accepted alternative answers also lists them after the reference."""
    msgs = case["input"]["messages"]
    alts = case.get("accepted_alternatives")
    also = f"\n\nAlso acceptable reference outputs:\n{json.dumps(alts)}" if alts else ""
    return (f"You are grading a model output.\nCriteria: {crit or 'Pass if the candidate is at least as good as the reference.'}\n\n"
            f"Request:\n{json.dumps(msgs)}\n\nReference output:\n{json.dumps(case.get('reference_output'))}{also}\n\n"
            f"Candidate output:\n{out}\n\nReply only with JSON {{\"pass\": true|false, \"reason\": \"...\"}}")


def label_sha(case: dict) -> str:
    return hashlib.sha256(json.dumps([case.get("reference_output"), case.get("accepted_alternatives")],
                                     sort_keys=True).encode()).hexdigest()[:16]


def field_match(sc: dict, case: dict, out: str) -> tuple[bool, str]:
    """Exact match on the scorer's fields against the reference, or against any alternative the label audit accepted."""
    ok, why = _field_match(sc, case, out, case.get("reference_output"))
    for alt in case.get("accepted_alternatives") or []:
        if ok:
            break
        ok = _field_match(sc, case, out, alt)[0]
    return ok, "" if ok else why


def _field_match(sc: dict, case: dict, out: str, reference: object) -> tuple[bool, str]:
    def get(o, p):
        for k in p:
            o = o[k]
        return o

    def eq(x, y):
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (x, y)):
            return abs(x - y) < 1e-9
        return x == y

    try:
        o = json.loads(out)
    except Exception:  # noqa: BLE001
        return False, "not JSON"
    ref = reference if sc["params"].get("expected", "reference") == "reference" else case.get("scorer_metadata")
    for f in sc["params"]["fields"]:
        p = f["path"] if isinstance(f, dict) else [f]
        try:
            v = get(o, p)
        except Exception:  # noqa: BLE001
            return False, f"missing {p}"
        if not eq(v, get(ref, p)):
            return False, f"{p}: {v!r} != {get(ref, p)!r}"
    return True, ""


def json_exact(case: dict, out: str) -> tuple[bool, str]:
    """json_exact@1: the output is strict JSON with the reference's values, key set and key order at every level."""
    def same(x, y):
        if isinstance(x, bool) or isinstance(y, bool) or x is None or y is None:
            return type(x) is type(y) and x == y
        if isinstance(x, (int, decimal.Decimal)) and isinstance(y, (int, decimal.Decimal)):
            return x == y
        if type(x) is not type(y):
            return False
        if isinstance(x, dict):
            return list(x) == list(y) and all(same(x[k], y[k]) for k in x)
        if isinstance(x, list):
            return len(x) == len(y) and all(map(same, x, y))
        return x == y

    def pairs(kv):
        if len({k for k, _ in kv}) != len(kv):
            raise ValueError("duplicate key")
        return dict(kv)

    def bad(c):
        raise ValueError(c)  # NaN and Infinity are not JSON

    try:  # decimals are kept exact so that two different numbers never compare equal after rounding
        o = json.loads(out, object_pairs_hook=pairs, parse_float=decimal.Decimal, parse_constant=bad)
        ref = json.loads(json.dumps(case["reference_output"]), parse_float=decimal.Decimal)
    except Exception:  # noqa: BLE001
        return False, "not JSON"
    return (True, "") if same(o, ref) else (False, f"{out[:120]!r} != reference")


LOCAL = {"field_match@1", "json_exact@1"}  # scored here; every other scorer goes to the judge


def score(a: argparse.Namespace) -> None:
    cases, scorers, roles = load_inputs()
    by_id = {c["id"]: c for cs in cases.values() for c in cs}
    calls = latest(read_jsonl(CALLS))

    jcache = {(r["key"], r["output_sha"]): r for r in read_jsonl(JUDGEMENTS)
              if r["error"] is None and r["label_sha"] == label_sha(by_id[r["key"].split("|")[2]])}
    spend = Spend(a.budget, sum(r.get("cost_usd") or 0 for r in read_jsonl(CALLS) + read_jsonl(JUDGEMENTS)))
    bearer = None
    lock = threading.Lock()
    todo = []
    for k, r in calls.items():
        sc = scorers[r["template"]]
        if r["error"] is None and sc["builtin"] not in LOCAL:
            sha = hashlib.sha256(r["output"].encode()).hexdigest()[:16]
            if (k, sha) not in jcache:
                todo.append((k, r, sc, sha))
    print(f"{len(todo)} judge calls to make", file=sys.stderr)

    def judge(item: tuple) -> None:
        nonlocal bearer
        k, r, sc, sha = item
        if not spend.ok():
            return
        bearer = bearer or key()
        jr = call(sc["params"]["judge_model"], {"messages": [{"role": "user", "content": judge_prompt(by_id[r["case_id"]], sc["params"].get("criteria", ""), r["output"])}],
                                                "response_format": {"type": "json_object"}}, bearer)
        spend.add(jr.get("cost_usd"))
        row = {"key": k, "output_sha": sha, "label_sha": label_sha(by_id[r["case_id"]]), "judge_model": sc["params"]["judge_model"],
               "ts": now(), "error": jr["error"], "verdict_raw": jr.get("output"), "cost_usd": jr.get("cost_usd")}
        with lock:
            with JUDGEMENTS.open("a") as f:
                f.write(json.dumps(row) + "\n")
            if jr["error"] is None:
                jcache[(k, sha)] = row

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        list(ex.map(judge, todo))

    rows = []
    for k, r in sorted(calls.items()):
        base = {"key": k, "template": r["template"], "model": r["model"], "case_id": r["case_id"], "rep": r["rep"],
                "roles": roles[r["template"]].get(r["model"], [])}  # today's roles, not those at call time
        if r["error"] is not None:
            rows.append({**base, "status": "error", "reason": r["error"]})
            continue
        sc = scorers[r["template"]]
        if sc["builtin"] == "field_match@1":
            ok, why = field_match(sc, by_id[r["case_id"]], r["output"])
        elif sc["builtin"] == "json_exact@1":
            ok, why = json_exact(by_id[r["case_id"]], r["output"])
        else:
            j = jcache.get((k, hashlib.sha256(r["output"].encode()).hexdigest()[:16]))
            if j is None:
                rows.append({**base, "status": "judge_error", "reason": "no judgement"})
                continue
            try:
                v = json.loads(re.sub(r"^```(json)?|```$", "", (j["verdict_raw"] or "").strip()))
                ok, why = bool(v["pass"]), str(v.get("reason", ""))
            except Exception:  # noqa: BLE001
                ok, why = False, "judge unparsable: " + (j["verdict_raw"] or "")[:100]
        rows.append({**base, "status": "pass" if ok else "fail", "reason": why})
    SCORES.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(json.dumps({s: sum(r["status"] == s for r in rows) for s in ("pass", "fail", "error", "judge_error")}), file=sys.stderr)


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


SEED, FLIPS, BOOTS = 20261106, 20000, 10000


def sign_flip_p(diffs: list[int]) -> float:
    """Two-sided sign-flip permutation test on cluster-level differences (cases or templates)."""
    d = [x for x in diffs if x]
    obs, rng = abs(sum(d)), random.Random(SEED)
    hits = sum(abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= obs for _ in range(FLIPS))
    return (hits + 1) / (FLIPS + 1)


def template_bootstrap(cells: list[tuple], stat) -> list[float]:
    rng = random.Random(SEED)
    vals = sorted(stat([cells[rng.randrange(len(cells))] for _ in cells]) for _ in range(BOOTS))
    return [vals[int(0.025 * BOOTS)], vals[int(0.975 * BOOTS) - 1]]


def perm_p(p: float) -> str:
    """A sign-flip p at its floor, 1 / (FLIPS + 1), only says p < 1e-4."""
    return "< 1e-4" if p < 1e-4 else f"{p:.2g}"


def paired(cases: dict[str, list[dict]], idx: dict[tuple, str], lab: str, ref: str) -> dict:
    """Call-level McNemar, plus tests that keep a case's reps and a template's cases together."""
    b = c = both = 0
    per_case: dict[str, int] = defaultdict(int)
    per_t: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for t, cs in cases.items():
        for case in cs:
            for rep in range(REPS):
                x, y = idx.get((t, case["id"], rep, lab)), idx.get((t, case["id"], rep, ref))
                if x in ("pass", "fail") and y in ("pass", "fail"):
                    both += 1
                    b += x == "pass" and y == "fail"
                    c += x == "fail" and y == "pass"
                    per_case[case["id"]] += (x == "pass") - (y == "pass")
                    cell = per_t[t]
                    cell[0], cell[1], cell[2] = cell[0] + (x == "pass"), cell[1] + (y == "pass"), cell[2] + 1
    better = sum(v[0] > v[1] for v in per_t.values())
    worse = sum(v[0] < v[1] for v in per_t.values())
    return {"pairs": both, "only_role_pass": b, "only_ref_pass": c, "mcnemar_exact_p": mcnemar_exact(b, c),
            "case_clustered_p": sign_flip_p(list(per_case.values())),
            "template_clustered_p": sign_flip_p([v[0] - v[1] for v in per_t.values()]),
            "templates_better": better, "templates_worse": worse, "template_sign_p": mcnemar_exact(better, worse),
            "template_bootstrap95_points": template_bootstrap(
                list(per_t.values()), lambda s: 100 * (sum(v[0] for v in s) - sum(v[1] for v in s)) / sum(v[2] for v in s))}


def status_index(scores: list[dict]) -> dict[tuple, str]:
    return {(s["template"], s["case_id"], s["rep"], lab): s["status"] for s in scores for lab in s["roles"]}


def summary(_: argparse.Namespace) -> None:
    cases, _, roles = load_inputs()
    scores = read_jsonl(SCORES)
    calls = latest(read_jsonl(CALLS))
    all_calls = read_jsonl(CALLS)
    judgements = read_jsonl(JUDGEMENTS)
    role_names = [f"fixed:{n}" for n in FIXED] + PICK_ROLES + ["incumbent"]
    by_role: dict[str, list[dict]] = defaultdict(list)
    for s in scores:
        for lab in s["roles"]:
            by_role[lab].append(s)
    res: dict = {"generated": now(), "reps": REPS, "cases": sum(len(c) for c in cases.values()), "roles": {}}
    for lab in role_names:
        rs = by_role[lab]
        k = sum(r["status"] == "pass" for r in rs)
        n = sum(r["status"] in ("pass", "fail") for r in rs)
        cost = [calls[r["key"]].get("cost_usd") or 0 for r in rs if r["status"] in ("pass", "fail")]
        per_t: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
        for r in rs:
            cell = per_t[r["template"]]
            cell[0] += r["status"] == "pass"
            cell[1] += r["status"] in ("pass", "fail")
            cell[2] += r["status"] in ("error", "judge_error")
        lo, hi = wilson(k, n)
        tcells = [(v[0], v[1]) for v in per_t.values() if v[1]]
        res["roles"][lab] = {"pass": k, "scored": n, "errors": sum(r["status"] in ("error", "judge_error") for r in rs),
                             "pass_rate": k / n if n else None, "wilson95": [lo, hi],
                             "template_bootstrap95": template_bootstrap(tcells, lambda s: sum(a for a, _ in s) / sum(b for _, b in s)),
                             "mean_cost_per_call_usd": sum(cost) / len(cost) if cost else None,
                             "templates_all_pass": sum(1 for v in per_t.values() if v[1] and v[0] == v[1]),
                             "templates_scored": sum(1 for v in per_t.values() if v[1]),
                             "per_template": {t: {"pass": v[0], "scored": v[1], "errors": v[2]} for t, v in sorted(per_t.items())}}
    idx = status_index(scores)
    pair = {lab: paired(cases, idx, lab, "incumbent") for lab in role_names if lab != "incumbent"}
    res["paired_vs_incumbent"] = pair
    pick_pair = {f"{p} vs {f}": paired(cases, idx, p, f) for p in PICK_ROLES
                 for f in role_names if f.startswith("fixed:")}
    res["paired_pick_vs_fixed"] = pick_pair
    flaky = defaultdict(int)
    grp: dict[tuple, list[str]] = defaultdict(list)
    for s in scores:
        if s["status"] in ("pass", "fail"):
            grp[(s["template"], s["model"], s["case_id"])].append(s["status"])
    for (t, m, _), v in grp.items():
        if len(set(v)) > 1:
            flaky[m] += 1
    res["cases_with_rep_disagreement_by_model"] = dict(sorted(flaky.items()))
    res["errors_by_model"] = {m: sum(1 for r in calls.values() if r["model"] == m and r["error"] is not None)
                              for m in sorted({r["model"] for r in calls.values()})}
    res["error_attempt_rows"] = sum(1 for r in all_calls if r["error"] is not None)
    res["spend_usd"] = {"answers": round(sum(r.get("cost_usd") or 0 for r in all_calls), 4),
                        "judge": round(sum(r.get("cost_usd") or 0 for r in judgements), 4)}
    audited = sum("label_audit" in c for cs in cases.values() for c in cs)
    res["labels_changed_by_audit"] = audited
    (OUT / "summary.json").write_text(json.dumps(res, indent=1) + "\n")

    L = [TITLE, "",
         f"Generated {res['generated']}. All {res['cases']} held-out cases, {REPS} reps each. "
         "Errors (calls that failed after retries) are excluded from pass rates and listed separately."
         + (f" Labels are the held-out set after the blind label audit ({audited} cases changed; see "
            "`label-audit/report.md`; the pre-audit summary is in `r1/pre-audit/`)." if audited else ""), "",
         "| Role | Pass / scored | Pass rate | 95% Wilson (per call) | 95% template bootstrap | Templates at 100% | Errors | Mean cost per call |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for lab in role_names:
        r = res["roles"][lab]
        rate = f"{r['pass_rate']:.1%}" if r["scored"] else "–"
        wil = f"{r['wilson95'][0]:.1%}–{r['wilson95'][1]:.1%}" if r["scored"] else "–"
        boot = f"{r['template_bootstrap95'][0]:.1%}–{r['template_bootstrap95'][1]:.1%}" if r["scored"] else "–"
        cost = f"${r['mean_cost_per_call_usd']:.6f}" if r["mean_cost_per_call_usd"] is not None else "–"
        L.append(f"| {lab} | {r['pass']} / {r['scored']} | {rate} | {wil} | {boot} | {r['templates_all_pass']} / {r['templates_scored']} | {r['errors']} | {cost} |")

    def ptable(rows: dict, a: str, b: str) -> list[str]:
        T = [f"| Comparison | Pairs | Only {a} passes | Only {b} passes | Call-level p | Case-clustered p | Template-clustered p | "
             "Templates better / worse | Template sign p | Difference, template bootstrap 95% |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for lab, p in rows.items():
            lo, hi = p["template_bootstrap95_points"]
            T.append(f"| {lab} | {p['pairs']} | {p['only_role_pass']} | {p['only_ref_pass']} | {p['mcnemar_exact_p']:.2g} | "
                     f"{perm_p(p['case_clustered_p'])} | {perm_p(p['template_clustered_p'])} | {p['templates_better']} / {p['templates_worse']} | "
                     f"{p['template_sign_p']:.2g} | {lo:+.1f} to {hi:+.1f} points |")
        return T

    L += ["", "Paired against the incumbent on the same case and rep. The call-level test treats 3 reps × 400 cases as "
          "independent; the case- and template-clustered tests (sign flips over cases or templates) and the template "
          "bootstrap do not, and are the ones to quote:", "", *ptable(pair, "role", "incumbent")]
    L += ["", "Per-task pick paired against each cheap fixed model:", "", *ptable(pick_pair, "pick", "fixed")]
    L += ["", "Per template, passes out of scored calls (errors in brackets):", "",
          "| Template | " + " | ".join(role_names) + " |", "|---|" + "---:|" * len(role_names)]
    for t in sorted(cases):
        cells = []
        for lab in role_names:
            v = res["roles"][lab]["per_template"].get(t, {"pass": 0, "scored": 0, "errors": 0})
            cells.append(f"{v['pass']}/{v['scored']}" + (f" [{v['errors']}]" if v["errors"] else ""))
        L.append(f"| {t} | " + " | ".join(cells) + " |")
    L += ["", f"Spend: ${res['spend_usd']['answers']:.2f} on answers, ${res['spend_usd']['judge']:.2f} on the judge. "
          f"{res['error_attempt_rows']} call rows ended in an error and were retried on a later pass."]
    (OUT / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:14]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "call", "score", "summary"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--budget", type=float, default=5.0, help="hard stop on total spend (answers + judge) in USD")
    ap.add_argument("--concurrency", type=int, default=24)
    a = ap.parse_args()
    {"plan": plan, "call": run_calls, "score": score, "summary": summary}[a.cmd](a)


if __name__ == "__main__":
    main()
