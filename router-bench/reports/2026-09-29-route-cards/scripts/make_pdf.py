"""Build the report PDF: cover (overview.png), summary page, one page per card in complexity order."""
import csv, html, subprocess, os
from PIL import Image
from paths import ROOT, CARDS, WORK, LOGO as LOGO_PATH, INTER, MONO, chrome
OUT=str(ROOT)
rows=sorted(csv.DictReader(open(OUT+'/headline_numbers.csv')),key=lambda r:int(r['level']))
e=html.escape
LOGO=f'file://{LOGO_PATH}'
css=r'''
@font-face{font-family:"Inter Tight";src:url("file://__INTER__");font-weight:100 900}
@font-face{font-family:"JetBrains Mono";src:url("file://__MONO__");font-weight:100 900}
@page{size:1200pt 675pt;margin:0}
*{margin:0;padding:0;box-sizing:border-box}
html,body{background:#0d1115;color:#fafafa;font-family:"Inter Tight";-webkit-print-color-adjust:exact;print-color-adjust:exact}
.page{width:1600px;height:900px;position:relative;overflow:hidden;page-break-after:always;background:#0d1115}
.page:last-child{page-break-after:auto}
.glow{position:absolute;left:-260px;top:-320px;width:1200px;height:900px;background:radial-gradient(closest-side,rgba(20,184,166,.11),rgba(20,184,166,0))}
.brand{position:absolute;left:64px;top:48px;display:flex;align-items:center;gap:14px;font-size:22px;font-weight:600;letter-spacing:-.01em}
.brand img{width:38px;height:38px;border-radius:9px}
.kick{position:absolute;right:64px;top:58px;font-family:"JetBrains Mono";font-size:15px;color:#2dd4bf;letter-spacing:.1em;text-transform:uppercase}
.mono{font-family:"JetBrains Mono"}
/* cover */
.cover h1{position:absolute;left:64px;top:112px;font-size:44px;font-weight:600;letter-spacing:-.03em;line-height:1.1;width:1480px}
.cover .sub{position:absolute;left:66px;top:174px;font-family:"JetBrains Mono";font-size:16px;color:#a3a3a3}
.cover .ov{position:absolute;left:221px;top:222px;width:1158px;height:641px;border-radius:12px;border:1px solid #1f2830;overflow:hidden}
.cover .ov img{width:1158px;height:640px;display:block}
.cover .fade{position:absolute;left:0;right:0;bottom:0;height:70px;background:linear-gradient(rgba(13,17,21,0),#0d1115)}
/* summary */
.sum h2{position:absolute;left:64px;top:118px;font-size:40px;font-weight:600;letter-spacing:-.025em;width:1470px;line-height:1.1}
.sum .intro{position:absolute;left:64px;top:178px;width:1470px;font-size:19px;line-height:1.5;color:#a3a3a3}
.sum .intro b{color:#fafafa;font-weight:500}
.stats{position:absolute;left:64px;top:292px;width:680px;display:grid;grid-template-columns:1fr 1fr;gap:18px}
.stat{background:#11161b;border:1px solid #1c232a;border-radius:14px;padding:24px 24px 22px;height:250px;display:flex;flex-direction:column;justify-content:space-between}
.stat .n{font-size:48px;white-space:nowrap;font-weight:600;letter-spacing:-.04em;line-height:1;color:#2dd4bf}
.stat .n.w{color:#fafafa}
.stat .l{font-family:"JetBrains Mono";font-size:13.5px;color:#a3a3a3;line-height:1.45;letter-spacing:.02em}
.stat .l b{color:#fafafa;font-weight:600}
.bul{position:absolute;left:790px;top:292px;width:746px;list-style:none}
.bul li{position:relative;padding:0 0 0 26px;margin:0 0 17px;font-size:18.5px;line-height:1.42;color:#d4d4d4}
.bul li:before{content:"";position:absolute;left:2px;top:10px;width:8px;height:8px;border-radius:2px;background:#14b8a6}
.bul li.m{color:#a3a3a3;font-size:17px}
.bul li.m:before{background:#525252}
.bul b{color:#fafafa;font-weight:600}
.bul .t{color:#2dd4bf;font-weight:600}
.foot{position:absolute;left:64px;right:64px;bottom:34px;display:flex;justify-content:space-between;font-family:"JetBrains Mono";font-size:13px;color:#737373}
/* card */
.card img{position:absolute;left:64px;top:24px;width:1472px;height:828px;border-radius:10px;border:1px solid #1f2830}
.cap{position:absolute;left:66px;right:66px;top:862px;display:flex;justify-content:space-between;font-family:"JetBrains Mono";font-size:14px;color:#737373}
.cap .lv{color:#2dd4bf;font-weight:600;margin-right:14px}
.cap .rt{color:#fafafa}
.cap .pk{color:#a3a3a3} .cap .pk b{color:#2dd4bf;font-weight:500}
'''
css=css.replace('__INTER__',INTER).replace('__MONO__',MONO)
os.makedirs(WORK/'pdfimg',exist_ok=True)
for r in rows:  # card PNGs -> high-quality JPEG to keep the PDF small
    Image.open(CARDS/f"{r['route']}.png").convert('RGB').save(WORK/'pdfimg'/f"{r['route']}.jpg",quality=93,subsampling=0,optimize=True)
