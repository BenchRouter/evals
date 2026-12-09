# plan_then_answer (complexity level 4, T1 Foundational)

Require an explicit short plan before the numeric answer in a fixed JSON schema.

**Shape inspiration:** agent planning traces / GAIA-style structured final answers; original arithmetic fixture.

**Core pass criteria:** JSON with 2–3 plan steps and `answer=34` (start 10; each hour +4−1 = +3; after 8 hours → 34).

**Cost notes:** tiny problem text; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/plan-then-answer`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original widget problem. | 5 | 9 |
| `v2-paraphrase` | paraphrase | Same problem, reworded instruction. | 5 | 5 |
| `v3-new-problem` | new_fixture | Tank drain with a one-off refill. | 5 | 6 |
| `v4-distractor-numbers` | distractor | Irrelevant quantities in the story. | 5 | 6 |
| `v5-decimal` | new_fixture | Discount, coupon then tax (decimal answer). | 5 | 6 |
