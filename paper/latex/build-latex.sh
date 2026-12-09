#!/usr/bin/env bash
set -euo pipefail

latex_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
paper_dir="$(dirname -- "$latex_dir")"
build_dir="$(mktemp -d "${TMPDIR:-/tmp}/benchrouter-latex.XXXXXX")"
trap 'rm -rf -- "$build_dir"' EXIT

figures=(fig0_heldout.pdf fig_workflow.pdf fig1_ppf.pdf fig2_cost_pass.pdf fig3_live.png)
mkdir -p "$latex_dir/figures" "$build_dir/figures"
for figure in "${figures[@]}"; do
    cp -- "$paper_dir/$figure" "$latex_dir/figures/$figure"
    cp -- "$latex_dir/figures/$figure" "$build_dir/figures/$figure"
done
cp -- "$latex_dir/main.tex" "$latex_dir/refs.bib" "$build_dir/"

cd -- "$build_dir"
"${TECTONIC:-tectonic}" --keep-intermediates --keep-logs "$@" main.tex
test -s main.log
if grep -Ei 'Warning:.*undefined|Rerun to get cross-references right' main.log; then
    printf '%s\n' 'LaTeX has unresolved references or citations.' >&2
    exit 1
fi
test -s main.bbl
test -s main.pdf

# The arXiv build can use the generated bibliography without running BibTeX.
COPYFILE_DISABLE=1 tar -czf arxiv-upload.tar.gz main.tex main.bbl \
    "${figures[@]/#/figures/}"
mv -- main.bbl "$latex_dir/main.bbl"
mv -- main.pdf "$latex_dir/paper-arxiv.pdf"
mv -- arxiv-upload.tar.gz "$latex_dir/arxiv-upload.tar.gz"
printf 'Built %s and %s\n' "$latex_dir/paper-arxiv.pdf" "$latex_dir/arxiv-upload.tar.gz"
