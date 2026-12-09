"""Preflight and per-job decision accounting for the learned router arms."""
from __future__ import annotations

import time
from dataclasses import dataclass, replace

from router_bench.adapters import Arm
from router_bench.learned_routers import (
    ROUTER_MODELS, DecisionError, build_decision, build_tier_decision, openrouter_model_ids, question_id,
    request_decision,
)
from router_bench.spend import BudgetExceeded, SpendGuard

# Conservative hold before a decision. On missing Workers AI cost, settle the
# guard using the audit's list price and usage with headroom; leave cost null in results.
DECISION_RESERVE_USD = 0.01
# Workers AI list prices per million input tokens; Clef does not bill output tokens.
CLEF_PRICE_PER_M = {"router:clef": 0.24, "router:clef-flash": 0.038, "tier:clef": 0.24, "tier:clef-flash": 0.038}
ROUTER_RETRIES = 2
ROUTER_TERMINAL = ("router_error", "router_invalid_choice")


class LearnedRouterArm(Arm):
    def __init__(self, name: str) -> None:
        self.name = name
        self.keys_needed = ("OPENROUTER_API_KEY",)
        if name in CLEF_PRICE_PER_M:
            self.keys_needed += ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_KEY")


def router_preflight(pools, active, keys, sample, dry_run, guard):
    """Fetch the full catalog once and make at most one cheap Workers AI probe."""
    listed = None if dry_run else openrouter_model_ids()
    dropped = {
        slug: sorted(set(pool.models) - listed) if listed is not None else []
        for slug, pool in pools.items()
    }
    probe = None
    clef = next((arm.name for arm in active if arm.name in CLEF_PRICE_PER_M), None)
    if clef and not dry_run:
        pool = filtered_pool(pools["json-field-extract"], dropped)
        messages, task = sample(pool)
        state, questions, _ = decision_for(clef, pool, messages, task)
        held = guard.reserve(DECISION_RESERVE_USD)
        try:
            response = request_decision(clef, state, questions, keys)
        except DecisionError as exc:
            charged = held if exc.cost_usd is None else exc.cost_usd
            guard.settle(held, charged)
            probe = {"arm": clef, "auth_denied": exc.auth_denied, "http_status": exc.http_status,
                     "api_codes": list(exc.api_codes), "error": str(exc), "cost_usd": exc.cost_usd,
                     "guard_charged_usd": charged}
        else:
            cost = decision_cost(response)
            charged = guard_decision_cost(clef, response, cost, held)
            guard.settle(held, charged)
            probe = {"arm": clef, "auth_denied": False, "cost_usd": cost, "guard_charged_usd": charged}
    return {"dropped_models": dropped, "clef_probe": probe, "simulated": dry_run}


def decision_for(arm, pool, messages, task):
    if arm.startswith("tier:"):
        return build_tier_decision(pool, messages)
    return build_decision(pool, messages, task)


def decision_cost(response):
    value = (response.get("usage") or {}).get("cost")
    return float(value) if type(value) in (float, int) and value >= 0 else None


def guard_decision_cost(arm, response, cost, held):
    if cost is not None:
        return cost
    usage = response.get("usage") or {}
    tokens = usage.get("input_tokens", usage.get("prompt_tokens"))
    if arm in CLEF_PRICE_PER_M and type(tokens) is int and tokens > 0:
        output = usage.get("output_tokens", usage.get("completion_tokens")) or 0
        return (tokens + max(0, output)) * 2 * CLEF_PRICE_PER_M[arm] / 1e6
    return held


def filtered_pool(pool, dropped):
    remove = set(dropped[pool.slug])
    candidates = [c for c in pool.candidates if c.model not in remove]
    if not candidates:
        raise ValueError(f"OpenRouter has no listed candidates for {pool.slug}")
    return replace(pool, candidates=candidates)


