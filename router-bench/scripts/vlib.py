"""Helpers for authoring eval variants (used by build_variants.py)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def fx(task_dir: str, name: str) -> str:
    return (ROOT / "tasks" / task_dir / "fixtures" / name).read_text(encoding="utf-8")


def dumps(v: Any) -> str:
    return json.dumps(v, indent=2) + "\n"


def compact(v: Any) -> str:
    return json.dumps(v, separators=(",", ":"))


def token_spec(value: str, forbid: list[str] | None = None, forbid_id: str = "forbidden_string") -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    if forbid:
        checks.append({"id": forbid_id, "op": "forbid", "values": forbid, "weight": 1})
    checks.append({"id": "wrong_answer", "op": "token", "value": value, "weight": 3})
    return {"format": "token", "checks": checks}


def int_spec(value: int) -> dict[str, Any]:
    return {"format": "integer", "checks": [{"id": "wrong_answer", "op": "integer", "value": value, "weight": 1}]}


def variant(vid: str, kind: str, description: str, spec: dict[str, Any], reference: str, bad: list[tuple[str, str, str | None]],
            *, system_prompt: str | None = None, user_prompt: str | None = None, fixtures: dict[str, str] | None = None,
            py_exec: dict[str, Any] | None = None, critical: bool | None = None, samples: int | None = None) -> dict[str, Any]:
    v: dict[str, Any] = {"id": vid, "kind": kind, "description": description}
    if critical is not None:
        v["critical"] = critical
    if samples is not None:
        v["samples"] = samples
    if system_prompt:
        v["system_prompt"] = system_prompt
    if user_prompt:
        v["user_prompt"] = user_prompt
    if fixtures is not None:
        v["fixtures"] = fixtures
    v["spec"] = spec
    if py_exec:
        v["py_exec"] = py_exec
    v["reference_output"] = reference
    v["bad_outputs"] = [{"id": b[0], "output": b[1], **({"expect_reason": b[2]} if b[2] else {})} for b in bad]
    return v


def filler(n: int, fmt: str) -> list[str]:
    return [fmt.format(i=i, i3=f"{i:03d}", w=i % 7) for i in range(1, n + 1)]
