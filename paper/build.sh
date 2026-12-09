#!/usr/bin/env bash
# Build paper.pdf and paper.docx from paper.md. Needs python3 with markdown, matplotlib, numpy, python-docx and
# pymupdf, Google Chrome, and the agentic benchmark at router-bench/ in the repo root, or at $ROUTER_BENCH (for Figure 3).
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
CHROME=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
export PAPER_FONTS="$PWD/.fonts"

mkdir -p "$PAPER_FONTS"
for spec in inter-tight:400:normal inter-tight:500:normal inter-tight:600:normal inter-tight:700:normal \
  inter-tight:400:italic source-serif-4:400:normal source-serif-4:400:italic source-serif-4:600:normal \
  source-serif-4:600:italic jetbrains-mono:400:normal jetbrains-mono:500:normal; do
  IFS=: read -r fam w st <<< "$spec"
  for sub in latin greek; do
    out="$PAPER_FONTS/$fam-$sub-$w-$st.ttf"
    [ -s "$out" ] || curl -fsSL -o "$out" "https://cdn.jsdelivr.net/fontsource/fonts/$fam@latest/$sub-$w-$st.ttf" || rm -f "$out"
  done
done

(cd analysis && "$PY" figs.py --figure-3)
tmp=$(mktemp -d)
"$PY" analysis/md2html.py paper.md "$tmp/paper.html" "$PAPER_FONTS"
"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer --generate-pdf-document-outline \
  --print-to-pdf="$tmp/paper.pdf" "file://$tmp/paper.html" 2>/dev/null
"$PY" - "$tmp/paper.pdf" paper.pdf <<'EOF'
import sys, pymupdf
d = pymupdf.open(sys.argv[1])
d.set_metadata({'title': open('paper.md').readline().removeprefix('# ').strip(),
                'author': 'Troy Simpson, Nav Patel', 'subject': 'BenchRouter preprint, December 2026',
                'keywords': 'LLM routing, evals, Personal Pareto Frontier, model selection', 'creator': 'BenchRouter'})
d.save(sys.argv[2], garbage=3, deflate=True)
EOF
"$PY" analysis/md2docx.py paper.md paper.docx
rm -rf "$tmp"
echo "built paper.pdf and paper.docx"
