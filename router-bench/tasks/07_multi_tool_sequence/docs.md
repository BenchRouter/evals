# multi_tool_sequence (complexity level 7, T2 Structured)

Produce a correctly ordered multi-tool call chain; avoid irrelevant tools.

**Shape inspiration:** ToolBench / API-Bank multi-tool ordering; original catalog + goal.

**Core pass criteria:** `lookup_user` → `list_orders` → `get_order_total` in order; email `sam@example.com`; no `send_email`.

**Cost notes:** small catalog; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/multi-tool-sequence`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original goal. | 4 | 9 |
| `v2-paraphrase` | paraphrase | Reworded goal. | 4 | 5 |
| `v3-new-catalog` | new_fixture | Inventory reservation flow with a forbidden cancel tool. | 4 | 6 |
| `v4-distractor-user` | distractor | A different user plus an irrelevant email request. | 4 | 5 |
| `v5-two-orders` | new_fixture | Totals for the first two orders (4 calls). | 4 | 5 |
