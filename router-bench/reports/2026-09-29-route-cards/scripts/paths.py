"""Shared paths for the report build. Everything is relative to this folder."""
import os, shutil, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # reports/2026-09-29-route-cards
REPO = ROOT.parents[1]                                   # repo root
DATA = ROOT / 'data'
CARDS = ROOT / 'cards'
ASSETS = ROOT / 'assets'
WORK = ROOT / 'scripts' / '_work'                          # scratch output (gitignored)
TASKS = REPO / 'tasks'
LOGO = ASSETS / 'logo-mark.png'

_CANDIDATES = {
    'Inter Tight': ['/usr/share/fonts/truetype/sand-box/google/Inter Tight/InterTight-VariableFont_wght.ttf'],
    'JetBrains Mono': ['/usr/share/fonts/truetype/sand-box/google/JetBrains Mono/JetBrainsMono-VariableFont_wght.ttf'],
}
_ENV = {'Inter Tight': 'INTER_TIGHT_TTF', 'JetBrains Mono': 'JETBRAINS_MONO_TTF'}

def font(family):
    """Path to a TTF for `family`: env override, known location, then fc-match."""
    p = os.environ.get(_ENV[family])
    if p and Path(p).exists():
        return p
    for c in _CANDIDATES[family]:
        if Path(c).exists():
            return c
    if shutil.which('fc-match'):
        out = subprocess.run(['fc-match', '-f', '%{file}', family], capture_output=True, text=True).stdout.strip()
        if out and family.split()[0].lower() in Path(out).name.lower():
            return out
    raise SystemExit(f'Font "{family}" not found; install it or set {_ENV[family]}=/path/to/font.ttf')

INTER = font('Inter Tight')
MONO = font('JetBrains Mono')

def chrome():
    for b in ('google-chrome', 'chromium', 'chromium-browser'):
        if shutil.which(b):
            return b
    raise SystemExit('Need google-chrome or chromium on PATH')
