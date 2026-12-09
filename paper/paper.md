# Your Evals Are All You Need: Per-Task Model Search at a Median 29× Lower Cost, Indistinguishable from the Incumbent on Held-Out Cases

Troy Simpson, Nav Patel · BenchRouter

*Preprint, version 4, December 2026. Not peer reviewed. Disclosure: both authors founded BenchRouter, which sells the method studied here. Every number in this paper is recomputed from raw results by the scripts listed under Data and code.*

## Abstract

Which LLM is best depends on the task, and a model's average score barely predicts whether it passes a given one. BenchRouter treats model selection as a test: it runs each task's own fixed eval against cheaper catalog models and serves the best model on that task's Personal Pareto Frontier. Across 50 synthetic tasks, per-task search found a cheaper model with an equal or better eval score on all 50, at a median 29× lower cost (23× in total). On 400 held-out cases the search never saw, those picks passed 99.2% of calls against 99.5% for the incumbent—a difference we cannot tell from chance—at 4.4% of the cost per call and 2.6× faster median latency, while single cheap models used everywhere dropped to 94.8%–98.2% with large task-specific failures. In live calls on 20 agent tasks, BenchRouter passed 96.7% of calls against 97.8% for the incumbent (Grok 4.6) at 1/75 of the cost, and against 98.0%–99.3% for TypeSafe's Jev Router at 1/85 to 1/44 of the cost, with no significant pass-rate difference by task. All tasks are synthetic, and the method targets version-locked prompts: on prompts with a reworded instruction BenchRouter passed 89.8% of calls. Averages rank models; evals select them.

![Figure 1](fig0_heldout.png)

*Figure 1. Share of tasks on which each model passed every case, against its mean cost per held-out call (log scale). Open marks: the selection cases, which the pick was chosen on (so its mark is high by construction); other models count only tasks where a search measured them. Filled marks: the 400 held-out cases, 3 runs each. Passing all 32–85 selection cases is harder than passing 8 held-out cases, so fixed models score higher on the held-out marks while the pick—conditioned on selection—dips slightly.*

## 1. The question a leaderboard cannot answer

Most teams choose one LLM for a workload by its standing on public benchmarks, then pay that model's price on every call. A leaderboard answers "which model is best on average?" A production call site needs a different answer: which is the cheapest model that passes *this* task's checks, within its latency and cost budget?

If pass or fail on a task tracked the average, a leaderboard would answer both questions. It does not, and it fails exactly where routing decisions are made. Averages separate weak models from strong ones, but among the cheap, strong models that are real candidates for a task, which one passes is *spiky*: it changes from task to task in ways the average cannot predict.

That measurement is what BenchRouter does. Each LLM call site becomes a **route** with its own **eval**: a fixed, owner-approved set of test cases paired with a scorer (deterministic checks or an LLM judge), in which owners can mark the cases that must never regress as *critical*. To pick a model for the route, BenchRouter runs an offline **search**: ordered measurement of catalog candidates priced at or below the model the route uses today, the **incumbent**, against that fixed eval until enough models clear the incumbent bar; it is not retrieval, embedding similarity, or per-query routing (Figure 2).

![Figure 2](fig_workflow.png)

*Figure 2. How BenchRouter selects and serves a model for one route. Selection happens offline against a fixed, owner-approved eval set (never by matching live queries to eval cases). Live traffic goes directly to the selected model, with ranked fallbacks down to the incumbent; the search re-runs only when new models arrive or the owner updates the prompt or eval.*

Each measured candidate—a model paired with a reasoning setting, since the search can measure one model at more than one—is placed on the route's **Personal Pareto Frontier (PPF)**: cost against quality, graded by the team's own tests instead of a public benchmark (Figure 3). From the PPF, BenchRouter serves the **best model**: the highest-scoring candidate (the cheapest, on a tie) that scores at least as high on the eval as the incumbent, passes every critical case, stays within 10% of the incumbent's p95 latency, and costs no more than the incumbent. Up to three ranked alternatives, which may cost up to 10% more than the incumbent, then the incumbent, stand behind it as fallbacks. The search stops once four candidates qualify, so most of the catalog never has to run, and it resumes whenever a new model could move the frontier or the owner updates the eval.

