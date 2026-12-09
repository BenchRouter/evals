# Cost

## Models

- Incumbent (direct mode and BenchRouter route baseline): OpenRouter `x-ai/grok-4.6`.
- Activated mode: BenchRouter serves each route with the model it selects; the served model and reported cost are
  recorded per call.

Cost per call comes from the reported `usage.cost` when present, else from the public OpenRouter price for the
served model, else from a grok-4.6 estimate ($2 / MTok prompt, $6 / MTok completion).

## Measured

Calibration run on 2026-09-25: every variant once (100 calls) directly against `x-ai/grok-4.6`, 99/100 passed,
**$0.49** reported cost (about $0.0049 per call). The largest prompt is about 26k characters (level 16).

| Run | Calls | Projected cost on the incumbent |
|-----|------:|--------------------------------:|
| Dry run / calibration / unit tests | 0 | $0 |
| One call per task (`run_suite`) | 20 | ~$0.10 |
| Every variant once (`run_suite --all-variants`) | 100 | ~$0.50 |
| Stress, default (`run_stress`, flat `--runs 30`) | 600 | ~$3 |

Cheaper served models under BenchRouter bring the stress cost down. The stress runner takes `--budget-usd` (use 40
as the hard cap) and stops scheduling new calls once reported spend passes it.

## Controls

- Fixture-only context (no web dumps), `temperature=0`, per-task `max_tokens` (2048 to 3600). `x-ai/grok-4.6` reasons before answering and some upstreams count those
  reasoning tokens against `max_tokens`; the earlier 64-900 caps truncated about 27% of calls to empty output
  (`finish_reason=length`) in the first BenchRouter run. Only tokens actually generated are billed, so headroom is free.
- Retries only on transport errors (network, HTTP 429/5xx), max 4 per call with backoff.
- `--rps` and `--concurrency` bound request rate.

## If a task gets expensive

Shorten fixtures first, then reduce `max_tokens`, then tighten the system prompt. Do not add live browsing.
