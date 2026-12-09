"""Run the task-complexity suite once per task (or once per variant with --all-variants)."""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

from runner.openrouter_client import DEFAULT_MODEL, OpenRouterClient, load_env
from runner.run_task import RESULTS_DIR, TASKS_DIR, load_catalog, load_json, run_live, validate_task
from runner.task_eval import load_variants


def check_catalog(catalog: dict) -> list[str]:
    errs = []
    levels = [e["complexity_level"] for e in catalog["tasks"]]
    if levels != list(range(1, len(levels) + 1)):
        errs.append("catalog complexity_level must be 1..N in order")
    if len(catalog["tasks"]) != 20:
        errs.append(f"expected 20 tasks, found {len(catalog['tasks'])}")
    routes = [e["route_id"] for e in catalog["tasks"]]
    if len(set(routes)) != len(routes):
        errs.append("route ids must be unique (one route per task)")
    for e in catalog["tasks"]:
        task = load_json(TASKS_DIR / e["dir"] / "task.json")
        for k in ("id", "complexity_level", "complexity_tier", "route_id"):
            if task.get(k) != e.get(k):
                errs.append(f"catalog/task.json mismatch for {e['dir']}: {k}")
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run benchrouter-task-complexity-benchmark suite")
    ap.add_argument("--dry-run", action="store_true", help="Validate all tasks; no API")
    ap.add_argument("--model", default=None, help="Override model id (direct OpenRouter only)")
    ap.add_argument("--tasks", default=None, help="Comma-separated task ids (default: all)")
    ap.add_argument("--all-variants", action="store_true", help="Run every variant once instead of the baseline only")
    ap.add_argument("--results-dir", default=str(RESULTS_DIR))
    args = ap.parse_args(argv)
    load_env()
    catalog = load_catalog()
    errs = check_catalog(catalog)
    entries = catalog["tasks"]
    if args.tasks:
        wanted = {t.strip() for t in args.tasks.split(",") if t.strip()}
        entries = [e for e in entries if e["id"] in wanted or e["dir"] in wanted or e["route_slug"] in wanted]
    if args.dry_run:
        ok = not errs
        for msg in errs:
            print("FAIL", msg)
        for e in entries:
            r = validate_task(TASKS_DIR / e["dir"])
            print(f"[{'OK' if r['ok'] else 'FAIL'}] L{e['complexity_level']:02d} {e['complexity_tier']} {e['dir']:34s} route={e['route_id']} variants={r['variants']} max_chars={r['max_prompt_chars']}")
            for x in r["errors"]:
                print("   -", x)
            ok = ok and r["ok"]
        return 0 if ok else 1
    if errs:
        print("\n".join(errs), file=sys.stderr)
        return 1
    client = OpenRouterClient(model=args.model or DEFAULT_MODEL)
    out_dir = Path(args.results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"suite_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.jsonl"
    passed = failed = 0
    cost = 0.0
    with out_path.open("w", encoding="utf-8") as fh:
        for e in entries:
            tdir = TASKS_DIR / e["dir"]
            vids = [v["id"] for v in load_variants(tdir)] if args.all_variants else [None]
            for vid in vids:
                try:
                    r = run_live(tdir, client, variant_id=vid, model=args.model)
                except Exception as ex:  # noqa: BLE001
                    r = {"task_id": e["id"], "complexity_level": e["complexity_level"], "variant_id": vid, "passed": False, "reason_code": "call_error", "error": str(ex)[:300]}
                fh.write(json.dumps(r) + "\n")
                passed += bool(r.get("passed"))
                failed += not r.get("passed")
                cost += float((r.get("usage") or {}).get("cost_usd") or 0)
                print(f"{'PASS' if r.get('passed') else 'FAIL'} L{e['complexity_level']:02d} {e['id']}/{r.get('variant_id')} score={r.get('score')} reason={r.get('reason_code')} model={r.get('served_model')}", flush=True)
    print(json.dumps({"passed": passed, "failed": failed, "cost_usd": round(cost, 6), "results": str(out_path)}, indent=2))
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        raise SystemExit(1)
