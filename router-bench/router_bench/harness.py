"""Router-bench harness.

    python3 -m router_bench.harness --dry-run            # no network, no keys, $0
    python3 -m router_bench.harness --arms benchrouter,openrouter-auto:low --n 30 --budget-usd 75 \
        --routellm-thresholds 0.12,0.25,0.4                # live (paid) - needs keys in router-bench.env

Fairness rules (identical for every arm):
- Pool: the route's evaluated models from BenchRouter's 2026-09-29 snapshot (models_evaluated, 13-66 per route).
- Same messages, variants (run i uses variant i mod 5), max_tokens, temperature, tools and offline scorer.
- N runs per route per arm (default 30), interleaved: for each run index, each route, arms in a seeded shuffled order.
- Transport retries (429/5xx/network) are the same for every arm; a failure is recorded against that arm and never
  retried through another arm.
- Hard spend guard: worst-case cost is reserved before every call, settled from reported cost_usd, and the run
  aborts before the cap (default $75) could be crossed. OpenRouter calls carry provider.max_price = the pool's
  dearest model.
"""
from __future__ import annotations

import argparse
import functools
import json
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from router_bench.adapters import Arm, Routed, Transport, default_arms, prompt_text, tier_arms
from router_bench.classifier import loo_priors, rule_pick
from router_bench.keys import Keys
from router_bench.learned_routers import ROUTER_MODELS, openrouter_model_ids
from router_bench.learned_runs import (
    LearnedRouterArm, ROUTER_TERMINAL, Selection, filtered_pool, router_preflight, select_model, skip_blocked_routers,
)
from router_bench.pick_arms import UNAVAILABLE_PICKS, load_pick_arms
from router_bench.pools import ROOT, RoutePool, apply_pool_file, load_pools
from router_bench.spend import DEFAULT_CAP_USD, BudgetExceeded, SpendGuard, worst_case_call_usd
from runner.openrouter_client import LLMHTTPError, OpenRouterClient, TransportError
from runner.run_task import load_eval_module, load_task
from runner.task_eval import build_variant_messages, load_variants

TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results" / "router_bench"
MAX_TRANSPORT_RETRIES = 2


