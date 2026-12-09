// ---- task-complexity scoring engine (JS mirror of runner/scoring.py) ----
// Deterministic and deps-free. No fs, network, child_process, clock, randomness,
// or app imports. Kept in lock-step with runner/scoring.py by
// tests/test_scorer_parity.py (every calibration fixture must get the same verdict
// and reason code from both implementations).

var FENCE_RE = /^```[A-Za-z0-9_+-]*[ \t]*\r?\n?([\s\S]*?)\r?\n?[ \t]*```$/;

function stripFence(text) {
  var t = String(text == null ? "" : text).trim();
  var m = t.match(FENCE_RE);
  if (m) return m[1].trim();
  return t;
}

function normalizeToken(text) {
  var t = stripFence(text);
  var pairs = [["**", "**"], ["`", "`"], ['"', '"'], ["'", "'"]];
  var changed = true;
  while (changed && t) {
    changed = false;
    for (var i = 0; i < pairs.length; i++) {
      var a = pairs[i][0], b = pairs[i][1];
      if (t.length >= a.length + b.length && t.indexOf(a) === 0 && t.slice(t.length - b.length) === b) {
        t = t.slice(a.length, t.length - b.length).trim();
        changed = true;
      }
    }
    if (t.slice(-1) === ".") {
      t = t.slice(0, -1).trim();
      changed = true;
    }
  }
  return t;
}

function getPath(root, path) {
  if (path === undefined || path === null || path === "" || (Array.isArray(path) && path.length === 0)) return [true, root];
  var parts = Array.isArray(path) ? path : String(path).split(".");
  var cur = root;
  for (var i = 0; i < parts.length; i++) {
    var part = parts[i];
    if (cur !== null && typeof cur === "object" && !Array.isArray(cur)) {
      if (!Object.prototype.hasOwnProperty.call(cur, part)) return [false, null];
      cur = cur[part];
    } else if (Array.isArray(cur)) {
      if (!/^-?\d+$/.test(String(part))) return [false, null];
      var idx = parseInt(part, 10);
      if (idx < 0 || idx >= cur.length) return [false, null];
      cur = cur[idx];
    } else {
      return [false, null];
    }
  }
  return [true, cur];
}

function isNumber(v) { return typeof v === "number" && isFinite(v); }
function isObj(v) { return v !== null && typeof v === "object" && !Array.isArray(v); }

function toNumber(v, coerce) {
  if (isNumber(v)) return v;
  if (coerce && typeof v === "string") {
    var s = v.trim().replace(/,/g, "").replace(/^[£$€]/, "");
    if (/^-?\d+(\.\d+)?$/.test(s)) return parseFloat(s);
  }
  return null;
}

function typeName(v) {
  if (v === null || v === undefined) return "null";
  if (typeof v === "boolean") return "boolean";
  if (typeof v === "number") return Number.isInteger(v) ? "integer" : "number";
  if (typeof v === "string") return "string";
  if (Array.isArray(v)) return "array";
  if (typeof v === "object") return "object";
  return "unknown";
}

function typeOk(v, want) {
  var got = typeName(v);
  if (want === "number") return got === "number" || got === "integer";
  return got === want;
}