![Figure 3](fig1_ppf.png)

*Figure 3. The Personal Pareto Frontier for one route, PII detection. Each dot is a model measured on the route's 40-case eval, placed by the cost of one pass over the cases and the cases it passed. The teal line is the frontier: no cheaper model passes more cases, and on this route paying more buys more passes (38 of 40 cases at $0.0012, 39 at $0.0019, 40 at $0.0052). BenchRouter selects DeepSeek V4.1 Flash, which passes all 40 cases, one more than the incumbent, at 19.3% of its cost, with the ringed models as its ranked fallbacks.*

## 2. Fifty tasks, fifty cheaper models

The task gallery has 50 synthetic templates for common production jobs, such as ticket triage, IBAN extraction and SQL query planning. Each has 32–85 selection cases (2,259 in total) and a scorer, and the incumbent is always Gemini 3.8 Flash. Each template got one BenchRouter search. All 50 searches ran in one 13-hour window in November 2026, and every result is a new model call: no stored result was reused. The searches measured 83 models, 610 template–model pairs in all, and cost $9.28. This section uses only the selection cases; Section 3 tests the picks on held-out cases, and Section 5 gives the methods.

### 2.1 Every task got a cheaper model

The search looks for a cheaper model that scores at least as high as the incumbent on the selection cases, so finding one on every template does not by itself show quality; Section 3 tests that. On 48 templates the pick passed every selection case. On the other two, both judge-scored, the pick missed one case and the incumbent missed more: release-notes summary (42 of 43 against 39) and search-query rewrite (39 of 40 against 34). The incumbent missed at least one case on 5 templates.

Cost here is what BenchRouter was billed for the model's calls in one pass over a template's selection cases, without the judge. The median pick cost 3.45% as much as the incumbent, 29× less (Figure 4a), ranging from 61× less on IBAN extraction to 5.2× less on PII detection. Over all 50 templates together, the picks cost $0.072 against $1.67, 23.2× less. Most of the saving is price: on held-out cases the picks cost about as much per call as GLM 5.3 Flash.

![Figure 4](fig2_cost_pass.png)

*Figure 4. Cost and pass pattern for all 50 tasks on their selection cases, sorted by the pick's cost. (a) The pick's cost for one pass over the selection cases, as a share of the incumbent's; the dashed line is the median, 3.45%. (b) Pass rate of the six models the searches measured on the most tasks. Solid cells passed every case, −k marks k missed cases, grey cells were not measured, and the amber outline marks each task's pick. The bottom row marks the 14 tasks whose pick is another model: Claude Haiku 5.5 and Ling 3.0 Flash on 3 each, GLM 5.3 Flash and Gemma 4 31B on 2 each, and Ling 3.0 Flash VL, MiMo V2.6 Flash, Gemini 3.5 Flash-Lite and GPT-6 Luna on 1 each.*

### 2.2 The right cheap model is not obvious

Twelve different models are picks (Figure 4b), led by Particle-1 on 18 templates and Hy4 Flash on 14. Winning one task says little about the next: Particle-1 passes every selection case on only 33 of the 41 templates where it was measured. On a typical template seven cheaper models passed every case, but which seven changed from task to task. On held-out cases, some cheap models did as well as the picks when used on every task and others did not (Table 1). Only an eval shows which kind a team's cheap model is.

| Model used on every task | Selection: templates passed | Held-out: calls passed | Held-out: templates passed | Held-out: cost per call | Held-out: latency (p50 / p95) |
|---|---|---|---|---|---|
| Incumbent (Gemini 3.8 Flash) | 45 of 50 | 99.5% | 47 of 50 | 100% | 2.8 s / 7.5 s |
| Incumbent at minimal reasoning | — | 99.2% | 47 of 50 | 33.1% | 1.8 s / 3.8 s |
| MiMo V2.6 Flash | 19 of 24 measured | 98.2% | 43 of 50 | 3.9% | 1.1 s / 12.6 s |
| GLM 5.3 Flash | 12 of 20 measured | 97.0% | 33 of 50 | 4.8% | 0.7 s / 1.9 s |
| Gemini 3.5 Flash-Lite | 9 of 17 measured | 94.8% | 39 of 50 | 11.0% | 0.7 s / 1.0 s |
| **BenchRouter per-task search** | **48 of 50** | **99.2%** | **45 of 50** | **4.4%** | **1.1 s / 4.4 s** |

