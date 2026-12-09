"""Figures for paper.md, written as SVG (inlined in the PDF) and PNG (for the docx).

Run from paper/analysis after build_parsed.py to make Figures 1 and 2.
Pass --figure-3 to also regenerate Figure 4 (fig3_live) from the live router benchmark.
Fonts come from PAPER_FONTS (default ../.fonts, filled by ../build.sh). No API calls.
"""
import collections
import math
import os
import random
import sys
from pathlib import Path

import matplotlib
import numpy as np

import live_results as live
from stats_v4 import INC, incumbent, load_json, main_matrix, scored_rows

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.transforms import offset_copy

HERE = Path(__file__).resolve().parent
PAPER = HERE.parent
fonts = sorted(Path(os.environ.get('PAPER_FONTS', PAPER / '.fonts')).glob('inter-tight-latin-*.ttf'))
for f in fonts:
    fm.fontManager.addfont(f)
TEAL9, TEAL7, TEAL6, TEAL3, TEAL1 = '#134e4a', '#0f766e', '#0d9488', '#5eead4', '#f0fdfa'
N1, N2, N3, N4, N6, N7, N9 = '#f5f5f5', '#e5e5e5', '#d4d4d4', '#a3a3a3', '#525252', '#404040', '#171717'
AMBER, AMBER8 = '#f59e0b', '#92400e'
plt.rcParams.update({
    'font.family': 'Inter Tight' if fonts else matplotlib.rcParamsDefault['font.family'],
    'font.size': 7, 'svg.fonttype': 'none', 'pdf.fonttype': 42, 'svg.hashsalt': 'benchrouter-preprint', 'axes.edgecolor': N3, 'axes.linewidth': 0.6,
    'axes.labelcolor': N7, 'axes.labelsize': 7, 'xtick.color': N4, 'ytick.color': N4, 'xtick.labelcolor': N6,
    'ytick.labelcolor': N6, 'xtick.labelsize': 6.6, 'ytick.labelsize': 6.6, 'xtick.major.size': 2.5,
    'ytick.major.size': 2.5, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6, 'text.color': N9,
    'legend.fontsize': 6.6, 'legend.frameon': False, 'axes.titlesize': 7.4, 'axes.titleweight': 'semibold',
    'axes.titlelocation': 'left', 'axes.titlepad': 8, 'axes.titlecolor': N9})
W_IN = 6.5


def save(fig, name):
    fig.savefig(PAPER / f'{name}.svg', bbox_inches='tight', pad_inches=0.02, metadata={'Date': None})
    fig.savefig(PAPER / f'{name}.png', dpi=220, bbox_inches='tight', pad_inches=0.04, metadata={'Software': None})
    fig.savefig(PAPER / f'{name}.pdf', bbox_inches='tight', pad_inches=0.02, metadata={'CreationDate': None})
    plt.close(fig)


def clean(ax, grid=True):
    for s in ['top', 'right']: ax.spines[s].set_visible(False)
    if grid: ax.yaxis.grid(True, color=N2, lw=0.5); ax.set_axisbelow(True)


d = load_json(HERE / 'parsed.json')
M = main_matrix(d)
T = sorted(d)
W = {t: d[t]['chain'][0] for t in T}
inc = {t: incumbent(d[t])['cost'] for t in T}
share = {t: W[t]['cost'] / inc[t] * 100 for t in T}
order = sorted(T, key=lambda t: share[t])
NAME = {'xiaomi/mimo-v2.6-flash': 'MiMo V2.6 Flash', 'particle-ai/particle-1': 'Particle-1',
        'deepseek/deepseek-v4.1-flash-1017': 'DeepSeek V4.1 Flash 1017', 'z-ai/glm-5.3-flash': 'GLM 5.3 Flash',
        INC: 'Gemini 3.8 Flash', 'google/gemini-3.5-flash-lite': 'Gemini 3.5 Flash-Lite',
        'anthropic/claude-haiku-5.5': 'Claude Haiku 5.5', 'nex-agi/nex-n2.6': 'Nex N2.6',
        'deepseek/deepseek-v4.1-flash': 'DeepSeek V4.1 Flash', 'meta/muse-ember': 'Muse Ember',
        'tencent/hy4-flash': 'Hy4 Flash', 'thinkingmachines/inkling-2-small': 'Inkling 2 Small'}


