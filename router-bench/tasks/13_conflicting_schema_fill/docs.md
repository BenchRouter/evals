# conflicting_schema_fill (complexity level 13, T4 Advanced)

Resolve conflicting soft constraints against hard priority rules when filling a JSON schema.

**Core pass criteria:** Exact object `{name: batch-eu-01, region: EU, max_batch: 10, include_debug: false, retries: 3}`.

**Cost notes:** compact schema+brief; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/conflicting-schema-fill`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original schema/brief. | 5 | 9 |
| `v2-paraphrase` | paraphrase | Reworded instruction. | 5 | 5 |
| `v3-apac` | new_fixture | Different tenant; soft debug preference applies (no hard rule). | 5 | 6 |
| `v4-customer-lure` | distractor | Brief includes a customer email contradicting hard rules. | 5 | 5 |
| `v5-schema-max` | new_fixture | ops_cap exceeds schema maximum; schema wins. | 5 | 6 |
