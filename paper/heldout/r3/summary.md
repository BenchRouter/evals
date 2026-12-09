# R3: R2 plus the incumbent at minimal reasoning, on the random held-out set

Generated 2026-11-24T21:55:58+00:00. All 400 held-out cases, 3 reps each. Errors (calls that failed after retries) are excluded from pass rates and listed separately.

| Role | Pass / scored | Pass rate | 95% Wilson (per call) | 95% template bootstrap | Templates at 100% | Errors | Mean cost per call |
|---|---:|---:|---:|---:|---:|---:|---:|
| fixed:glm-5.3-flash | 1164 / 1200 | 97.0% | 95.9%–97.8% | 95.1%–98.5% | 33 / 50 | 0 | $0.000036 |
| fixed:mimo-v2.6-flash | 1178 / 1200 | 98.2% | 97.2%–98.8% | 95.8%–99.7% | 43 / 50 | 0 | $0.000029 |
| fixed:gemini-3.5-flash-lite | 1138 / 1200 | 94.8% | 93.4%–95.9% | 90.0%–98.2% | 39 / 50 | 0 | $0.000082 |
| fixed:gemini-3.8-flash-minimal | 1190 / 1200 | 99.2% | 98.5%–99.5% | 98.0%–100.0% | 47 / 50 | 0 | $0.000246 |
| pick | 1190 / 1200 | 99.2% | 98.5%–99.5% | 98.2%–99.8% | 45 / 50 | 0 | $0.000033 |
| incumbent | 1194 / 1200 | 99.5% | 98.9%–99.8% | 98.8%–100.0% | 47 / 50 | 0 | $0.000744 |

Paired against the incumbent on the same case and rep. The call-level test treats 3 reps × 400 cases as independent; the case- and template-clustered tests (sign flips over cases or templates) and the template bootstrap do not, and are the ones to quote:

| Comparison | Pairs | Only role passes | Only incumbent passes | Call-level p | Case-clustered p | Template-clustered p | Templates better / worse | Template sign p | Difference, template bootstrap 95% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fixed:glm-5.3-flash | 1200 | 2 | 32 | 6.9e-08 | < 1e-4 | 0.00025 | 1 / 16 | 0.00027 | -4.0 to -1.2 points |
| fixed:mimo-v2.6-flash | 1200 | 3 | 19 | 0.00086 | 0.0046 | 0.13 | 2 / 6 | 0.29 | -3.2 to -0.1 points |
| fixed:gemini-3.5-flash-lite | 1200 | 3 | 59 | 1.7e-14 | < 1e-4 | 0.0054 | 2 / 11 | 0.022 | -9.6 to -1.3 points |
| fixed:gemini-3.8-flash-minimal | 1200 | 4 | 8 | 0.39 | 0.47 | 0.62 | 1 / 3 | 0.62 | -1.2 to +0.3 points |
| pick | 1200 | 4 | 8 | 0.39 | 0.47 | 0.32 | 1 / 4 | 0.38 | -0.8 to +0.1 points |

Per-task pick paired against each cheap fixed model:

| Comparison | Pairs | Only pick passes | Only fixed passes | Call-level p | Case-clustered p | Template-clustered p | Templates better / worse | Template sign p | Difference, template bootstrap 95% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pick vs fixed:glm-5.3-flash | 1200 | 34 | 8 | 6.9e-05 | 0.0005 | 0.0033 | 15 / 3 | 0.0075 | +0.8 to +3.7 points |
| pick vs fixed:mimo-v2.6-flash | 1200 | 19 | 7 | 0.029 | 0.063 | 0.29 | 6 / 4 | 0.75 | -0.2 to +2.8 points |
| pick vs fixed:gemini-3.5-flash-lite | 1200 | 59 | 7 | 2.4e-11 | < 1e-4 | 0.012 | 10 / 2 | 0.039 | +1.1 to +9.3 points |
| pick vs fixed:gemini-3.8-flash-minimal | 1200 | 9 | 9 | 1 | 1 | 1 | 2 / 4 | 0.69 | -0.8 to +1.1 points |

Per template, passes out of scored calls (errors in brackets):

| Template | fixed:glm-5.3-flash | fixed:mimo-v2.6-flash | fixed:gemini-3.5-flash-lite | fixed:gemini-3.8-flash-minimal | pick | incumbent |
|---|---:|---:|---:|---:|---:|---:|
| address-parsing | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| answerability-qa | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| cart-total | 20/24 | 24/24 | 0/24 | 24/24 | 24/24 | 24/24 |
| code-language-detection | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| commit-message-classification | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| content-moderation | 23/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| contract-clause-classification | 24/24 | 24/24 | 24/24 | 24/24 | 23/24 | 24/24 |
| date-normalization | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| dedupe-match | 24/24 | 24/24 | 21/24 | 24/24 | 22/24 | 24/24 |
| email-needs-reply | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| entity-extraction | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| escalation-decision | 23/24 | 21/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| faq-matching | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| iban-extraction | 23/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| intent-routing | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| invoice-receipt-extraction | 23/24 | 23/24 | 24/24 | 24/24 | 22/24 | 22/24 |
| job-seniority-classification | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| json-repair | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| language-detection | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| lead-scoring | 20/24 | 24/24 | 17/24 | 24/24 | 24/24 | 24/24 |
| log-severity-classification | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| meeting-action-items | 23/24 | 21/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| meeting-extraction | 23/24 | 24/24 | 21/24 | 24/24 | 23/24 | 24/24 |
| money-extraction | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| name-parsing | 24/24 | 24/24 | 22/24 | 24/24 | 24/24 | 24/24 |
| news-topic-classification | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| order-id-extraction | 22/24 | 23/24 | 21/24 | 24/24 | 24/24 | 24/24 |
| phone-e164 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| pii-detection | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| product-categorization | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| prompt-injection-detection | 22/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| release-notes-summary | 15/24 | 12/24 | 20/24 | 20/24 | 20/24 | 21/24 |
| resume-fields | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| review-aspect-classification | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| sales-reply-classification | 23/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| search-query-rewrite | 22/24 | 24/24 | 24/24 | 19/24 | 24/24 | 23/24 |
| sentiment-analysis | 24/24 | 24/24 | 21/24 | 23/24 | 24/24 | 24/24 |
| shipping-address-completeness | 24/24 | 24/24 | 23/24 | 24/24 | 24/24 | 24/24 |
| signup-form-extraction | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| spam-detection | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| sql-query-plan | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| support-reply-summarization | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| survey-theme-classification | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| ticket-triage | 22/24 | 23/24 | 18/24 | 24/24 | 24/24 | 24/24 |
| timezone-conversion | 23/24 | 24/24 | 18/24 | 24/24 | 24/24 | 24/24 |
| tool-call-selection | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| transaction-categorization | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| translation-qa | 24/24 | 23/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| travel-slot-filling | 23/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| unit-conversion | 22/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |

Spend: $1.41 on answers, $0.28 on the judge. 0 call rows ended in an error and were retried on a later pass.
