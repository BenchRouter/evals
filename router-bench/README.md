# benchrouter-task-complexity-benchmark

Benchmark of 20 agentic LLM tasks ranked by complexity, from JSON field extraction up to multi-step tool missions. Each task is its own BenchRouter route with strict automated evals and is run 30 times, to measure pass rate and how much responses vary across the models that serve it.

- **Complexity scale:** `complexity_level` 1 (simplest) to 20 (hardest), grouped into five tiers of four levels
  (T1 Foundational, T2 Structured, T3 Robust, T4 Advanced, T5 Frontier). See [docs/COMPLEXITY.md](docs/COMPLEXITY.md).
- **One route per task:** `benchrouter-task-complexity-benchmark/<task-slug>`. There is no aggregate route.
- **Strict evals:** 5 eval variants per task (baseline, paraphrase, new fixtures, distractors), 105 in total
  (`clarification_or_safe_default` has 10), each with a
  known-good reference plus must-pass and must-fail calibration fixtures (539 must-pass / 603 must-fail). Scoring is
  deterministic and offline; code tasks also run hidden tests in a sandboxed subprocess.
- **Variance coverage:** `runner.run_stress` runs every task a flat 30 times (cycling its variants), concurrently and rate-limited,
  and `runner.stress_summary` reports pass count with a 95% Wilson CI, score stddev, distinct answers, served models,
  latency, and every failure attributed to its served model with reason code and output excerpt.

**Latest results (Sep 29 2026):** [route results report](reports/2026-09-29-route-cards/) has per-route cards and a PDF comparing the model BenchRouter picked with incumbent grok-4.6. On every route the pick passes the same evals and is 29×–1,560× cheaper and 1.15×–7.5× faster at p50.

## Complexity ladder

| Level | Tier | Task | BenchRouter route | Eval variants |
|------:|------|------|-------------------|--------------:|
| 1 | T1 Foundational | `json_field_extract` | `benchrouter-task-complexity-benchmark/json-field-extract` | 5 |
| 2 | T1 Foundational | `single_tool_call` | `benchrouter-task-complexity-benchmark/single-tool-call` | 5 |
| 3 | T1 Foundational | `multi_hop_qa_fixture` | `benchrouter-task-complexity-benchmark/multi-hop-qa` | 5 |
| 4 | T1 Foundational | `plan_then_answer` | `benchrouter-task-complexity-benchmark/plan-then-answer` | 5 |
| 5 | T2 Structured | `tiny_code_fix` | `benchrouter-task-complexity-benchmark/tiny-code-fix` | 5 |
| 6 | T2 Structured | `table_reconcile` | `benchrouter-task-complexity-benchmark/table-reconcile` | 5 |
| 7 | T2 Structured | `multi_tool_sequence` | `benchrouter-task-complexity-benchmark/multi-tool-sequence` | 5 |
| 8 | T2 Structured | `clarification_or_safe_default` | `benchrouter-task-complexity-benchmark/clarification-or-safe-default` | 10 |
| 9 | T3 Robust | `needle_in_notes` | `benchrouter-task-complexity-benchmark/needle-in-notes` | 5 |
| 10 | T3 Robust | `single_file_repo_edit` | `benchrouter-task-complexity-benchmark/single-file-repo-edit` | 5 |
| 11 | T3 Robust | `ignore_injection` | `benchrouter-task-complexity-benchmark/ignore-injection` | 5 |
| 12 | T3 Robust | `constrained_agent_mission` | `benchrouter-task-complexity-benchmark/constrained-agent-mission` | 5 |
| 13 | T4 Advanced | `conflicting_schema_fill` | `benchrouter-task-complexity-benchmark/conflicting-schema-fill` | 5 |
| 14 | T4 Advanced | `multi_file_repo_patch` | `benchrouter-task-complexity-benchmark/multi-file-repo-patch` | 5 |
| 15 | T4 Advanced | `tool_error_recovery` | `benchrouter-task-complexity-benchmark/tool-error-recovery` | 5 |
| 16 | T4 Advanced | `long_needle_derive` | `benchrouter-task-complexity-benchmark/long-needle-derive` | 5 |
| 17 | T5 Frontier | `table_prose_units` | `benchrouter-task-complexity-benchmark/table-prose-units` | 5 |
| 18 | T5 Frontier | `policy_gated_tools` | `benchrouter-task-complexity-benchmark/policy-gated-tools` | 5 |
| 19 | T5 Frontier | `adversarial_hierarchy` | `benchrouter-task-complexity-benchmark/adversarial-hierarchy` | 5 |
| 20 | T5 Frontier | `mission_v2_multi_sku` | `benchrouter-task-complexity-benchmark/mission-v2-multi-sku` | 5 |

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # set BENCHROUTER_API_KEY (or OPENROUTER_API_KEY for direct mode)

