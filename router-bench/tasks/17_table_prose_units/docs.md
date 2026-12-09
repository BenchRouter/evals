# table_prose_units (complexity level 17, T5 Frontier)

Reconcile CSV kg weights with a prose lb re-measure and flat surcharge.

**Core pass criteria:** `{"total_kg": 8.8}` (B2→2.0 via 4.4/2.2, +0.30 surcharge).

**Cost notes:** tiny fixtures; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/table-prose-units`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original table/notes. | 4 | 9 |
| `v2-paraphrase` | paraphrase | Reworded instruction. | 4 | 5 |
| `v3-new-conversion` | new_fixture | Different conversion factor and SKUs. | 4 | 6 |
| `v4-calibrated-vs-unverified` | distractor | One calibrated re-measure plus an unverified claim. | 4 | 6 |
| `v5-excluded-sku` | new_fixture | A SKU is excluded from the shipment. | 4 | 5 |
| `d1-renamed-skus` | derived | Distinct-input clone of v1-baseline (identifiers renamed: A1, B2, C3, D4, E5). | 4 | 9 |
| `d2-renamed-skus` | derived | Distinct-input clone of v2-paraphrase (identifiers renamed: A1, B2, C3, D4, E5). | 4 | 5 |
| `d3-renamed-skus` | derived | Distinct-input clone of v3-new-conversion (identifiers renamed: A1, B7, C5). | 4 | 6 |
| `d4-renamed-skus` | derived | Distinct-input clone of v4-calibrated-vs-unverified (identifiers renamed: A1, B2, C3, D4, E5). | 4 | 6 |
| `d5-renamed-skus` | derived | Distinct-input clone of v5-excluded-sku (identifiers renamed: A1, B2, C3, D4, E5). | 4 | 5 |
| `x1-v2-paraphrase` | derived | Distinct-input clone of v2-paraphrase (identifiers renamed: A1, B2, C3, D4). | 4 | 5 |
| `x1-v3-new-conversion` | derived | Distinct-input clone of v3-new-conversion (identifiers renamed: A1, B7, C5). | 4 | 6 |
| `x1-v4-calibrated-vs-unverified` | derived | Distinct-input clone of v4-calibrated-vs-unverified (identifiers renamed: A1, B2, C3, D4). | 4 | 6 |
| `x2-v4-calibrated-vs-unverified` | derived | Distinct-input clone of v4-calibrated-vs-unverified (identifiers renamed: A1, B2, C3, D4). | 4 | 6 |
| `x3-v4-calibrated-vs-unverified` | derived | Distinct-input clone of v4-calibrated-vs-unverified (identifiers renamed: A1, B2, C3, D4). | 4 | 6 |
| `x4-v4-calibrated-vs-unverified` | derived | Distinct-input clone of v4-calibrated-vs-unverified (identifiers renamed: A1, B2, C3, D4). | 4 | 6 |
| `x1-v5-excluded-sku` | derived | Distinct-input clone of v5-excluded-sku (identifiers renamed: A1, B2, C3, D4). | 4 | 5 |
| `x2-v5-excluded-sku` | derived | Distinct-input clone of v5-excluded-sku (identifiers renamed: A1, B2, C3, D4). | 4 | 5 |
| `x3-v5-excluded-sku` | derived | Distinct-input clone of v5-excluded-sku (identifiers renamed: A1, B2, C3, D4). | 4 | 5 |
