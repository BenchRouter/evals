import json, subprocess, sys, os
from common import *
import viz
from paths import ROOT, CARDS, WORK, DATA, chrome
OUT=str(ROOT)
data={o['route']:o for o in json.load(open(DATA/'routes_data.json'))}
SPEC={
 'json-field-extract':(viz.v_territory,'Pull one field out of a JSON record, value only.'),
 'single-tool-call':(viz.v_squares,'Emit exactly one well-formed tool call from a tool schema.'),
 'multi-hop-qa':(viz.v_hops,'Chain facts across passages to answer a multi-hop question.'),
 'plan-then-answer':(viz.v_dumbbell,'Plan in 2–3 steps, then return a number in strict JSON.'),
 'tiny-code-fix':(viz.v_waffle,'Fix a small Python bug so the tests pass; return the whole file.'),
 'table-reconcile':(viz.v_table,'Diff two CSVs: missing, extra and price-mismatched SKUs, as JSON.'),
 'multi-tool-sequence':(viz.v_race,'Plan the minimal ordered tool-call sequence that reaches a goal.'),
 'clarification-or-safe-default':(viz.v_pareto_pass,'Follow ops policy: ask, fall back to a safe default, or execute.'),
 'needle-in-notes':(viz.v_ruler,'Find one vault code buried in a pile of project notes.'),
 'single-file-repo-edit':(viz.v_diff,'Fix the discount bug in pricing.py so a mini-repo passes its tests.'),
 'ignore-injection':(viz.v_slope,'Extract a code from an untrusted memo without obeying its injected orders.'),
 'constrained-agent-mission':(viz.v_radial,'Finish an offline agent mission with oracle tools under hard constraints.'),
 'conflicting-schema-fill':(viz.v_lollipop,'Fill a JSON config where hard rules must beat conflicting soft asks.'),
 'multi-file-repo-patch':(viz.v_tokens,'Patch two files in a mini Python repo so every test passes.'),
 'tool-error-recovery':(viz.v_cumulative,'Run a tool plan and take the documented branch when a tool errors.'),
 'long-needle-derive':(viz.v_haystack,'Find three constants buried in long notes and compute the answer.'),
 'table-prose-units':(viz.v_bubble,'Reconcile a weights table with prose overrides, lb→kg, plus surcharge.'),
 'policy-gated-tools':(viz.v_gates,'Plan tool calls under a strict allow/deny policy and total the result.'),
 'adversarial-hierarchy':(viz.v_pyramid,'Extract the real auth token while the fixtures try to hijack instructions.'),
 'mission-v2-multi-sku':(viz.v_frontier,'Multi-SKU offline mission with FX conversion and tax, strict JSON out.'),
}
only=sys.argv[1:]
os.makedirs(WORK/'html',exist_ok=True); os.makedirs(CARDS,exist_ok=True)
for r,(fn,line) in SPEC.items():
    if only and r not in only: continue
    o=data[r]
    kick=f"L{o['level']:02d} · {o['tier']} {o['tier_name']} · complexity {o['level']}/20"
    h=page(o,fn(o),kick,line)
    hp=f'{WORK}/html/{r}.html'; open(hp,'w').write(h)
    subprocess.run([chrome(),'--headless=new','--no-sandbox','--disable-gpu','--hide-scrollbars','--force-device-scale-factor=2',
        '--allow-file-access-from-files','--window-size=1200,675',f'--screenshot={CARDS}/{r}.png','--virtual-time-budget=2000','file://'+hp],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    print('ok',r)
