import json
from PIL import Image, ImageDraw, ImageFont
from paths import ROOT, CARDS, DATA, INTER, MONO, LOGO
OUT=str(ROOT)
d=sorted(json.load(open(DATA/'routes_data.json')),key=lambda o:o['level'])
cw,ch,g,top=480,270,28,150; cols,rows=5,4
W=cols*cw+(cols+1)*g; H=top+rows*ch+(rows+1)*g+50
im=Image.new('RGB',(W,H),'#0d1115'); dr=ImageDraw.Draw(im)
inter=INTER
mono=MONO
f1=ImageFont.truetype(inter,52); f1.set_variation_by_axes([640]); f2=ImageFont.truetype(mono,20); f3=ImageFont.truetype(mono,17)
logo=Image.open(LOGO).convert('RGBA').resize((56,56),Image.LANCZOS)
im.paste(logo,(g,44),logo)
dr.text((g+76,40),'grok-4.6 → BenchRouter picks, 20 routes',font=f1,fill='#fafafa')
dr.text((g+78,108),'benchrouter-task-complexity-benchmark · complexity 1–20 · every pick passes the same evals as the incumbent',font=f2,fill='#a3a3a3')
for k,o in enumerate(d):
    r,c=divmod(k,cols); x=g+c*(cw+g); y=top+g+r*(ch+g)
    t=Image.open(f"{CARDS}/{o['route']}.png").convert('RGB').resize((cw,ch),Image.LANCZOS)
    im.paste(t,(x,y)); dr.rounded_rectangle([x-1,y-1,x+cw,y+ch],radius=6,outline='#1f2830',width=2)
dr.text((g,H-50),'Source: BenchRouter production eval evidence (route catalog view) · cost = measured eval cost per call · latency = p50 · 2026-09-29',font=f3,fill='#737373')
im.save(OUT+'/overview.png',optimize=True); print(im.size)
