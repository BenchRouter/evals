# tiny_code_fix (complexity level 5, T2 Structured)

Fix a one-line bug in a tiny Python helper; local tests must pass.

**Shape inspiration:** HumanEval / MBPP tiny function repair; original buggy `clamp`.

**Core pass criteria:** model code makes `test_mid`, `test_low`, `test_high` pass (high branch returns `hi`).

**Cost notes:** two tiny files; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/tiny-code-fix`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original clamp bug; hidden edge tests. | 3 | 6 |
| `v2-paraphrase` | paraphrase | Reworded instruction. | 3 | 4 |
| `v3-leap-year` | new_fixture | Missing century rule. | 3 | 5 |
| `v4-mean` | new_fixture | Off-by-one divisor and empty guard. | 3 | 5 |
| `v5-distractor-comment` | distractor | Misleading comment claims a different line is buggy. | 3 | 5 |
