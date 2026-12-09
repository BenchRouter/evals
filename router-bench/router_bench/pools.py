"""Per-route candidate pools, oracle and prices from BenchRouter's 2026-09-29 eval snapshot (633 model-task pairs)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ROUTES_DATA = ROOT / "reports" / "2026-09-29-route-cards" / "data" / "routes_data.json"
CATALOG = ROOT / "tasks" / "catalog.json"


@dataclass
class Candidate:
    model: str
    passed: bool  # pass_rate == 1 on BenchRouter's evals (audit definition)
    price_in: float  # USD per token
    price_out: float
    cost_call: float | None  # measured eval cost per call


@dataclass
class RoutePool:
    slug: str
    route_id: str
    task_id: str
    task_dir: str
    level: int
    incumbent: str
    oracle: str  # BenchRouter's best model on the snapshot; used only for oracle-hit scoring
    candidates: list[Candidate] = field(default_factory=list)

    @property
    def models(self) -> list[str]:
        return [c.model for c in self.candidates]

    def cand(self, model: str) -> Candidate | None:
        return next((c for c in self.candidates if c.model == model), None)

    def max_price(self) -> dict[str, float]:
        """OpenRouter provider.max_price in USD per million tokens: the dearest pool model, so no call can price above the pool."""
        return {"prompt": max(c.price_in for c in self.candidates) * 1e6,
                "completion": max(c.price_out for c in self.candidates) * 1e6}

    def strong_weak(self) -> tuple[str, str]:
        """RouteLLM two-model setup: strong = dearest model that passed, weak = cheapest model in the pool."""
        def unit(c: Candidate) -> float:
            return c.price_in + c.price_out
        passing = [c for c in self.candidates if c.passed] or self.candidates
        strong = max(passing, key=unit).model
        weak = min(self.candidates, key=unit).model
        return strong, weak


def _f(x: Any) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def load_pools(routes_path: Path = ROUTES_DATA) -> dict[str, RoutePool]:
    routes = json.loads(routes_path.read_text())
    cat = {t["route_id"].split("/", 1)[1]: t for t in json.loads(CATALOG.read_text())["tasks"]}
    out: dict[str, RoutePool] = {}
    for r in routes:
        t = cat[r["route"]]
        out[r["route"]] = RoutePool(
            slug=r["route"], route_id=t["route_id"], task_id=t["id"], task_dir=t["dir"], level=int(r["level"]),
            incumbent=r["incumbent"], oracle=r["best"],
            candidates=[Candidate(m["model"], m.get("pass_rate") == 1, _f(m.get("price_in")), _f(m.get("price_out")),
                                  m.get("cost_call")) for m in r["models"]])
    return out


def apply_pool_file(pools: dict[str, RoutePool], pool_file: Path, price_fallbacks: dict | None = None) -> dict[str, RoutePool]:
    """Replace each route's candidate list with a derived pool (e.g. BenchRouter's current per-route pool).

    Snapshot pass flags are kept for snapshot models; models new to a route get passed=False (unknown).
    Oracle stays the snapshot `best` (labelled as such in reports)."""
    spec = json.loads(Path(pool_file).read_text())["routes"]
    for slug, pool in pools.items():
        if slug not in spec:
            continue
        old = {c.model: c for c in pool.candidates}
        candidates = []
        for row in spec[slug]["models"]:
            model = row["model"]
            snapshot = old.get(model)
            prices = []
            for field in ("price_in", "price_out"):
                value = row.get(field)
                if value is None:
                    if price_fallbacks is None or snapshot is None:
                        raise ValueError(f"Missing {field} for {slug}/{model} in {pool_file.name}")
                    value = getattr(snapshot, field)
                    price_fallbacks.setdefault(slug, {}).setdefault(model, []).append(field)
                prices.append(float(value))
            candidates.append(Candidate(model, snapshot.passed if snapshot else False, *prices,
                                        snapshot.cost_call if snapshot else None))
        pool.candidates = candidates
    return pools
