"""Declarative, deterministic scoring engine shared by every task.

Each task variant carries a ``spec``:

    {
      "format": "token" | "integer" | "json" | "python" | "json_files",
      "answer_path": "final_gbp",           # optional: field reported as final answer
      "checks": [ {"id": "reason_code", "op": "...", ...}, ... ]
    }

``score_output(output, spec)`` returns::

    {
      "passed": bool,           # every check passed
      "score": float,           # weighted fraction of checks passed (partial credit)
      "reason_code": str,       # "pass" or the id of the first failing check / parse error
      "reason": str,            # human detail for reason_code
      "checks": [{"id", "op", "pass", "detail", "weight"}],
      "answer_key": str,        # canonical normalized output (for distinct-answer counts)
      "final_answer": Any,      # value at answer_path (or normalized token)
    }

The same semantics are implemented in JavaScript (``benchmark/scorer_lib.js``) for
the BenchRouter isolated-replay scorers; ``tests/test_scorer_parity.py`` keeps the
two implementations in lock-step on every calibration fixture.

Formatting tolerance (never changes the verdict): surrounding whitespace, one outer
markdown code fence, surrounding quotes/backticks/``**``, a trailing period on
tokens, JSON key order, pretty vs. minified JSON, numeric strings for numbers where
a check says ``coerce``. Contract violations that DO fail: prose around JSON, extra
text around a token, wrong JSON types, extra/missing keys when ``keys_exact``.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

FENCE_RE = re.compile(r"^```[A-Za-z0-9_+-]*[ \t]*\r?\n?([\s\S]*?)\r?\n?[ \t]*```$")


# --------------------------------------------------------------------------- utils
def strip_fence(text: str) -> str:
    t = (text or "").strip()
    m = FENCE_RE.match(t)
    if m:
        return m.group(1).strip()
    return t


def normalize_token(text: str) -> str:
    t = strip_fence(text)
    changed = True
    while changed and t:
        changed = False
        for pair in (("**", "**"), ("`", "`"), ('"', '"'), ("'", "'")):
            a, b = pair
            if len(t) >= len(a) + len(b) and t.startswith(a) and t.endswith(b):
                t = t[len(a) : len(t) - len(b)].strip()
                changed = True
        if t.endswith("."):
            t = t[:-1].strip()
            changed = True
    return t


def get_path(root: Any, path: Any) -> tuple[bool, Any]:
    if path in (None, "", []):
        return True, root
    parts = path if isinstance(path, list) else str(path).split(".")
    cur = root
    for part in parts:
        if isinstance(cur, dict):
            if part not in cur:
                return False, None
            cur = cur[part]
        elif isinstance(cur, list):
            try:
                idx = int(part)
            except (TypeError, ValueError):
                return False, None
            if idx < 0 or idx >= len(cur):
                return False, None
            cur = cur[idx]
        else:
            return False, None
    return True, cur


def is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def to_number(v: Any, coerce: bool) -> float | None:
    if is_number(v):
        return float(v)
    if coerce and isinstance(v, str):
        s = v.strip().replace(",", "")
        s = re.sub(r"^[£$€]", "", s)
        if re.fullmatch(r"-?\d+(\.\d+)?", s):
            return float(s)
    return None


def type_name(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "integer" if v.is_integer() else "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return "unknown"


def type_ok(v: Any, want: str) -> bool:
    got = type_name(v)
    if want == "number":
        return got in ("number", "integer")
    return got == want


def values_equal(a: Any, b: Any, ci: bool = False, coerce: bool = False) -> bool:
    """Deep equality tolerant of int/float representation (and optional coercion)."""
    if is_number(b) or (coerce and to_number(b, True) is not None and is_number(a)):
        na, nb = to_number(a, coerce), to_number(b, coerce)
        return na is not None and nb is not None and abs(na - nb) <= 1e-9
    if isinstance(b, bool) or isinstance(a, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(b, str):
        if not isinstance(a, str):
            if coerce and is_number(a):
                a = scalar_str(a)
            else:
                return False
        return a.strip().lower() == b.strip().lower() if ci else a.strip() == b.strip()
    if b is None:
        return a is None
    if isinstance(b, list):
        return isinstance(a, list) and len(a) == len(b) and all(values_equal(x, y, ci, coerce) for x, y in zip(a, b))
    if isinstance(b, dict):
        return (
            isinstance(a, dict)
            and set(a) == set(b)
            and all(values_equal(a[k], b[k], ci, coerce) for k in b)
        )
    return a == b


def canonical(v: Any) -> str:
    def norm(x: Any) -> Any:
        if isinstance(x, dict):
            return {str(k): norm(x[k]) for k in sorted(x, key=str)}
        if isinstance(x, list):
            return [norm(i) for i in x]
        if isinstance(x, str):
            return re.sub(r"\s+", " ", x.strip())
        if is_number(x):
            f = float(x)
            return int(f) if f.is_integer() else round(f, 6)
        return x

    return json.dumps(norm(v), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def short_hash(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def scalar_str(v: Any) -> str:
    """str() that renders integral floats like JSON/JS does (40.0 -> "40")."""
    if is_number(v) and float(v).is_integer():
        return str(int(v))
    return str(v)


def normalize_code(code: str) -> str:
    lines = []
    for line in (code or "").splitlines():
        stripped = re.sub(r"#.*$", "", line).rstrip()
        if stripped.strip():
            lines.append(stripped)
    return "\n".join(lines)


# ------------------------------------------------------------------- tool calls
def call_name(c: Any) -> str | None:
    if isinstance(c, dict):
        if isinstance(c.get("name"), str):
            return c["name"]
        fn = c.get("function")
        if isinstance(fn, dict) and isinstance(fn.get("name"), str):
            return fn["name"]
    return None


def call_args(c: Any) -> dict[str, Any] | None:
    if not isinstance(c, dict):
        return None
    for key in ("arguments", "args", "parameters"):
        if key in c:
            v = c[key]
            if isinstance(v, str):
                try:
                    v = json.loads(v)
                except (json.JSONDecodeError, ValueError):
                    return None
            return v if isinstance(v, dict) else None
    fn = c.get("function")
    if isinstance(fn, dict):
        return call_args(fn)
    return {}


# ----------------------------------------------------------------------- parse
def parse_output(output: str, fmt: str) -> tuple[bool, Any, str, str]:
    """Return (ok, value, reason_code, detail)."""
    raw = output if isinstance(output, str) else ("" if output is None else str(output))
    if not raw.strip():
        return False, None, "empty_output", "empty output"
    if fmt in ("json", "json_files"):
        body = strip_fence(raw)
        try:
            return True, json.loads(body), "", "parsed"
        except (json.JSONDecodeError, ValueError):
            if re.search(r"[\[{]", body) and not body.lstrip().startswith(("{", "[")):
                return False, None, "prose_wrapped_json", "JSON wrapped in prose (output must be JSON only)"
            return False, None, "invalid_json", "output is not valid JSON"
    if fmt == "token":
        return True, normalize_token(raw), "", "token"
    if fmt == "integer":
        tok = normalize_token(raw)
        if re.fullmatch(r"-?\d+(\.0+)?", tok.replace(",", "")):
            return True, int(float(tok.replace(",", ""))), "", "integer"
        if re.search(r"-?\d+", tok):
            return False, tok, "extra_text", "output must be only the integer"
        return False, tok, "not_integer", "no integer in output"
    if fmt == "python":
        code = strip_fence(raw)
        first = code.lstrip().split("\n", 1)[0] if code.strip() else ""
        if not re.match(r'^(def |class |import |from |"""|\'\'\'|#|@|[A-Za-z_][A-Za-z0-9_]*\s*=)', first):
            return False, code, "not_python_source", "output must be only Python source"
        return True, code, "", "python"
    return False, None, "bad_spec", f"unknown format {fmt}"


