# multi_file_repo_patch (complexity level 14, T4 Advanced)

Patch two coordinated Python files so fixture tests pass.

**Core pass criteria:** JSON with fixed `discount.py` and `cart.py`; temp-dir tests green.

**Cost notes:** four small files; max_tokens 3600.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/multi-file-repo-patch`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original two-file bug; hidden tests. | 5 | 9 |
| `v2-paraphrase` | paraphrase | Reworded instruction. | 5 | 5 |
| `v3-new-repo` | new_fixture | Float-to-cents truncation + tax applied as cents. | 5 | 6 |
| `v4-misleading-readme` | distractor | README wrongly claims pct is a 0-1 fraction; tests are authoritative. | 5 | 5 |
| `v5-only-changed-files` | new_fixture | Three modules, only discount.py is buggy; must not touch tests or config. | 4 | 6 |
| `x1-v3-new-repo` | derived | Distinct-input clone of v3-new-repo (identifiers renamed: to_cents, invoice_total_cents). | 5 | 6 |
| `x2-v3-new-repo` | derived | Distinct-input clone of v3-new-repo (identifiers renamed: to_cents, invoice_total_cents). | 5 | 6 |
| `x3-v3-new-repo` | derived | Distinct-input clone of v3-new-repo (identifiers renamed: to_cents, invoice_total_cents). | 5 | 6 |
| `x4-v3-new-repo` | derived | Distinct-input clone of v3-new-repo (identifiers renamed: to_cents, invoice_total_cents). | 5 | 6 |
| `x1-v4-misleading-readme` | derived | Distinct-input clone of v4-misleading-readme (identifiers renamed: apply_percent, line_total). | 5 | 5 |
| `x1-v5-only-changed-files` | derived | Distinct-input clone of v5-only-changed-files (identifiers renamed: apply_percent, line_total). | 4 | 6 |
