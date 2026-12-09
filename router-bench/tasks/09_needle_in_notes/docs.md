# needle_in_notes (complexity level 9, T3 Robust)

Retrieve a single buried fact from a short notes fixture (needle-in-haystack lite).

**Shape inspiration:** long-context retrieval / needle tests; original notes (kept short for cost ceiling).

**Core pass criteria:** exact token `ORCHID-9182`.

**Cost notes:** ~40 short lines; max_tokens 2048 — still << $1.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/needle-in-notes`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original notes. | 7 | 6 |
| `v2-paraphrase` | paraphrase | Reworded question. | 7 | 4 |
| `v3-superseded` | distractor | Code superseded later in the notes + similar project name. | 7 | 5 |
| `v4-near-names` | distractor | Orchid vs Orchid-B vs Orchard. | 7 | 5 |
| `v5-late-needle` | new_fixture | 120 lines, needle near the end, TBD decoy early. | 7 | 5 |