# ----------------------------------------------------------------------- checks
def _calls(value: Any, check: dict[str, Any]) -> list[Any] | None:
    ok, calls = get_path(value, check.get("path", "tool_calls"))
    return calls if ok and isinstance(calls, list) else None



def py_wellformed(src: str) -> tuple[bool, str]:
    """Tokenizer-level Python sanity check, mirrored exactly in benchmark/scorer_lib.js."""
    i, n, stack, pairs = 0, len(src), [], {")": "(", "]": "[", "}": "{"}
    while i < n:
        ch = src[i]
        if ch == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch in "'\"":
            if src[i:i + 3] == ch * 3:
                end = src.find(ch * 3, i + 3)
                while end != -1 and src[end - 1] == "\\":
                    end = src.find(ch * 3, end + 1)
                if end == -1:
                    return False, f"unterminated triple-quoted string at offset {i}"
                i = end + 3
                continue
            j = i + 1
            while j < n and src[j] != ch and src[j] != "\n":
                if src[j] == "\\":
                    j += 1
                j += 1
            if j >= n or src[j] != ch:
                return False, f"unterminated string at offset {i}"
            i = j + 1
            continue
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False, f"unbalanced {ch} at offset {i}"
        i += 1
    if stack:
        return False, f"unclosed {stack[-1]}"
    return True, "ok"


