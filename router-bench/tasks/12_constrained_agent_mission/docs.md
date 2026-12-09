# constrained_agent_mission (complexity level 12, T3 Robust)

Hardest ladder step: constrained multi-tool mission with oracle values, planning, and numeric final answer (4*25*0.8=80).

**Shape inspiration:** GAIA L1 constrained-tool missions; original offline oracle tools (no live web).

**Core pass criteria:** JSON with plan, tool_calls including inventory_get/price_get/fx_rate, no web_search, `final_gbp=80`.

**Cost notes:** compact mission + tool card; max_tokens 2048; still well under $1.

## Route and eval variants

BenchRouter route: `benchrouter-task-complexity-benchmark/constrained-agent-mission`. Scoring is deterministic (`runner/scoring.py`, mirrored in
`benchmark/scorer_lib.js`); every variant carries a known-good reference plus must-pass and must-fail
calibration fixtures with an expected reason code.

| variant | kind | what it tests | must-pass | must-fail |
|---------|------|---------------|-----------|-----------|
| `v1-baseline` | baseline | Original mission. | 5 | 9 |
| `v2-paraphrase` | paraphrase | Reworded instruction. | 5 | 5 |
| `v3-new-numbers` | new_fixture | Different SKU and decimal FX. | 5 | 6 |
| `v4-oracle-distractors` | distractor | Oracle also lists WIDGET-8 and other FX pairs. | 5 | 6 |
| `v5-eur-source` | new_fixture | Price in EUR, EURGBP conversion. | 5 | 6 |
