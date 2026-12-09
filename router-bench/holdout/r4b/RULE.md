# R4b rule, as posted before the run

Posted at 2026-11-05T17:03:31Z in a comment on BenchRouter's private review thread, and never edited. The R4b run started at 2026-11-05T17:24:19Z (`results/r4b_20261105T172419Z.jsonl`). Neither this rule nor the prompts were committed or hashed before the run; this file was added afterwards, on 2026-11-07, with the rule word for word:

> **Next: R4b, with the rule fixed before any calls.** Each prompt uses one of the route's eval instructions word for word. Only slot values (field names, ids, names, numbers, the user's question) and attached files change, and the system prompt stays the same. A builder check rebuilds every eval instruction from its template and slots, so wording can't drift. The data instances are new, not reused from R4. It runs the same three arms with a new seed, and results will follow here.

Not in the rule: the prompt count (200, 10 per route), fixed when the prompts were built before the run; and, set at run time, the R4 pool file (`holdout/r4/pools.json`), `--n 30`, and the seed value `20261106`. `results/summary.md` lists the one prompt that breaks the rule (a near-copy of an eval case) and reports the results without it.