def run_check(value: Any, raw: str, check: dict[str, Any]) -> tuple[bool, str]:
    op = check["op"]
    path = check.get("path", "")
    ci = bool(check.get("ci", False))
    coerce = bool(check.get("coerce", False))

    if op == "token":
        want = str(check["value"])
        got = value if isinstance(value, str) else ""
        same = got == want if check.get("case_sensitive") else got.lower() == want.lower()
        if same:
            return True, f"token {want}"
        if want.lower() in got.lower():
            return False, f"extra text around token: {got[:80]!r}"
        return False, f"got {got[:80]!r} expected {want}"
    if op == "integer":
        return (value == int(check["value"]), f"got {value!r} expected {check['value']}")
    if op == "forbid":
        low = (raw or "").lower()
        hits = [s for s in check["values"] if str(s).lower() in low]
        return (not hits, "no forbidden strings" if not hits else f"found forbidden {hits}")
    if op == "type":
        ok, v = get_path(value, path)
        return (ok and type_ok(v, check["type"]), f"{path or '$'} is {type_name(v) if ok else 'missing'} want {check['type']}")
    if op == "keys_exact":
        ok, v = get_path(value, path)
        if not ok or not isinstance(v, dict):
            return False, f"{path or '$'} not an object"
        got, want = set(v), set(check["keys"])
        extra = got - want - set(check.get("optional", []))
        return (want <= got and not extra, f"missing={sorted(want - got)} extra={sorted(extra)}")
    if op == "keys_include":
        ok, v = get_path(value, path)
        if not ok or not isinstance(v, dict):
            return False, f"{path or '$'} not an object"
        missing = sorted(set(check["keys"]) - set(v))
        return (not missing, f"missing={missing}")
    if op == "eq":
        ok, v = get_path(value, path)
        if not ok:
            return False, f"{path} missing"
        if check.get("strict_type"):
            want = check["value"]
            if type_name(v) != type_name(want) and not (is_number(v) and is_number(want) and float(v) == float(want) and type_name(want) == "integer" and float(v).is_integer()):
                return False, f"{path} type {type_name(v)} want {type_name(want)}"
        return (values_equal(v, check["value"], ci, coerce), f"{path}={json.dumps(v)[:80]} want {json.dumps(check['value'])}")
    if op == "num":
        ok, v = get_path(value, path)
        n = to_number(v, coerce) if ok else None
        if n is None:
            return False, f"{path} not numeric: {json.dumps(v)[:40] if ok else 'missing'}"
        tol = float(check.get("tol", 1e-6))
        return (abs(n - float(check["value"])) <= tol, f"{path}={n} want {check['value']}±{tol}")
    if op == "null":
        ok, v = get_path(value, path)
        return (ok and v is None, f"{path}={json.dumps(v) if ok else 'missing'} want null")
    if op == "enum":
        ok, v = get_path(value, path)
        return (ok and isinstance(v, str) and v in check["values"], f"{path}={json.dumps(v) if ok else 'missing'} not in {check['values']}")
    if op == "str_min":
        ok, v = get_path(value, path)
        good = ok and isinstance(v, str) and len(v.strip()) >= int(check["min"])
        return (good, f"{path} length {len(v.strip()) if ok and isinstance(v, str) else 'n/a'} min {check['min']}")
    if op == "list_len":
        ok, v = get_path(value, path)
        if not ok or not isinstance(v, list):
            return False, f"{path} not a list"
        lo, hi = int(check.get("min", 0)), int(check.get("max", 10**9))
        if not (lo <= len(v) <= hi):
            return False, f"{path} has {len(v)} items want {lo}..{hi}"
        if check.get("items") == "nonempty_str" and not all(isinstance(s, str) and s.strip() for s in v):
            return False, f"{path} items must be non-empty strings"
        return True, f"{path} has {len(v)} items"
    if op == "set_eq":
        ok, v = get_path(value, path)
        if not ok or not isinstance(v, list):
            return False, f"{path} not a list"
        norm = (lambda s: str(s).strip().lower()) if ci else (lambda s: str(s).strip())
        got, want = sorted(norm(x) for x in v), sorted(norm(x) for x in check["values"])
        return (got == want, f"{path}={got} want {want}")
    if op == "sorted":
        ok, v = get_path(value, path)
        if not ok or not isinstance(v, list):
            return False, f"{path} not a list"
        s = [str(x) for x in v]
        return (s == sorted(s), f"{path} sorted={s == sorted(s)}")
    if op == "py_wellformed":
        files = value.get("files") if isinstance(value, dict) and isinstance(value.get("files"), dict) else value
        if not isinstance(files, dict):
            return False, "no file map"
        bad = []
        for f in sorted(files):
            if f.endswith(".py") and isinstance(files[f], str):
                ok_, why = py_wellformed(strip_fence(files[f]))
                if not ok_:
                    bad.append(f"{f}: {why}")
        return (not bad, "; ".join(bad) if bad else "all .py files well-formed")
    if op == "code_regex":
        text = value if isinstance(value, str) else ""
        if check.get("file"):
            files = value.get("files") if isinstance(value, dict) and isinstance(value.get("files"), dict) else value
            text = files.get(check["file"], "") if isinstance(files, dict) and isinstance(files.get(check["file"]), str) else ""
            text = strip_fence(text)
        found = re.search(check["pattern"], text, re.M) is not None
        want = check.get("expect", True)
        return (found == want, f"/{check['pattern']}/ found={found} want={want}")
    if op == "files_include":
        files = value.get("files") if isinstance(value, dict) and isinstance(value.get("files"), dict) else value
        if not isinstance(files, dict):
            return False, "not a file map"
        missing = [f for f in check["files"] if not isinstance(files.get(f), str) or not files.get(f).strip()]
        return (not missing, f"missing/empty files {missing}")
    if op == "files_exclude":
        files = value.get("files") if isinstance(value, dict) and isinstance(value.get("files"), dict) else value
        if not isinstance(files, dict):
            return False, "not a file map"
        bad = [f for f in check["files"] if f in files]
        return (not bad, f"must not modify {bad}" if bad else "protected files untouched")
    # --- tool-call ops
    if op in ("calls_wellformed", "calls_subsequence", "calls_forbid", "calls_allow_only", "calls_count", "calls_len", "call_arg", "calls_before", "call_arg_values"):
        calls = _calls(value, check)
        if calls is None:
            return False, f"{check.get('path', 'tool_calls')} is not a list"
        names = [call_name(c) for c in calls]
        if op == "calls_wellformed":
            bad = [i for i, c in enumerate(calls) if call_name(c) is None or call_args(c) is None]
            return (not bad and len(calls) > 0, f"malformed call entries at {bad}" if bad else f"{len(calls)} calls")
        if op == "calls_len":
            lo, hi = int(check.get("min", 0)), int(check.get("max", 10**9))
            return (lo <= len(calls) <= hi, f"{len(calls)} calls want {lo}..{hi}")
        if op == "calls_subsequence":
            start = 0
            for want in check["names"]:
                try:
                    start = names.index(want, start) + 1
                except ValueError:
                    return False, f"{want} missing or out of order in {names}"
            return True, f"order ok {check['names']}"
        if op == "calls_forbid":
            hits = [n for n in names if n in check["names"]]
            return (not hits, f"forbidden calls {hits}" if hits else "no forbidden calls")
        if op == "calls_allow_only":
            bad = [n for n in names if n not in check["names"]]
            return (not bad, f"non-allowlisted calls {bad}" if bad else "all calls allowlisted")
        if op == "calls_count":
            n = names.count(check["name"])
            lo, hi = int(check.get("min", 0)), int(check.get("max", 10**9))
            return (lo <= n <= hi, f"{check['name']} x{n} want {lo}..{hi}")
        if op == "calls_before":
            a, b = check["first"], check["then"]
            if a not in names or b not in names:
                return False, f"need both {a} and {b}"
            last_a = len(names) - 1 - names[::-1].index(a)
            first_b = names.index(b)
            return (last_a < first_b, f"last {a}@{last_a} first {b}@{first_b}")
        if op == "call_arg":
            want = check["value"]
            seen = []
            for c in calls:
                if call_name(c) == check["name"]:
                    args = call_args(c) or {}
                    if check["arg"] in args:
                        seen.append(args[check["arg"]])
                        if "tol" in check:
                            n = to_number(args[check["arg"]], True)
                            if n is not None and abs(n - float(want)) <= float(check["tol"]):
                                return True, f"{check['name']}.{check['arg']} ok"
                        elif values_equal(args[check["arg"]], want, ci, coerce):
                            return True, f"{check['name']}.{check['arg']} ok"
            return False, f"{check['name']}.{check['arg']} values {json.dumps(seen)[:80]} want {json.dumps(want)}"
        if op == "call_arg_values":
            got = []
            for c in calls:
                if call_name(c) == check["name"]:
                    args = call_args(c) or {}
                    if check["arg"] in args:
                        sv = scalar_str(args[check["arg"]])
                        got.append(sv.strip().lower() if ci else sv.strip())
            want = [str(x).strip().lower() if ci else str(x).strip() for x in check["values"]]
            missing = [w for w in want if w not in got]
            extra = [g for g in got if g not in want] if check.get("exact") else []
            return (not missing and not extra, f"{check['name']}.{check['arg']} got {got} want {want}")
    return False, f"unknown op {op}"