pages=[]
pages.append(f'''<div class="page cover"><div class="glow"></div>
<div class="brand"><img src="{LOGO}">BenchRouter</div><div class="kick">Sep 30, 2026</div>
<h1>Task-complexity benchmark: BenchRouter vs a single frontier model</h1>
<div class="sub">BenchRouter's agentic benchmark repository · 20 routes · incumbent x-ai/grok-4.6</div>
<div class="ov"><img src="file://{OUT}/overview.png"></div></div>''')
pages.append(f'''<div class="page sum"><div class="glow"></div>
<div class="brand"><img src="{LOGO}">BenchRouter</div><div class="kick">Summary</div>
<h2>Task-complexity benchmark: BenchRouter vs a single frontier model</h2>
<p class="intro">We put <b>20 agentic LLM tasks</b>, ranked by complexity (json-field-extract up to mission-v2-multi-sku), on BenchRouter's agentic benchmark repository. Each task is its own BenchRouter route with strict evals, and <b>grok-4.6</b> is the incumbent. BenchRouter evaluated <b>13 to 66 candidate models per route</b> and picked a winner with no manual mapping or pinning.</p>
<div class="stats">
 <div class="stat"><div class="n">29×–1,560×</div><div class="l"><b>cheaper per call</b><br>than grok-4.6, same evals passed</div></div>
 <div class="stat"><div class="n w">1.15×–7.5×</div><div class="l"><b>faster at p50</b><br>on every route</div></div>
 <div class="stat"><div class="n w">100/100</div><div class="l"><b>fresh end-to-end live run</b><br>passed, Sep 29, for about $0.004</div></div>
 <div class="stat"><div class="n">20/20</div><div class="l"><b>routes serve BenchRouter's pick</b><br>live check, Sep 29</div></div>
</div>
<ul class="bul">
 <li>On every route, the model BenchRouter picked <b>passes the same evals as grok-4.6</b>.</li>
 <li>The picks are <b>29× to 1,560× cheaper</b> per call and <b>1.15× to 7.5× faster</b> at p50.</li>
 <li>The best case is <b>multi-tool-sequence</b>, where <span class="t">mistral-nemo</span> is <b>1,560× cheaper</b> and <b>7.3× faster</b>.</li>
 <li><b>ignore-injection</b> runs on <span class="t">solar-mini4</span> and is <b>7.5× faster</b>.</li>
 <li>Live check Sep 29: all 20 routes serve BenchRouter's own pick, and a fresh end-to-end run <b>passed 100/100</b> for about $0.004.</li>
 <li>16 dropped tests of new models (voxtral, mimo-v2.5/v2.6-pro, claude-sonnet-5.5) were re-queued. They all finished, and <b>no route's pick changed</b>.</li>
 <li class="m">Issues we found and reported along the way: an init timeout, D1 overload errors, a missing output-headroom warning for reasoning models, and eval previews that stay open after their PR merges.</li>
</ul>
<div class="foot"><span>Per-route numbers: BenchRouter production evals · cost = measured eval cost per call · latency = p50</span><span>2 / {len(rows)+2}</span></div></div>''')
for k,r in enumerate(rows):
    pages.append(f'''<div class="page card"><img src="file://{WORK}/pdfimg/{r['route']}.jpg">
<div class="cap"><span><span class="lv">L{int(r['level']):02d}</span><span class="rt">{e(r['route'])}</span></span><span class="pk">pick <b>{e(r['best'])}</b> · {k+3} / {len(rows)+2}</span></div></div>''')
h=f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{"".join(pages)}</body></html>'
open(WORK/'report.html','w').write(h)

# Chrome prints 1200x675.12pt pages; crop to exactly 1200x675pt to drop a white hairline at the bottom.
raw=WORK/'raw.pdf'; dst=ROOT/'benchrouter-task-complexity-benchmark.pdf'
subprocess.run([chrome(),'--headless=new','--no-sandbox','--disable-gpu','--allow-file-access-from-files','--no-pdf-header-footer',
    f'--print-to-pdf={raw}','--virtual-time-budget=5000',f'file://{WORK}/report.html'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
rd=PdfReader(raw); w=PdfWriter()
for p in rd.pages:
    top=float(p.mediabox.top); box=RectangleObject([0,top-675,1200,top]); p.mediabox=box; p.cropbox=box; w.add_page(p)
w.add_metadata({'/Title':'Task-complexity benchmark: BenchRouter vs a single frontier model','/Author':'BenchRouter'})
w.write(dst); print('wrote',dst,len(rd.pages),'pages')