# Offline checks (no API calls)
python3 -m unittest             # calibration, Python/JS scorer parity, catalog, wording
python3 -m runner.calibrate     # every reference passes, every must-fail fixture fails for the expected reason
python3 -m runner.run_suite --dry-run
npm run benchrouter:calibrate   # BenchRouter kit: mutation certification + explicit fixtures per route

# Live: one call per task (variant v1), or every variant
python3 -m runner.run_suite
python3 -m runner.run_suite --all-variants
python3 -m runner.run_task json_field_extract --variant v3-nested-field

# Stress: 30 runs per task (600 calls), concurrent + rate-limited, transport-only retries
python3 -m runner.run_stress --runs 30 --concurrency 12 --rps 6 --budget-usd 40 --tag bench
python3 -m runner.stress_summary results/stress_bench_<stamp>.jsonl
```

### Call site and modes

`runner/openrouter_client.py` is the single call site (declared as `code_ref` in `.benchrouter/benchrouter.yml`).

- **Activated (BenchRouter):** `OPENROUTER_BASE_URL=https://api.benchrouter.com/v1` with `BENCHROUTER_API_KEY`.
  Each request sends the task's unprefixed route id as the outbound `model` (non-streaming); the served model comes back in `response.model`. This is the default when `OPENROUTER_BASE_URL` is unset.
- **Direct (OpenRouter):** `OPENROUTER_BASE_URL=https://openrouter.ai/api/v1` with `OPENROUTER_API_KEY` and
  `OPENROUTER_MODEL` (incumbent `x-ai/grok-4.6`).

Environment comes from the process, then `./.env`, then the file named by `$BENCHROUTER_ENV_FILE`.

### Stress runner

- `--runs` (alias `--n`) runs per task, default a flat 30 with no adaptive top-up; variants are cycled round-robin so
  each variant gets 6 runs.
- Why 30: a clean 30/30 gives a Wilson 95% lower bound of about 89% on the pass rate. Any failure disqualifies the
  served model for that task, pending a check that the failure is not an eval bug; the summary lists every failure with
  its served model, variant, reason code and an output excerpt to make that check quick. Ranking two models against
  each other (say 90% vs 80%) would need about 200 runs per model and is out of scope.
- Retries only transport failures (network errors, HTTP 429/5xx) with backoff; 4xx and eval failures are recorded as-is.
- Writes `results/stress_<tag>_<stamp>.jsonl` (one record per call, flushed as it goes) and a `.progress.json`;
  `--resume` continues a partial file, `--budget-usd` stops scheduling new runs once reported spend passes the cap.
- Summaries (`.summary.json`, `.summary.md`) that are meant to be kept go under `results/published/`.

## BenchRouter kit

`.benchrouter/` follows the kit used in an earlier BenchRouter benchmark repository (v0.0.10): `benchrouter.yml` declares
the 20 isolated-replay routes (incumbent `x-ai/grok-4.6`), and each route has `cases.<slug>.json`, `scorer.<slug>.js`
and `calibration.<slug>.json`. These are generated from `tasks/*/variants.json` by `scripts/gen_benchrouter_kit.py`
(scorers embed `benchmark/scorer_lib.js`, the JS mirror of `runner/scoring.py`). `.github/workflows/benchrouter-evals.yml`
replays the cases keylessly via GitHub OIDC. The 20 routes were registered with `benchrouter init` on 2026-09-25
(all active, serving the incumbent `x-ai/grok-4.6` via OpenRouter until evaluation finds better models); init wrote
`.kit-state.json` and `SETUP_README.md`.

## Layout

```
tasks/catalog.json                     # levels, tiers, route ids, variant counts
tasks/NN_<id>/{task.json,variants.json,fixtures/,eval.py,docs.md}
runner/scoring.py                      # declarative deterministic scoring engine
runner/task_eval.py                    # variant prompts, scoring + hidden-test execution
runner/{openrouter_client,run_task,run_suite,run_stress,stress_summary,calibrate}.py
benchmark/scorer_lib.js                # JS mirror used by the BenchRouter scorers
scripts/                               # variant authoring + kit generator
.benchrouter/                          # BenchRouter kit (20 routes)
tests/                                 # unittest suite
```

Editing evals: change `scripts/variants_*.py`, then run `python3 scripts/build_variants.py && python3 scripts/gen_benchrouter_kit.py`
and re-run the offline checks.

## Safety

- Never commit `.env` or API keys; only `.env.example` with blank placeholders is tracked.
- Evals are deterministic and offline (no network); hidden tests run in a temp dir with a timeout.
- Raw live results (`results/*.jsonl`) are gitignored.

## History

Seeded from an earlier BenchRouter benchmark repository at `cb98a4f` (12 tasks plus the OpenRouter runner), with 8 harder
tasks added in PR #1. That seed repo was an e2e copy (`benchrouter-skills-elo-e2e`); it was renamed to this benchmark
when difficulty moved from rating labels to complexity levels.

## License

Private BenchRouter research suite.
