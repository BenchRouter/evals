# R4: fresh out-of-sample prompts, all arms

Source `r4_20261105T155655Z.jsonl`: 1800 jobs, 1800 rows in the attempt log. Each of the 20 routes ran 10 fresh variants (in no eval) 3 times per arm. A job that never returned an answer counts as a fail for its arm.

| Arm | Pass / jobs | Pass rate (95% Wilson) | Total cost | Cost per pass | Out-of-pool serves | Final errors | Error rows in log | Transport retries |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| benchrouter | 567 / 600 | 94.5% (92.4%–96.1%) | $0.0452 | $0.000080 | 4 | 0 | 0 | 0 |
| openrouter-auto:low | 570 / 600 | 95.0% (93.0%–96.5%) | $0.1052 | $0.000185 | 0 | 0 | 0 | 0 |
| openrouter-auto:max | 559 / 600 | 93.2% (90.9%–94.9%) | $0.3192 | $0.000571 | 0 | 0 | 0 | 0 |

Paired on the same route, run and prompt (exact McNemar):

| Comparison | Pairs | Only BenchRouter passes | Only other passes | p |
|---|---:|---:|---:|---:|
| benchrouter vs openrouter-auto:low | 600 | 22 | 25 | 0.771 |
| benchrouter vs openrouter-auto:max | 600 | 34 | 26 | 0.366 |

The same comparison without pairs where either side returned no answer (`empty_output`: 39 jobs, openrouter-auto:max ×23, openrouter-auto:low ×16; 38 of them stopped on length at the route's `max_tokens`). Every arm gets the same `max_tokens`, so an empty answer is a real fail on the route; this table shows how much of the gap it explains:

| Comparison | Pairs | Only BenchRouter passes | Only other passes | p |
|---|---:|---:|---:|---:|
| benchrouter vs openrouter-auto:low | 584 | 10 | 25 | 0.0167 |
| benchrouter vs openrouter-auto:max | 577 | 15 | 26 | 0.117 |

Per route, passes out of 30 and cost:

| Route | BenchRouter best (pool) | benchrouter | openrouter-auto:low | openrouter-auto:max |
|---|---|---:|---:|---:|
| adversarial-hierarchy | google/gemma-4-26b-a4b-it | 30/30 ($0.0008) | 29/30 ($0.0038) | 29/30 ($0.0036) |
| clarification-or-safe-default | perceptron/perceptron-mk1 | 30/30 ($0.0042) | 27/30 ($0.0076) | 26/30 ($0.0128) |
| conflicting-schema-fill | google/gemma-4-26b-a4b-it | 30/30 ($0.0019) | 27/30 ($0.0090) | 23/30 ($0.0152) |
| constrained-agent-mission | inclusionai/ling-3.0-flash-vl | 30/30 ($0.0027) | 29/30 ($0.0059) | 28/30 ($0.0227) |
| ignore-injection | google/gemma-4-26b-a4b-it | 30/30 ($0.0005) | 30/30 ($0.0010) | 29/30 ($0.0009) |
| json-field-extract | nex-agi/nex-n2.5-mini | 27/30 ($0.0001) | 30/30 ($0.0005) | 30/30 ($0.0005) |
| long-needle-derive | inclusionai/ling-3.0-flash | 30/30 ($0.0047) | 30/30 ($0.0103) | 30/30 ($0.1362) |
| mission-v2-multi-sku | z-ai/glm-5.3-flash | 24/30 ($0.0077) | 22/30 ($0.0112) | 27/30 ($0.0133) |
| multi-file-repo-patch | perceptron/perceptron-mk1.5 | 18/30 ($0.0076) | 22/30 ($0.0137) | 18/30 ($0.0432) |
| multi-hop-qa | mistralai/mistral-nemo | 28/30 ($0.0002) | 30/30 ($0.0006) | 30/30 ($0.0005) |
| multi-tool-sequence | mistralai/mistral-nemo | 30/30 ($0.0002) | 28/30 ($0.0065) | 24/30 ($0.0071) |
| needle-in-notes | mistralai/mistral-nemo | 30/30 ($0.0012) | 30/30 ($0.0030) | 30/30 ($0.0028) |
| plan-then-answer | z-ai/glm-5.3-flash | 30/30 ($0.0014) | 30/30 ($0.0034) | 29/30 ($0.0063) |
| policy-gated-tools | deepseek/deepseek-v4-flash | 30/30 ($0.0036) | 30/30 ($0.0027) | 30/30 ($0.0031) |
| single-file-repo-edit | google/gemma-4-26b-a4b-it | 30/30 ($0.0014) | 29/30 ($0.0016) | 28/30 ($0.0016) |
| single-tool-call | mistralai/mistral-nemo | 30/30 ($0.0002) | 30/30 ($0.0008) | 30/30 ($0.0007) |
| table-prose-units | openai/gpt-6-luna | 30/30 ($0.0016) | 28/30 ($0.0044) | 29/30 ($0.0093) |
| table-reconcile | google/gemma-4-26b-a4b-it | 29/30 ($0.0010) | 29/30 ($0.0032) | 29/30 ($0.0108) |
| tiny-code-fix | mistralai/mistral-nemo | 21/30 ($0.0001) | 30/30 ($0.0112) | 30/30 ($0.0163) |
| tool-error-recovery | google/gemma-4-26b-a4b-it | 30/30 ($0.0040) | 30/30 ($0.0048) | 30/30 ($0.0123) |

Most-served models and fail reasons per arm:

- **benchrouter** served: google/gemma-4-26b-a4b-it ×180, mistralai/mistral-nemo ×150, z-ai/glm-5.3-flash ×60, nex-agi/nex-n2.5-mini ×30, perceptron/perceptron-mk1 ×30, perceptron/perceptron-mk1.5 ×30. Fail reasons: bug_still_present ×9, wrong_skus_field ×6, missing_files ×6, wrong_answer ×5, scores_bug_present ×3, convert_bug_present ×3. Out of pool: particle-ai/particle-1 ×4.
- **openrouter-auto:low** served: upstage/solar-mini4 ×400, z-ai/glm-5.3-flash ×120, upstage/solar-pro4 ×48, qwen/qwen3.8-27b ×30, openai/gpt-6-luna-pro ×1, deepseek/deepseek-v4.1-flash-1017 ×1. Fail reasons: empty_output ×16, wrong_max_batch ×3, invalid_json ×3, hidden_tests_failed ×2, wrong_action ×1, wrong_price_mismatches ×1.
- **openrouter-auto:max** served: upstage/solar-mini4 ×269, upstage/solar-pro4 ×144, z-ai/glm-5.3-flash ×120, qwen/qwen3.8-27b ×42, openai/gpt-6.1-sol ×19, google/gemini-3.8-flash ×6. Fail reasons: empty_output ×23, invalid_json ×4, wrong_action ×3, bug_still_present ×2, wrong_final_gbp ×2, wrong_max_batch ×2.
