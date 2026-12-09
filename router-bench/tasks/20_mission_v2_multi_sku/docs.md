# mission_v2_multi_sku (complexity level 20, T5 Frontier)

Hardest ladder step: multi-SKU inventory+price, FX, UK tax, rounding; forbid web_search.

**Core pass criteria:** tool_calls cover both SKUs + fx_rate + tax_rate, no web_search, `final_gbp=172.8`.

**Cost notes:** compact mission + tool card; max_tokens 2800.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/mission-v2-multi-sku`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original mission (hint included). | 5 | 9 |
| `v2-no-hint` | paraphrase | Worked-answer hint removed; reworded prompt. | 5 | 5 |
| `v3-three-skus` | new_fixture | Three SKUs. | 5 | 5 |
| `v4-zero-stock-distractors` | distractor | One SKU has zero stock; EU tax/EUR FX decoys in oracle. | 5 | 6 |
| `v5-inverse-fx` | new_fixture | Only the inverse pair GBPUSD is quoted. | 5 | 5 |