function valuesEqual(a, b, ci, coerce) {
  if (isNumber(b) || (coerce && toNumber(b, true) !== null && isNumber(a))) {
    var na = toNumber(a, coerce), nb = toNumber(b, coerce);
    return na !== null && nb !== null && Math.abs(na - nb) <= 1e-9;
  }
  if (typeof a === "boolean" || typeof b === "boolean") return typeof a === "boolean" && typeof b === "boolean" && a === b;
  if (typeof b === "string") {
    if (typeof a !== "string") {
      if (coerce && isNumber(a)) a = String(a);
      else return false;
    }
    return ci ? a.trim().toLowerCase() === b.trim().toLowerCase() : a.trim() === b.trim();
  }
  if (b === null || b === undefined) return a === null || a === undefined;
  if (Array.isArray(b)) {
    if (!Array.isArray(a) || a.length !== b.length) return false;
    for (var i = 0; i < b.length; i++) if (!valuesEqual(a[i], b[i], ci, coerce)) return false;
    return true;
  }
  if (isObj(b)) {
    if (!isObj(a)) return false;
    var ka = Object.keys(a).sort(), kb = Object.keys(b).sort();
    if (ka.length !== kb.length) return false;
    for (var j = 0; j < kb.length; j++) {
      if (ka[j] !== kb[j]) return false;
      if (!valuesEqual(a[kb[j]], b[kb[j]], ci, coerce)) return false;
    }
    return true;
  }
  return a === b;
}

function js(v) { try { return JSON.stringify(v === undefined ? null : v); } catch (e) { return String(v); } }

function callName(c) {
  if (isObj(c)) {
    if (typeof c.name === "string") return c.name;
    if (isObj(c["function"]) && typeof c["function"].name === "string") return c["function"].name;
  }
  return null;
}

function callArgs(c) {
  if (!isObj(c)) return null;
  var keys = ["arguments", "args", "parameters"];
  for (var i = 0; i < keys.length; i++) {
    if (Object.prototype.hasOwnProperty.call(c, keys[i])) {
      var v = c[keys[i]];
      if (typeof v === "string") {
        try { v = JSON.parse(v); } catch (e) { return null; }
      }
      return isObj(v) ? v : null;
    }
  }
  if (isObj(c["function"])) return callArgs(c["function"]);
  return {};
}

