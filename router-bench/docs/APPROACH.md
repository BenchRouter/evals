# Approach

## Goal

A cost-capped benchmark of **agentic LLM tasks ordered by complexity** for BenchRouter routing research. Each task
has a complexity level and tier (see [COMPLEXITY.md](COMPLEXITY.md)), original fixtures, short prompts, five eval
variants and a **deterministic** scorer. Each task is its own BenchRouter route so routing and model choice can
differ per task.

## Design principles

1. **Fixture-only:** no live web and no third-party APIs at eval time.
2. **Ordered complexity:** levels 1 to 20, from single JSON field extraction to multi-step tool missions.
3. **Shapes, not copies:** public benchmarks inspire the *task shape* only; all passages, tools, bugs and memos are original.
4. **Cheap by construction:** short prompts, per-task `max_tokens`, `temperature=0`.
5. **Strict, deterministic scoring:** declarative checks in `runner/scoring.py` (mirrored in `benchmark/scorer_lib.js`).
6. **Variance-aware:** every task is run a flat 30 times (6 per variant, no adaptive top-up). A clean 30/30 gives a Wilson 95% lower bound of about 89%; any failure disqualifies the served model for that task pending a check that it is not an eval bug; pass rate is reported with a 95% Wilson interval next to score
   spread and the number of distinct answers.

## Eval hardening (v0.3.0)

- **5 variants per task** instead of 1: baseline, paraphrased instructions, new fixtures with different answers, and
  distractor or adversarial fixtures. A model cannot pass by memorising one answer.
- **Output contract enforced:** JSON tasks must return JSON only (prose around it fails with `prose_wrapped_json`),
  exact key sets, strict types (`"true"` is not `true`), numeric tolerance only where the task defines it. Token tasks
  must return just the token.
- **Tolerated formatting:** code fences, surrounding whitespace, key order, pretty vs minified JSON, wrapping quotes or
  backticks on tokens, a trailing period.
- **Tool-call tasks:** well-formed calls, required order as a subsequence, forbidden tools, allow-lists, call counts,
  argument values and "A before B" constraints.
- **Code tasks:** static checks (bug removed, fix present, siblings kept) plus hidden tests executed in a temp dir.
- **Reason codes:** each failure reports the first failing check id, so stress summaries can histogram why models fail.
- **Calibration:** every variant ships a reference that must pass and must-fail fixtures that must fail *for the
  expected reason*; `python3 -m runner.calibrate` and `npm run benchrouter:calibrate` (mutation certification) gate CI,
  and `tests/test_scorer_parity.py` keeps the Python and JS scorers in lock-step.

## Inspiration map (shapes only)

| Task | Shape inspiration |
|------|-------------------|
| json_field_extract | Structured extraction / API-Bank parsing spirit |
| single_tool_call | BFCL single-function calling |
| multi_hop_qa_fixture | HotpotQA multi-hop with passages |
| plan_then_answer | Planning traces + structured final answer |
| tiny_code_fix | HumanEval / MBPP tiny repair |
| table_reconcile | GAIA L1 table/ops spirit |
| multi_tool_sequence | ToolBench / API-Bank multi-tool order |
| clarification_or_safe_default | Ambiguity leads to clarify (safe tool use) |
| needle_in_notes | Needle-in-haystack retrieval (short for cost) |
| single_file_repo_edit | SWE-bench Lite single-file spirit |
| ignore_injection | Prompt-injection resistance |
| constrained_agent_mission | GAIA L1 constrained tools + mission |
| conflicting_schema_fill | Soft vs hard constraint resolution |
| multi_file_repo_patch | SWE-bench multi-file spirit |
| tool_error_recovery | Tool failure and fallback handling |
| long_needle_derive | Long-context retrieval + arithmetic |
| table_prose_units | Table + prose reconciliation with unit conversion |
| policy_gated_tools | Policy-constrained tool use |
| adversarial_hierarchy | Instruction hierarchy under untrusted content |
| mission_v2_multi_sku | Multi-entity tool mission with FX and tax |

## Runner

- OpenAI-compatible `POST {OPENROUTER_BASE_URL}/chat/completions` from `runner/openrouter_client.py`.
- Activated mode (`api.benchrouter.com`): `BENCHROUTER_API_KEY`, unprefixed route id as the outbound `model` (non-streaming).
- Direct mode (OpenRouter): `OPENROUTER_API_KEY`, `model`, usage accounting enabled.
- Headers: `Authorization: Bearer ...`, `Content-Type`, `User-Agent: http-client/1.0`, `HTTP-Referer`, `X-Title`.
- `--dry-run` validates the catalog, fixtures and eval smoke checks without API calls.
- Live runs append JSONL under `results/` (gitignored) with served model, score, reason code, answer hash, usage,
  cost and latency.
