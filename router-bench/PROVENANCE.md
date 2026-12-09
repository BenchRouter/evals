# Provenance

This directory is a snapshot of BenchRouter's private agentic benchmark repository, imported so Section 4 of *Your Evals Are All You Need* (and Figure 4 / `fig3_live`) can be recomputed from this repository.

## Source

- Repository: BenchRouter's private agentic benchmark repository
- Commit: `1a4a9d09a02d585ccff2bb72befad43d613528da`
- Commit date: 2026-11-05 12:59:55 America/Toronto
- Subject: `feat: R4b data-only holdout run across all router arms`
- Branch at this commit: `r4b-data-only-holdout`

The tree was exported with `git archive` at that exact commit. No source git history is included.

## Stale branch note

The paper uses commit `1a4a9d0`. The remote branch `r4b-data-only-holdout` later moved and, as of this import (2026-11-20), points at `bd3b1fee8e89aee04e67ab1492e6f1ad4002ebdd` (squash-merged PR #30, 2026-11-06 21:59:25 America/Toronto). That tip has diverged from this snapshot. Do not treat the live branch tip as this tree.

## Why this path

`paper/analysis/figs.py` resolves the live-run data at `$ROUTER_BENCH` or, by default, `../../router-bench` relative to `paper/analysis/` — that is, this directory, `benchrouter-templates/router-bench/`. The October 25 final run used for Figure 4 is at `reports/2026-10-25-router-bench-final/data/`.

## Import notes

- `.github/workflows` from the source repo were renamed to `.github-source/` so they cannot be mistaken for workflows of this repository. (A nested `.github` would not run on GitHub in any case.)
- A secret scan was run before the commit. No live API keys, tokens, private keys, or real `.env` files were found. Placeholder assignments in `.env.example` and test fixtures were left as in the source. Synthetic `account_id` values in the R4 `json_field_extract` holdout fixtures (and the script that generated them) are eval expected-answers, not workspace credentials, and were left intact.

## Supplement (2026-11-23)

Files missing from `1a4a9d0` but cited by the paper, taken from later source commits (byte-identical):

| Path | Source commit | Notes |
| --- | --- | --- |
| `holdout/r4b/RULE.md` | `887dcb4` | Rule as posted before the R4b run. Confirms the new-input run was designed after the reworded run. |
| `holdout/r4/results/instruction-split.{json,md}` | `bd3b1fe` / `887dcb4` (same blobs) | Per-prompt labels. Paper’s “59 reworded” = `close` (32) + `reworded` (27); that pool is 89.8% / 97.7% / 98.3%. |
| `scripts/split_r4_by_instruction.py` | same | Script that produced the split (needs the rest of this tree to re-run). |

