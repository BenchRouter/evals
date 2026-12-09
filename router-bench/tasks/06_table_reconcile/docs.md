# table_reconcile (complexity level 6, T2 Structured)

Diff two small CSVs: extras and price mismatches.

**Shape inspiration:** spreadsheet / ops reconcile tasks (GAIA L1 table spirit); original CSVs.

**Core pass criteria:** `extra_in_right=["E5"]`, `price_mismatches=["C3"]`, empty missing list.

**Cost notes:** ~10 rows total; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/table-reconcile`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original tables. | 5 | 7 |
| `v2-paraphrase` | paraphrase | Reworded instruction. | 5 | 5 |
| `v3-bigger-format-trap` | new_fixture | 8 SKUs; 10.00 vs 10.0 and 12.00 vs 12 are NOT mismatches. | 5 | 6 |
| `v4-qty-distractor` | distractor | Quantity differences must not count as price mismatches. | 5 | 5 |
| `v5-identical-reordered` | new_fixture | Same rows, different order: all lists empty. | 5 | 5 |
| `d1-renamed-skus` | derived | Distinct-input clone of v1-baseline (identifiers renamed: A1, B2, C3, D4, E5). | 5 | 7 |
| `d2-renamed-skus` | derived | Distinct-input clone of v1-baseline (identifiers renamed: A1, B2, C3, D4, E5). | 5 | 7 |
| `d3-renamed-skus` | derived | Distinct-input clone of v4-qty-distractor (identifiers renamed: A1, B2, C3, D4, E5). | 5 | 5 |
| `x1-v1-baseline` | derived | Distinct-input clone of v1-baseline (identifiers renamed: A1, B2, C3, D4, E5). | 5 | 7 |
| `x1-v4-qty-distractor` | derived | Distinct-input clone of v4-qty-distractor (identifiers renamed: A1, B2, C3, D4). | 5 | 5 |
