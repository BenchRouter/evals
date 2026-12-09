"""Variant loading, prompt construction and evaluation for task-complexity tasks.

Every task directory holds ``variants.json`` (authored by ``scripts/build_variants.py``):
a list of eval variants (baseline, paraphrased prompt, new fixture, distractor ...).
Each variant has its own prompts/fixtures, a declarative scoring ``spec`` (see
``runner/scoring.py``), a known-good ``reference_output`` and deliberately broken
``bad_outputs`` used for calibration.

Code tasks additionally carry ``py_exec``: the model's code is written into a temp
dir next to the fixture files and hidden tests are executed with the local Python
interpreter (subprocess, 10 s timeout, no network needed).
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from runner.scoring import parse_output, score_output, strip_fence

ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "tasks"


def load_variants(task_dir: Path) -> list[dict[str, Any]]:
    path = Path(task_dir) / "variants.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["variants"] if isinstance(data, dict) else data


def variant_by_id(task_dir: Path, variant_id: str | None) -> dict[str, Any]:
    variants = load_variants(task_dir)
    if not variant_id:
        return variants[0]
    for v in variants:
        if v["id"] == variant_id:
            return v
    raise KeyError(f"unknown variant {variant_id} for {task_dir.name}")


def variant_fixtures(task: dict[str, Any], task_dir: Path, variant: dict[str, Any]) -> dict[str, str]:
    if variant.get("fixtures") is not None:
        return dict(variant["fixtures"])
    out: dict[str, str] = {}
    for name in task.get("fixture_files") or []:
        out[name] = (Path(task_dir) / "fixtures" / name).read_text(encoding="utf-8")
    return out


def build_variant_messages(task: dict[str, Any], task_dir: Path, variant: dict[str, Any]) -> list[dict[str, str]]:
    fixtures = variant_fixtures(task, task_dir, variant)
    user = variant.get("user_prompt") or task["user_prompt"]
    parts = [f"### Fixture: {name}\n{text}" for name, text in fixtures.items()]
    if parts:
        user = user + "\n\n" + "\n\n".join(parts)
    messages: list[dict[str, str]] = []
    system = variant.get("system_prompt") or task.get("system_prompt")
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": user})
    return messages


def _run_python_tests(files: dict[str, str], test_source: str) -> tuple[bool, str]:
    runner = (
        "import traceback, _hidden_tests as t\n"
        "names = sorted(n for n in dir(t) if n.startswith('test_') and callable(getattr(t, n)))\n"
        "failed = []\n"
        "for n in names:\n"
        "    try:\n"
        "        getattr(t, n)()\n"
        "    except Exception as e:\n"
        "        failed.append(n + ': ' + type(e).__name__ + ' ' + str(e)[:120])\n"
        "print('RAN', len(names))\n"
        "for f in failed: print('FAIL', f)\n"
        "raise SystemExit(1 if failed or not names else 0)\n"
    )
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        for name, text in files.items():
            dest = tdir / Path(name).name
            dest.write_text(text, encoding="utf-8")
        (tdir / "_hidden_tests.py").write_text(test_source, encoding="utf-8")
        (tdir / "_run.py").write_text(runner, encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, "-E", "-s", "_run.py"],
                cwd=str(tdir),
                capture_output=True,
                text=True,
                timeout=10,
            )
        except subprocess.TimeoutExpired:
            return False, "tests timed out (10s)"
        out = (proc.stdout + proc.stderr).strip()
        return proc.returncode == 0, out[-600:] or f"exit {proc.returncode}"


def exec_checks(output: str, variant: dict[str, Any], fixtures: dict[str, str]) -> list[dict[str, Any]]:
    """Python-only executable checks (hidden tests). Returned as precomputed checks."""
    spec = variant["spec"]
    pe = variant.get("py_exec")
    if not pe:
        return []
    ok, value, _code, _detail = parse_output(output, spec.get("format", "json"))
    if not ok:
        return [{"id": "hidden_tests_failed", "op": "py_tests", "result": False, "detail": "not executed (unparseable output)", "weight": pe.get("weight", 3)}]
    files: dict[str, str] = {}
    prefix = pe.get("fixture_prefix", "")
    for name, text in fixtures.items():
        if name.startswith(prefix):
            files[name[len(prefix):]] = text
    if spec["format"] == "python":
        files[pe["target_file"]] = value
    else:
        fm = value.get("files") if isinstance(value, dict) and isinstance(value.get("files"), dict) else value
        if not isinstance(fm, dict):
            return [{"id": "hidden_tests_failed", "op": "py_tests", "result": False, "detail": "no file map", "weight": pe.get("weight", 3)}]
        for fname, text in fm.items():
            if isinstance(text, str) and fname not in pe.get("protected", []):
                files[Path(fname).name] = strip_fence(text)
    passed, detail = _run_python_tests(files, pe["test_source"])
    return [{"id": "hidden_tests_failed", "op": "py_tests", "result": passed, "detail": detail, "weight": pe.get("weight", 3)}]


def evaluate_variant(output: str, task: dict[str, Any], task_dir: Path, variant: dict[str, Any]) -> dict[str, Any]:
    fixtures = variant_fixtures(task, task_dir, variant)
    extra = exec_checks(output, variant, fixtures)
    result = score_output(output, variant["spec"], extra_checks=extra)
    result["variant_id"] = variant["id"]
    # legacy keys used by older runner output
    result["reason"] = result.get("reason")
    return result


def evaluate_task_output(output: str, fixtures_dir: Path, task: dict[str, Any], variant: dict[str, Any] | None = None, **_: Any) -> dict[str, Any]:
    task_dir = Path(fixtures_dir).parent
    v = variant or load_variants(task_dir)[0]
    return evaluate_variant(output, task, task_dir, v)