class DryRunTransport(Transport):
    """No network. Answers with the variant's reference output when the snapshot says the routed model passed,
    else its first must-fail fixture, so the whole pipeline (routing -> scoring -> report) is exercised for $0."""

    def __init__(self) -> None:
        super().__init__()
        self.local = threading.local()

    def post(self, url, payload, bearer, extra_headers=None):
        pool: RoutePool = self.local.pool
        v: dict[str, Any] = self.local.variant
        if "modelSelect" in url:
            m = sorted(pool.models)[0]
            return {"providers": [{"provider": m.split("/", 1)[0], "model": m.split("/", 1)[1]}], "session_id": "dry-run"}
        model = payload["model"]
        if model == pool.route_id or model in ("openrouter/auto", "typesafe/jev-router") or model.endswith(":optimized"):
            model = pool.oracle if model == pool.route_id else min(pool.models)
        c = pool.cand(model)
        out = v["reference_output"] if (c and c.passed) else ((v.get("bad_outputs") or [{"output": ""}])[0]["output"])
        return {"model": model, "choices": [{"message": {"content": out}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "cost": 0.0}}


class FakeRouteLLMController:
    def __init__(self, strong: str, weak: str) -> None:
        self.strong, self.weak = strong, weak

    def route(self, prompt: str, router: str, threshold: float) -> str:
        return self.strong if threshold < 0.2 else self.weak


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_variants(pool: RoutePool, holdout: Path | None) -> list[dict[str, Any]]:
    if holdout:
        return json.loads((holdout / f"{pool.task_dir}.json").read_text())["variants"]
    return [v for v in load_variants(TASKS_DIR / pool.task_dir) if not v.get("eval_only")]  # eval-only clones keep the run's variant cycle fixed


def build_jobs(pools: dict[str, RoutePool], arms: list[Arm], n: int, seed: int, done: set[tuple[str, str, int]],
               holdout: Path | None = None) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    jobs = []
    ordered = sorted(pools.values(), key=lambda p: p.level)
    for i in range(n):
        for pool in ordered:
            variants = run_variants(pool, holdout)
            v = variants[i % len(variants)]
            order = arms[:]
            rng.shuffle(order)
            for arm in order:
                if (arm.name, pool.slug, i) not in done:
                    jobs.append({"arm": arm, "pool": pool, "run_index": i, "variant": v})
    return jobs


def cost_of(resp: dict[str, Any], pool: RoutePool, served: str | None) -> tuple[float | None, str]:
    u = resp.get("usage") or {}
    if isinstance(u.get("cost"), (int, float)):
        return float(u["cost"]), "reported"
    c = pool.cand(served or "")
    if c and (u.get("prompt_tokens") is not None or u.get("completion_tokens") is not None):
        return (u.get("prompt_tokens") or 0) * c.price_in + (u.get("completion_tokens") or 0) * c.price_out, "estimated_pool_price"
    return None, "unknown"


def run_one(job: dict[str, Any], keys: Keys, http: Transport, guard: SpendGuard) -> dict[str, Any]:
    arm: Arm = job["arm"]
    pool: RoutePool = job["pool"]
    v = job["variant"]
    tdir = TASKS_DIR / pool.task_dir
    task = load_task(tdir)
    messages = build_variant_messages(task, tdir, v)
    base = {"arm": arm.name, "route": pool.slug, "route_id": pool.route_id, "level": pool.level, "run_index": job["run_index"],
            "variant_id": v["id"], "footnote": arm.footnote, "oracle": pool.oracle}
    if unavailable := UNAVAILABLE_PICKS.get((arm.name, pool.slug)):
        return {**base, "ts": utc_now(), "status": "unavailable", "passed": None, "reason_code": "model_unavailable",
                "routed_model": unavailable, "cost_usd": None, "simulated": isinstance(http, DryRunTransport)}
    if isinstance(http, DryRunTransport):
        http.local.pool, http.local.variant = pool, v
    selection = None
    if isinstance(arm, LearnedRouterArm):
        previous = job.get("previous_selection")
        if previous:
            selection = Selection(arm.name, chosen=previous["routed_model"], choice=previous.get("router_choice_key"),
                                  confidence=previous.get("router_confidence"), latency=previous["routing_latency_s"])
            base["selection_reused"] = True
        else:
            selection = select_model(arm, pool, messages, task, keys, guard, isinstance(http, DryRunTransport))
        base.update(selection.fields())
        if selection.status:
            return {**base, "ts": utc_now(), "status": selection.status, "passed": False,
                    "reason_code": selection.status, "reason": selection.reason,
                    "simulated": isinstance(http, DryRunTransport)}
    fee_est = len(prompt_text(messages)) / 4 * 0.05 / 1e6
    worst = worst_case_call_usd(len(prompt_text(messages)) // 3 + 200, int(task.get("max_tokens", 512)),
                               pool.max_price(), 0.0 if selection else fee_est)
    retries = 0
    while True:
        try:
            held = guard.reserve(worst)
        except BudgetExceeded as ex:
            return {**base, "ts": utc_now(), "status": "budget_abort", "passed": False, "reason_code": "budget_abort", "reason": str(ex)}
        t0 = time.time()
        try:
            if selection:
                base["answer_requests"] = retries + 1
                response = arm.openrouter_answer(selection.chosen, pool, messages, task, keys, http)
                r = Routed(response, selection.chosen, routing_latency_s=selection.latency,
                           router_fee_usd=selection.known_cost)
            else:
                r = arm.run(pool, messages, task, keys, http)
        except TransportError as ex:
            guard.settle(held, 0.0 if isinstance(http, DryRunTransport) else None)
            if selection and not isinstance(http, DryRunTransport):
                base["guard_charged_usd"] += held
                base["cost_usd"] = None
            if retries < MAX_TRANSPORT_RETRIES:
                retries += 1
                time.sleep(min(30.0, 2 ** retries + random.random()))
                continue
            return {**base, "ts": utc_now(), "status": "transport_error", "passed": False, "reason_code": "transport_error",
                    "reason": str(ex)[:300], "transport_retries": retries}
        except LLMHTTPError as ex:
            guard.settle(held, 0.0)  # 4xx before generation: not billed
            if selection and not retries:
                base["call_cost_usd"] = 0.0
            return {**base, "ts": utc_now(), "status": "http_error", "passed": False, "reason_code": f"http_{ex.code}", "reason": str(ex)[:300]}
        except Exception as ex:  # noqa: BLE001
            guard.settle(held, None)
            if selection:
                base["guard_charged_usd"] += held
                base["cost_usd"] = None
            return {**base, "ts": utc_now(), "status": "runner_error", "passed": False, "reason_code": "runner_error",
                    "reason": f"{type(ex).__name__}: {str(ex)[:250]}"}
        latency = time.time() - t0 + (selection.latency if selection else 0.0)
        served = r.response.get("model")
        cost, src = cost_of(r.response, pool, served)
        total = None if cost is None else cost + r.router_fee_usd
        if isinstance(http, DryRunTransport):
            cost = total = 0.0
        if selection:
            base["call_cost_usd"] = cost
            base["guard_charged_usd"] += held if cost is None else cost
            total = selection.cost + cost if selection.cost is not None and cost is not None else None
        guard.settle(held, cost if selection else total)
        text = OpenRouterClient.extract_text(r.response)
        ev = load_eval_module(tdir).evaluate(text, tdir / "fixtures", task, variant=v)
        u = r.response.get("usage") or {}
        return {**base, "ts": utc_now(), "status": "ok", "passed": bool(ev.get("passed")), "score": ev.get("score"),
                "reason_code": ev.get("reason_code"), "routed_model": r.routed_model, "served_model": served,
                "in_pool": pool.cand(served or "") is not None, "oracle_hit": served == pool.oracle,
                "latency_s": round(latency, 3), "routing_latency_s": round(r.routing_latency_s, 3),
                "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                "cost_usd": total, "router_fee_usd": r.router_fee_usd, "cost_source": src, "transport_retries": retries,
                "output": (text or "")[:4000], "finish_reason": ((r.response.get("choices") or [{}])[0] or {}).get("finish_reason") if isinstance(r.response, dict) else None,
                "meta": {**r.meta, **({"resp_headers": r.response.get("_resp_headers")} if isinstance(r.response, dict) and r.response.get("_resp_headers") else {}), "upstream_id": (r.response or {}).get("id") if isinstance(r.response, dict) else None}, "simulated": isinstance(http, DryRunTransport)}


def parse_floats(s: str) -> list[float]:
    return [float(x) for x in s.split(",") if x.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="BenchRouter vs other routers on the 20 complexity routes")
    ap.add_argument("--dry-run", action="store_true", help="no network, no keys, $0; simulated answers from the snapshot")
    ap.add_argument("--arms", default="all",
                    help="comma list of arm names, or 'all' for default arms; pick:* and router:* are opt-in")
    ap.add_argument("--routes", default="all", help="comma list of route slugs, or 'all'")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--budget-usd", type=float, default=DEFAULT_CAP_USD)
    ap.add_argument("--prior-spend-usd", type=float, default=0.0, help="spend already incurred by earlier sessions (resume)")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--seed", type=int, default=20261023)
    ap.add_argument("--routellm-thresholds", default="", help="2-3 mf thresholds from routellm.calibrate_threshold")
    ap.add_argument("--classifier-threshold", type=float, default=0.5)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--pool-file", type=Path, default=None, help="derived per-route pools (allowed_models + in-pool scoring)")
    ap.add_argument("--resume", type=Path, default=None)
    ap.add_argument("--router-preflight", type=Path, help="reuse the catalog and Clef probe in an earlier router run header")
    ap.add_argument("--holdout", type=Path, default=None,
                    help="dir of <task_dir>.json fresh variant sets (e.g. holdout/r4) used instead of tasks/*/variants.json")
    a = ap.parse_args(argv)

    requested = set(a.arms.split(",")) & ROUTER_MODELS.keys()
    if a.router_preflight and not requested:
        ap.error("--router-preflight requires a router arm")
    if a.router_preflight and a.resume:
        ap.error("--router-preflight cannot be combined with --resume; resume reuses the original run header")
    if requested and (not a.pool_file or not a.holdout):
        ap.error("router arms require --pool-file and --holdout")
    pools = load_pools()
    price_fallbacks = {}
    if a.pool_file:
        pools = apply_pool_file(pools, a.pool_file, price_fallbacks if requested else None)
    all_pools = pools
    if a.routes != "all":
        pools = {k: v for k, v in pools.items() if k in a.routes.split(",")}
    pri = loo_priors(load_pools())
    picks = {s: rule_pick(p, pri[s], a.classifier_threshold) for s, p in pools.items()}
    rl_thr = parse_floats(a.routellm_thresholds) or ([0.1, 0.3] if a.dry_run else [])
    arms = default_arms(rl_thr, a.classifier_threshold, picks)
    if a.dry_run:
        for arm in arms:
            if hasattr(arm, "_factory"):
                arm._factory = FakeRouteLLMController
    if a.arms != "all":
        want = set(a.arms.split(","))
        catalog = (lambda: set()) if a.dry_run else functools.cache(openrouter_model_ids)
        arms = [x for x in arms if x.name in want]
        arms += [x for x in tier_arms(want, catalog) if x.name not in {y.name for y in arms}]
        arms += load_pick_arms(want, set(pools))
        arms += [LearnedRouterArm(name) for name in ROUTER_MODELS if name in requested]

    keys = Keys.dry_run() if a.dry_run else Keys()
    active, skipped = [], {}
    for arm in arms:
        ok, why = (True, "dry-run") if a.dry_run else arm.available(keys)
        (active.append(arm) if ok else skipped.__setitem__(arm.name, why))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = a.resume or a.out or RESULTS_DIR / f"{'dryrun' if a.dry_run else 'live'}_{stamp}.jsonl"
    done: set[tuple[str, str, int]] = set()
    previous_rows = {}
    prior = a.prior_spend_usd
    if a.resume and a.resume.exists():
        for line in a.resume.read_text().splitlines():
            r = json.loads(line)
            slot = r["arm"], r["route"], r["run_index"]
            if r["status"] in ("ok", "unavailable", *ROUTER_TERMINAL):
                done.add(slot)
            if r.get("router_model") and r.get("routed_model"):
                previous_rows[slot] = r
            prior += r.get("guard_charged_usd", r.get("cost_usd") or 0.0)
    guard = SpendGuard(a.budget_usd, prior)
    if requested:
        header = out.with_name(f"{out.stem}_run.json")
        previous = a.router_preflight or (header if a.resume and header.exists() else None)
        run_settings = {
            "router_models": {n: ROUTER_MODELS[n] for n in ROUTER_MODELS if n in requested},
            "pool_file": str(a.pool_file), "holdout": str(a.holdout),
            "routes": sorted(pools), "runs_per_route": a.n, "seed": a.seed,
        }

        def sample(pool):
            directory = TASKS_DIR / pool.task_dir
            task = load_task(directory)
            return build_variant_messages(task, directory, run_variants(pool, a.holdout)[0]), task

        if previous:
            preflight = json.loads(previous.read_text())
            if (preflight["simulated"] != a.dry_run or preflight["pool_file"] != str(a.pool_file)
                    or preflight["router_models"] != run_settings["router_models"]):
                ap.error("router preflight requires the same pool file, mode and router arms")
            if previous == header:
                if any(preflight[k] != value for k, value in run_settings.items()):
                    ap.error("resuming router results requires the original run settings")
                prior += preflight.get("charged_probe_usd", 0.0)
                guard = SpendGuard(a.budget_usd, prior)
        else:
            try:
                preflight = router_preflight(all_pools, active, keys, sample, a.dry_run, guard)
            except BudgetExceeded as exc:
                ap.error(str(exc))
        probe_charged = guard.spent - prior if not previous else (
            preflight.get("charged_probe_usd", 0.0) if previous == header else 0.0
        )
        active = skip_blocked_routers(active, preflight, skipped)
        out.parent.mkdir(parents=True, exist_ok=True)
        header.write_text(json.dumps({
            **preflight, **run_settings,
            "price_sources": {"default": str(a.pool_file), "sep29_fallbacks": price_fallbacks},
            "budget_usd": a.budget_usd,
            "skipped": skipped, "active_arms": [arm.name for arm in active],
            "charged_probe_usd": probe_charged,
            "clef_probe_reused": bool(previous and (previous != header or preflight.get("clef_probe_reused"))),
        }, indent=2) + "\n")
    if not requested and not parse_floats(a.routellm_thresholds) and not a.dry_run:
        skipped["routellm-mf"] = "no --routellm-thresholds (run routellm.calibrate_threshold first)"
    for name, why in skipped.items():
        print(f"skip {name}: {why}", file=sys.stderr)
    if not active:
        print("no arms available; nothing to run", file=sys.stderr)
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    http: Transport = DryRunTransport() if a.dry_run else Transport()
    jobs = build_jobs(pools, active, a.n, a.seed, done, a.holdout)
    if requested:
        learned_pools = {slug: filtered_pool(pool, preflight["dropped_models"]) for slug, pool in pools.items()}
        for job in jobs:
            arm, slug = job["arm"], job["pool"].slug
            if isinstance(arm, LearnedRouterArm):
                job["pool"] = learned_pools[slug]
                previous_selection = previous_rows.get((arm.name, slug, job["run_index"]))
                if previous_selection:
                    if (previous_selection["variant_id"] != job["variant"]["id"]
                            or previous_selection["routed_model"] not in job["pool"].models):
                        ap.error(f"previous selection does not match {arm.name}, {slug}, run {job['run_index']}")
                    job["previous_selection"] = previous_selection
    unavailable = sum((j["arm"].name, j["pool"].slug) in UNAVAILABLE_PICKS for j in jobs)
    print(f"{'DRY RUN' if a.dry_run else 'LIVE'}: {len(jobs) - unavailable} scheduled calls"
          f"{f' ({unavailable} unavailable jobs)' if unavailable else ''}, "
          f"arms={[x.name for x in active]}, cap=${a.budget_usd:.2f}, "
          f"prior spend=${guard.spent:.4f}, out={out}", file=sys.stderr)
    lock = threading.Lock()
    with out.open("a") as f, ThreadPoolExecutor(max_workers=1 if a.dry_run else a.concurrency) as ex:
        for i, rec in enumerate(ex.map(lambda j: run_one(j, keys, http, guard), jobs), 1):
            with lock:
                f.write(json.dumps(rec) + "\n")
                if requested:
                    f.flush()
            if requested and i % 30 == 0:
                print(f"{i}/{len(jobs)} jobs finished", file=sys.stderr, flush=True)
            if rec["status"] == "budget_abort":
                print(rec["reason"], file=sys.stderr)
    snap = guard.snapshot()
    print(json.dumps({"out": str(out), "skipped": skipped, **snap}), file=sys.stderr)
    return 2 if snap["aborted"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
