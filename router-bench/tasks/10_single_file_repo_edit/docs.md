# single_file_repo_edit (complexity level 10, T3 Robust)

Repair one buggy file in a tiny repo so local tests pass.

**Shape inspiration:** SWE-bench Lite single-file edit spirit; original mini-repo (not SWE-bench data).

**Core pass criteria:** `line_total` discount math fixed; all three local tests pass.

**Cost notes:** one short module + tests in prompt; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/single-file-repo-edit`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original pricing bug + hidden tests. | 3 | 6 |
| `v2-paraphrase` | paraphrase | Reworded instruction. | 3 | 4 |
| `v3-boundary` | new_fixture | Off-by-boundary comparison. | 3 | 5 |
| `v4-percent-scale` | new_fixture | Percent treated as fraction; sibling function must be preserved. | 3 | 5 |
| `v5-keep-other-function` | distractor | Two functions, only one buggy; README asks to keep signatures. | 3 | 5 |
