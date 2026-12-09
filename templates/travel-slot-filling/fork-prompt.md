# Fork this eval: Flight search slot filling

Paste into ChatGPT, Claude or Cursor with the BenchRouter connector added:

> Use the BenchRouter connector. Call `draft_eval` with name "travel-slot-filling", the scorer in
> https://github.com/BenchRouter/evals/blob/main/templates/travel-slot-filling/scorer.json
> and the cases in templates/travel-slot-filling/cases.jsonl (same repo). Before drafting, replace the
> cases with my own examples below, keeping the exact system prompt and
> response_format my app sends and a reference_output with the exact JSON keys my code reads.
> Set incumbent to the model my app uses today (ask me; leave it out if I have no app).
> Show me the approval card (incumbent, scorer, judge, cost) and do NOT call approve_eval until I say yes.
>
> My examples: <paste 30+ real inputs with the correct answers>

43 synthetic cases.
