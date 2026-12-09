"""Fixed picks from the learned routers' zero-shot audit."""
from __future__ import annotations

import json

from router_bench.adapters import ClassifierArm
from router_bench.pools import ROOT

PICKS_FILE = ROOT / "reports/2026-10-01-clef-router-audit/data/picks_scored.json"
PICK_ARMS = ("pick:jev", "pick:clef", "pick:clef-flash")
UNAVAILABLE_PICKS = {
    ("pick:clef-flash", "multi-file-repo-patch"): "bytedance-seed/seed-2.0-code",
    ("pick:clef", "adversarial-hierarchy"): "inception/mercury-2.5",
}


class PickArm(ClassifierArm):
    """Use the audit's single recorded choice for a route."""

    def __init__(self, name: str, picks: dict[str, str]) -> None:
        self.name = name
        self.picks = picks


def load_pick_arms(wanted: set[str], routes: set[str]) -> list[PickArm]:
    names = [name for name in PICK_ARMS if name in wanted]
    if not names:
        return []
    rows = json.loads(PICKS_FILE.read_text())
    picks: dict[str, dict[str, str]] = {name: {} for name in names}
    for row in rows:
        name, route = f"pick:{row['model']}", row["route"]
        if row["mode"] != "zeroshot" or name not in picks or route not in routes:
            continue
        if route in picks[name] or not row["pick"]:
            raise ValueError(f"Expected one zero-shot pick for {name} on {route}")
        if (name, route) in UNAVAILABLE_PICKS and row["pick"] != UNAVAILABLE_PICKS[name, route]:
            raise ValueError(f"Audit pick changed for {name} on {route}")
        picks[name][route] = row["pick"]
    for name, by_route in picks.items():
        if missing := routes - by_route.keys():
            raise ValueError(f"Missing zero-shot picks for {name}: {', '.join(sorted(missing))}")
    return [PickArm(name, picks[name]) for name in names]
