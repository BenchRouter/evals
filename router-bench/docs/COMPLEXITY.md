# Task complexity scale

Every task has a `complexity_level` from 1 (simplest) to 20 (hardest) and a `complexity_tier` that groups four
consecutive levels. Levels are suite-local ordinal labels for intended relative difficulty (more steps, more
constraints, longer context, more adversarial fixtures). They are not transferable ratings, and a higher level does
not promise a lower pass rate for every model; the stress runs (30 per task) measure the actual pass rate per task.

| Tier | Name | Levels | What changes |
|------|------|--------|--------------|
| T1 | Foundational | 1-4 | One extraction, one call, short multi-hop or a two-step plan |
| T2 | Structured | 5-8 | Small code repair, table reconciliation, ordered tool sequences, safe clarification |
| T3 | Robust | 9-12 | Distractor-heavy retrieval, file edits with hidden tests, injection resistance, constrained missions |
| T4 | Advanced | 13-16 | Conflicting constraints, multi-file patches, tool-error recovery, long-context derivation |
| T5 | Frontier | 17-20 | Unit-converting reconciliation, policy-gated tools, instruction hierarchy, multi-SKU missions |

## Legacy mapping

Before v0.3.0 the suite labelled difficulty with Elo-style numbers (900-2800 in 100-point steps). The order is
unchanged; the old label is `800 + 100 x complexity_level`. The legacy field was removed from `task.json`.

| Level | Tier | Tier name | Task | Legacy Elo label |
|------:|------|-----------|------|-----------------:|
| 1 | T1 | Foundational | `json_field_extract` | 900 |
| 2 | T1 | Foundational | `single_tool_call` | 1000 |
| 3 | T1 | Foundational | `multi_hop_qa_fixture` | 1100 |
| 4 | T1 | Foundational | `plan_then_answer` | 1200 |
| 5 | T2 | Structured | `tiny_code_fix` | 1300 |
| 6 | T2 | Structured | `table_reconcile` | 1400 |
| 7 | T2 | Structured | `multi_tool_sequence` | 1500 |
| 8 | T2 | Structured | `clarification_or_safe_default` | 1600 |
| 9 | T3 | Robust | `needle_in_notes` | 1700 |
| 10 | T3 | Robust | `single_file_repo_edit` | 1800 |
| 11 | T3 | Robust | `ignore_injection` | 1900 |
| 12 | T3 | Robust | `constrained_agent_mission` | 2000 |
| 13 | T4 | Advanced | `conflicting_schema_fill` | 2100 |
| 14 | T4 | Advanced | `multi_file_repo_patch` | 2200 |
| 15 | T4 | Advanced | `tool_error_recovery` | 2300 |
| 16 | T4 | Advanced | `long_needle_derive` | 2400 |
| 17 | T5 | Frontier | `table_prose_units` | 2500 |
| 18 | T5 | Frontier | `policy_gated_tools` | 2600 |
| 19 | T5 | Frontier | `adversarial_hierarchy` | 2700 |
| 20 | T5 | Frontier | `mission_v2_multi_sku` | 2800 |