def model_name(model):
    return NAME.get(model, model)

# Figure 2 (fig_workflow): BenchRouter offline selection vs. live serving workflow
fig, ax = plt.subplots(figsize=(W_IN, 1.95))
ax.set_xlim(0, 10)
ax.set_ylim(0, 3.0)
ax.axis('off')

# Stage bracket headers
ax.plot([0.12, 7.22], [2.72, 2.72], color=N3, lw=0.7)
ax.text(3.67, 2.82, 'OFFLINE SELECTION (ONE-TIME, AGAINST A FIXED EVAL)', ha='center', va='bottom',
        fontsize=5.9, fontweight='semibold', color=N6)
ax.plot([7.60, 9.88], [2.72, 2.72], color=TEAL6, lw=0.9)
ax.text(8.74, 2.82, 'LIVE TRAFFIC', ha='center', va='bottom',
        fontsize=5.9, fontweight='semibold', color=TEAL7)

boxes = [
    (0.12, 0.88, 2.15, 1.62, N1, N3, N9, N6,
     '1. Route + Fixed Eval',
     'Owner-approved cases\n+ scorer (exact match\nor LLM judge).\nStatic test set.'),
    (2.60, 0.88, 2.15, 1.62, N1, N3, N9, N6,
     '2. Offline Search',
     'Run the same fixed eval\non catalog models priced\nat or below incumbent\nuntil 4 qualify.'),
    (5.08, 0.88, 2.15, 1.62, TEAL1, TEAL6, TEAL9, TEAL7,
     '3. Personal Pareto\nFrontier (PPF)',
     'Cost vs. pass rate on\nthis route’s own tests\n(Figure 3).'),
    (7.60, 0.88, 2.28, 1.62, TEAL7, TEAL7, 'white', '#ccfbf1',
     '4. Serve Best',
     'Route live calls directly\nto best model + ranked\nfallbacks to incumbent.\nNo per-call router.'),
]
for bx, by, bw, bh, fc, ec, tc, bc, heading, body in boxes:
    ax.add_patch(FancyBboxPatch((bx, by), bw, bh, boxstyle='round,pad=0.04,rounding_size=0.10',
                                facecolor=fc, edgecolor=ec, lw=0.9, zorder=2))
    has_two = '\n' in heading
    ax.text(bx + 0.13, by + bh - 0.16, heading, ha='left', va='top',
            fontsize=6.8, fontweight='semibold', color=tc, linespacing=1.18, zorder=3)
    ax.text(bx + 0.13, by + bh - (0.66 if has_two else 0.44), body, ha='left', va='top',
            fontsize=6.0, color=bc, linespacing=1.34, zorder=3)

for x1, x2 in ((2.31, 2.56), (4.79, 5.04), (7.27, 7.56)):
    ax.add_patch(FancyArrowPatch((x1, 1.69), (x2, 1.69), arrowstyle='-|>,head_length=4.2,head_width=2.6',
                                 color=TEAL6 if x2 > 7 else N6, lw=0.95, zorder=3))

# Feedback loop arrow underneath from Serve Best back to Offline Search
ax.plot([8.74, 8.74, 3.67], [0.84, 0.34, 0.34], color=N4, lw=0.8, ls=(0, (3, 2)), zorder=1)
ax.add_patch(FancyArrowPatch((3.67, 0.34), (3.67, 0.85), arrowstyle='-|>,head_length=4.0,head_width=2.5',
                             color=N4, lw=0.8, zorder=2))
