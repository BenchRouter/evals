# Your Evals Are All You Need: data and code

Data, code and build files for the preprint *Your Evals Are All You Need: Per-Task Model Search at a Median 29× Lower Cost, Indistinguishable from the Incumbent on Held-Out Cases* (Troy Simpson, Nav Patel; BenchRouter, version 4, December 2026). The paper is `paper/paper.pdf`.

## Layout

| Path | Contents |
|---|---|
| `templates/` | The 50 synthetic task templates: selection cases and scorers. |
| `heldout/` | The 8 held-out cases per template (400 in total), drawn before the search. |
| `gallery/snapshot-2026-11-18/` | The search results: every model run, its billed cost and its per-case results. |
| `paper/heldout/` | The held-out split (`split.py`) and the held-out runs (`r2.py`, `r3.py` and their results). |
| `router-bench/` | The agentic benchmark for Section 4: 20 routes, prompts, harness and live-call results. |
| `paper/` | The paper source (`paper.md`, `latex/`), figures, and the analysis scripts in `paper/analysis/`. |

## Reproduce the numbers

Python 3.11 or later, with `matplotlib`, `numpy`, `markdown`, `python-docx` and `pymupdf`. No API keys or network access are needed.

```bash
cd paper
python analysis/build_parsed.py      # Sections 2 and 3 inputs
python analysis/stats_v4.py          # Sections 2 and 3 statistics
python analysis/figs.py --figure-3   # Figures 1 to 5
python analysis/check_numbers.py     # checks every number in paper.md against the raw results
```

`check_numbers.py` prints one line per claim and ends with the pass count. `bash build.sh` builds `paper.pdf` and `paper.docx` (needs headless Chrome), and `bash latex/build-latex.sh` builds the LaTeX version.

The live calls in `router-bench/` can be rerun with `router-bench/router_bench/harness.py`. That needs an OpenRouter key and costs money; see `router-bench/README.md`.

## License

MIT. See `LICENSE`.
