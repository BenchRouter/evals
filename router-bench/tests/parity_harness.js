// Reads [{output, spec}] JSON on stdin, prints [{pass, reason_code}] using benchmark/scorer_lib.js.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const src = fs.readFileSync(path.join(__dirname, "..", "benchmark", "scorer_lib.js"), "utf8");
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(src + "\n;this.__scoreSpec = scoreSpec;", sandbox);
const items = JSON.parse(fs.readFileSync(0, "utf8"));
const out = items.map((it) => {
  const r = sandbox.__scoreSpec(it.output, it.spec);
  return { pass: r.passed === true, reason_code: r.reason_code || null };
});
process.stdout.write(JSON.stringify(out));