ax.text(6.20, 0.14, 'Re-run offline search only when new models arrive or the owner updates the prompt or eval',
        ha='center', va='center', fontsize=5.9, style='italic', color=N6)
save(fig, 'fig_workflow')
print('Figure 2 (fig_workflow): workflow schematic')

# Figure 3 (fig1_ppf): the Personal Pareto Frontier for one route
t = 'pii-detection'
FALLBACK_LABEL_OFFSET = {2: (5, -5), 3: (5, -26), 4: (5, -13)}  # points from each ringed fallback
record = d[t]
chain = record['chain']
baseline = incumbent(record)
rows = scored_rows(record)
n = record['cases']
costs, passed = [row['cost'] for row in rows], [row['k'] for row in rows]
x_lo, x_hi = min(costs) / 1.25, max(costs) * 1.2
y_lo, y_hi = min(passed) - 0.55, n + 0.85
fig, ax = plt.subplots(figsize=(W_IN, 2.6))
front = []
for row in sorted(rows, key=lambda row: (row['cost'], -row['k'])):
    if not front or row['k'] > front[-1][1]:
        front.append((row['cost'], row['k']))
xs, ys = zip(*front, (x_hi, front[-1][1]))
ax.fill_between(xs, ys, y_lo, step='post', color=TEAL1, zorder=0, lw=0)
ax.step(xs, ys, where='post', color=TEAL6, lw=1.3, zorder=1,
        label='Personal Pareto Frontier', solid_joinstyle='miter')
ax.scatter(costs, passed, s=18, color=N4, zorder=2, lw=0)
for row in chain:
    m, k, c, r = (row[key] for key in ('model', 'k', 'cost', 'rank'))
    pctc = c / inc[t] * 100
    if r == 1:
        label = 'Best model and incumbent' if row is baseline else 'Best model'
        ax.scatter(c, k, s=80, color=TEAL7, zorder=4, edgecolor='white', lw=1.1)
        ax.annotate(f'{label} · {model_name(m)}\n{k}/{n} cases · {pctc:.1f}% of incumbent cost', (c, k),
                    xytext=(8, 8), textcoords='offset points', ha='left', fontsize=7.2, color=TEAL7, fontweight='semibold',
                    linespacing=1.35)
    elif row is baseline:
        ax.scatter(c, k, s=46, color=N7, zorder=3, lw=0)
        ax.annotate(f'Incumbent · {model_name(m)}\n{k}/{n} cases · 100% of cost', (c, k), xytext=(-2, -9),
                    textcoords='offset points', ha='right', va='top', fontsize=6.8, color=N7, linespacing=1.35)
    else:
        ax.scatter(c, k, s=34, facecolor='white', edgecolor=TEAL6, lw=1.2, zorder=3)
        # Fallback labels sit below their points, in the empty band under the frontier step, so no label
        # crosses a line or a point. Lower ranks drop further, so their leaders never cross.
        dx, dy = FALLBACK_LABEL_OFFSET[r]
        ax.annotate(f'#{r} {model_name(m)} · {pctc:.1f}%', (c, k), xytext=(dx, dy), textcoords='offset points',
                    ha='left', va='top' if dy > -10 else 'center', fontsize=6.4, color=N6,
                    arrowprops=None if dy > -10 else
                    {'arrowstyle': '-', 'color': N4, 'lw': 0.5, 'relpos': (0, 0.5), 'shrinkA': 0, 'shrinkB': 3})
ax.set_xscale('log')
ax.set_xlim(x_lo, x_hi)
ax.set_ylim(y_lo, y_hi)
ax.xaxis.set_major_locator(matplotlib.ticker.LogLocator(subs=(1, 3)))
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f'${x:g}'))
ax.minorticks_off()
ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True, nbins=5))
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda y, _: f'{y:g}/{n}'))
ax.set_xlabel(f"Cost of one pass over the route's {n} eval cases (USD, log scale)")
ax.set_ylabel('Eval cases passed')
ax.legend(loc='lower right', handlelength=1.6)
clean(ax); save(fig, 'fig1_ppf')
print(f'Figure 3 (fig1_ppf): {t}, {n} cases, {len(rows)} scored rows')
for row in chain:
    print(f"  Chain rank {row['rank']}: {row['model']} / {row['profile']}, "
          f"{row['k']}/{row['n']} passed, ${row['cost']:.6f} ({row['cost'] / inc[t]:.2%} of incumbent)")
