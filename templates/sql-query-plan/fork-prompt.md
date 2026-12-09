# Fork this eval: Text-to-SQL query plan

Paste into ChatGPT, Claude or Cursor with the BenchRouter connector added:

> Use the BenchRouter connector. Call `draft_eval` with name "sql-query-plan", the scorer in
> https://github.com/BenchRouter/evals/blob/main/templates/sql-query-plan/scorer.json
> and the cases in templates/sql-query-plan/cases.jsonl (same repo). Before drafting, replace the
> cases with my own examples below, keeping the exact system prompt and
> response_format my app sends and a reference_output with the exact JSON keys my code reads.
> Set incumbent to the model my app uses today (ask me; leave it out if I have no app).
> Show me the approval card (incumbent, scorer, judge, cost) and do NOT call approve_eval until I say yes.
>
> My examples: <paste 30+ real inputs with the correct answers>

40 synthetic cases.
