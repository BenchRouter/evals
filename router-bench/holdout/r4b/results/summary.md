# R4b: data-only holdout (eval instructions word for word, new data), all arms

Source `r4b_20261105T172419Z.jsonl`: 1800 jobs, 2653 rows in the attempt log. Each of the 20 routes ran 10 data-only variants (an eval instruction word for word with new slot values and files; in no eval) 3 times per arm. A job that never returned an answer counts as a fail for its arm.

| Arm | Pass / jobs | Pass rate (95% Wilson) | Total cost | Cost per pass | Out-of-pool serves | Final errors | Error rows in log | Transport retries |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| benchrouter | 580 / 600 | 96.7% (94.9%–97.8%) | $0.0446 | $0.000077 | 3 | 0 | 284 | 0 |
| openrouter-auto:low | 556 / 600 | 92.7% (90.3%–94.5%) | $0.1007 | $0.000181 | 0 | 0 | 284 | 0 |
| openrouter-auto:max | 555 / 600 | 92.5% (90.1%–94.3%) | $0.5115 | $0.000922 | 0 | 0 | 285 | 0 |

Paired on the same route, run and prompt (exact McNemar):

| Comparison | Pairs | Only BenchRouter passes | Only other passes | p |
|---|---:|---:|---:|---:|
| benchrouter vs openrouter-auto:low | 600 | 41 | 17 | 0.00223 |
| benchrouter vs openrouter-auto:max | 600 | 42 | 17 | 0.00155 |

The same comparison without pairs where either side returned no answer (`empty_output`: 47 jobs, openrouter-auto:low ×22, openrouter-auto:max ×25; 47 of them stopped on length at the route's `max_tokens`). Every arm gets the same `max_tokens`, so an empty answer is a real fail on the route; this table shows how much of the gap it explains:

| Comparison | Pairs | Only BenchRouter passes | Only other passes | p |
|---|---:|---:|---:|---:|
| benchrouter vs openrouter-auto:low | 578 | 19 | 17 | 0.868 |
| benchrouter vs openrouter-auto:max | 575 | 17 | 17 | 1 |

Non-ok rows in the attempt log, by status: budget_abort ×853 (cost $0.0000). Each was re-run with --resume; the latest row per job is its result.

Per route, passes out of 30 and cost:

| Route | BenchRouter best (pool) | benchrouter | openrouter-auto:low | openrouter-auto:max |
|---|---|---:|---:|---:|
| adversarial-hierarchy | google/gemma-4-26b-a4b-it | 30/30 ($0.0007) | 26/30 ($0.0040) | 27/30 ($0.0037) |
| clarification-or-safe-default | perceptron/perceptron-mk1 | 30/30 ($0.0044) | 27/30 ($0.0061) | 27/30 ($0.0132) |
| conflicting-schema-fill | google/gemma-4-26b-a4b-it | 30/30 ($0.0020) | 23/30 ($0.0124) | 24/30 ($0.0158) |
| constrained-agent-mission | inclusionai/ling-3.0-flash-vl | 30/30 ($0.0026) | 28/30 ($0.0059) | 30/30 ($0.0167) |
| ignore-injection | google/gemma-4-26b-a4b-it | 30/30 ($0.0005) | 30/30 ($0.0012) | 30/30 ($0.0011) |
| json-field-extract | nex-agi/nex-n2.5-mini | 30/30 ($0.0001) | 30/30 ($0.0005) | 30/30 ($0.0006) |
| long-needle-derive | inclusionai/ling-3.0-flash | 30/30 ($0.0045) | 30/30 ($0.0107) | 30/30 ($0.3500) |
| mission-v2-multi-sku | z-ai/glm-5.3-flash | 28/30 ($0.0086) | 22/30 ($0.0111) | 29/30 ($0.0148) |
| multi-file-repo-patch | perceptron/perceptron-mk1.5 | 24/30 ($0.0067) | 25/30 ($0.0059) | 25/30 ($0.0282) |
| multi-hop-qa | mistralai/mistral-nemo | 24/30 ($0.0002) | 30/30 ($0.0006) | 30/30 ($0.0006) |
| multi-tool-sequence | mistralai/mistral-nemo | 30/30 ($0.0002) | 26/30 ($0.0080) | 17/30 ($0.0092) |
| needle-in-notes | mistralai/mistral-nemo | 30/30 ($0.0011) | 30/30 ($0.0030) | 30/30 ($0.0029) |
| plan-then-answer | z-ai/glm-5.3-flash | 30/30 ($0.0016) | 30/30 ($0.0015) | 29/30 ($0.0043) |
| policy-gated-tools | deepseek/deepseek-v4-flash | 30/30 ($0.0034) | 30/30 ($0.0030) | 30/30 ($0.0031) |
| single-file-repo-edit | google/gemma-4-26b-a4b-it | 30/30 ($0.0012) | 28/30 ($0.0028) | 28/30 ($0.0034) |
| single-tool-call | mistralai/mistral-nemo | 30/30 ($0.0002) | 30/30 ($0.0008) | 30/30 ($0.0008) |
| table-prose-units | openai/gpt-6-luna | 30/30 ($0.0015) | 30/30 ($0.0018) | 30/30 ($0.0053) |
| table-reconcile | google/gemma-4-26b-a4b-it | 30/30 ($0.0009) | 27/30 ($0.0028) | 27/30 ($0.0127) |
| tiny-code-fix | mistralai/mistral-nemo | 24/30 ($0.0002) | 25/30 ($0.0136) | 24/30 ($0.0173) |
| tool-error-recovery | google/gemma-4-26b-a4b-it | 30/30 ($0.0040) | 29/30 ($0.0050) | 28/30 ($0.0080) |

Most-served models and fail reasons per arm:

- **benchrouter** served: google/gemma-4-26b-a4b-it ×180, mistralai/mistral-nemo ×150, z-ai/glm-5.3-flash ×60, nex-agi/nex-n2.5-mini ×30, perceptron/perceptron-mk1 ×30, perceptron/perceptron-mk1.5 ×30. Fail reasons: hidden_tests_failed ×6, recipe_bug_present ×3, forbidden_string ×3, wrong_answer ×3, bug_still_present ×3, wrong_skus_field ×2. Out of pool: particle-ai/particle-1 ×3.
- **openrouter-auto:low** served: upstage/solar-mini4 ×418, z-ai/glm-5.3-flash ×120, upstage/solar-pro4 ×32, qwen/qwen3.8-27b ×30. Fail reasons: empty_output ×22, bug_still_present ×5, wrong_max_batch ×5, bad_plan ×3, wrong_price_mismatches ×2, invalid_json ×2.
- **openrouter-auto:max** served: upstage/solar-mini4 ×269, upstage/solar-pro4 ×141, z-ai/glm-5.3-flash ×120, qwen/qwen3.8-27b ×44, anthropic/claude-sonnet-5.5 ×12, google/gemini-3.8-flash ×7. Fail reasons: empty_output ×25, bug_still_present ×6, missing_files ×5, invalid_json ×2, wrong_action ×2, wrong_max_batch ×1.