print(f'  Frontier (cost, cases passed): {front}')

# Figure 4 (fig2_cost_pass): best-model cost share (a) and pass pattern of six high-coverage models (b), same task order
coverage = collections.Counter(m for rows in M.values() for m in rows)
cols = sorted(coverage, key=lambda model: (-coverage[model], model))[:6]
rowlab = [model_name(m) + (' (incumbent)' if m == INC else '') for m in cols] + ['Best model is another model']
fig, (a, b) = plt.subplots(2, 1, figsize=(W_IN, 4.5), sharex=True, gridspec_kw={'height_ratios': [1.25, 1.15], 'hspace': 0.32})
vals = [share[t] for t in order]; med = float(np.median(vals)); x = np.arange(len(order))
a.bar(x, vals, color=TEAL6, width=0.72, lw=0)
a.axhline(med, color=AMBER, lw=0.9, ls=(0, (4, 2)))
a.annotate(f'median {med:.2f}% of the incumbent’s cost', (0.08, med),
           xycoords=a.get_yaxis_transform(), xytext=(0, 3), textcoords='offset points', color=AMBER8, fontsize=6.6)
for j, fmt in ((0, '.0f'), (-1, '.1f')):
    a.annotate(f'{100 / vals[j]:{fmt}}×', (x[j], max(vals[j], med)), xytext=(0, 2), textcoords='offset points',
               ha='center', fontsize=6.2, color=TEAL7, fontweight='semibold')
a.set_ylim(0, max(vals) * 1.12)
a.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=5))
a.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(100, decimals=0))
a.set_ylabel('Cost vs. incumbent')
a.set_title('a   Pick cost for one pass as a share of the incumbent’s')
clean(a); a.tick_params(axis='x', length=0)
A = np.full((len(cols) + 1, len(order)), np.nan); K = {}
for j, t in enumerate(order):
    for i, m in enumerate(cols):
        if m in M[t]:
            v = M[t][m]; A[i, j] = v['k'] / v['n']; K[(i, j)] = v['n'] - v['k']
    if W[t]['model'] not in cols: A[len(cols), j] = 1.0; K[(len(cols), j)] = 0
cmap = LinearSegmentedColormap.from_list('teal', ['#f0fdfa', '#99f6e4', '#2dd4bf', TEAL6, TEAL7])
cmap.set_bad('white')
b.imshow(np.clip(A, 0.85, 1.0), cmap=cmap, aspect='auto', vmin=0.85, vmax=1.0, interpolation='nearest')
for j, t in enumerate(order):
    for i in range(len(cols) + 1):
        if np.isnan(A[i, j]):
            if i < len(cols): b.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fill=True, color=N2, lw=0))
            continue
        if K[(i, j)]: b.text(j, i, f'−{K[(i, j)]}', ha='center', va='center', fontsize=4.6,
                             color=TEAL9 if A[i, j] < 0.97 else 'white')
    bi = cols.index(W[t]['model']) if W[t]['model'] in cols else len(cols)
    b.add_patch(plt.Rectangle((j - .5, bi - .5), 1, 1, fill=False, ec=AMBER, lw=1.1, zorder=3))
