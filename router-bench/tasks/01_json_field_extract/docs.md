# json_field_extract (complexity level 1, T1 Foundational)

Simplest skill: read a small JSON fixture and return one field verbatim.

**Shape inspiration:** basic structured extraction (API-Bank / tool-result parsing spirit), original fixture.

**Core pass criteria:** model output equals `BR-77421` after light normalization.

**Cost notes:** tiny prompt + max_tokens 2048; well under $0.01 on `x-ai/grok-4.6`.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/json-field-extract`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original prompt and fixture. | 7 | 7 |
| `v2-paraphrase` | paraphrase | Paraphrased request, same fixture. | 7 | 5 |
| `v3-nested-field` | new_fixture | Nested path with a legacy decoy sibling. | 7 | 5 |
| `v4-distractor-ids` | distractor | Several *order_id-like fields; only the top-level one counts. | 7 | 6 |
| `v5-array-lookup` | new_fixture | Select from an array by predicate. | 7 | 5 |
