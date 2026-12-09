# R4 split by instruction (exploratory)

The instruction is the first paragraph of the user message. Numbers, file names and ids are masked, and the result is compared with every eval variant's instruction on the same route (difflib ratio). A prompt with the route's system prompt is "same-instruction" at ratio >= 0.9, "close" at >= 0.7, and "reworded" otherwise. This was chosen after R4 ran, so it is exploratory; R4b is the test whose rule was fixed before it ran. A stricter word-for-word matcher (scripts/r4b_frames.py) puts 134 prompts in the first class instead of 141.

| Class | Prompts | benchrouter | openrouter-auto:low | openrouter-auto:max |
|---|---:|---:|---:|---:|
| same-instruction | 141 | 408/423 (96.5%) | 397/423 (93.9%) | 385/423 (91.0%) |
| close | 32 | 86/96 (89.6%) | 96/96 (100.0%) | 96/96 (100.0%) |
| reworded | 27 | 73/81 (90.1%) | 77/81 (95.1%) | 78/81 (96.3%) |

| Class | Comparison | Only BenchRouter / only other | Call-level p | Prompt-clustered p | Routes better / worse / tied |
|---|---|---:|---:|---:|---:|
| same-instruction | benchrouter vs openrouter-auto:low | 19 / 8 | 0.052 | 0.14 | 8 / 2 / 9 |
| same-instruction | benchrouter vs openrouter-auto:max | 33 / 10 | 0.00061 | 0.012 | 9 / 2 / 8 |
| close | benchrouter vs openrouter-auto:low | 0 / 10 | 0.002 | 0.13 | 0 / 3 / 8 |
| close | benchrouter vs openrouter-auto:max | 0 / 10 | 0.002 | 0.13 | 0 / 3 / 8 |
| reworded | benchrouter vs openrouter-auto:low | 3 / 7 | 0.34 | 0.62 | 1 / 3 / 11 |
| reworded | benchrouter vs openrouter-auto:max | 1 / 6 | 0.12 | 0.38 | 1 / 3 / 11 |