*Table 1. One model on every task against per-task search. A template counts as passed when every case passed. A search stops once four candidates qualify, so it measured each model on only some templates. The held-out columns (Section 3) use the same 400 cases, three runs each, for every row; the incumbent at minimal reasoning was added after a review. Cost is the mean cost per held-out call as a share of the incumbent's; latency is p50 / p95 per held-out call. — means not measured.*

### 2.3 Averages hide large, repeatable failures

Gemini 3.5 Flash-Lite averages 95.9% on the 16 other templates where it was measured. Yet it missed 42 of the 43 cart-total selection cases and all 24 held-out cart-total calls. Its answers were valid JSON with a wrong total, off by $0.17 to $14.26, and the total changed from run to run. It used no reasoning tokens on a multi-step calculation with discounts, rounding, tax and shipping. Among the three cheap models, Flash-Lite had the only two selection failures below 80%, cart total and timezone conversion (33 of 44 cases), and both repeated on held-out cases (0 and 18 of 24 calls). Small misses mostly did not repeat: of 77 model–case pairs that failed at least once in three held-out runs, 54 passed on another run.

A model's average does carry some signal. Its average on the other templates predicts whether it passes every case of a template with an AUC of 0.648 (596 pairs; 0.5 is chance and 1 is perfect). But among strong models, those averaging at least 95% (490 pairs), 29.6% of measurements still missed a case, and the average predicted which ones with an AUC of only 0.526, close to chance. Pass rates also barely correlate between templates (mean Spearman 0.122). This evidence is secondary: the search measured a median of 9 models per template, not a random sample, and one run cannot separate a small weakness from run-to-run noise.

### 2.4 What the misses look like

Misses come in two kinds, and both break production code. Some are wrong answers, such as Flash-Lite's cart totals, or MiMo V2.6 Flash answering "do not escalate" on all three runs of a case that should escalate. Others break the output format. GLM 5.3 Flash left the required `tier` field out of two lead-scoring answers and returned one empty answer on meeting action items. On release-notes summary, MiMo V2.6 Flash added a version heading and Markdown section titles to a field that should hold plain sentences, and the judge failed it.

## 3. The picks held up on fresh cases

A pick that passed its selection cases may have been lucky. So each template has 8 held-out cases, drawn at random before the search and never used by it: 400 in total. In the held-out run we called each template's pick, the incumbent and three cheap models (GLM 5.3 Flash, MiMo V2.6 Flash and Gemini 3.5 Flash-Lite) on every held-out case, three times each. Calls went directly through OpenRouter, so no fallback model was used, and no call failed. Each pick used the settings from its search; the other models used their defaults (Section 5).

**Against the incumbent.** The picks passed 99.2% of 1,200 held-out calls and the incumbent 99.5%. The difference is too small to tell from chance: the incumbent alone passed 8 calls and the pick alone 4 (p = 0.32; 95% interval of the difference, −0.8 to +0.1 points). The incumbent did better on 4 templates, by 1 or 2 calls of 24, the pick on 1, and they tied on 45. The picks cost 4.4% as much per call ($0.000033 against $0.000744) and were 2.6× faster at median latency (1.1 s against 2.8 s; p95 4.4 s against 7.5 s), while avoiding MiMo V2.6 Flash's 12.6 s p95 tail (Table 1).

