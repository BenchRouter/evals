# Held-out scores (for paper writing)

- `heldout-scores.md`: per-template summary. `heldout-raw.json`: per-case rows (template, model, case id, pass, reason, output excerpt), total cost, winners.
- `score.py`: script that produced them. It runs each template's winner and the incumbent (`google/gemini-3.8-flash`) once on 8 held-out cases per template.

**How to read these numbers**
- Winners were picked first from late-October search results, not the Nov 2 results: they differ from the Nov 2 picks on 4 templates (`meeting-extraction`, `resume-fields`, `search-query-rewrite`, `tool-call-selection`). The held-out cases were then run once against each already-picked winner and the incumbent.
- The held-out cases were **never used for search, selection, or tuning**.
- Each model ran once per case, so there are no repeated runs.
- 3 templates were **not scored** because of OpenRouter 429 rate limits: `release-notes-summary`, `resume-fields`, `transaction-categorization`.
- 2 expected answers looked questionable here: **invoice-receipt-extraction case 006** and **news case 004**. The blind label audit (`label-audit/report.md`) found both ambiguous, not wrong, and both now accept alternatives.
- This run is superseded by R1 (`r1.py`, results in `r1/`): both pick sets, the incumbent and three cheap fixed models on all 400 held-out cases, 3 reps each, with no errors.

**Reproducing.** `score.py` reads the per-template inputs (`args/`) and the winners list (`v2.md`) from its working directory; neither is committed. The winners it used are recorded in `heldout-raw.json`. It reads the API key from a local env file outside the repo, and no key is stored here. `r1.py` needs only committed inputs: `heldout/*.jsonl`, `templates/*/scorer.json`, `paper/analysis/parsed.json` and `heldout-raw.json`.