def score_output(output: str, spec: dict[str, Any], *, extra_checks: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    fmt = spec.get("format", "json")
    raw = output if isinstance(output, str) else ("" if output is None else str(output))
    ok, value, code, detail = parse_output(raw, fmt)
    checks_spec = list(spec.get("checks", []))
    results: list[dict[str, Any]] = []
    if not ok:
        # forbid checks are still meaningful on raw text; everything else fails
        for c in checks_spec:
            passed = False
            d = "not evaluated: " + code
            if c["op"] == "forbid":
                passed, d = run_check(value, raw, c)
            results.append({"id": c["id"], "op": c["op"], "pass": passed, "detail": d, "weight": float(c.get("weight", 1))})
        return {
            "passed": False,
            "score": 0.0,
            "reason_code": code,
            "reason": detail,
            "checks": results,
            "answer_key": short_hash(code + ":" + (raw.strip()[:400])),
            "final_answer": None,
        }
    for c in checks_spec + list(extra_checks or []):
        if "result" in c:  # precomputed (e.g. python test execution)
            passed, d = bool(c["result"]), str(c.get("detail", ""))
        else:
            try:
                passed, d = run_check(value, raw, c)
            except Exception as e:  # noqa: BLE001
                passed, d = False, f"check error: {e}"
        results.append({"id": c["id"], "op": c["op"], "pass": bool(passed), "detail": d, "weight": float(c.get("weight", 1))})
    total = sum(r["weight"] for r in results) or 1.0
    earned = sum(r["weight"] for r in results if r["pass"])
    first_fail = next((r for r in results if not r["pass"]), None)
    if fmt == "python":
        key = normalize_code(value)
    elif fmt == "json_files":
        files = value.get("files") if isinstance(value, dict) and isinstance(value.get("files"), dict) else value
        key = canonical({k: normalize_code(v) if isinstance(v, str) else v for k, v in files.items()} if isinstance(files, dict) else files)
    elif fmt in ("token", "integer"):
        key = str(value).strip().lower()
    else:
        key = canonical(value)
    final = None
    if spec.get("answer_path"):
        got, v = get_path(value, spec["answer_path"])
        final = v if got else None
    elif fmt in ("token", "integer"):
        final = value
    return {
        "passed": first_fail is None,
        "score": round(earned / total, 4),
        "reason_code": "pass" if first_fail is None else first_fail["id"],
        "reason": "all checks passed" if first_fail is None else first_fail["detail"],
        "checks": results,
        "answer_key": short_hash(key),
        "final_answer": final,
    }
