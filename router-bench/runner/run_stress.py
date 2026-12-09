"""Stress runner: run each task a flat N times (default 30) concurrently with rate limiting.

Runs cycle through each task's eval variants (run i uses variant i % len(variants)), so
30 runs of a 5-variant task = 6 samples per variant.  There is no adaptive top-up: a single
failure disqualifies the served model for that task (after ruling out an eval bug).  Only transport failures
(network errors, timeouts, HTTP 429/5xx) are retried; model failures and HTTP 4xx are
recorded as data.  Every finished run is appended (and flushed) to a JSONL file, so an
interrupted run can be resumed with --resume <jsonl>.

    python3 -m runner.run_stress --runs 30 --concurrency 12 --rps 6 --budget-usd 40
    python3 -m runner.run_stress --runs 2 --tasks json_field_extract --tag smoke
    python3 -m runner.stress_summary results/stress_30x_<stamp>.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import threading
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from runner.openrouter_client import DEFAULT_MODEL, LLMHTTPError, OpenRouterClient, TransportError, load_env
from runner.run_task import RESULTS_DIR, TASKS_DIR, load_catalog, run_live
from runner.task_eval import load_variants


class RateLimiter:
    """Simple token bucket: at most `rps` request starts per second (process-wide)."""

    def __init__(self, rps: float) -> None:
        self.interval = 1.0 / rps if rps > 0 else 0.0
        self.lock = threading.Lock()
        self.next_t = time.monotonic()

    def wait(self) -> None:
        if not self.interval:
            return
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next_t)
            self.next_t = t + self.interval
        delay = t - time.monotonic()
        if delay > 0:
            time.sleep(delay)


def fetch_price_table(timeout: float = 20.0) -> dict[str, dict[str, float]]:
    """Public OpenRouter model list -> USD per MTok, used when a response has no usage.cost."""
    try:
        req = urllib.request.Request("https://openrouter.ai/api/v1/models", headers={"User-Agent": "http-client/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        out = {}
        for m in data.get("data", []):
            p = m.get("pricing") or {}
            try:
                out[m["id"]] = {"prompt": float(p.get("prompt", 0)) * 1e6, "completion": float(p.get("completion", 0)) * 1e6}
            except (TypeError, ValueError):
                continue
        return out
    except Exception:  # noqa: BLE001
        return {}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_jobs(entries: list[dict[str, Any]], n: int, done: set[tuple[str, int]]) -> list[dict[str, Any]]:
    jobs = []
    for e in entries:
        variants = [v for v in load_variants(TASKS_DIR / e["dir"]) if not v.get("eval_only")]
        for i in range(n):
            if (e["id"], i) in done:
                continue
            v = variants[i % len(variants)]
            jobs.append({"entry": e, "run_index": i, "variant_id": v["id"]})
    return jobs


def run_one(job: dict[str, Any], client: OpenRouterClient, limiter: RateLimiter, max_retries: int, model: str | None,
            prices: dict[str, dict[str, float]]) -> dict[str, Any]:
    e = job["entry"]
    base = {"ts": None, "task_id": e["id"], "complexity_level": e["complexity_level"], "complexity_tier": e["complexity_tier"],
            "route_id": e["route_id"], "run_index": job["run_index"], "variant_id": job["variant_id"]}
    retries = 0
    transport_errors: list[str] = []
    while True:
        limiter.wait()
        try:
            r = run_live(TASKS_DIR / e["dir"], client, variant_id=job["variant_id"], model=model, price_table=prices)
            u = r.get("usage") or {}
            rec = {**base, "ts": utc_now(), "status": "ok", "passed": r["passed"], "score": r["score"], "reason_code": r["reason_code"],
                   "reason": (r.get("reason") or "")[:300], "answer_key": r["answer_key"], "final_answer": r.get("final_answer"),
                   "variant_kind": r.get("variant_kind"), "served_model": r.get("served_model"), "activated": r.get("activated"),
                   "requested_model": r.get("requested_model"), "finish_reason": r.get("finish_reason"), "latency_s": r["latency_s"],
                   "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"), "cost_usd": u.get("cost_usd"),
                   "cost_source": u.get("cost_source"), "transport_retries": retries, "failed_checks": [c["id"] for c in r.get("checks", []) if not c["pass"]],
                   "output_head": (r.get("output_text") or "")[:600]}
            return rec
        except TransportError as ex:
            transport_errors.append(str(ex)[:200])
            if retries >= max_retries:
                return {**base, "ts": utc_now(), "status": "transport_error", "passed": False, "score": 0.0, "reason_code": "transport_error",
                        "reason": transport_errors[-1], "transport_retries": retries, "transport_errors": transport_errors}
            retries += 1
            time.sleep(min(30.0, (2 ** retries) + random.random()))
        except LLMHTTPError as ex:
            return {**base, "ts": utc_now(), "status": "http_error", "passed": False, "score": 0.0, "reason_code": f"http_{ex.code}",
                    "reason": str(ex)[:300], "transport_retries": retries}
        except Exception as ex:  # noqa: BLE001  (bug in runner/eval) - record, do not retry
            return {**base, "ts": utc_now(), "status": "runner_error", "passed": False, "score": 0.0, "reason_code": "runner_error",
                    "reason": f"{type(ex).__name__}: {str(ex)[:250]}", "transport_retries": retries}


DEFAULT_N = 30  # flat runs per task: 6 per variant for 5-variant tasks (600 calls for the 20-task suite)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", "--n", dest="n", type=int, default=DEFAULT_N, help=f"flat runs per task, no top-up (default {DEFAULT_N})")
    ap.add_argument("--tasks", default=None, help="comma-separated task ids (default all 20)")
    ap.add_argument("--concurrency", type=int, default=12)
    ap.add_argument("--rps", type=float, default=6.0, help="max request starts per second")
    ap.add_argument("--max-transport-retries", type=int, default=4)
    ap.add_argument("--model", default=None, help="direct-OpenRouter model override (ignored when activated)")
    ap.add_argument("--tag", default=None, help="file tag (default: <n>x)")
    ap.add_argument("--results-dir", default=str(RESULTS_DIR))
    ap.add_argument("--resume", default=None, help="append to an existing JSONL and skip finished runs")
    ap.add_argument("--budget-usd", type=float, default=None, help="stop scheduling new runs once spend exceeds this")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    load_env()
    catalog = load_catalog()
    entries = catalog["tasks"]
    if args.tasks:
        wanted = {t.strip() for t in args.tasks.split(",") if t.strip()}
        entries = [e for e in entries if wanted & {e["id"], e["dir"], e["route_slug"]}]
    out_dir = Path(args.results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    done: set[tuple[str, int]] = set()
    if args.resume:
        out_path = Path(args.resume)
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("status") != "transport_error":
                    done.add((r["task_id"], r["run_index"]))
    else:
        tag = args.tag or f"{args.n}x"
        out_path = out_dir / f"stress_{tag}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.jsonl"
    client = OpenRouterClient(model=args.model or DEFAULT_MODEL)
    prices = fetch_price_table()
    jobs = build_jobs(entries, args.n, done)
    random.Random(7).shuffle(jobs)  # interleave tasks so rate limits hit evenly
    print(f"endpoint={'benchrouter' if client.activated else 'openrouter'} jobs={len(jobs)} (skipped {len(done)}) concurrency={args.concurrency} rps={args.rps} -> {out_path}", flush=True)
    progress_path = out_path.with_suffix(".progress.json")
    lock = threading.Lock()
    stats = {"done": 0, "passed": 0, "transport_error": 0, "http_error": 0, "runner_error": 0, "cost_usd": 0.0, "started": utc_now()}
    stop = threading.Event()
    limiter = RateLimiter(args.rps)

    def guarded(job):
        if stop.is_set():
            return None
        return run_one(job, client, limiter, args.max_transport_retries, args.model, prices)

    with out_path.open("a", encoding="utf-8") as fh, ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futs = [pool.submit(guarded, j) for j in jobs]
        for fut in as_completed(futs):
            rec = fut.result()
            if rec is None:
                continue
            with lock:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
                stats["done"] += 1
                stats["passed"] += bool(rec.get("passed"))
                if rec["status"] != "ok":
                    stats[rec["status"]] = stats.get(rec["status"], 0) + 1
                stats["cost_usd"] += float(rec.get("cost_usd") or 0)
                if args.budget_usd is not None and stats["cost_usd"] > args.budget_usd and not stop.is_set():
                    stop.set()
                    print(f"BUDGET STOP at ${stats['cost_usd']:.4f}", flush=True)
                if stats["done"] % 25 == 0 or stats["done"] == len(jobs):
                    stats["updated"] = utc_now()
                    progress_path.write_text(json.dumps({**stats, "total_jobs": len(jobs), "jsonl": str(out_path)}, indent=2), encoding="utf-8")
                    print(f"[{stats['done']}/{len(jobs)}] pass={stats['passed']} transport_err={stats['transport_error']} http_err={stats['http_error']} runner_err={stats['runner_error']} cost=${stats['cost_usd']:.4f}", flush=True)
    stats["finished"] = utc_now()
    progress_path.write_text(json.dumps({**stats, "total_jobs": len(jobs), "jsonl": str(out_path)}, indent=2), encoding="utf-8")
    print(json.dumps({**stats, "jsonl": str(out_path)}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        raise SystemExit(1)
