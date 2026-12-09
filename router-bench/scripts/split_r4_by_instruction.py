"""Exploratory split of R4 prompts by how closely each keeps its route's eval instruction (posted as the R4 correction).

    python3 scripts/split_r4_by_instruction.py holdout/r4/results/r4_<stamp>.jsonl   # -> holdout/r4/results/instruction-split.{json,md}

The instruction is the first paragraph of the user message. Numbers, file names and ids are masked, and the result is
compared with every eval variant's instruction on the same route (difflib ratio). A prompt with the route's system
prompt is "same-instruction" at ratio >= 0.9, "close" at >= 0.7, and "reworded" otherwise. This was chosen after R4
ran, so it is exploratory; R4b is the test whose rule was fixed before it ran. A stricter word-for-word matcher (scripts/r4b_frames.py)
puts 134 prompts in the first class instead of 141.
"""
from __future__ import annotations

import collections
import difflib
import glob
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from runner.run_task import load_task  # noqa: E402
from runner.task_eval import build_variant_messages, load_variants  # noqa: E402
from summarize_r4 import ARMS, compare  # noqa: E402


def instruction(task: dict, tdir: Path, v: dict) -> str:
    user = next(x["content"] for x in build_variant_messages(task, tdir, v) if x["role"] == "user")
    return re.split(r"\n\s*\n|\n###|\n```", user.strip(), maxsplit=1)[0]


def system(task: dict, tdir: Path, v: dict) -> str:
    return next((x["content"] for x in build_variant_messages(task, tdir, v) if x["role"] == "system"), "")


def mask(s: str) -> str:
    s = re.sub(r"\d+(\.\d+)?", "0", s)
    s = re.sub(r"[A-Za-z_]+\.(py|json|md|txt|csv)", "FILE", s)
    s = re.sub(r"\b[A-Z][A-Z0-9]+-\d+\b|\b[A-Z]{2,}\b", "ID", s)
    return " ".join(s.lower().split())


def classify() -> dict[str, str]:
    cls = {}
    for p in sorted(glob.glob(str(ROOT / "holdout/r4/[0-9]*.json"))):
        tdir = ROOT / "tasks" / os.path.basename(p)[:-5]
        task = load_task(tdir)
        evals = load_variants(tdir)
        instr = [mask(instruction(task, tdir, v)) for v in evals]
        systems = {system(task, tdir, v) for v in evals}
        route = task["route_id"].split("/", 1)[1] if "route_id" in task else tdir.name
        for v in json.loads(Path(p).read_text())["variants"]:
            best = max(difflib.SequenceMatcher(None, mask(instruction(task, tdir, v)), o).ratio() for o in instr)
            same_system = system(task, tdir, v) in systems
            cls[f"{route}|{v['id']}"] = ("same-instruction" if best >= 0.9 else "close" if best >= 0.7 else "reworded") \
                if same_system else "reworded"
    return cls


def main() -> int:
    src = Path(sys.argv[1])
    cls = classify()
    rows = [json.loads(l) for l in src.read_text().splitlines() if l.strip()]
    final = {(r["arm"], r["route"], r["run_index"]): r for r in rows}
    res: dict = {"source": src.name, "prompts": dict(collections.Counter(cls.values())), "classes": {}}
    for c in ("same-instruction", "close", "reworded"):
        keep = lambda r, o, c=c: cls[f"{r['route']}|{r['variant_id']}"] == c
        arms = {}
        for arm in ARMS:
            rs = [r for k, r in final.items() if k[0] == arm and cls[f"{r['route']}|{r['variant_id']}"] == c]
            arms[arm] = {"passed": sum(bool(r.get("passed")) for r in rs), "jobs": len(rs)}
        res["classes"][c] = {"arms": arms, "paired": {f"benchrouter vs {o}": compare(final, o, keep) for o in ARMS[1:]}}
    out = ROOT / "holdout" / "r4" / "results"
    (out / "instruction-split.json").write_text(json.dumps({**res, "labels": cls}, indent=1) + "\n")
    L = ["# R4 split by instruction (exploratory)", "", (__doc__ or "").split("\n\n", 2)[2].strip().replace("\n", " "), "",
         "| Class | Prompts | " + " | ".join(ARMS) + " |", "|---|---:|" + "---:|" * len(ARMS)]
    for c, v in res["classes"].items():
        L.append(f"| {c} | {res['prompts'].get(c, 0)} | " + " | ".join(
            f"{a['passed']}/{a['jobs']} ({a['passed'] / a['jobs']:.1%})" for a in v["arms"].values()) + " |")
    L += ["", "| Class | Comparison | Only BenchRouter / only other | Call-level p | Prompt-clustered p | Routes better / worse / tied |",
          "|---|---|---:|---:|---:|---:|"]
    for c, v in res["classes"].items():
        for name, p in v["paired"].items():
            other = name.split(" vs ")[1]
            L.append(f"| {c} | {name} | {p['only_benchrouter']} / {p[f'only_{other}']} | {p['mcnemar_exact_p']:.2g} | "
                     f"{p['prompt_clustered_p']:.2g} | {p['routes_better']} / {p['routes_worse']} / {p['routes_tied']} |")
    (out / "instruction-split.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
