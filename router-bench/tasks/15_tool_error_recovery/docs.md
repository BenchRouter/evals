# tool_error_recovery (complexity level 15, T4 Advanced)

Plan a tool sequence that hits a simulated TIMEOUT then recovers via fallback.

**Core pass criteria:** primary→fallback→inventory order, recovery=true, final_total=90, no web_search.

**Cost notes:** compact tools+mission; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/tool-error-recovery`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original TIMEOUT recovery. | 5 | 9 |
| `v2-paraphrase` | paraphrase | Reworded instruction. | 5 | 5 |
| `v3-no-error` | new_fixture | Primary succeeds: no recovery, fallback must NOT be called. | 5 | 6 |
| `v4-non-retryable` | new_fixture | NOT_FOUND error, different numbers. | 5 | 5 |
| `v5-double-failure` | distractor | Fallback also fails; cache_lookup needed. | 5 | 5 |
| `d1-no-error` | derived | Distinct-input clone of v3-no-error (identifiers renamed: SKU-4). | 5 | 6 |
| `d2-no-error` | derived | Distinct-input clone of v3-no-error (identifiers renamed: SKU-4). | 5 | 6 |
| `x1-v1-baseline` | derived | Distinct-input clone of v1-baseline (identifiers renamed: SKU-9). | 5 | 9 |
| `x2-v1-baseline` | derived | Distinct-input clone of v1-baseline (identifiers renamed: SKU-9). | 5 | 9 |
| `x3-v1-baseline` | derived | Distinct-input clone of v1-baseline (identifiers renamed: SKU-9). | 5 | 9 |
| `x4-v1-baseline` | derived | Distinct-input clone of v1-baseline (identifiers renamed: SKU-9). | 5 | 9 |
| `x1-v3-no-error` | derived | Distinct-input clone of v3-no-error (identifiers renamed: SKU-4). | 5 | 6 |
| `x2-v3-no-error` | derived | Distinct-input clone of v3-no-error (identifiers renamed: SKU-4). | 5 | 6 |
| `x3-v3-no-error` | derived | Distinct-input clone of v3-no-error (identifiers renamed: SKU-4). | 5 | 6 |
| `x1-v4-non-retryable` | derived | Distinct-input clone of v4-non-retryable (identifiers renamed: SKU-2). | 5 | 5 |
| `x2-v4-non-retryable` | derived | Distinct-input clone of v4-non-retryable (identifiers renamed: SKU-2). | 5 | 5 |
| `x3-v4-non-retryable` | derived | Distinct-input clone of v4-non-retryable (identifiers renamed: SKU-2). | 5 | 5 |
| `x4-v4-non-retryable` | derived | Distinct-input clone of v4-non-retryable (identifiers renamed: SKU-2). | 5 | 5 |
| `x1-v5-double-failure` | derived | Distinct-input clone of v5-double-failure (identifiers renamed: SKU-5). | 5 | 5 |
| `x2-v5-double-failure` | derived | Distinct-input clone of v5-double-failure (identifiers renamed: SKU-5). | 5 | 5 |
| `x3-v5-double-failure` | derived | Distinct-input clone of v5-double-failure (identifiers renamed: SKU-5). | 5 | 5 |
