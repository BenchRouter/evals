# multi_hop_qa_fixture (complexity level 3, T1 Foundational)

Combine two fixture passages to answer; ignore distractor.

**Shape inspiration:** HotpotQA multi-hop with supporting passages; original passages (not Hotpot data).

**Core pass criteria:** answer year `2019`.

**Cost notes:** three short passages; max_tokens 2048.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/multi-hop-qa`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original question. | 7 | 6 |
| `v2-paraphrase` | paraphrase | Reworded question. | 7 | 4 |
| `v3-new-chain` | new_fixture | New 3-hop chain with a parallel distractor chain. | 7 | 5 |
| `v4-distractor-year` | distractor | Same chain plus a sales-office year and unrelated lab. | 7 | 5 |
| `v5-arithmetic-hop` | new_fixture | Two facts + subtraction. | 7 | 5 |
