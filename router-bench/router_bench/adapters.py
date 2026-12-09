"""Router arms. Each arm turns (route pool, messages, task) into one answer call and reports what it picked.

Rules shared by every arm (enforced by the harness, not here): same per-route pool, same prompts/variants/scorer,
same max_tokens/temperature/tools, and no fallback to another arm on failure.

Live HTTP goes through ``Transport``; ``DryRunTransport`` replaces it with no network at all.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from runner.openrouter_client import USER_AGENT
from dataclasses import dataclass, field
from typing import Any, Callable

from router_bench.keys import Keys
from router_bench.pools import RoutePool
from runner.openrouter_client import BENCHROUTER_BASE_URL, LLMHTTPError, TransportError

OPENROUTER_BASE = "https://openrouter.ai/api/v1"
MARTIAN_BASE = "https://api.withmartian.com/v1"
NOTDIAMOND_SELECT = "https://api.notdiamond.ai/v2/modelRouter/modelSelect?type=openrouter"
# Not Diamond pay-as-you-go: $0.05 per million tokens routed (notdiamond.ai/pricing, checked 2026-10-23). Docs also list a
# free Discovery tier (100K routing requests/month); we charge the fee anyway so the guard stays conservative.
NOTDIAMOND_FEE_PER_M_TOKENS = 0.05


@dataclass
class Routed:
    response: dict[str, Any]
    routed_model: str | None  # the model the router chose (before serving)
    routing_latency_s: float = 0.0  # separate selection call, if any (counted in end-to-end latency)
    router_fee_usd: float = 0.0
    meta: dict[str, Any] = field(default_factory=dict)


class Transport:
    """Minimal JSON POST. Errors map onto runner's TransportError (429/5xx/network) and LLMHTTPError (other 4xx)."""

    def __init__(self, timeout_s: float = 120.0) -> None:
        self.timeout_s = timeout_s

    def post(self, url: str, payload: dict[str, Any], bearer: str, extra_headers: dict[str, str] | None = None) -> dict[str, Any]:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
        req.add_header("Authorization", f"Bearer {bearer}")
        req.add_header("Content-Type", "application/json")
        if not url.startswith(f"{OPENROUTER_BASE}/"):
            req.add_header("HTTP-Referer", "https://github.com/BenchRouter/evals")
            req.add_header("X-Title", "router-bench")
        req.add_header("User-Agent", USER_AGENT)
        for k, v in (extra_headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                body = resp.read().decode().replace(bearer, "[redacted]")
                hdrs = {k.lower(): v for k, v in resp.headers.items()
                        if k.lower().startswith("x-benchrouter-") or k.lower() in ("server-timing", "x-request-id")}
        except urllib.error.HTTPError as e:
            err = e.read().decode(errors="replace").replace(bearer, "[redacted]")[:300]
            if e.code == 429 or e.code >= 500:
                raise TransportError(f"HTTP {e.code}: {err}") from e
            raise LLMHTTPError(e.code, err) from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise TransportError(f"transport: {type(e).__name__}") from e
        data = json.loads(body)
        if isinstance(data, dict) and data.get("error") and not data.get("choices"):
            code = data["error"].get("code") if isinstance(data["error"], dict) else None
            if isinstance(code, int) and (code == 429 or code >= 500):
                raise TransportError(f"upstream {code}")
            raise LLMHTTPError(code if isinstance(code, int) else 400, json.dumps(data["error"])[:300])
        if isinstance(data, dict) and hdrs:
            data["_resp_headers"] = hdrs
        return data


def chat_payload(model: str, messages: list[dict[str, Any]], task: dict[str, Any]) -> dict[str, Any]:
    p: dict[str, Any] = {"model": model, "messages": messages, "max_tokens": int(task.get("max_tokens", 512)),
                         "temperature": float(task.get("temperature", 0.0)), "stream": False}
    if task.get("tools"):
        p["tools"] = task["tools"]
    return p


def prompt_text(messages: list[dict[str, Any]]) -> str:
    return "\n\n".join(str(m.get("content") or "") for m in messages)


class Arm:
    name = "arm"
    keys_needed: tuple[str, ...] = ()
    footnote: str | None = None  # set when the arm is not a like-for-like comparison
    sets_max_price = True  # whether the answer call carries provider.max_price

    def available(self, keys: Keys) -> tuple[bool, str]:
        missing = [k for k in self.keys_needed if not keys.has(k)]
        return (not missing, f"missing {', '.join(missing)}" if missing else "ok")

    def run(self, pool: RoutePool, messages: list[dict[str, Any]], task: dict[str, Any], keys: Keys, http: Transport) -> Routed:
        raise NotImplementedError

    # OpenRouter answer call, shared by every arm that only *selects* a model.
    @staticmethod
    def openrouter_answer(model: str, pool: RoutePool, messages, task, keys: Keys, http: Transport) -> dict[str, Any]:
        p = chat_payload(model, messages, task)
        p["usage"] = {"include": True}
        p["provider"] = {"max_price": pool.max_price()}
        return http.post(f"{OPENROUTER_BASE}/chat/completions", p, keys.get("OPENROUTER_API_KEY"))


class BenchRouterArm(Arm):
    """The route id is the model. BenchRouter decides; we never pin or map a model to the route."""
    name = "benchrouter"
    keys_needed = ("BENCHROUTER_API_KEY",)
    sets_max_price = False

    def run(self, pool, messages, task, keys, http):
        resp = http.post(f"{BENCHROUTER_BASE_URL}/chat/completions", chat_payload(pool.route_id, messages, task), keys.get("BENCHROUTER_API_KEY"))
        return Routed(resp, resp.get("model"))


class OpenRouterAutoArm(Arm):
    keys_needed = ("OPENROUTER_API_KEY",)

    def __init__(self, cost_tier: str) -> None:
        self.cost_tier = cost_tier
        self.name = f"openrouter-auto:{cost_tier}"

    def run(self, pool, messages, task, keys, http):
        p = chat_payload("openrouter/auto", messages, task)
        p["usage"] = {"include": True}
        p["plugins"] = [{"id": "auto-router", "allowed_models": pool.models, "cost_tier": self.cost_tier}]
        p["provider"] = {"max_price": pool.max_price()}
        resp = http.post(f"{OPENROUTER_BASE}/chat/completions", p, keys.get("OPENROUTER_API_KEY"),
                         {"X-OpenRouter-Metadata": "enabled"})
        return Routed(resp, resp.get("model"), meta={"jev_router": jev_router_stage(resp)})


def jev_router_stage(resp: dict[str, Any]) -> dict[str, Any]:
    """The jev-router step of OpenRouter's router metadata: why it picked, and what it considered."""
    pipeline = ((resp.get("openrouter_metadata") or {}).get("pipeline") or []) if isinstance(resp, dict) else []
    data = next((s.get("data") or {} for s in pipeline if isinstance(s, dict) and s.get("name") == "jev-router"), {})
    keep = ("reason", "pipeline", "list_fallback", "list_tier_cap", "resolved_models", "advisor_model")
    out = {k: data.get(k) for k in keep if data.get(k) is not None}
    out["candidates"] = [{k: c.get(k) for k in ("model", "effort", "tier")} for c in data.get("candidates") or []]
    return out


class JevRouterArm(Arm):
    """TypeSafe's Jev Router (typesafe/jev-router) on OpenRouter, at one cost tier.

    Its allowed_models is only a preference with fallback, so every catalog model outside the route's pool also goes in
    excluded_models, which the router never relaxes. Any served model outside the pool is still scored as out of pool."""
    keys_needed = ("OPENROUTER_API_KEY",)

    def __init__(self, cost_tier: str, catalog: Callable[[], set[str]], listed: bool = True) -> None:
        self.cost_tier = cost_tier
        self.listed = listed
        self.sets_max_price = listed
        self.name = f"jev-router:{cost_tier}" if listed else f"jev-router-nolist:{cost_tier}"
        self._catalog = catalog

    def run(self, pool, messages, task, keys, http):
        p = chat_payload("typesafe/jev-router", messages, task)
        p["usage"] = {"include": True}
        if self.listed:
            p["plugins"] = [{"id": "jev-router", "cost_tier": self.cost_tier, "allowed_models": pool.models,
                             "excluded_models": sorted(self._catalog() - set(pool.models))}]
            p["provider"] = {"max_price": pool.max_price()}
        else:  # no model list and no price cap, so Jev picks from its own catalog; the spend guard reserves at
            # pool prices, so --budget-usd is a soft cap for these arms (one in-flight call can overrun it)
            p["plugins"] = [{"id": "jev-router", "cost_tier": self.cost_tier}]
        resp = http.post(f"{OPENROUTER_BASE}/chat/completions", p, keys.get("OPENROUTER_API_KEY"),
                         {"X-OpenRouter-Metadata": "enabled"})
        return Routed(resp, resp.get("model"), meta={"jev_router": jev_router_stage(resp)})


class DirectModelArm(Arm):
    """One model on every call, straight through OpenRouter: the route's incumbent as a baseline.
    No price cap, because the incumbent can cost more than any model on the route's list. The spend guard reserves at
    pool prices, so --budget-usd is a soft cap for this arm. Pass a fixed model id, not a router such as openrouter/auto."""
    keys_needed = ("OPENROUTER_API_KEY",)
    sets_max_price = False

    def __init__(self, model: str) -> None:
        self.model = model
        self.name = f"model:{model}"

    def run(self, pool, messages, task, keys, http):
        p = chat_payload(self.model, messages, task)
        p["usage"] = {"include": True}
        resp = http.post(f"{OPENROUTER_BASE}/chat/completions", p, keys.get("OPENROUTER_API_KEY"))
        return Routed(resp, resp.get("model"))


class NotDiamondArm(Arm):
    keys_needed = ("NOTDIAMOND_API_KEY", "OPENROUTER_API_KEY")

    def __init__(self, tradeoff: str | None) -> None:
        self.tradeoff = tradeoff
        self.name = f"notdiamond:{tradeoff or 'quality'}"

    def run(self, pool, messages, task, keys, http):
        providers = [{"provider": m.split("/", 1)[0], "model": m.split("/", 1)[1]} for m in pool.models]
        body: dict[str, Any] = {"messages": messages, "llm_providers": providers}
        if task.get("tools"):
            body["tools"] = task["tools"]
        if self.tradeoff:
            body["tradeoff"] = self.tradeoff
        t0 = time.time()
        sel = http.post(NOTDIAMOND_SELECT, body, keys.get("NOTDIAMOND_API_KEY"))
        rl = time.time() - t0
        prov = (sel.get("providers") or [sel.get("provider") or {}])[0]
        chosen = f"{prov.get('provider')}/{prov.get('model')}" if prov.get("provider") else prov.get("model")
        if chosen not in pool.models:
            raise LLMHTTPError(422, f"Not Diamond picked a model outside the pool: {chosen}")
        resp = self.openrouter_answer(chosen, pool, messages, task, keys, http)
        fee = (len(prompt_text(messages)) / 4) * NOTDIAMOND_FEE_PER_M_TOKENS / 1e6  # ~4 chars/token estimate
        return Routed(resp, chosen, rl, fee, {"session_id": sel.get("session_id")})


class MartianArm(Arm):
    """Martian Gateway `:optimized` suffix. FOOTNOTED: Martian does not document how it chooses or whether it can be
    limited to a pool, so this is not a like-for-like comparison until Martian explains it."""
    name = "martian:optimized"
    keys_needed = ("MARTIAN_API_KEY",)
    footnote = "Martian ':optimized' selection is undocumented and cannot be restricted to the pool; footnoted, not ranked."
    sets_max_price = False

    def run(self, pool, messages, task, keys, http):
        strong, _ = pool.strong_weak()
        resp = http.post(f"{MARTIAN_BASE}/chat/completions", chat_payload(f"{strong}:optimized", messages, task), keys.get("MARTIAN_API_KEY"))
        return Routed(resp, resp.get("model"), meta={"base_model": strong})


class RouteLLMArm(Arm):
    """RouteLLM matrix-factorisation router. TWO-MODEL comparison only: strong = dearest passing pool model,
    weak = cheapest pool model. Threshold must come from RouteLLM's own calibration (calibrate_threshold)."""
    keys_needed = ("OPENAI_API_KEY", "OPENROUTER_API_KEY")  # OpenAI for mf embeddings; OpenRouter for the answer
    footnote = "Two-model (strong/weak) comparison, not a pool router."

    def __init__(self, threshold: float, controller_factory: Callable[..., Any] | None = None) -> None:
        self.threshold = threshold
        self.name = f"routellm-mf@{threshold:g}"
        self._factory = controller_factory
        self._ctl: dict[tuple[str, str], Any] = {}

    def available(self, keys):
        ok, why = super().available(keys)
        if not ok:
            return ok, why
        if self._factory is None:
            try:
                import routellm.controller  # noqa: F401
            except ImportError:
                return False, "routellm not installed (pip install 'routellm[serve,eval]')"
        return True, "ok"

    def _controller(self, strong: str, weak: str, keys: Keys):
        if (strong, weak) not in self._ctl:
            if self._factory:
                self._ctl[(strong, weak)] = self._factory(strong=strong, weak=weak)
            else:
                import os
                from routellm.controller import Controller
                os.environ.setdefault("OPENAI_API_KEY", keys.get("OPENAI_API_KEY"))
                self._ctl[(strong, weak)] = Controller(routers=["mf"], strong_model=strong, weak_model=weak)
        return self._ctl[(strong, weak)]

    def run(self, pool, messages, task, keys, http):
        strong, weak = pool.strong_weak()
        t0 = time.time()
        chosen = self._controller(strong, weak, keys).route(prompt=prompt_text(messages), router="mf", threshold=self.threshold)
        rl = time.time() - t0
        resp = self.openrouter_answer(chosen, pool, messages, task, keys, http)
        return Routed(resp, chosen, rl, meta={"strong": strong, "weak": weak})


class ClassifierArm(Arm):
    """Classifier-model baseline: the leave-one-task-out rule's pick (offline, $0 to choose), answered via OpenRouter."""
    keys_needed = ("OPENROUTER_API_KEY",)

    def __init__(self, threshold: float, picks: dict[str, str]) -> None:
        self.threshold = threshold
        self.picks = picks
        self.name = f"classifier:loo-rule@{threshold:.1f}"

    def run(self, pool, messages, task, keys, http):
        chosen = self.picks[pool.slug]
        return Routed(self.openrouter_answer(chosen, pool, messages, task, keys, http), chosen)


def default_arms(routellm_thresholds: list[float], classifier_threshold: float, classifier_picks: dict[str, str]) -> list[Arm]:
    arms: list[Arm] = [BenchRouterArm(), OpenRouterAutoArm("low"), OpenRouterAutoArm("max"),
                       NotDiamondArm(None), NotDiamondArm("cost"), MartianArm()]
    arms += [RouteLLMArm(t) for t in routellm_thresholds]
    arms.append(ClassifierArm(classifier_threshold, classifier_picks))
    return arms


TIERS = ("low", "medium", "high")


def tier_arms(wanted: set[str], catalog: Callable[[], set[str]]) -> list[Arm]:
    """Opt-in cost-tier arms: openrouter-auto:<tier> beyond the defaults, and jev-router:<tier>."""
    arms: list[Arm] = [OpenRouterAutoArm(t) for t in TIERS if f"openrouter-auto:{t}" in wanted and t != "low"]
    arms += [JevRouterArm(t, catalog) for t in TIERS if f"jev-router:{t}" in wanted]
    arms += [JevRouterArm(t, catalog, listed=False) for t in TIERS if f"jev-router-nolist:{t}" in wanted]
    arms += [DirectModelArm(w.split(":", 1)[1]) for w in sorted(wanted) if w.startswith("model:")]
    return arms
