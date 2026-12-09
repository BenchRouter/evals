# single_tool_call (complexity level 2, T1 Foundational)

Emit exactly one correctly typed tool call as JSON.

**Shape inspiration:** BFCL (Berkeley Function-Calling Leaderboard) single-function calling; original tool schema + fixture.

**Core pass criteria:** `name=get_weather` and arguments `city_id=42`, `units=metric`.

**Cost notes:** short schema + max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/single-tool-call`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original prompt. | 5 | 9 |
| `v2-paraphrase-imperial` | paraphrase | Colloquial request implying imperial units. | 5 | 5 |
| `v3-distractor-tools` | distractor | Similar-looking tools (forecast, by-name). | 5 | 6 |
| `v4-new-tool` | new_fixture | Different tool/argument schema. | 5 | 6 |
| `v5-distractor-number` | distractor | Irrelevant city id in the prompt. | 5 | 5 |
