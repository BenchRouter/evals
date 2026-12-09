"""Raw live-benchmark inputs shared by the paper's figure and number audit."""

import json
import os
import sys
from collections import defaultdict
from dataclasses import dataclass
from math import fsum
from pathlib import Path

BENCH = Path(os.environ.get("ROUTER_BENCH", Path(__file__).resolve().parents[2] / "router-bench"))
HOLDOUT = BENCH / "holdout"
R4 = HOLDOUT / "r4"
R4B = HOLDOUT / "r4b"
REPORTS = BENCH / "reports"
NEW_INPUTS = R4B / "results/r4b_20261105T172419Z.jsonl"
REWORDED = R4 / "results/r4_20261105T155655Z.jsonl"
R4_INSTRUCTION_SPLIT = REWORDED.with_name("instruction-split.json")
JEV_RUNS = HOLDOUT / "r4b-routers"
JEV_NO_LIST = JEV_RUNS / "results/r4b_nolist_20261123T164732Z.jsonl"
AUTO_LOW_NOV22 = JEV_RUNS / "results/r4b_routers_v2_20261122T161457Z.jsonl"
GROK_46 = JEV_RUNS / "results/r4b_grok46_20261124T204904Z.jsonl"
BENCHROUTER = "benchrouter"
AUTO_LOW = "openrouter-auto:low"
GROK_46_MODEL = "x-ai/grok-4.6"
GROK_46_ARM = f"model:{GROK_46_MODEL}"
JEV_TIERS = ("low", "medium", "high")
JEV_NO_LIST_ARMS = tuple(f"jev-router-nolist:{tier}" for tier in JEV_TIERS)


def reject_constant(name):
    raise ValueError(f"non-standard JSON constant {name}")


def load_json(path):
    with path.open(encoding="utf-8") as src:
        return json.load(src, parse_constant=reject_constant)


def load_jobs(path, arms=None):
    """Group attempts in log order by arm, route and run index."""
    runs = defaultdict(lambda: defaultdict(list))
    with path.open(encoding="utf-8") as src:
        for line in src:
            if line.strip():
                row = json.loads(line, parse_constant=reject_constant)
                if arms is None or row["arm"] in arms:
                    runs[row["arm"]][row["route"], row["run_index"]].append(row)
    for arm, jobs in runs.items():
        for (route, i), attempts in jobs.items():
            status = attempts[-1].get("status")
            if status not in ("ok", "unavailable"):
                sys.exit(f"FAIL premise: {path}: {arm}, {route}, run {i}: final status {status!r}")
    return dict(runs)


def by_route(jobs):
    routes = defaultdict(dict)
    for (route, i), attempts in jobs.items():
        routes[route][route, i] = attempts
    return routes


@dataclass(frozen=True)
class Totals:
    passed: int
    calls: int
    cost: float

    @property
    def rate(self):
        return self.passed / self.calls

    @property
    def cost_per_pass(self):
        return self.cost / self.passed if self.passed else None

    @property
    def cost_per_call(self):
        return self.cost / self.calls


def totals(jobs):
    """Count passes and billed costs from the final attempt for each job."""
    rows = [attempts[-1] for attempts in jobs.values()]
    return Totals(sum(row["status"] == "ok" and bool(row["passed"]) for row in rows),
                  sum(row["status"] != "unavailable" for row in rows),
                  fsum(row.get("cost_usd") or 0.0 for row in rows))


def task_catalog():
    return {row["route_slug"]: row["dir"] for row in load_json(BENCH / "tasks/catalog.json")["tasks"]}


def task_specs():
    return {slug: load_json(BENCH / "tasks" / folder / "task.json") for slug, folder in task_catalog().items()}
