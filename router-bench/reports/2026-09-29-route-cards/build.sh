#!/usr/bin/env bash
# Rebuild cards, overview and PDF from the committed data/ snapshot. No API calls.
set -euo pipefail
cd "$(dirname "$0")/scripts"
python3 make_data.py      # data/catalog_*.json + show_*.json + openrouter_models.json -> data/routes_data.json
python3 render.py         # cards/<route>.png (HTML/SVG rendered by headless Chrome at 2x)
python3 overview.py       # overview.png contact sheet
python3 make_pdf.py       # benchrouter-task-complexity-benchmark.pdf
