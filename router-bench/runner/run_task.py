"""Run one task-complexity task (one variant) against BenchRouter/OpenRouter, or dry-run validate it."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from runner.openrouter_client import DEFAULT_MODEL, OpenRouterClient, load_env
from runner.task_eval import build_variant_messages, load_variants, variant_by_id

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"
RESULTS_DIR = ROOT / "results"
REQUIRED_TASK_FIELDS = ["id", "complexity_level", "complexity_tier", "title", "route_id", "system_prompt", "user_prompt", "max_tokens"]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_catalog() -> dict[str, Any]:
    return load_json(TASKS_DIR / "catalog.json")


def resolve_task_dir(task_id: str) -> Path:
    for entry in load_catalog()["tasks"]:
        if task_id in (entry["id"], entry["dir"], entry.get("route_slug"), entry.get("route_id")):
            path = TASKS_DIR / entry["dir"]
            if not path.is_dir():
                raise FileNotFoundError(f"Task dir missing: {path}")
            return path
    raise KeyError(f"Unknown task id: {task_id}")


def load_task(task_dir: Path) -> dict[str, Any]:
    task = load_json(task_dir / "task.json")
    task["_dir"] = str(task_dir)
    return task


def load_eval_module(task_dir: Path):
    eval_path = task_dir / "eval.py"
    spec = importlib.util.spec_from_file_location(f"eval_{task_dir.name}", eval_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load eval: {eval_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def validate_task(task_dir: Path) -> dict[str, Any]:
    """Structural validation used by dry-run (no network)."""
    errors: list[str] = []
    if not (task_dir / "task.json").is_file():
        return {"ok": False, "errors": ["missing task.json"]}
    try:
        task = load_task(task_dir)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "errors": [f"bad task.json: {e}"]}
    for key in REQUIRED_TASK_FIELDS:
        if key not in task:
            errors.append(f"missing field: {key}")
    if "elo" in task:
        errors.append("legacy field 'elo' present (use complexity_level)")
    for name in task.get("fixture_files") or []:
        if not (task_dir / "fixtures" / name).is_file():
            errors.append(f"missing fixture: {name}")
    for f in ("eval.py", "docs.md", "variants.json"):
        if not (task_dir / f).is_file():
            errors.append(f"missing {f}")
    max_chars = 0
    n_variants = 0
    try:
        variants = load_variants(task_dir)
        n_variants = len(variants)
        if n_variants < 4:
            errors.append(f"need >=4 eval variants, found {n_variants}")
        mod = load_eval_module(task_dir)
        for v in variants:
            msgs = build_variant_messages(task, task_dir, v)
            max_chars = max(max_chars, sum(len(m["content"]) for m in msgs))
            r = mod.evaluate(v["reference_output"], task_dir / "fixtures", task, variant=v)
            if not r.get("passed"):
                errors.append(f"reference output fails for {v['id']}: {r.get('reason_code')}")
            r = mod.evaluate("", task_dir / "fixtures", task, variant=v)
            if r.get("passed"):
                errors.append(f"empty output passes for {v['id']}")
        if max_chars > 40_000:
            errors.append(f"prompt too long for cost ceiling: {max_chars} chars")
    except Exception as e:  # noqa: BLE001
        errors.append(f"variant/eval smoke failed: {e}")
    return {"ok": not errors, "errors": errors, "task_id": task.get("id"), "complexity_level": task.get("complexity_level"),
            "route_id": task.get("route_id"), "variants": n_variants, "max_prompt_chars": max_chars, "max_tokens": task.get("max_tokens")}


def run_live(task_dir: Path, client: OpenRouterClient, *, variant_id: str | None = None, model: str | None = None,
             price_table: dict[str, dict[str, float]] | None = None) -> dict[str, Any]:
    """One call + evaluation. Raises TransportError on network/5xx/429 (caller may retry)."""
    task = load_task(task_dir)
    variant = variant_by_id(task_dir, variant_id)
    messages = build_variant_messages(task, task_dir, variant)
    t0 = time.time()
    response = client.chat_completions(
        messages,
        model=model or task.get("model") or client.model,
        route=task["route_id"],
        max_tokens=int(task.get("max_tokens", 512)),
        temperature=float(task.get("temperature", 0.0)),
        tools=task.get("tools"),
    )
    latency_s = time.time() - t0
    text = OpenRouterClient.extract_text(response)
    served_model = response.get("model") if isinstance(response, dict) else None
    price = (price_table or {}).get(served_model or "")
    usage = OpenRouterClient.extract_usage(response, price)
    finish = None
    try:
        finish = (response.get("choices") or [{}])[0].get("finish_reason")
    except Exception:  # noqa: BLE001
        pass
    eval_result = load_eval_module(task_dir).evaluate(text, task_dir / "fixtures", task, variant=variant)
    return {
        "task_id": task["id"],
        "complexity_level": task["complexity_level"],
        "complexity_tier": task["complexity_tier"],
        "route_id": task["route_id"],
        "variant_id": variant["id"],
        "variant_kind": variant.get("kind"),
        "activated": client.activated,
        "requested_model": None if client.activated else (model or task.get("model") or client.model),
        "served_model": served_model,
        "passed": bool(eval_result.get("passed")),
        "score": eval_result.get("score"),
        "reason_code": eval_result.get("reason_code"),
        "reason": eval_result.get("reason"),
        "answer_key": eval_result.get("answer_key"),
        "final_answer": eval_result.get("final_answer"),
        "checks": [{k: c[k] for k in ("id", "pass")} for c in eval_result.get("checks", [])],
        "finish_reason": finish,
        "output_text": text,
        "usage": usage,
        "latency_s": round(latency_s, 3),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one task-complexity task")
    parser.add_argument("task_id", help="Task id, dir name, or route slug (e.g. json_field_extract)")
    parser.add_argument("--variant", default=None, help="Variant id (default: first / baseline)")
    parser.add_argument("--dry-run", action="store_true", help="Validate only; no API call")
    parser.add_argument("--model", default=None, help="Override model id (direct OpenRouter only)")
    parser.add_argument("--out", default=None, help="Optional JSON result path")
    args = parser.parse_args(argv)
    load_env()
    task_dir = resolve_task_dir(args.task_id)
    if args.dry_run:
        result = validate_task(task_dir)
        print(json.dumps(result, indent=2))
        return 0 if result["ok"] else 1
    client = OpenRouterClient(model=args.model or DEFAULT_MODEL)
    result = run_live(task_dir, client, variant_id=args.variant, model=args.model)
    text = json.dumps(result, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    return 0 if result.get("passed") else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        raise SystemExit(1)
