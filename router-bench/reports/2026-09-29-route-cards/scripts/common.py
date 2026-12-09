import json, math, html, base64
from paths import INTER, MONO, LOGO as LOGO_PATH
TEAL='#2dd4bf'; TEAL2='#14b8a6'; TEAL3='#0d9488'; INC='#fb923c'; BG='#0d1115'; PANEL='#11161b'
GRID='#1c232a'; AX='#3a444e'; MUT='#737373'; MUT2='#a3a3a3'; WHITE='#fafafa'; DIM='#4b5563'; FAIL='#2a323a'
VW,VH=680,430   # viz svg size

def esc(s): return html.escape(str(s))
def short(m): return m.split('/',1)[1]
def fmt_mult(x):
    return f"{x:,.0f}×" if x>=10 else f"{x:.1f}×"
def per_m(c):  # cost per call -> $ per 1M calls
    v=c*1e6
    if v>=1000: return f"${v:,.0f}"
    if v>=100: return f"${v:.0f}"
    if v>=10: return f"${v:.1f}"
    return f"${v:.2f}"
def sec(ms):
    s=ms/1000
    return f"{s:.1f}s" if s>=10 else f"{s:.2f}s"
def pr(m): return f"{round(m['pass_rate']*m['cases'])}/{m['cases']}"

class Log:
    def __init__(s,d0,d1,r0,r1): s.a,s.b,s.r0,s.r1=math.log10(d0),math.log10(d1),r0,r1
    def __call__(s,v): return s.r0+(math.log10(v)-s.a)/(s.b-s.a)*(s.r1-s.r0)
class Lin:
    def __init__(s,d0,d1,r0,r1): s.d0,s.d1,s.r0,s.r1=d0,d1,r0,r1
    def __call__(s,v): return s.r0+(v-s.d0)/(s.d1-s.d0)*(s.r1-s.r0)

def T(x,y,s,size=12,fill=MUT2,anchor='start',font='mono',weight=400,extra=''):
    fam="JetBrains Mono" if font=='mono' else "Inter Tight"
    return f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" {extra}>{esc(s)}</text>'

def decades(lo,hi):
    out=[];e=math.floor(math.log10(lo))
    while 10**e<=hi*1.0001:
        if 10**e>=lo*0.9999: out.append(10**e)
        e+=1
    return out
def cost_label_m(v):  # v is $/1M calls
    if v>=1000: return f"${v/1000:g}K"
    return f"${v:g}"

def summary(o):
    m={x['model']:x for x in o['models']}
    i=m[o['incumbent']]; b=m[o['best']]
    return i,b,i['cost_call']/b['cost_call'],i['lat_p50']/b['lat_p50']

LOGO='data:image/png;base64,'+base64.b64encode(open(LOGO_PATH,'rb').read()).decode()

def page(o, svg, kicker, summary_line, note=''):
    i,b,cx,lx=summary(o)
    faster = lx>=1
    lat_word = 'faster' if faster else 'slower'
    lat_val = fmt_mult(lx if faster else 1/lx)
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:"Inter Tight";src:url("file://{INTER}");font-weight:100 900}}
@font-face{{font-family:"JetBrains Mono";src:url("file://{MONO}");font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1200px;height:675px;background:{BG};color:{WHITE};font-family:"Inter Tight";overflow:hidden;position:relative}}
.glow{{position:absolute;left:-200px;top:-260px;width:900px;height:700px;background:radial-gradient(closest-side,rgba(20,184,166,.10),rgba(20,184,166,0));pointer-events:none}}
.hdr{{position:absolute;left:44px;top:34px;right:44px;display:flex;align-items:center;justify-content:space-between}}
.brand{{display:flex;align-items:center;gap:11px;font-size:17px;font-weight:600;letter-spacing:-.01em}}
.brand img{{width:30px;height:30px;border-radius:7px}}
.kick{{font-family:"JetBrains Mono";font-size:12.5px;color:{TEAL};letter-spacing:.08em;text-transform:uppercase}}
.title{{position:absolute;left:44px;top:88px;width:1110px}}
.title h1{{font-size:38px;font-weight:600;letter-spacing:-.025em;line-height:1.05}}
.title p{{margin-top:9px;font-size:18px;color:{MUT2};font-weight:400;letter-spacing:-.005em}}
.left{{position:absolute;left:44px;top:196px;width:380px}}
.lbl{{font-family:"JetBrains Mono";font-size:11px;letter-spacing:.12em;color:{MUT};text-transform:uppercase}}
.swap{{margin-top:12px;font-family:"JetBrains Mono";font-size:14.5px;line-height:1.55}}
.swap .from{{color:{MUT2};text-decoration:line-through;text-decoration-color:rgba(251,146,60,.7);text-decoration-thickness:1.5px}}
.swap .arrow{{color:{MUT};margin:0 2px}}
.swap .to{{color:{TEAL};font-weight:600}}
.big{{margin-top:26px;display:flex;flex-direction:column;gap:14px}}
.big .row{{display:flex;align-items:baseline;gap:14px}}
.big .n{{font-size:84px;font-weight:600;letter-spacing:-.045em;line-height:.9;color:{TEAL}}}
.big .n.sm{{font-size:56px;color:{WHITE}}}
.big .n.slow{{color:{INC}}}
.big .w{{font-size:20px;color:{MUT2};font-weight:500}}
.par{{margin-top:26px;display:flex;align-items:center;gap:10px;font-family:"JetBrains Mono";font-size:13px;color:{MUT2}}}
.par b{{color:{WHITE};font-weight:600}}
.chip{{border:1px solid rgba(45,212,191,.45);color:{TEAL};border-radius:999px;padding:3px 10px;font-size:11.5px;letter-spacing:.06em}}
.viz{{position:absolute;left:476px;top:190px;width:{VW}px;height:{VH}px}}
.ftr{{position:absolute;left:44px;right:44px;bottom:24px;display:flex;justify-content:space-between;font-family:"JetBrains Mono";font-size:11px;color:{MUT}}}
</style></head><body><div class="glow"></div>
<div class="hdr"><div class="brand"><img src="{LOGO}">BenchRouter</div><div class="kick">{esc(kicker)}</div></div>
<div class="title"><h1>{esc(o['title'])}</h1><p>{esc(summary_line)}</p></div>
<div class="left">
 <div class="lbl">Incumbent → BenchRouter pick</div>
 <div class="swap"><span class="from">{esc(i['model'])}</span><br><span class="arrow">↳</span> <span class="to">{esc(b['model'])}</span></div>
 <div class="big">
  <div class="row"><span class="n">{fmt_mult(cx)}</span><span class="w">cheaper</span></div>
  <div class="row"><span class="n sm{'' if faster else ' slow'}">{lat_val}</span><span class="w">{lat_word}</span></div>
 </div>
 <div class="par"><span class="chip">QUALITY PARITY</span> pass <b>{pr(i)}</b> → <b>{pr(b)}</b></div>
</div>
<div class="viz">{svg}</div>
<div class="ftr"><span>{per_m(i['cost_call'])} → {per_m(b['cost_call'])} per 1M calls · p50 {sec(i['lat_p50'])} → {sec(b['lat_p50'])}{(' · '+note) if note else ''}</span><span>BenchRouter production evals · 2026-09-29</span></div>
</body></html>'''

def svgwrap(inner):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{VW}" height="{VH}" viewBox="0 0 {VW} {VH}">{inner}</svg>'