for i in range(1, len(cols) + 1): b.axhline(i - .5, color='white', lw=0.8)
for j in range(1, len(order)): b.axvline(j - .5, color='white', lw=0.5)
b.axhline(len(cols) - .5, color=N3, lw=0.6)
b.set_yticks(range(len(rowlab))); b.set_yticklabels(rowlab, fontsize=6.3); b.tick_params(axis='y', length=0)
b.set_xticks(x); b.set_xticklabels(order, rotation=90, fontsize=5.6); b.tick_params(axis='x', length=0)
for s in b.spines.values(): s.set_visible(False)
b.set_title(f'b   Pass pattern of the {len(cols)} highest-coverage models on the same tasks')
save(fig, 'fig2_cost_pass')
others = collections.Counter(W[t]['model'] for t in T if W[t]['model'] not in cols)
print(f'Figure 4 (fig2_cost_pass): {len(T)} templates, median pick share {med:.4f}%, '
      f'median incumbent / pick ratio {np.median([inc[t] / W[t]["cost"] for t in T]):.4f}x')
print(f'  Main-pass coverage: {[(m, coverage[m]) for m in cols]}')
print(f'  Other picks ({sum(others.values())} templates): {dict(others.most_common())}')

# Figure 1 (fig0_heldout): tasks with every case passed, on selection cases and on held-out cases, against held-out cost per call
R3 = load_json(PAPER / 'heldout' / 'r3' / 'summary.json')['roles']
R3_INC = R3['incumbent']['mean_cost_per_call_usd']
ROWS = [  # role in the held-out run, label, kind, model whose main selection rows count (None: not searched)
    ('incumbent', 'Incumbent, default', 'inc', INC),
    ('fixed:gemini-3.8-flash-minimal', 'Incumbent, minimal reasoning', 'inc', None),
    ('pick', 'Per-task pick', 'pick', 'PICK'),
    ('fixed:mimo-v2.6-flash', 'MiMo V2.6 Flash', 'fixed', 'xiaomi/mimo-v2.6-flash'),
    ('fixed:glm-5.3-flash', 'GLM 5.3 Flash', 'fixed', 'z-ai/glm-5.3-flash'),
    ('fixed:gemini-3.5-flash-lite', 'Gemini 3.5 Flash-Lite', 'fixed', 'google/gemini-3.5-flash-lite')]
LEFT = {'MiMo V2.6 Flash', 'Per-task pick', 'Incumbent, minimal reasoning'}
AT_TOP = {'Per-task pick'}  # label beside the upper mark, clear of other lines


def selection_full(model):
    rows = [W[t] for t in T] if model == 'PICK' else [M[t][model] for t in T if model in M[t]]
    return sum(r['k'] == r['n'] for r in rows), len(rows)


fig, ax = plt.subplots(figsize=(W_IN, 2.25))
colour = {'inc': N6, 'pick': TEAL7, 'fixed': N4}
print('Figure 1: tasks fully passed, selection vs held-out')
for role, label, kind, model in ROWS:
    r, c = R3[role], colour[kind]
    x = r['mean_cost_per_call_usd'] / R3_INC * 100
    held = 100 * r['templates_all_pass'] / r['templates_scored']
    sel = selection_full(model) if model else None
    ys = [held] + ([100 * sel[0] / sel[1]] if sel else [])
    marker, size = ('D', 40) if kind == 'pick' else ('o', 22)
    ax.plot([x, x], [min(ys), max(ys)], color=c, lw=0.8, zorder=2)
    ax.scatter(x, held, s=size, color=c, edgecolor='white', lw=0.6, zorder=3, marker=marker)
    if sel:
        ax.scatter(x, ys[1], s=size, facecolor='white', edgecolor=c, lw=1.0, zorder=3, marker=marker)
    left = label in LEFT
    ax.annotate(label, (x, max(ys) if label in AT_TOP else min(ys)), xytext=(-6 if left else 6, 0), textcoords='offset points', ha='right' if left else 'left',
                va='center', fontsize=6.2, color=TEAL7 if kind == 'pick' else N7, fontweight='semibold' if kind == 'pick' else 'normal')
    print(f"  {label}: cost {x:.1f}% of incumbent; held-out {r['templates_all_pass']}/{r['templates_scored']}"
          + (f'; selection {sel[0]}/{sel[1]}' if sel else ''))