def skip_blocked_routers(active, preflight, skipped):
    probe = preflight["clef_probe"]
    if not probe or not probe["auth_denied"]:
        return active
    codes = ", ".join(str(code) for code in probe["api_codes"])
    detail = f"HTTP {probe['http_status']}" if probe["http_status"] is not None else "Workers AI response"
    if codes:
        detail += f", Cloudflare code {codes}"
    for arm in active:
        if arm.name in CLEF_PRICE_PER_M:
            skipped[arm.name] = f"Clef blocked: needs a Workers AI token ({detail})"
    return [arm for arm in active if arm.name not in CLEF_PRICE_PER_M]


@dataclass
class Selection:
    arm: str
    chosen: str | None = None
    choice: str | None = None
    confidence: float | None = None
    cost: float | None = 0.0
    latency: float = 0.0
    requests: int = 0
    known_cost: float = 0.0
    guard_cost: float = 0.0
    input_tokens: int | None = 0
    probabilities: dict | None = None
    status: str | None = None
    reason: str | None = None

    def add_cost(self, cost):
        if cost is not None:
            self.known_cost += cost
        self.cost = self.cost + cost if self.cost is not None and cost is not None else None

    def fields(self):
        return {
            "router": self.arm.removeprefix("router:"), "router_model": ROUTER_MODELS[self.arm],
            "router_choice": self.chosen, "router_choice_key": self.choice,
            "router_confidence": self.confidence, "router_requests": self.requests,
            "routed_model": self.chosen, "served_model": None, "router_cost_usd": self.cost,
            "router_known_cost_usd": self.known_cost, "call_cost_usd": None,
            "routing_latency_s": round(self.latency, 3), "cost_usd": self.cost,
            "guard_charged_usd": self.guard_cost, "router_input_tokens": self.input_tokens,
            "router_probabilities": self.probabilities,
        }


def select_model(arm, pool, messages, task, keys, guard: SpendGuard, dry_run):
    result = Selection(arm.name)
    state, questions, candidates = decision_for(arm.name, pool, messages, task)
    if dry_run:
        result.choice, result.chosen = next(iter(candidates.items()))
        return result

    start = time.monotonic()
    for attempt in range(ROUTER_RETRIES + 1):
        try:
            held = guard.reserve(DECISION_RESERVE_USD)
        except BudgetExceeded as exc:
            result.status, result.reason = "budget_abort", str(exc)
            break
        result.requests += 1
        try:
            response = request_decision(arm.name, state, questions, keys)
        except DecisionError as exc:
            charged = held if exc.cost_usd is None else exc.cost_usd
            guard.settle(held, charged)
            result.guard_cost += charged
            result.add_cost(exc.cost_usd)
            if exc.retryable and attempt < ROUTER_RETRIES:
                time.sleep(2 ** (attempt + 1))
                continue
            result.status, result.reason = "router_error", str(exc)
            break
        cost = decision_cost(response)
        result.add_cost(cost)
        tokens = (response.get("usage") or {}).get("input_tokens")
        result.input_tokens = (result.input_tokens + tokens
                               if result.input_tokens is not None and type(tokens) is int and tokens >= 0 else None)
        charged = guard_decision_cost(arm.name, response, cost, held)
        guard.settle(held, charged)
        result.guard_cost += charged
        answers = response.get("answers")
        answer = answers.get(question_id(arm.name)) if isinstance(answers, dict) else None
        answer = answer if isinstance(answer, dict) else {}
        key = answer.get("choice")
        result.choice = key if isinstance(key, str) else None
        result.chosen = candidates.get(result.choice)
        confidence = answer.get("confidence")
        result.confidence = confidence if type(confidence) in (float, int) else None
        probabilities = answer.get("probabilities")
        result.probabilities = probabilities if isinstance(probabilities, dict) else None
        if result.chosen is not None and result.chosen not in pool.models:
            result.status, result.reason = "router_invalid_choice", f"Tier model not in the pool: {result.chosen}"
            result.chosen = None
        if result.chosen is None:
            result.status, result.reason = "router_invalid_choice", "Router did not return a candidate key"
        break
    result.latency = time.monotonic() - start
    return result
