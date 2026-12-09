"""Eval for clarification_or_safe_default (complexity level 8, tier T2).

Scoring is declarative: each variant in variants.json carries a ``spec`` interpreted by
runner/scoring.py (mirrored in JS for the BenchRouter route scorer). Code tasks also run
hidden tests via runner/task_eval.py. Returns passed, score (partial credit 0..1),
reason_code, per-check results, answer_key and final_answer.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from runner.task_eval import evaluate_task_output  # noqa: E402


def evaluate(output: str, fixtures_dir: Path, task: dict[str, Any], variant: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
    return evaluate_task_output(output, fixtures_dir, task, variant=variant)