function parseOutput(output, fmt) {
  var raw = typeof output === "string" ? output : (output == null ? "" : String(output));
  if (!raw.trim()) return [false, null, "empty_output", "empty output"];
  if (fmt === "json" || fmt === "json_files") {
    var body = stripFence(raw);
    try {
      return [true, JSON.parse(body), "", "parsed"];
    } catch (e) {
      var ls = body.replace(/^\s+/, "");
      if (/[\[{]/.test(body) && !(ls.charAt(0) === "{" || ls.charAt(0) === "[")) return [false, null, "prose_wrapped_json", "JSON wrapped in prose (output must be JSON only)"];
      return [false, null, "invalid_json", "output is not valid JSON"];
    }
  }
  if (fmt === "token") return [true, normalizeToken(raw), "", "token"];
  if (fmt === "integer") {
    var tok = normalizeToken(raw);
    var nc = tok.replace(/,/g, "");
    if (/^-?\d+(\.0+)?$/.test(nc)) return [true, Math.trunc(parseFloat(nc)), "", "integer"];
    if (/-?\d+/.test(tok)) return [false, tok, "extra_text", "output must be only the integer"];
    return [false, tok, "not_integer", "no integer in output"];
  }
  if (fmt === "python") {
    var code = stripFence(raw);
    var first = code.trim() ? code.replace(/^\s+/, "").split("\n")[0] : "";
    if (!/^(def |class |import |from |"""|'''|#|@|[A-Za-z_][A-Za-z0-9_]*\s*=)/.test(first)) return [false, code, "not_python_source", "output must be only Python source"];
    return [true, code, "", "python"];
  }
  return [false, null, "bad_spec", "unknown format " + fmt];
}

function fileMap(value) {
  if (isObj(value) && isObj(value.files)) return value.files;
  return value;
}

function pyWellformed(src) {
  // Tokenizer-level Python sanity check (mirrors runner/scoring.py py_wellformed):
  // every string literal (incl. triple-quoted docstrings) terminates, brackets balance.
  var i = 0, n = src.length, stack = [], pairs = { ")": "(", "]": "[", "}": "{" };
  while (i < n) {
    var ch = src[i];
    if (ch === "#") { while (i < n && src[i] !== "\n") i++; continue; }
    if (ch === "'" || ch === '"') {
      var q3 = src.substr(i, 3) === ch + ch + ch;
      if (q3) {
        var end = src.indexOf(ch + ch + ch, i + 3);
        while (end !== -1 && src[end - 1] === "\\") end = src.indexOf(ch + ch + ch, end + 1);
        if (end === -1) return [false, "unterminated triple-quoted string at offset " + i];
        i = end + 3; continue;
      }
      var j = i + 1;
      while (j < n && src[j] !== ch && src[j] !== "\n") { if (src[j] === "\\") j++; j++; }
      if (j >= n || src[j] !== ch) return [false, "unterminated string at offset " + i];
      i = j + 1; continue;
    }
    if (ch === "(" || ch === "[" || ch === "{") stack.push(ch);
    else if (pairs[ch]) { if (stack.pop() !== pairs[ch]) return [false, "unbalanced " + ch + " at offset " + i]; }
    i++;
  }
  if (stack.length) return [false, "unclosed " + stack[stack.length - 1]];
  return [true, "ok"];
}

function runCheck(value, raw, c) {
  var op = c.op, path = c.path || "", ci = !!c.ci, coerce = !!c.coerce;
  var r, v, lo, hi;
  if (op === "token") {
    var want = String(c.value);
    var got = typeof value === "string" ? value : "";
    var same = c.case_sensitive ? got === want : got.toLowerCase() === want.toLowerCase();
    if (same) return [true, "token " + want];
    if (got.toLowerCase().indexOf(want.toLowerCase()) !== -1) return [false, "extra text around token: " + js(got.slice(0, 80))];
    return [false, "got " + js(got.slice(0, 80)) + " expected " + want];
  }
  if (op === "integer") return [value === parseInt(c.value, 10), "got " + js(value) + " expected " + c.value];
  if (op === "forbid") {
    var low = String(raw || "").toLowerCase();
    var hits = c.values.filter(function (s) { return low.indexOf(String(s).toLowerCase()) !== -1; });
    return [hits.length === 0, hits.length === 0 ? "no forbidden strings" : "found forbidden " + js(hits)];
  }
  if (op === "type") { r = getPath(value, path); return [r[0] && typeOk(r[1], c.type), (path || "$") + " is " + (r[0] ? typeName(r[1]) : "missing") + " want " + c.type]; }
  if (op === "keys_exact" || op === "keys_include") {
    r = getPath(value, path);
    if (!r[0] || !isObj(r[1])) return [false, (path || "$") + " not an object"];
    var have = Object.keys(r[1]);
    var missing = c.keys.filter(function (k) { return have.indexOf(k) === -1; }).sort();
    if (op === "keys_include") return [missing.length === 0, "missing=" + js(missing)];
    var optional = Array.isArray(c.optional) ? c.optional : [];
    var extra = have.filter(function (k) { return c.keys.indexOf(k) === -1 && optional.indexOf(k) === -1; }).sort();
    return [missing.length === 0 && extra.length === 0, "missing=" + js(missing) + " extra=" + js(extra)];
  }
  if (op === "eq") {
    r = getPath(value, path);
    if (!r[0]) return [false, path + " missing"];
    if (c.strict_type) {
      var tw = typeName(c.value), tg = typeName(r[1]);
      if (tg !== tw && !(isNumber(r[1]) && isNumber(c.value) && r[1] === c.value && tw === "integer" && Number.isInteger(r[1]))) return [false, path + " type " + tg + " want " + tw];
    }
    return [valuesEqual(r[1], c.value, ci, coerce), path + "=" + js(r[1]).slice(0, 80) + " want " + js(c.value)];
  }
  if (op === "num") {
    r = getPath(value, path);
    var n = r[0] ? toNumber(r[1], coerce) : null;
    if (n === null) return [false, path + " not numeric: " + (r[0] ? js(r[1]).slice(0, 40) : "missing")];
    var tol = c.tol !== undefined ? Number(c.tol) : 1e-6;
    return [Math.abs(n - Number(c.value)) <= tol, path + "=" + n + " want " + c.value + "±" + tol];
  }
  if (op === "null") { r = getPath(value, path); return [r[0] && r[1] === null, path + "=" + (r[0] ? js(r[1]) : "missing") + " want null"]; }
  if (op === "enum") { r = getPath(value, path); return [r[0] && typeof r[1] === "string" && c.values.indexOf(r[1]) !== -1, path + "=" + (r[0] ? js(r[1]) : "missing") + " not in " + js(c.values)]; }
  if (op === "str_min") {
    r = getPath(value, path);
    var okS = r[0] && typeof r[1] === "string" && r[1].trim().length >= Number(c.min);
    return [okS, path + " length " + (r[0] && typeof r[1] === "string" ? r[1].trim().length : "n/a") + " min " + c.min];
  }
  if (op === "list_len") {
    r = getPath(value, path);
    if (!r[0] || !Array.isArray(r[1])) return [false, path + " not a list"];
    lo = c.min !== undefined ? Number(c.min) : 0; hi = c.max !== undefined ? Number(c.max) : 1e9;
    if (!(lo <= r[1].length && r[1].length <= hi)) return [false, path + " has " + r[1].length + " items want " + lo + ".." + hi];
    if (c.items === "nonempty_str" && !r[1].every(function (s) { return typeof s === "string" && s.trim(); })) return [false, path + " items must be non-empty strings"];
    return [true, path + " has " + r[1].length + " items"];
  }
  if (op === "set_eq") {
    r = getPath(value, path);
    if (!r[0] || !Array.isArray(r[1])) return [false, path + " not a list"];
    var norm = ci ? function (s) { return String(s).trim().toLowerCase(); } : function (s) { return String(s).trim(); };
    var g = r[1].map(norm).sort(), w = c.values.map(norm).sort();
    return [js(g) === js(w), path + "=" + js(g) + " want " + js(w)];
  }
  if (op === "sorted") {
    r = getPath(value, path);
    if (!r[0] || !Array.isArray(r[1])) return [false, path + " not a list"];
    var s1 = r[1].map(String), s2 = s1.slice().sort();
    return [js(s1) === js(s2), path + " sorted=" + (js(s1) === js(s2))];
  }
  if (op === "py_wellformed") {
    var pf = fileMap(value);
    if (!isObj(pf)) return [false, "no file map"];
    var bad = [];
    Object.keys(pf).sort().forEach(function (f) {
      if (/\.py$/.test(f) && typeof pf[f] === "string") { var w = pyWellformed(stripFence(pf[f])); if (!w[0]) bad.push(f + ": " + w[1]); }
    });
    return [bad.length === 0, bad.length ? bad.join("; ") : "all .py files well-formed"];
  }
  if (op === "code_regex") {
    var text = typeof value === "string" ? value : "";
    if (c.file) {
      var fm = fileMap(value);
      text = isObj(fm) && typeof fm[c.file] === "string" ? stripFence(fm[c.file]) : "";
    }
    var found = new RegExp(c.pattern, "m").test(text);
    var wantF = c.expect === undefined ? true : !!c.expect;
    return [found === wantF, "/" + c.pattern + "/ found=" + found + " want=" + wantF];
  }
  if (op === "files_include" || op === "files_exclude") {
    var files = fileMap(value);
    if (!isObj(files)) return [false, "not a file map"];
    if (op === "files_include") {
      var miss = c.files.filter(function (f) { return typeof files[f] !== "string" || !files[f].trim(); });
      return [miss.length === 0, "missing/empty files " + js(miss)];
    }
    var badF = c.files.filter(function (f) { return Object.prototype.hasOwnProperty.call(files, f); });
    return [badF.length === 0, badF.length ? "must not modify " + js(badF) : "protected files untouched"];
  }
  var callOps = ["calls_wellformed", "calls_subsequence", "calls_forbid", "calls_allow_only", "calls_count", "calls_len", "call_arg", "calls_before", "call_arg_values"];
  if (callOps.indexOf(op) !== -1) {
    r = getPath(value, c.path !== undefined ? c.path : "tool_calls");
    if (!r[0] || !Array.isArray(r[1])) return [false, (c.path !== undefined ? c.path : "tool_calls") + " is not a list"];
    var calls = r[1];
    var names = calls.map(callName);
    var i;
    if (op === "calls_wellformed") {
      var bad = [];
      for (i = 0; i < calls.length; i++) if (callName(calls[i]) === null || callArgs(calls[i]) === null) bad.push(i);
      return [bad.length === 0 && calls.length > 0, bad.length ? "malformed call entries at " + js(bad) : calls.length + " calls"];
    }
    if (op === "calls_len") {
      lo = c.min !== undefined ? Number(c.min) : 0; hi = c.max !== undefined ? Number(c.max) : 1e9;
      return [lo <= calls.length && calls.length <= hi, calls.length + " calls want " + lo + ".." + hi];
    }
    if (op === "calls_subsequence") {
      var start = 0;
      for (i = 0; i < c.names.length; i++) {
        var at = names.indexOf(c.names[i], start);
        if (at === -1) return [false, c.names[i] + " missing or out of order in " + js(names)];
        start = at + 1;
      }
      return [true, "order ok " + js(c.names)];
    }
    if (op === "calls_forbid") {
      var fh = names.filter(function (n) { return c.names.indexOf(n) !== -1; });
      return [fh.length === 0, fh.length ? "forbidden calls " + js(fh) : "no forbidden calls"];
    }
    if (op === "calls_allow_only") {
      var na2 = names.filter(function (n) { return c.names.indexOf(n) === -1; });
      return [na2.length === 0, na2.length ? "non-allowlisted calls " + js(na2) : "all calls allowlisted"];
    }
    if (op === "calls_count") {
      var cnt = names.filter(function (n) { return n === c.name; }).length;
      lo = c.min !== undefined ? Number(c.min) : 0; hi = c.max !== undefined ? Number(c.max) : 1e9;
      return [lo <= cnt && cnt <= hi, c.name + " x" + cnt + " want " + lo + ".." + hi];
    }
    if (op === "calls_before") {
      if (names.indexOf(c.first) === -1 || names.indexOf(c.then) === -1) return [false, "need both " + c.first + " and " + c.then];
      var lastA = names.lastIndexOf(c.first), firstB = names.indexOf(c.then);
      return [lastA < firstB, "last " + c.first + "@" + lastA + " first " + c.then + "@" + firstB];
    }
    if (op === "call_arg") {
      var seen = [];
      for (i = 0; i < calls.length; i++) {
        if (names[i] !== c.name) continue;
        var args = callArgs(calls[i]) || {};
        if (!Object.prototype.hasOwnProperty.call(args, c.arg)) continue;
        seen.push(args[c.arg]);
        if (c.tol !== undefined) {
          var nn = toNumber(args[c.arg], true);
          if (nn !== null && Math.abs(nn - Number(c.value)) <= Number(c.tol)) return [true, c.name + "." + c.arg + " ok"];
        } else if (valuesEqual(args[c.arg], c.value, ci, coerce)) {
          return [true, c.name + "." + c.arg + " ok"];
        }
      }
      return [false, c.name + "." + c.arg + " values " + js(seen).slice(0, 80) + " want " + js(c.value)];
    }
    if (op === "call_arg_values") {
      var gotV = [];
      for (i = 0; i < calls.length; i++) {
        if (names[i] !== c.name) continue;
        var a2 = callArgs(calls[i]) || {};
        if (Object.prototype.hasOwnProperty.call(a2, c.arg)) {
          var sv = typeof a2[c.arg] === "string" ? a2[c.arg] : pyStr(a2[c.arg]);
          gotV.push(ci ? sv.trim().toLowerCase() : sv.trim());
        }
      }
      var wantV = c.values.map(function (x) { var s = String(x).trim(); return ci ? s.toLowerCase() : s; });
      var missV = wantV.filter(function (w) { return gotV.indexOf(w) === -1; });
      var extraV = c.exact ? gotV.filter(function (g) { return wantV.indexOf(g) === -1; }) : [];
      return [missV.length === 0 && extraV.length === 0, c.name + "." + c.arg + " got " + js(gotV) + " want " + js(wantV)];
    }
  }
  return [false, "unknown op " + op];
}

function pyStr(v) {
  // str() as Python would render simple scalars (used for arg comparisons)
  if (v === null || v === undefined) return "None";
  if (typeof v === "boolean") return v ? "True" : "False";
  return String(v);
}

function scoreSpec(output, spec) {
  var fmt = spec.format || "json";
  var raw = typeof output === "string" ? output : (output == null ? "" : String(output));
  var parsed = parseOutput(raw, fmt);
  var checks = Array.isArray(spec.checks) ? spec.checks : [];
  var results = [];
  var i, res;
  if (!parsed[0]) {
    for (i = 0; i < checks.length; i++) {
      res = [false, "not evaluated: " + parsed[2]];
      if (checks[i].op === "forbid") res = runCheck(parsed[1], raw, checks[i]);
      results.push({ id: checks[i].id, pass: !!res[0], detail: res[1], weight: checks[i].weight !== undefined ? Number(checks[i].weight) : 1 });
    }
    return { passed: false, score: 0, reason_code: parsed[2], reason: parsed[3], checks: results };
  }
  for (i = 0; i < checks.length; i++) {
    try { res = runCheck(parsed[1], raw, checks[i]); } catch (e) { res = [false, "check error: " + (e && e.message ? e.message : String(e))]; }
    results.push({ id: checks[i].id, pass: !!res[0], detail: res[1], weight: checks[i].weight !== undefined ? Number(checks[i].weight) : 1 });
  }
  var total = 0, earned = 0, firstFail = null;
  for (i = 0; i < results.length; i++) {
    total += results[i].weight;
    if (results[i].pass) earned += results[i].weight; else if (!firstFail) firstFail = results[i];
  }
  if (!total) total = 1;
  return {
    passed: firstFail === null,
    score: Math.round((earned / total) * 10000) / 10000,
    reason_code: firstFail === null ? "pass" : firstFail.id,
    reason: firstFail === null ? "all checks passed" : firstFail.detail,
    checks: results
  };
}

// BenchRouter scorer contract: score({ request, output, reference, metadata }) -> { pass, checks, reasons }
function score(input) {
  input = input || {};
  var md = input.metadata || {};
  var spec = md.spec || {};
  var codeRef = String(md.code_ref || "runner/scoring.py");
  var res = scoreSpec(input.output, spec);
  var checks = [];
  if (res.checks.length === 0 || !res.passed && res.reason_code !== "pass" && res.checks.every(function (c) { return c.id !== res.reason_code; })) {
    checks.push({ name: "parse:" + (spec.format || "json"), pass: false, detail: res.reason_code + ": " + res.reason, code_ref: codeRef });
  }
  for (var i = 0; i < res.checks.length; i++) {
    var ch = res.checks[i];
    checks.push({ name: String(ch.id), pass: !!ch.pass, detail: String(ch.detail || (ch.pass ? "ok" : "failed")), code_ref: codeRef });
  }
  if (res.passed && checks.length === 0) checks.push({ name: "all_checks", pass: true, detail: "all checks passed", code_ref: codeRef });
  var reasons = res.passed ? [] : [res.reason_code + ": " + res.reason];
  return { pass: res.passed === true, checks: checks, reasons: reasons, score: res.score, reason_code: res.reason_code };
}
