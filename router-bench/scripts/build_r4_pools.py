"""Build holdout/r4/pools.json: the 2026-10-25 per-route pool UNION each route's current BenchRouter best model,
every model priced at today's OpenRouter list price. Models OpenRouter no longer lists are dropped and recorded.

    python3 scripts/build_r4_pools.py holdout/r4/routes_snapshot.json
"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "reports" / "2026-10-25-router-bench-final" / "data" / "fair" / "current_pools.json"
OUT = ROOT / "holdout" / "r4" / "pools.json"


def main() -> int:
    snap = json.loads(Path(sys.argv[1]).read_text())
    best = {r["id"].split("/", 1)[1]: r["model"] for r in snap["data"]}
    base = json.loads(BASE.read_text())["routes"]
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=60) as r:
        listed = {m["id"]: m["pricing"] for m in json.loads(r.read())["data"]}
    day = datetime.now(timezone.utc).date().isoformat()
    routes, dropped, added = {}, {}, {}
    for slug, spec in sorted(base.items()):
        names = [m["model"] for m in spec["models"]]
        if slug in best and best[slug] not in names:
            names.append(best[slug])
            added[slug] = best[slug]
        models = []
        for m in names:
            p = listed.get(m)
            if p is None:
                dropped.setdefault(slug, []).append(m)
                continue
            src = "benchrouter_best_" + day if added.get(slug) == m else "pool_2026-10-25"
            models.append({"model": m, "price_in": float(p["prompt"]), "price_out": float(p["completion"]), "source": src})
        routes[slug] = {"models": models, "benchrouter_best": best.get(slug)}
    missing = sorted(s for s in best if s not in base)
    if missing:
        sys.exit(f"routes in the snapshot but not in the base pool file: {missing}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "derivation": f"2026-10-25 pool ({BASE.relative_to(ROOT)}) UNION each route's BenchRouter best model from "
                      f"/v1/routes on {day}; every price = OpenRouter /api/v1/models list price on {day}; "
                      "models OpenRouter no longer lists are dropped (see dropped_not_listed).",
        "added_benchrouter_best": added, "dropped_not_listed": dropped, "routes": routes}, indent=1) + "\n")
    print(json.dumps({"routes": len(routes), "added": added, "dropped": dropped,
                      "pool_sizes": {s: len(r["models"]) for s, r in routes.items()}}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
