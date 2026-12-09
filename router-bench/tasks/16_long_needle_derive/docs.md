# long_needle_derive (complexity level 16, T4 Advanced)

Find three buried constants in long notes and derive `17*3+11=62`.

**Core pass criteria:** integer answer `62` only.

**Cost notes:** ~long notes still under prompt ceiling; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/long-needle-derive`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original notebook. | 4 | 6 |
| `v2-paraphrase` | paraphrase | Reworded question. | 4 | 4 |
| `v3-revised-constant` | distractor | Multiplier revised later; retired values present. | 4 | 5 |
| `v4-subtract` | new_fixture | Different formula (subtraction) + rejected draft. | 4 | 5 |
| `v5-unit-trap` | new_fixture | Surcharge given in dozens. | 4 | 4 |