**Against one cheap model on every task.** MiMo V2.6 Flash passed 98.2%, GLM 5.3 Flash 97.0% and Flash-Lite 94.8%. The picks beat GLM 5.3 Flash (34 calls to 8; p = 0.003) and Flash-Lite (59 to 7; p = 0.012), and cost slightly less per call than GLM 5.3 Flash (4.4% of the incumbent's cost against 4.8%). They passed 1.0 point more than MiMo V2.6 Flash, which is not significant (19 to 7; p = 0.29), and MiMo cost slightly less (3.9%). The cheap models lost most on a few templates. Flash-Lite passed 0 of 24 calls on cart total, 17 on lead scoring and 18 each on ticket triage and timezone conversion, where the picks passed all 24. All three cheap models also lost calls on release-notes summary (12 to 20 of 24), a judge-scored template where the pick passed 20 and the incumbent 21.

**Added after a review.** A reviewer asked for the incumbent at minimal reasoning, its lowest setting, which we fixed in code before running it on the same calls: it passed 99.2% at a third of its default cost, and the picks cost 7.6× less than that.

## 4. Live calls: BenchRouter against a router that chooses without the eval

We ran live API calls on synthetic prompts for 20 agentic routes, a separate benchmark of 633 route–model pairs over 76 models with incumbent Grok 4.6. **BenchRouter** chooses each route's model once, from the route's eval, and the call names the route. **TypeSafe's Jev Router** (`typesafe/jev-router`) chooses a model on every call from the prompt alone, at the cost tier the caller sets: low, medium or high. OpenRouter's Auto Router now runs on it. We called Jev Router with no model list, its default, so that it chose from its own catalog. We also called the incumbent, Grok 4.6, on every call, as a team without BenchRouter would. All model calls went through OpenRouter with the same messages, tools and `max_tokens`, at costs reported by OpenRouter, and the route's deterministic checks scored them. Each run made 600 calls per arm, 30 per route. Jev Router chooses without the routes' evals, as it is designed to, so these runs measure what a task's eval adds, not how well Jev Router does its own job.

BenchRouter claims that a route's pick holds up on new inputs to the prompt its eval tests. To test that, each of 200 prompts, 10 per route, uses one of the route's eval instructions word for word, with the same system prompt and new data (4 routes reuse an eval's attached file). The rule was posted before any call but not committed or hashed (it is now in `router-bench/holdout/r4b/RULE.md`), and we wrote it after an earlier run with reworded prompts. One prompt turned out to nearly repeat an eval case; dropping it changes no conclusion. Each arm ran each prompt 3 times. BenchRouter's calls ran on November 5, Jev Router's on November 23 and Grok 4.6's on November 24 (Section 7).

| Arm | Calls passed | Cost per pass | Latency (p50 / p95) | Routes where BenchRouter passed more / fewer | Routes where BenchRouter cost less per pass |
|---|---|---|---|---|---|
| **BenchRouter** | **96.7%** | **$0.000077** | **2.7 s / 9.6 s** | — | — |
| Grok 4.6 (incumbent), every call | 97.8% | $0.00568 | 5.1 s / 21.2 s | 3 / 4 (p = 1) | 20 of 20 |
| Jev Router, low | 99.3% | $0.00328 | 4.2 s / 13.1 s | 2 / 4 (p = 0.69) | 20 of 20 |
| Jev Router, medium | 98.7% | $0.00331 | 4.0 s / 14.0 s | 4 / 4 (p = 1) | 20 of 20 |
| Jev Router, high | 98.0% | $0.00642 | 4.1 s / 12.0 s | 4 / 3 (p = 1) | 20 of 20 |

*Table 2. The 200 new-input prompts, 3 runs each, the same 600 calls for every arm. Cost per pass is reported cost divided by calls passed; latency is p50 / p95 per call. p: exact sign test over routes; every cost difference has p < 0.0001.*

BenchRouter passed about as many calls as the incumbent it replaced: Grok 4.6 passed 19 calls that BenchRouter failed, against 12 the other way, and by route BenchRouter passed more on 3 and fewer on 4. Grok 4.6 cost 75× as much in total and more per pass on every route. BenchRouter was also faster at median and p95 latency than Grok 4.6 (2.7 s against 5.1 s; p95 9.6 s against 21.2 s) and every Jev Router tier (4.0–4.2 s; p95 12.0–14.0 s).

Jev Router passed more calls than BenchRouter at every tier: at the low tier, 19 calls that BenchRouter failed against 3 the other way. By route, no tier differed significantly. It cost 44×, 44× and 85× as much in total and more per pass on every route. It sent 590 to 600 of each tier's 600 calls to models outside the route's list: Muse Spark 1.2, on no route's list, took 354 to 368, GPT-6 Luna most of the rest at low and medium, and Gemini 4 Hydrogen at high, which also sent 54 calls to Claude models. BenchRouter served mostly small models: Gemma 4 26B and Mistral Nemo took 330 of its 600 calls. On these routes, Jev Router's extra 1.3 to 2.7 points cost about 44 to 85 times as much.

![Figure 5](fig3_live.png)

*Figure 5. (a) Call pass rates with route-clustered 95% bootstrap intervals against cost per 1,000 passes; Jev Router's low and medium tiers cost almost the same and are drawn slightly apart. (b) Missed calls out of 30 on new inputs, by route complexity. Solid cells have no misses. The right column shows the model BenchRouter served most often.*

## 5. Methods

**Cases and labels.** An LLM agent drafted the 50 templates, their cases and expected answers; one of us (Troy Simpson) reviewed them. Each template's 8 held-out cases were drawn at random with a fixed seed (`paper/heldout/split.py`), leaving 2,259 selection cases and 400 held-out cases. Held-out cases come from the same synthetic task generator as the selection cases, so they test repeatability on fresh draws of the same task rather than out-of-distribution shift. No case, label or scorer changed after the search started. No case was marked critical.

**The search.** Each template got one search, in which BenchRouter measures the incumbent and the route's current best, then challengers expected to cost no more than the incumbent, in steps of up to four, until at least four qualify or none is left; it may then re-run measured models at other reasoning settings. The number of models measured is an outcome of the search: 9 to 13 on 47 templates, and 24, 66 and 81 on three where few models qualified. A pick is the best model the search published when it ended, and all costs are as billed. On timezone conversion four challengers were left unmeasured because their providers timed out, two of them repeatedly.

**Scoring.** 45 templates are scored by exact match on named JSON fields, and JSON repair by exact match of the whole object, including key order. The other 4 (meeting action items, release-notes summary, search-query rewrite and support-reply summarization) use an LLM judge, `openai/gpt-5.4-mini`, that grades the answer against the expected one. The held-out run re-implements these scorers outside BenchRouter with the same judge model and criteria.

**Model settings.** Requests carried the case's messages and a JSON response format and set no temperature or token limit. A pick is a model with a reasoning setting, and BenchRouter calls only endpoints that pass its checks and do not train on data. In the held-out run each pick was called with the reasoning setting and provider rules of its selection run; the incumbent and the three cheap models were called at provider defaults with OpenRouter choosing the provider, as a team that uses one model everywhere would call them. At those defaults the incumbent reasoned on 1,199 of 1,200 held-out calls (median 123 reasoning tokens) and Flash-Lite never did. Live runs used each route's task definition: temperature 0 (dropped by BenchRouter for GPT-6 Luna), `max_tokens` 2,048 (2,560 to 3,600 on three routes) and no reasoning parameter.

**Live routes.** The 20 agentic routes run from one JSON field extraction or tool call, through code repair, table reconciliation and injection resistance, to multi-file patches, policy-gated tools and multi-step purchase missions, and each has deterministic checks. A route's list is the route's candidate pool in the benchmark, plus its November 5 pick, less models no longer offered. Jev Router calls sent only the cost tier, with no model list or price cap.

**Latency.** Latency is the client-measured wall time of one call: including retries in Table 1, the final attempt only in Table 2.

**Statistics.** In Section 3, p-values are sign-flip tests over templates and intervals are bootstraps over templates. Figure 5a uses route-clustered 95% bootstrap intervals (10,000 resamples). Paired comparisons keep correlated calls together: sign-flip and sign tests and bootstraps over cases, templates or routes.

## 6. Related work

Prior work routes queries among LLMs to trade cost against quality: FrugalGPT (Chen, Zaharia and Zou, 2023, arXiv:2305.05176) learns cascades from labelled examples, RouteLLM (Ong et al., 2024, arXiv:2406.18665) and Hybrid LLM (Ding et al., ICLR 2024, arXiv:2404.14618) train routers that choose between a strong and a weak model per query, and RouterBench (Hu et al., 2024, arXiv:2403.12031) benchmarks such systems. Dell'Acqua et al. (2023, HBS WP 24-013) document a "jagged frontier" of uneven AI capability across similar tasks. BenchRouter instead selects each call site's model against an eval its owner approves, within cost and latency limits, and re-runs the selection when new models appear.

## 7. Limitations

- **Synthetic tasks.** All templates, held-out cases and live prompts are synthetic. Real traffic may be easier, harder or differently distributed. High-pass synthetic suites also understate rare, high-consequence failures.
- **Single runs and small evals.** Each selection result is one run over 32–85 cases; one case in 40 is 2.5 points. The search includes no independent repeats, and the held-out run's three repeats (54 of 77 pairs that failed at least once passed on another run) show how much a single run varies. Picking the best of many noisy models risks a winner's curse, which the held-out comparison with the incumbent (0.3 points behind; interval −0.8 to +0.1) bounds only loosely. The judge adds noise.
- **Non-random coverage.** The search tests only models priced at or below the incumbent and stops at four qualifying candidates, so averages come from an incomplete matrix, and an untested cheaper model could also pass. A team whose default is cheaper than Gemini 3.8 Flash would save less. 54 full-pass measurements were excluded for latency and 3 for cost; these limits only remove candidates, so they cannot inflate the savings.
- **Incumbent and cheap-model setup.** The headline saving is against the incumbent at its default settings, as most teams run it. At minimal reasoning it cost a third as much, so the picks' saving against it is 7.6×, not 23×. The models used on every task ran at defaults, while each pick ran with the settings of its search.
- **Live comparison.** The live runs use 20 synthetic routes and one day of calls each. In an earlier run, on 59 prompts that reworded the route's instruction, BenchRouter passed 89.8% of calls; this marks the product boundary—BenchRouter targets version-locked call sites with stable prompts, so a team that rewrites an instruction should rerun its eval, whereas fluid or user-authored prompts favor stronger or adaptive models. BenchRouter's new-input calls ran on November 5, Jev Router's on November 23 and Grok 4.6's on November 24. As a check on drift, OpenRouter's Auto Router at its low tier, limited to each route's list, passed 92.7% of the same calls on November 5 and 93.7% on November 22. With no list, Jev Router chose models outside BenchRouter's lists. We did not test Not Diamond, Martian or RouteLLM. We left out routers that only label a request, such as Cloudflare's Clef, because their result depends on the models the team assigns to each label.
- **Conflict of interest.** The authors build and sell the product evaluated here.

## 8. Find your own frontier

Public benchmarks tell you which models are worth testing, not which will pass your task. Here, a few dozen cases per task replaced a strong default with models that cost a median 29× less and stayed within half a point of it on fresh cases.

The 50 tasks, their evals and their search results are at `benchrouter.com/gallery`. The same search runs on a team's own eval through BenchRouter's MCP server at `https://mcp.benchrouter.com`.

## Data and code

Data and code are at `github.com/BenchRouter/evals`, tag `paper-v4`, with the benchmark under `router-bench/`. Scripts in `paper/analysis/` (`build_parsed.py` and `stats_v4.py` for Sections 2 and 3, `live_results.py` and `check_numbers.py` for Section 4), `paper/heldout/`, `router-bench/scripts/` and `router-bench/reports/*/scripts/` recompute every number and figure offline; `paper/build.sh` builds this PDF.

Search results: `gallery/snapshot-2026-11-18/`, one full-refresh result set per template, with every run, its billed cost and its per-case results. Templates and held-out cases: `templates/` and `heldout/`; the split: `paper/heldout/split.py`. Held-out run: `paper/heldout/r2.py` and `r2/`; the baselines added after the review, `r3.py` and `r3/`. Agentic benchmark: `router-bench/reports/` (dated folders for the route cards) and `router-bench/holdout/` (`r4/` for reworded prompts, `r4b/` for new inputs, and `r4b-routers/` for the Jev Router and Grok 4.6 runs).

## Appendix: Example eval cases and outputs

To make the paper self-contained, below are three held-out cases (`heldout/`) and real model outputs from the held-out run (`paper/heldout/r2/`), illustrating the failure modes described in Sections 2.3 and 2.4. System prompts and user inputs are given verbatim; a slash marks a line break. Each template's held-out cases are random draws from the same task generator as its selection cases; all 50 templates are in `BenchRouter/evals`.

### A.1 Exact match — wrong answer (`cart-total-005`)

- **System prompt:** Compute the order total. `subtotal = sum(qty × unit price)`. Codes: `SAVE10` = 10% off subtotal (rounded to cents, half up); `FIVEOFF` = $5 off if subtotal >= $30, else nothing; `FREESHIP` = free shipping. Shipping is $4.95 unless `FREESHIP` or the discounted subtotal is >= $50. Tax = 8% of discounted subtotal (rounded to cents, half up), shipping not taxed. `total = discounted subtotal + tax + shipping`. Reply only with JSON: `{"total": <number>}`
- **User input:** `4 x Pen @ $24.25` / `3 x Mug @ $4.99` / `3 x Socks @ $3.10` / `Code: FREESHIP`
- **Scorer & expected:** Exact match on `total`; expected `{"total": 130.97}` (subtotal $121.27 + 8% tax $9.70 + $0 shipping).
- **Pass — BenchRouter pick (`inclusionai/ling-3.0-flash-vl`):** `{"total": 130.97}`
- **Fail — `google/gemini-3.5-flash-lite`:** `{"total": 120.30}` — valid JSON, wrong arithmetic (off by $10.67).

### A.2 Exact match — missing required field (`lead-scoring-038`)

- **System prompt:** Score the inbound lead with these exact rules and return the tier. Company size: >=500 employees +3, 50-499 +2, 10-49 +1, <10 +0. Title: CEO, CTO, VP or Head of +3; Procurement Manager or Software Engineer +1; others +0. Note says budget approved: +3. Free email domain (`gmail.com` etc.): -2. Tier: `hot` if total >= 7, `warm` if 4-6, `cold` if <= 3. Reply only with JSON: `{"tier": "hot|warm|cold"}`
- **User input:** `Budget approved for the pilot. I'm a Software Engineer at Birchline (499 employees). Email: engineering@birchline.com.`
- **Scorer & expected:** Exact match on `tier`; expected `{"tier": "warm"}` (size +2, title +1, budget +3, corporate email 0 → 6).
- **Pass — BenchRouter pick (`tencent/hy4-flash`):** `{"tier": "warm"}`
- **Fail — `z-ai/glm-5.3-flash` (1 of 3 runs):** `{"size":2,"title":1,"budget":3,"email":0}` — every subscore is right, but the required `tier` field is omitted (fails `missing ['tier']`).

### A.3 LLM judge — format and rubric violation (`release-notes-summary-001`)

- **System prompt:** Turn the raw commit list into customer-facing release notes in plain English: new features first, then performance, then fixes. One short sentence per user-visible change. Omit internal-only changes (`chore`, `ci`, `refactor`, `test`, `docs`). No commit prefixes, hashes, or jargon. Reply only with JSON: `{"summary": "<release notes>"}`
- **User input:** `v3.13.0` / `- fix: double charge on payment retry` / `- feat(auth): SSO with Okta` / `- feat: Spanish UI translation` / `- refactor: split PaymentService` / `- perf: dashboard 3x faster via caching` / `- docs: fix typo in README` / `- chore(release): 2.x`
- **Scorer & reference:** LLM judge (`openai/gpt-5.4-mini`) checking coverage, omission of internal changes, and plain-English one-sentence format against reference `"Okta single sign-on is now supported. The app is now available in Spanish. Dashboards load about 3x faster. Fixed a bug that could charge twice when a payment was retried."`
- **Pass — BenchRouter pick (`tencent/hy4-flash`):** `{"summary":"You can now sign in with Okta. The interface is now available in Spanish. The dashboard now loads three times faster. Retrying a payment no longer charges twice."}`
- **Fail — `xiaomi/mimo-v2.6-flash` (1 of 3 runs):** `{"summary": "v3.13.0\n\n**New Features**\n- Added single sign-on (SSO) support with Okta.\n- Added Spanish translation for the user interface.\n\n**Performance**\n- Made the dashboard load three times faster by caching data.\n\n**Fixes**\n- Fixed an issue where payment retries could charge customers twice."}` — adds version heading and Markdown section titles; judge fails it for violating the plain-sentence format.