ax.set_xscale('log'); ax.set_xlim(1.2, 170)
ax.set_xticks([3, 5, 10, 20, 50, 100]); ax.set_xticklabels(['3%', '5%', '10%', '20%', '50%', '100%'])
ax.set_ylim(40, 102); ax.set_yticks(range(50, 101, 10)); ax.set_yticklabels([f'{v}%' for v in range(50, 101, 10)])
ax.set_xlabel("Cost per held-out call, as a share of the incumbent's (log scale)")
ax.set_ylabel('Tasks with every case passed')
ax.scatter([], [], s=22, facecolor='white', edgecolor=N6, label='Selection cases (tasks where measured)')
ax.scatter([], [], s=22, color=N6, label='Held-out cases (all 50 tasks)')
ax.legend(loc='lower right')
clean(ax)
save(fig, 'fig0_heldout')

if '--figure-3' not in sys.argv[1:]:
    sys.exit(0)

# Figure 5 (fig3_live): out-of-sample pass rates and misses on new inputs
def route_bootstrap95(jobs, seed=20261106, n_boot=10000):
    by_r = live.by_route(jobs)
    routes_sorted = sorted(by_r)
    route_stats = [(live.totals(by_r[rt]).passed, live.totals(by_r[rt]).calls) for rt in routes_sorted]
    rng = random.Random(seed)
    k_routes = len(route_stats)
    boots = []
    for _ in range(n_boot):
        passed = calls = 0
        for _ in range(k_routes):
            p, c = route_stats[rng.randrange(k_routes)]
            passed += p
            calls += c
        boots.append(passed / calls)
    boots.sort()
    return float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


bench = live.BENCHROUTER
new = live.load_jobs(live.NEW_INPUTS, (bench,))
grok = live.load_jobs(live.GROK_46, (live.GROK_46_ARM,))
no_list = live.load_jobs(live.JEV_NO_LIST, live.JEV_NO_LIST_ARMS)
LIVE_NAME = {
    'deepseek/deepseek-v4-flash': 'DeepSeek V4 Flash',
    'google/gemma-4-26b-a4b-it': 'Gemma 4 26B',
    'inclusionai/ling-3.0-flash': 'Ling 3.0 Flash',
    'inclusionai/ling-3.0-flash-vl': 'Ling 3.0 Flash VL',
    'mistralai/mistral-nemo': 'Mistral Nemo',
    'nex-agi/nex-n2.5-mini': 'Nex N2.5 Mini',
    'openai/gpt-6-luna': 'GPT-6 Luna',
    'perceptron/perceptron-mk1': 'Perceptron Mk1',
    'perceptron/perceptron-mk1.5': 'Perceptron Mk1.5',
    'z-ai/glm-5.3-flash': 'GLM 5.3 Flash',
}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 3.25), gridspec_kw={'width_ratios': [1, 1.1], 'wspace': 0.61})


def live_point(jobs, name, color, marker, offset, align='left', *, x_offset=0, label_below_interval=False):
    row = live.totals(jobs)
    if row.cost_per_pass is None:
        raise ValueError(f'{name} has no passing calls to plot')
    x, y = 1000 * row.cost_per_pass, 100 * row.rate
    lo, hi = route_bootstrap95(jobs)
    # Separate close marks in display space while keeping their measured values.
    position = offset_copy(a1.transData, fig=fig, x=x_offset, units='points')
    a1.errorbar(x, y, yerr=[[max(0.0, y - 100 * lo)], [max(0.0, 100 * hi - y)]], fmt=marker, color=color,
                ms=4.6, capsize=2, lw=0.85, transform=position)
    label_y = 100 * lo if label_below_interval else y
    a1.annotate(name, (x, label_y), xycoords=position, xytext=offset, textcoords='offset points',
                ha=align, va='center', fontsize=6.1, color=color)


