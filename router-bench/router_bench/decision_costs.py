"""List-price estimates for learned-router decisions without reported charges."""
from __future__ import annotations

from math import isfinite
from typing import Any, Mapping

from router_bench.learned_runs import CLEF_PRICE_PER_M


def router_list_cost(row: Mapping[str, Any]) -> float | None:
    """Estimate Workers AI decision charges from the reported input tokens."""
    rate = CLEF_PRICE_PER_M.get(row.get("arm"))
    tokens = row.get("router_input_tokens")
    if rate is None or type(tokens) not in (float, int) or not isfinite(tokens) or tokens < 0:
        return None
    if (tokens == 0 and row.get("router_requests") and not row.get("routed_model")
            and row["status"] in {"router_error", "budget_abort"}):
        return None  # No successful decision response established usage.
    return tokens * rate / 1e6


def decision_cost_parts(row: Mapping[str, Any]) -> tuple[float | None, float | None]:
    """Return the reported decision cost or its token-based estimate."""
    reported = row.get("router_cost_usd")
    if reported is None and row["status"] in {"unavailable", "budget_abort"} and not row.get("router_requests"):
        reported = 0.0
    return reported, router_list_cost(row) if reported is None else None


def answer_call_cost(row: Mapping[str, Any]) -> float | None:
    """Use zero for a job that stopped before an answer request."""
    cost = row.get("call_cost_usd")
    if (cost is None and row["status"] in {"router_error", "router_invalid_choice", "unavailable", "budget_abort"}
            and not (row.get("answer_requests") or row.get("served_model"))):
        return 0.0
    return cost
