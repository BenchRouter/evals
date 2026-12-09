# Held-out cases

Fresh cases for each of the 50 templates, written for held-out reruns (Nov 2, 2026). These cases are not derived from the cases in `templates/<slug>/cases.jsonl`. None of them matches an existing user input exactly.

- 8 cases per template, 400 in total. Ids are `<slug>-heldout-NNN`.
- Each template keeps its system prompt, `response_format` and scorer (`templates/<slug>/scorer.json`). Only the user content and reference output are new.
- Computed references: cart-total, unit-conversion, timezone-conversion (zoneinfo), lead-scoring, iban-extraction (valid checksums) and phone-e164. All others are hand-labelled.
- Each template has a matching BenchRouter draft eval (route `hosted/<slug>-heldout`). The drafts are not approved.
- Every case with a failing R1 call was regraded in a blind label audit (`paper/heldout/label-audit/`). No reference was wrong; 7 cases that the prompt allows more than one answer for now list them in `accepted_alternatives`, and keep the audit verdict and previous reference under `label_audit`. A field-match scorer passes an output that matches the reference or any alternative; the judge is shown the alternatives too.
