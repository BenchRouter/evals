"""Write one four-model tier ladder per route for the tier-router arms, from public data only.

Rule (no route eval is used):
- Price is a blend of 80% input and 20% output list price per million tokens (as in kerpopule/hermes-jev-skills).
- Quality is the Artificial Analysis intelligence index (snapshot in holdout/r4b-routers/tiers/aa_index_20261028.json).
- Keep the route's price-index frontier: walking up in price, keep a model only if its index beats every cheaper one.
- SIMPLE is the cheapest frontier model, REASONING the highest index, and MEDIUM and COMPLEX the frontier models whose
  index is nearest one third and two thirds of the way between them (cheaper wins a tie).

    PYTHONPATH=. python3 scripts/build_tier_ladders.py
"""
from __future__ import annotations

import json
from pathlib import Path

from router_bench.pools import ROOT, apply_pool_file, load_pools

INDEX = ROOT / "holdout/r4b-routers/tiers/aa_index_20261028.json"
POOL_FILE = ROOT / "holdout/r4/pools.json"
OUT = ROOT / "holdout/r4b-routers/tiers/ladders.json"
TIERS = ("SIMPLE", "MEDIUM", "COMPLEX", "REASONING")


def ladder(pool, index: dict[str, float]) -> dict[str, str]:
    rows = sorted(((0.8 * c.price_in + 0.2 * c.price_out) * 1e6, index[c.model], c.model)
                  for c in pool.candidates if index.get(c.model) is not None)
    rows.sort(key=lambda r: (r[0], -r[1]))
    frontier, best = [], float("-inf")
    for row in rows:
        if row[1] > best:
            frontier.append(row)
            best = row[1]
    lo, hi = frontier[0][1], frontier[-1][1]

    def nearest(target: float) -> str:
        return min(frontier, key=lambda r: (abs(r[1] - target), r[0]))[2]

    return dict(zip(TIERS, (frontier[0][2], nearest(lo + (hi - lo) / 3), nearest(lo + 2 * (hi - lo) / 3), frontier[-1][2])))


def main() -> None:
    index = {m["model"]: m["intelligence_index"] for m in json.loads(INDEX.read_text())["models"]}
    pools = apply_pool_file(load_pools(), POOL_FILE, {})
    out = {slug: ladder(pool, index) for slug, pool in sorted(pools.items())}
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(f"wrote {OUT} ({len(out)} routes)")


if __name__ == "__main__":
    main()