live_point(new[bench], 'BenchRouter', TEAL7, 'o', (5, 3))
live_point(grok[live.GROK_46_ARM], 'Grok 4.6', AMBER8, 's', (0, -8), 'center', label_below_interval=True)
for arm, tier, x_offset, (dx, dy, align) in zip(
    live.JEV_NO_LIST_ARMS, live.JEV_TIERS,
    (-4, 4, 4), ((-6, 3, 'right'), (-4, -7, 'right'), (6, 2, 'left')), strict=True,
):
    live_point(no_list[arm], tier, N7, 'D', (dx, dy), align, x_offset=x_offset,
               label_below_interval=tier == 'medium')

a1.set_xscale('log')
a1.set_xlim(0.054, 11)
a1.set_ylim(80, 100.5)
a1.set_xticks([0.1, 0.3, 1, 3, 10], ['$0.10', '$0.30', '$1', '$3', '$10'])
a1.minorticks_off()
a1.set_yticks(range(80, 101, 5), [f'{v}%' for v in range(80, 101, 5)])
a1.set_xlabel('Cost per 1,000 passing calls (log scale)')
a1.set_ylabel('Calls passed')
a1.set_title('a   Pass rate against cost')
a1.plot([], [], 'D', color=N7, ms=3.5, label='Jev Router, own catalog')
a1.legend(loc='lower right', handletextpad=0.2)
clean(a1)

tasks = live.task_specs()
routes = sorted(tasks, key=lambda route: int(tasks[route]['complexity_level']))
new_inputs = new | grok | {arm: no_list[arm] for arm in live.JEV_NO_LIST_ARMS}
by_arm = {arm: live.by_route(jobs) for arm, jobs in new_inputs.items()}
n_arms = len(by_arm)
model_column_x = n_arms - .22
calls_per_route, = {len(jobs) for arms in by_arm.values() for jobs in arms.values()}
for i, route in enumerate(routes):
    for j, arm in enumerate(by_arm.values()):
        slot = live.totals(arm[route])
        missed = slot.calls - slot.passed
        a2.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, lw=0,
                                   color='#ccfbf1' if missed else TEAL6))
        if missed:
            a2.text(j, i, f'−{missed}', ha='center', va='center', fontsize=5.8, color=TEAL9, fontweight='semibold')
    most_served = collections.Counter(
        attempts[-1]['served_model'] for attempts in by_arm[bench][route].values()
        if attempts[-1].get('served_model')
    ).most_common(1)
    most_served = most_served[0][0] if most_served else 'n/a'
    a2.text(model_column_x, i, LIVE_NAME.get(most_served, most_served), va='center', fontsize=6, color=TEAL7)

for j in range(1, n_arms):
    a2.axvline(j - .5, color='white', lw=2 if j == 2 else 0.8)
for i in range(1, len(routes)):
    a2.axhline(i - .5, color='white', lw=0.5)
a2.set_xlim(-0.5, n_arms - 0.5)
a2.set_ylim(len(routes) - 0.5, -0.5)
a2.set_yticks(range(len(routes)))
a2.set_yticklabels(routes, fontsize=5.9)
a2.set_xticks(range(n_arms))
a2.set_xticklabels(('Bench-\nRouter', 'Grok 4.6', *(tier.capitalize() for tier in live.JEV_TIERS)), fontsize=6)
a2.tick_params(length=0)
a2.text(3, -0.061, 'Jev Router, own catalog', transform=a2.get_xaxis_transform(),
        fontsize=6, color=N7, ha='center', va='top')
a2.text(model_column_x, -0.016, 'BenchRouter’s model', transform=a2.get_xaxis_transform(),
        fontsize=6, color=N6, va='top')
for spine in a2.spines.values():
    spine.set_visible(False)
a2.set_title(f'b   Missed calls on new inputs, of {calls_per_route} each')
save(fig, 'fig3_live')
