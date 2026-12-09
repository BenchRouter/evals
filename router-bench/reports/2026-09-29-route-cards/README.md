# Route results report, Sep 29 2026: BenchRouter picks vs grok-4.6

For each of the 20 routes in this benchmark, this report compares the model BenchRouter picked with the incumbent `x-ai/grok-4.6`. It shows each route's task, the pick, how much cheaper it is per call, how much faster it is at p50 latency, and its pass rate.

- **[benchrouter-task-complexity-benchmark.pdf](benchrouter-task-complexity-benchmark.pdf):** 22 pages (cover, summary, then one card per route, levels 1–20).
- **[overview.png](overview.png):** contact sheet of all 20 cards.
- **[cards/](cards/):** one 2400×1350 PNG per route (`<route-slug>.png`).
- **[headline_numbers.csv](headline_numbers.csv):** the numbers on each card, one row per route.

On every route, the pick passes the same evals as grok-4.6 (5/5, or 12/12 for `clarification-or-safe-default`). Picks are 29× to 1,560× cheaper per call and 1.15× to 7.5× faster at p50.

## Where the numbers come from

All figures come from BenchRouter's **production eval result set** for each route, pulled read-only on 2026-09-29 around 21:00 ET with the BenchRouter CLI (`routes catalog`, `routes show` and `evals list`; raw JSON is in `data/`). No new eval runs were made for this report.

- **Pass rate:** `pass_rate × cases` from the production result set (`view_evidence[production].tests[model]`).
- **Cost per call:** `actual_cost_usd / cases` (measured eval cost, including any prompt caching), shown on the cards per 1M calls.
- **Latency:** the result set's p50 (`avg_latency_ms`, which `evals list` reports as `median_latency_ms`) and p95.
- **Incumbent / pick:** `baseline_model` and `best_model` for each route.
- **Other dots and bars** on the charts are the other candidate models in the same result set (13–66 per route).
- **`list_price_cheaper_x`** in the CSV is a cross-check only: measured tokens × OpenRouter list prices (`data/openrouter_models.json`, trimmed to model id and pricing).
- **Task one-liners and complexity levels** come from `tasks/*/task.json` in this repo.

## Rebuild

Rebuilding from the committed `data/` snapshot makes no API calls:

```bash
pip install pillow pypdf          # Python 3.10+
# also needed: google-chrome or chromium on PATH, and the Inter Tight and JetBrains Mono fonts
# (found via fc-match, or set INTER_TIGHT_TTF / JETBRAINS_MONO_TTF to the .ttf paths)
./build.sh
```

`build.sh` runs these scripts in `scripts/`:

1. `make_data.py` turns the raw JSON into `data/routes_data.json` and `headline_numbers.csv`.
2. `render.py` renders the 20 cards to `cards/` (HTML/SVG from `viz.py` and `common.py`, screenshotted by headless Chrome at 2×).
3. `overview.py` builds `overview.png`.
4. `make_pdf.py` builds the PDF (HTML printed by headless Chrome, cards embedded as quality-93 JPEG, pages cropped to 1200×675 pt with pypdf).

Scratch files go to `scripts/_work/`, which is gitignored.

To refresh the data first, run `BENCHROUTER_ACCOUNT_TOKEN=... ./fetch_data.sh`. This needs the BenchRouter CLI (`@benchrouter/cli`, tested with 0.2.16) and makes read-only calls. The token is read from the environment only and must never be committed. The summary page text in `make_pdf.py` (live-check and re-queue notes) is fixed prose from Sep 29–30, so edit it if you refresh.
