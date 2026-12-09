from common import *
import math, zlib

PASS='#8b98a5'
def split(o):
    ms=o['models']; inc=o['incumbent']; best=o['best']
    return ms,[m for m in ms if m['pass_rate']>=1],inc,best
def col(m,o,passc=PASS,failc=DIM):
    if m['model']==o['best']: return TEAL
    if m['model']==o['incumbent']: return INC
    return passc if m['pass_rate']>=1 else failc
def legend(x,y,items):
    s='';cx=x
    for c,label,kind in items:
        if kind=='hollow': s+=f'<circle cx="{cx+5}" cy="{y-4}" r="4" fill="none" stroke="{c}" stroke-width="1.4"/>'
        else: s+=f'<circle cx="{cx+5}" cy="{y-4}" r="4.5" fill="{c}"/>'
        s+=T(cx+15,y,label,10.5,MUT); cx+=15+len(label)*6.6+18
    return s
def xaxis_log(sc,lo,hi,y,x0,x1,fmt=cost_label_m,title='',ty=None):
    s=f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{AX}"/>'
    for v in decades(lo,hi):
        x=sc(v); s+=f'<line x1="{x:.1f}" y1="{y}" x2="{x:.1f}" y2="{y+5}" stroke="{AX}"/>'+T(x,y+19,fmt(v),10.5,MUT,'middle')
    if title: s+=T(x1,ty or y-8,title,10.5,MUT,'end')
    return s
def star(cx,cy,r,fill):
    pts=[]
    for k in range(10):
        a=-math.pi/2+k*math.pi/5; rr=r if k%2==0 else r*0.45
        pts.append(f"{cx+rr*math.cos(a):.1f},{cy+rr*math.sin(a):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'
def lab(x,y,text,c,anchor='start',size=12,weight=600):
    return T(x,y,text,size,c,anchor,'mono',weight,f'stroke="{BG}" stroke-width="4" stroke-linejoin="round" paint-order="stroke"')
def sub(x,y,text,c=MUT2,anchor='start',size=10.5):
    return T(x,y,text,size,c,anchor,'mono',400,f'stroke="{BG}" stroke-width="4" stroke-linejoin="round" paint-order="stroke"')
def halo(x,y,r,c):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r+7}" fill="{c}" opacity=".13"/><circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{c}" stroke="{BG}" stroke-width="2"/>'

# 1. Pareto scatter cost vs pass rate (clarification)
def v_pareto_pass(o):
    ms,ps,inc,best=split(o); L,R,Tp,B=58,20,26,380
    cs=[m['cost_call']*1e6 for m in ms]; lo,hi=min(cs)/1.6,max(cs)*1.6
    X=Log(lo,hi,L,VW-R); Y=Lin(0,1,B,Tp)
    s=''
    for p in (0,.25,.5,.75,1):
        s+=f'<line x1="{L}" y1="{Y(p):.1f}" x2="{VW-R}" y2="{Y(p):.1f}" stroke="{GRID}"/>'+T(L-10,Y(p)+4,f"{int(p*100)}%",10.5,MUT,'end')
    b=[m for m in ms if m['model']==best][0]; bx=X(b['cost_call']*1e6)
    s+=f'<rect x="{bx:.1f}" y="{Tp-8}" width="{VW-R-bx:.1f}" height="{B-Tp+8}" fill="{TEAL}" opacity=".07"/>'
    s+=f'<path d="M{bx:.1f},{B} L{bx:.1f},{Y(1):.1f} L{VW-R},{Y(1):.1f}" fill="none" stroke="{TEAL}" stroke-width="1.6" stroke-dasharray="4 4"/>'
    s+=T(VW-R-10,B-12,'every model here costs more, scores no higher',10.5,TEAL,'end')
    # frontier among all
    srt=sorted(ms,key=lambda m:(m['cost_call'],-m['pass_rate'])); fr=[];bestp=-1
    for m in srt:
        if m['pass_rate']>bestp: fr.append(m); bestp=m['pass_rate']
    d=''
    for k,m in enumerate(fr):
        x,y=X(m['cost_call']*1e6),Y(m['pass_rate'])
        d+=(f'M{x:.1f},{y:.1f}' if k==0 else f' L{x:.1f},{prev:.1f} L{x:.1f},{y:.1f}'); prev=y
    s+=f'<path d="{d}" fill="none" stroke="{MUT2}" stroke-width="1.2" stroke-dasharray="1 3" stroke-linecap="round"/>'
    for m in ms:
        if m['model'] in (inc,best): continue
        x,y=X(m['cost_call']*1e6),Y(m['pass_rate'])
        s+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{PASS if m["pass_rate"]>=1 else "#56616c"}" opacity=".85"/>'
    i=[m for m in ms if m['model']==inc][0]
    ix,iy=X(i['cost_call']*1e6),Y(1); s+=halo(ix,iy,7,INC)+lab(ix,iy-18,'grok-4.6',INC,'middle')
    s+=halo(bx,Y(1),8,TEAL)+lab(bx,Y(1)-18,short(best),TEAL,'middle')
    s+=xaxis_log(X,lo,hi,B,L,VW-R)+T(L,B+40,'cost per 1M calls →',10.5,MUT)+T(L-44,Tp-12,'pass rate',10.5,MUT)
    s+=T(VW-R,B+40,f'{len(ms)} models evaluated · dotted = Pareto frontier',10.5,MUT,'end')
    return svgwrap(s)

# 2. radial (json-field-extract)
def v_radial(o):
    ms,ps,inc,best=split(o); cx,cy=300,212; r0,r1=44,200
    cs=[m['cost_call']*1e6 for m in ms]; lo,hi=min(cs)/1.5,max(cs)*1.25
    Rr=Log(lo,hi,r0,r1); s=''
    for v in decades(lo,hi):
        r=Rr(v); s+=f'<circle cx="{cx}" cy="{cy}" r="{r:.1f}" fill="none" stroke="{GRID}" stroke-width="1.2"/>'+T(cx+r*0.707+4,cy+r*0.707+12,cost_label_m(v),10,MUT)
    srt=sorted(ms,key=lambda m:m['cost_call']); n=len(srt)
    for k,m in enumerate(srt):
        a=-math.pi/2+ (k+0.5)/n*2*math.pi
        r=Rr(m['cost_call']*1e6); x,y=cx+r*math.cos(a),cy+r*math.sin(a)
        c=col(m,o,PASS,'#3b444d'); w=2.6 if c in (TEAL,INC) else 1.1
        s+=f'<line x1="{cx+r0*0.55*math.cos(a):.1f}" y1="{cy+r0*0.55*math.sin(a):.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="{w}" opacity="{1 if c in (TEAL,INC) else .5}" stroke-linecap="round"/>'
        if c in (TEAL,INC):
            s+=halo(x,y,7,c)
            name='grok-4.6' if c==INC else short(best)
            anchor='start' if math.cos(a)>=0 else 'end'; dx=16 if anchor=='start' else -16
            s+=lab(x+dx,y+4,name,c,anchor)+sub(x+dx,y+20,per_m(m['cost_call'])+' / 1M',MUT2,anchor)
        else: s+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{3.4 if m["pass_rate"]>=1 else 2.6}" fill="{c}"/>'
    s+=f'<circle cx="{cx}" cy="{cy}" r="4" fill="{TEAL}"/>'
    s+=T(VW-6,30,'distance from center',10.5,MUT,'end')+T(VW-6,46,'= cost per 1M calls',10.5,MUT,'end')
    s+=T(VW-6,VH-24,f'all {n} evaluated models',10.5,MUT,'end')+T(VW-6,VH-8,f'light = passed 5/5 ({sum(1 for m in ms if m["pass_rate"]>=1)} of {n})',10.5,MUT,'end')
    return svgwrap(s)

# 3. nested squares (single-tool-call)
def v_squares(o):
    ms,ps,inc,best=split(o); x0,y0=40,410; S=380
    ci=[m for m in ms if m['model']==inc][0]['cost_call']
    s=''
    for m in sorted(ps,key=lambda m:-m['cost_call']):
        side=S*math.sqrt(m['cost_call']/ci); c=col(m,o)
        if m['model']==inc: s+=f'<rect x="{x0}" y="{y0-side:.1f}" width="{side:.1f}" height="{side:.1f}" fill="{INC}" fill-opacity=".08" stroke="{INC}" stroke-width="2" rx="3"/>'
        elif m['model']==best: s+=f'<rect x="{x0}" y="{y0-side:.1f}" width="{side:.1f}" height="{side:.1f}" fill="{TEAL}" rx="1.5"/>'; bs=side
        else: s+=f'<rect x="{x0}" y="{y0-side:.1f}" width="{side:.1f}" height="{side:.1f}" fill="none" stroke="{PASS}" stroke-opacity=".35" stroke-width="1"/>'
    s+=lab(x0+S-12,y0-S+26,'grok-4.6',INC,'end',13)+T(x0+S-12,y0-S+44,per_m(ci)+' / 1M calls',10.5,MUT2,'end')
    b=[m for m in ms if m['model']==best][0]
    s+=f'<path d="M{x0+bs+3:.1f},{y0-bs/2:.1f} C {x0+120},{y0-20} {x0+200},{y0-60} {x0+S+26},{y0-80}" fill="none" stroke="{TEAL}" stroke-width="1.3"/>'
    s+=lab(x0+S+32,y0-84,short(best),TEAL,'start',13)+T(x0+S+32,y0-66,per_m(b['cost_call'])+' / 1M calls',10.5,MUT2)
    s+=T(x0+S+32,40,'square area = cost per call',10.5,MUT)
    s+=T(x0+S+32,58,f'faint outlines: other {len(ps)-2} models',10.5,MUT)+T(x0+S+32,74,'that also passed 5/5',10.5,MUT)
    return svgwrap(s)

# 4. decade hops (multi-hop-qa)
def v_hops(o):
    ms,ps,inc,best=split(o); L,R,base=30,30,330
    cs=[m['cost_call']*1e6 for m in ms]; lo,hi=min(cs)/1.8,max(cs)*1.8
    X=Log(lo,hi,L,VW-R); s=''
    s+=xaxis_log(X,lo,hi,base,L,VW-R)
    i=[m for m in ms if m['model']==inc][0]; b=[m for m in ms if m['model']==best][0]
    ci,cb=i['cost_call']*1e6,b['cost_call']*1e6
    pts=[ci]; v=ci
    while v/10>cb: v/=10; pts.append(v)
    pts.append(cb)
    for k in range(len(pts)-1):
        x1,x2=X(pts[k]),X(pts[k+1]); h=(x1-x2)*0.62; mx=(x1+x2)/2
        full=pts[k]/pts[k+1]
        s+=f'<path d="M{x1:.1f},{base} Q{mx:.1f},{base-2*h:.1f} {x2:.1f},{base}" fill="none" stroke="{TEAL}" stroke-width="2.2" opacity="{1-0.12*k}"/>'
        s+=T(mx,base-h-10,f'÷{full:.0f}' if full>=9.5 else f'÷{full:.1f}',13,TEAL,'middle','mono',600)
    for m in ms:
        if m['model'] in (inc,best): continue
        x=X(m['cost_call']*1e6); s+=f'<line x1="{x:.1f}" y1="{base-7}" x2="{x:.1f}" y2="{base+0}" stroke="{PASS}" stroke-width="2" opacity=".7"/>'
    s+=halo(X(ci),base,8,INC)+lab(X(ci),base+50,'grok-4.6',INC,'middle')+T(X(ci),base+66,per_m(i['cost_call']),10.5,MUT2,'middle')
    s+=halo(X(cb),base,8,TEAL)+lab(X(cb),base+50,short(best),TEAL,'middle')+T(X(cb),base+66,per_m(b['cost_call']),10.5,MUT2,'middle')
    s+=T(VW-R,24,'cost per 1M calls · each hop = one order of magnitude',10.5,MUT,'end')
    s+=T(VW-R,40,f'ticks: the other {len(ms)-2} models (all {len(ms)} passed 5/5)',10.5,MUT,'end')
    return svgwrap(s)

# 5. dumbbell latency p50-p95 (plan-then-answer)
def v_dumbbell(o):
    ms,ps,inc,best=split(o); rows=sorted(ps,key=lambda m:m['cost_call'])
    L=190; R=92; top=34; rh=(VH-top-34)/len(rows)
    mx=max(m['lat_p95'] for m in rows)*1.05; X=Lin(0,mx,L,VW-R); s=''
    for t in range(0,int(mx/1000)+1,2):
        x=X(t*1000); s+=f'<line x1="{x:.1f}" y1="{top-6}" x2="{x:.1f}" y2="{VH-30}" stroke="{GRID}"/>'+T(x,VH-14,f'{t}s',10.5,MUT,'middle')
    s+=T(L,16,'latency  ● p50 — p95',10.5,MUT)+T(VW-4,16,'$ / 1M calls',10.5,MUT,'end')
    for k,m in enumerate(rows):
        y=top+rh*(k+.5); c=col(m,o); hl=c in (TEAL,INC)
        if hl: s+=f'<rect x="0" y="{y-rh/2+1:.1f}" width="{VW}" height="{rh-2:.1f}" fill="{c}" opacity=".07" rx="4"/>'
        s+=T(L-12,y+4,'grok-4.6' if m['model']==inc else short(m['model'])[:24],11,c if hl else MUT2,'end','mono',600 if hl else 400)
        x1,x2=X(m['lat_p50']),X(m['lat_p95'])
        s+=f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="{3 if hl else 2}" opacity="{1 if hl else .45}" stroke-linecap="round"/>'
        s+=f'<circle cx="{x1:.1f}" cy="{y:.1f}" r="{5 if hl else 3.8}" fill="{c}"/><circle cx="{x2:.1f}" cy="{y:.1f}" r="{3.2 if hl else 2.6}" fill="{BG}" stroke="{c}" stroke-width="1.5"/>'
        s+=T(VW-4,y+4,per_m(m['cost_call']),11,c if hl else MUT2,'end','mono',600 if hl else 400)
    return svgwrap(s)

# 6. waffle (tiny-code-fix)
def v_waffle(o):
    ms,ps,inc,best=split(o); i,b,cx,lx=summary(o); n=int(round(cx))
    S=176; x0,y0=24,130; s=''
    s+=f'<rect x="{x0}" y="{y0}" width="{S}" height="{S}" rx="6" fill="{INC}"/>'
    s+=lab(x0+S/2,y0-18,'1 call',INC,'middle',14)+T(x0+S/2,y0+S+28,'grok-4.6',11,INC,'middle','mono',600)
    s+=T(x0+S+34,y0+S/2+10,'=',30,MUT2,'middle','sans',300)
    cols=22; rows=math.ceil(n/cols); pitch=min(19.5,(VW-(x0+S+64)-10)/cols); cell=pitch*0.78
    gx=x0+S+64; gy=y0+S/2-rows*pitch/2
    for k in range(n):
        r,c=divmod(k,cols); s+=f'<rect x="{gx+c*pitch:.1f}" y="{gy+r*pitch:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="1.6" fill="{TEAL}" opacity="{0.95 if k else 1}"/>'
    s+=lab(gx+cols*pitch/2,gy-18,f'{n} calls',TEAL,'middle',14)+T(gx+cols*pitch/2,gy+rows*pitch+24,short(best),11,TEAL,'middle','mono',600)
    s+=T(VW/2,VH-20,f'same dollars · {per_m(i["cost_call"])} vs {per_m(b["cost_call"])} per 1M calls',10.5,MUT,'middle')
    return svgwrap(s)

# 7. heat table (table-reconcile)
def v_table(o):
    ms,ps,inc,best=split(o); rows=sorted(ps,key=lambda m:m['cost_call'])
    colsx=[8,250,340,470,580]; heads=['model','pass','$ / 1M calls','p50','p95']
    top=40; rh=(VH-top-8)/len(rows); s=''
    for x,h in zip(colsx,heads): s+=T(x+(0 if h=='model' else 0),24,h.upper(),10,MUT,'start','mono',500,'letter-spacing="1"')
    cl=[m['cost_call'] for m in rows]; lo,hi=math.log10(min(cl)),math.log10(max(cl))
    ll=[m['lat_p50'] for m in rows]; lh=[m['lat_p95'] for m in rows]
    for k,m in enumerate(rows):
        y=top+rh*k; c=col(m,o); hl=c in (TEAL,INC)
        if k%2==0: s+=f'<rect x="0" y="{y:.1f}" width="{VW}" height="{rh:.1f}" fill="#12181e"/>'
        if hl: s+=f'<rect x="0.75" y="{y+0.75:.1f}" width="{VW-1.5}" height="{rh-1.5:.1f}" fill="none" stroke="{c}" stroke-width="1.5" rx="3"/>'
        ty=y+rh/2+4
        s+=T(colsx[0]+6,ty,'x-ai/grok-4.6' if m['model']==inc else m['model'][:30],11,c if hl else MUT2,'start','mono',600 if hl else 400)
        s+=T(colsx[1],ty,pr(m),11,WHITE if hl else MUT2)
        f=(math.log10(m['cost_call'])-lo)/(hi-lo) if hi>lo else 0
        s+=f'<rect x="{colsx[2]-4}" y="{y+3:.1f}" width="{112*(0.08+0.92*f):.1f}" height="{rh-6:.1f}" rx="2" fill="{INC if f>0.9 else TEAL3}" opacity="{0.25+0.55*f:.2f}"/>'
        s+=T(colsx[2]+2,ty,per_m(m['cost_call']),11,WHITE)
        for j,key,arr in ((3,'lat_p50',ll),(4,'lat_p95',lh)):
            g=(m[key]-min(arr))/(max(arr)-min(arr)) if max(arr)>min(arr) else 0
            s+=f'<rect x="{colsx[j]-4}" y="{y+3:.1f}" width="{80*(0.1+0.9*g):.1f}" height="{rh-6:.1f}" rx="2" fill="#475569" opacity="{0.2+0.5*g:.2f}"/>'
            s+=T(colsx[j]+2,ty,sec(m[key]),11,WHITE if hl else MUT2)
    return svgwrap(s)

# 8. bar race latency (multi-tool-sequence)
def v_race(o):
    ms,ps,inc,best=split(o); rows=sorted(ps,key=lambda m:m['lat_p50'])
    L=160; R=70; top=36; rh=(VH-top-34)/len(rows); mx=max(m['lat_p95'] for m in rows)
    X=Lin(0,mx,L,VW-R); s=''
    for t in range(0,int(mx/1000)+1,10):
        x=X(t*1000); s+=f'<line x1="{x:.1f}" y1="{top-6}" x2="{x:.1f}" y2="{VH-30}" stroke="{GRID}"/>'+T(x,VH-12,f'{t}s',10.5,MUT,'middle')
    s+=T(L,16,'time to finish the tool plan · bar = p50, whisker = p95',10.5,MUT)
    for k,m in enumerate(rows):
        y=top+rh*k+rh*0.2; h=rh*0.6; c=col(m,o); hl=c in (TEAL,INC)
        s+=T(L-12,y+h/2+4,'grok-4.6' if m['model']==inc else short(m['model'])[:22],11,c if hl else MUT2,'end','mono',600 if hl else 400)
        w=X(m['lat_p50'])-L
        s+=f'<line x1="{L+w:.1f}" y1="{y+h/2:.1f}" x2="{X(m["lat_p95"]):.1f}" y2="{y+h/2:.1f}" stroke="{c}" stroke-width="1.3" opacity=".5"/>'
        s+=f'<line x1="{X(m["lat_p95"]):.1f}" y1="{y+h/2-4:.1f}" x2="{X(m["lat_p95"]):.1f}" y2="{y+h/2+4:.1f}" stroke="{c}" stroke-width="1.3" opacity=".5"/>'
        s+=f'<rect x="{L}" y="{y:.1f}" width="{max(w,2):.1f}" height="{h:.1f}" rx="{h/2:.1f}" fill="{c}" opacity="{1 if hl else .55}"/>'
        s+=T(L+w+(8 if m['lat_p95']-m['lat_p50']<mx*0.08 else 8),y-3 if False else y+h/2+4,'' ,11,MUT2)
        tx=X(m['lat_p95'])+8
        s+=T(tx,y+h/2+4,sec(m['lat_p50']),11,c if hl else MUT2,'start','mono',600 if hl else 400)
    return svgwrap(s)

# 9. log ruler (needle-in-notes)
def v_ruler(o):
    ms,ps,inc,best=split(o); i,b,cx,lx=summary(o); L,R=36,36; s=''
    cs=[m['cost_call']*1e6 for m in ms]; lo,hi=min(cs)/2,max(cs)*2; X=Log(lo,hi,L,VW-R); y=150
    s+=T(L,40,'COST PER 1M CALLS',10.5,MUT,'start','mono',500,'letter-spacing="1"')
    s+=f'<rect x="{L}" y="{y-26}" width="{VW-L-R}" height="52" rx="6" fill="#141a20" stroke="{GRID}"/>'
    for v in decades(lo,hi):
        for k in range(1,10):
            vv=v*k
            if lo<=vv<=hi: xx=X(vv); s+=f'<line x1="{xx:.1f}" y1="{y-26}" x2="{xx:.1f}" y2="{y-26+(16 if k==1 else 7)}" stroke="{AX if k>1 else MUT}"/>'
        s+=T(X(v),y+44,cost_label_m(v),10.5,MUT,'middle')
    for m in ms:
        if m['model'] in (inc,best): continue
        xx=X(m['cost_call']*1e6); s+=f'<line x1="{xx:.1f}" y1="{y-4}" x2="{xx:.1f}" y2="{y+18}" stroke="{PASS if m["pass_rate"]>=1 else DIM}" stroke-width="2" opacity=".8"/>'
    xi,xb=X(i['cost_call']*1e6),X(b['cost_call']*1e6)
    for xx,c in ((xi,INC),(xb,TEAL)): s+=f'<line x1="{xx:.1f}" y1="{y-26}" x2="{xx:.1f}" y2="{y+26}" stroke="{c}" stroke-width="3"/>'
    s+=f'<path d="M{xb:.1f},{y-36} L{xb:.1f},{y-44} L{xi:.1f},{y-44} L{xi:.1f},{y-36}" fill="none" stroke="{TEAL}" stroke-width="1.4"/>'+T((xb+xi)/2,y-52,f'{cx:.0f}× cheaper',13,TEAL,'middle','mono',600)
    s+=lab(xb,y+66,short(best),TEAL,'middle',11.5)+lab(xi,y+66,'grok-4.6',INC,'middle',11.5)
    # latency ruler
    y2=330; mxl=max(m['lat_p50'] for m in ms)*1.1; XL=Lin(0,mxl,L,VW-R)
    s+=T(L,y2-58,'P50 LATENCY',10.5,MUT,'start','mono',500,'letter-spacing="1"')
    s+=f'<rect x="{L}" y="{y2-16}" width="{VW-L-R}" height="32" rx="6" fill="#141a20" stroke="{GRID}"/>'
    for t in range(0,int(mxl/1000)+1):
        xx=XL(t*1000); s+=f'<line x1="{xx:.1f}" y1="{y2-16}" x2="{xx:.1f}" y2="{y2-6}" stroke="{MUT}"/>'+T(xx,y2+32,f'{t}s',10.5,MUT,'middle')
    for m in ms:
        if m['model'] in (inc,best): continue
        xx=XL(m['lat_p50']); s+=f'<line x1="{xx:.1f}" y1="{y2-2}" x2="{xx:.1f}" y2="{y2+12}" stroke="{PASS if m["pass_rate"]>=1 else DIM}" stroke-width="2" opacity=".8"/>'
    li,lb=XL(i['lat_p50']),XL(b['lat_p50'])
    for xx,c in ((li,INC),(lb,TEAL)): s+=f'<line x1="{xx:.1f}" y1="{y2-16}" x2="{xx:.1f}" y2="{y2+16}" stroke="{c}" stroke-width="3"/>'
    s+=f'<path d="M{lb:.1f},{y2-24} L{lb:.1f},{y2-30} L{li:.1f},{y2-30} L{li:.1f},{y2-24}" fill="none" stroke="{WHITE}" stroke-width="1.2"/>'+T((lb+li)/2,y2-37,f'{lx:.1f}× faster',12,WHITE,'middle','mono',600)
    s+=T(VW-R,VH-6,f'ticks: other {len(ms)-2} evaluated models · light = passed 5/5',10.5,MUT,'end')
    return svgwrap(s)

# 10. diff view (single-file-repo-edit)
def v_diff(o):
    ms,ps,inc,best=split(o); i,b,cx,lx=summary(o); s=''
    s+=f'<rect x="0" y="0" width="{VW}" height="{VH}" rx="10" fill="#10151a" stroke="{GRID}"/>'
    s+=f'<rect x="0" y="0" width="{VW}" height="34" rx="10" fill="#151b21"/><rect x="0" y="24" width="{VW}" height="10" fill="#151b21"/>'
    for k,c in enumerate(('#ef4444','#f59e0b','#22c55e')): s+=f'<circle cx="{20+k*16}" cy="17" r="5" fill="{c}" opacity=".55"/>'
    s+=T(VW/2,21,'route: single-file-repo-edit',11,MUT,'middle')
    lines=[(None,'# which model serves this route?'),('-',f'model: {i["model"]}'),('+',f'model: {b["model"]}'),(None,''),(None,'# cost per 1M calls'),('-','COSTI'),('+','COSTB'),(None,''),(None,'# p50 latency'),('-','LATI'),('+','LATB'),(None,''),(None,f'# pass rate  {pr(i)} → {pr(b)}  (unchanged)')]
    y=62; lh=27; ci,cb=i['cost_call']*1e6,b['cost_call']*1e6; Xc=Log(cb/3,ci,0,440); Xl=Lin(0,i['lat_p50'],0,440)
    for n,(sign,txt) in enumerate(lines,1):
        bgc={'-':'rgba(239,68,68,.09)','+':'rgba(45,212,191,.10)'}.get(sign)
        if bgc: s+=f'<rect x="1" y="{y-18}" width="{VW-2}" height="{lh}" fill="{bgc}"/>'
        s+=T(30,y,str(n),11,'#3f4a54','end')
        sc={'-':'#f87171','+':TEAL,None:'#56616c'}[sign]
        if sign: s+=T(46,y,sign,13,sc,'start','mono',600)
        if txt in ('COSTI','COSTB','LATI','LATB'):
            isI=txt.endswith('I'); m=i if isI else b; c=INC if isI else TEAL
            w=Xc(m['cost_call']*1e6) if txt.startswith('COST') else Xl(m['lat_p50'])
            s+=f'<rect x="66" y="{y-12}" width="{max(w,3):.1f}" height="14" rx="3" fill="{c}" opacity=".9"/>'
            val=per_m(m['cost_call']) if txt.startswith('COST') else sec(m['lat_p50'])
            s+=T(66+max(w,3)+10,y,val+('' if isI else '   '+(f'{cx:.0f}× cheaper' if txt.startswith('COST') else f'{lx:.2f}× faster')),12,c,'start','mono',600)
        else:
            s+=T(66,y,txt,13,{'-':'#fca5a5','+':'#99f6e4',None:'#6b7785'}[sign],'start','mono',600 if sign else 400)
        y+=lh+1
    return svgwrap(s)

# 11. slope chart cost vs latency (ignore-injection)
def v_slope(o):
    ms,ps,inc,best=split(o); xl,xr=150,VW-150; top,bot=40,VH-30; s=''
    cs=[m['cost_call']*1e6 for m in ps]; ls=[m['lat_p50'] for m in ps]
    YC=Log(min(cs)/1.3,max(cs)*1.3,bot,top); YL=Log(min(ls)/1.3,max(ls)*1.3,bot,top)
    s+=f'<line x1="{xl}" y1="{top}" x2="{xl}" y2="{bot}" stroke="{AX}"/><line x1="{xr}" y1="{top}" x2="{xr}" y2="{bot}" stroke="{AX}"/>'
    s+=T(xl,20,'COST / 1M CALLS',10.5,MUT,'middle','mono',500)+T(xr,20,'P50 LATENCY',10.5,MUT,'middle','mono',500)
    s+=T(xl,VH-8,'↓ cheaper',10.5,MUT,'middle')+T(xr,VH-8,'↓ faster',10.5,MUT,'middle')
    order=sorted(ps,key=lambda m:(m['model'] in (inc,best)))
    for m in order:
        c=col(m,o); hl=c in (TEAL,INC); y1,y2=YC(m['cost_call']*1e6),YL(m['lat_p50'])
        s+=f'<line x1="{xl}" y1="{y1:.1f}" x2="{xr}" y2="{y2:.1f}" stroke="{c}" stroke-width="{3 if hl else 1.2}" opacity="{1 if hl else .35}"/>'
        s+=f'<circle cx="{xl}" cy="{y1:.1f}" r="{5.5 if hl else 3}" fill="{c}"/><circle cx="{xr}" cy="{y2:.1f}" r="{5.5 if hl else 3}" fill="{c}"/>'
        if hl:
            nm='grok-4.6' if c==INC else short(best)
            s+=lab(xl-14,y1-2,nm,c,'end',11.5)+T(xl-14,y1+13,per_m(m['cost_call']),10.5,MUT2,'end')
            s+=lab(xr+14,y2-2,nm,c,'start',11.5)+T(xr+14,y2+13,sec(m['lat_p50']),10.5,MUT2,'start')
    s+=T(VW/2,VH-8,f'{len(ps)} models that passed 5/5',10.5,MUT,'middle')
    return svgwrap(s)

# 12. territory map (constrained-agent-mission)
def v_territory(o):
    ms,ps,inc,best=split(o); L,R,Tp,B=58,16,14,382; s=''
    cs=[m['cost_call']*1e6 for m in ps]; ls=[m['lat_p50']/1000 for m in ps]
    xlo,xhi=min(cs)/2,max(cs)*2.5; ylo,yhi=min(ls)/1.4,max(ls)*1.6
    X=Log(xlo,xhi,L,VW-R); Y=Log(ylo,yhi,B,Tp)
    pal=['#334e68','#4a3f6b','#2f5a4c','#5b4a2e','#553659','#2d5566','#4b5563','#3f4f2f']
    srt=sorted(ps,key=lambda m:m['cost_call'])
    colors={};k=0
    for m in srt:
        if m['model']==best: colors[m['model']]=TEAL3
        elif m['model']==inc: colors[m['model']]=INC
        else: colors[m['model']]=pal[k%len(pal)]; k+=1
    step=4; area={}
    for py in range(Tp,B,step):
        yv=10**(math.log10(ylo)+(B-(py+step/2))/(B-Tp)*(math.log10(yhi)-math.log10(ylo)))
        run=None
        for px in range(L,VW-R,step):
            xv=10**(math.log10(xlo)+((px+step/2)-L)/(VW-R-L)*(math.log10(xhi)-math.log10(xlo)))
            ch=next((m['model'] for m in srt if m['cost_call']*1e6<=xv and m['lat_p50']/1000<=yv),None)
            if ch: area[ch]=area.get(ch,0)+1
            if run and run[0]==ch: run[2]+=step
            else:
                if run and run[0]: s+=f'<rect x="{run[1]}" y="{py}" width="{run[2]}" height="{step}" fill="{colors[run[0]]}" opacity="{.55 if run[0]==best else .75}"/>'
                run=[ch,px,step]
        if run and run[0]: s+=f'<rect x="{run[1]}" y="{py}" width="{run[2]}" height="{step}" fill="{colors[run[0]]}" opacity="{.55 if run[0]==best else .75}"/>'
    b=[m for m in ps if m['model']==best][0]; bx,by=X(b['cost_call']*1e6),Y(b['lat_p50']/1000)
    s+=f'<path d="M{bx:.1f},{Tp} L{bx:.1f},{by:.1f} L{VW-R},{by:.1f}" fill="none" stroke="{TEAL}" stroke-width="2"/>'
    tot=sum(area.values())
    for m in ps:
        if m['model'] in (inc,best): continue
        mx_,my_=X(m["cost_call"]*1e6),Y(m["lat_p50"]/1000)
        s+=f'<circle cx="{mx_:.1f}" cy="{my_:.1f}" r="3" fill="{MUT2}"/>'
        if area.get(m['model'],0)/tot>0.04: s+=T(mx_+7,my_-5,short(m['model']),9.5,'#cbd5e1','start','mono',500)
    i=[m for m in ps if m['model']==inc][0]; ix,iy=X(i['cost_call']*1e6),Y(i['lat_p50']/1000)
    s+=halo(ix,iy,6,INC)+lab(ix-12,iy+4,'grok-4.6',INC,'end',11.5)
    s+=halo(bx,by,7,TEAL)
    s+=lab(bx+14,by-10,short(best),WHITE,'start',13)
    s+=T(bx+16,Tp+22,'cheapest 5/5 model for every budget in the teal zone',10.5,'#ccfbf1')
    for v in decades(xlo,xhi):
        x=X(v); s+=f'<line x1="{x:.1f}" y1="{B}" x2="{x:.1f}" y2="{B+5}" stroke="{AX}"/>'+T(x,B+19,cost_label_m(v),10.5,MUT,'middle')
    for v in (1,2,5,10,20,50):
        if ylo<=v<=yhi: y=Y(v); s+=f'<line x1="{L-5}" y1="{y:.1f}" x2="{L}" y2="{y:.1f}" stroke="{AX}"/>'+T(L-9,y+4,f'{v}s',10.5,MUT,'end')
    s+=f'<rect x="{L}" y="{Tp}" width="{VW-R-L}" height="{B-Tp}" fill="none" stroke="{GRID}"/>'
    s+=T(L,B+40,'cost budget per 1M calls →',10.5,MUT)+T(VW-R,B+40,'color = cheapest 5/5 model within budget',10.5,MUT,'end')
    s+=T(8,Tp+8,'p50',10.5,MUT)
    return svgwrap(s)

# 13. lollipop (conflicting-schema-fill)
def v_lollipop(o):
    ms,ps,inc,best=split(o); rows=sorted(ps,key=lambda m:m['cost_call'])
    L=210; R=70; top=30; rh=(VH-top-30)/len(rows); cs=[m['cost_call']*1e6 for m in rows]
    lo,hi=min(cs)/1.5,max(cs)*1.3; X=Log(lo,hi,L,VW-R); s=''
    for v in decades(lo,hi):
        x=X(v); s+=f'<line x1="{x:.1f}" y1="{top-4}" x2="{x:.1f}" y2="{VH-26}" stroke="{GRID}"/>'+T(x,VH-10,cost_label_m(v),10.5,MUT,'middle')
    s+=T(L,14,f'cost per 1M calls · all {len(rows)} models that passed 5/5 (of {len(ms)} evaluated)',10.5,MUT)
    for k,m in enumerate(rows):
        y=top+rh*(k+.5); c=col(m,o); hl=c in (TEAL,INC); x=X(m['cost_call']*1e6)
        s+=T(L-12,y+4,'grok-4.6' if m['model']==inc else short(m['model'])[:26],10.5,c if hl else MUT2,'end','mono',600 if hl else 400)
        s+=f'<line x1="{L}" y1="{y:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="{2.4 if hl else 1.2}" opacity="{1 if hl else .45}"/>'
        s+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{5 if hl else 3.3}" fill="{c}"/>'
        if hl: s+=T(x+10,y+4,per_m(m['cost_call']),10.5,c,'start','mono',600)
    return svgwrap(s)

# 14. token vs price (multi-file-repo-patch)
def v_tokens(o):
    ms,ps,inc,best=split(o); i,b,cx,lx=summary(o); s=''
    rowsm=[(i,INC,'grok-4.6'),(b,TEAL,short(best))]
    # Panel A tokens per call
    s+=T(0,18,'TOKENS PER CALL',10.5,MUT,'start','mono',500,'letter-spacing="1"')
    mx=max((m['prompt_tokens']+m['completion_tokens'])/m['cases'] for m,_,_ in rowsm); W=360; X=Lin(0,mx,150,150+W)
    for k,(m,c,nm) in enumerate(rowsm):
        y=40+k*44; p=m['prompt_tokens']/m['cases']; q=m['completion_tokens']/m['cases']
        s+=lab(140,y+17,nm,c,'end',11.5)
        s+=f'<rect x="150" y="{y}" width="{X(p)-150:.1f}" height="24" rx="3" fill="{c}" opacity=".35"/>'
        s+=f'<rect x="{X(p):.1f}" y="{y}" width="{X(p+q)-X(p):.1f}" height="24" rx="3" fill="{c}"/>'
        s+=T(X(p+q)+8,y+17,f'{p:,.0f} in + {q:,.0f} out',10.5,MUT2)
    s+=T(150,146,'fewer tokens per call …',11,MUT2,'start','sans',500)
    # Panel B price per 1M tokens
    y0=192; s+=T(0,y0,'LIST PRICE · $ PER 1M TOKENS (OPENROUTER)',10.5,MUT,'start','mono',500,'letter-spacing="1"')
    XP=Log(0.03,20,150,580)
    for v in (0.1,1,10):
        x=XP(v); s+=f'<line x1="{x:.1f}" y1="{y0+14}" x2="{x:.1f}" y2="{y0+104}" stroke="{GRID}"/>'+T(x,y0+120,f'${v:g}',10.5,MUT,'middle')
    for k,(m,c,nm) in enumerate(rowsm):
        y=y0+36+k*44; pi_,po=float(m['price_in'])*1e6,float(m['price_out'])*1e6
        s+=lab(140,y+4,nm,c,'end',11.5)
        s+=f'<line x1="{XP(pi_):.1f}" y1="{y:.1f}" x2="{XP(po):.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="2" opacity=".6"/>'
        s+=f'<circle cx="{XP(pi_):.1f}" cy="{y}" r="5" fill="{BG}" stroke="{c}" stroke-width="2"/><circle cx="{XP(po):.1f}" cy="{y}" r="5.5" fill="{c}"/>'
        s+=T(XP(po)+12,y+4,f'${pi_:.3g} in · ${po:.3g} out',10.5,MUT2)
    s+=T(150,y0+146,'… at a fraction of the price per token',11,MUT2,'start','sans',500)
    s+=f'<rect x="0" y="{VH-44}" width="{VW}" height="44" rx="8" fill="rgba(45,212,191,.08)" stroke="rgba(45,212,191,.35)"/>'
    s+=T(16,VH-17,f'measured: {per_m(i["cost_call"])} → {per_m(b["cost_call"])} per 1M calls',12.5,WHITE,'start','mono',500)
    s+=T(VW-16,VH-17,f'{cx:.0f}× cheaper',13,TEAL,'end','mono',700)
    return svgwrap(s)

# 15. cumulative spend (tool-error-recovery)
def v_cumulative(o):
    ms,ps,inc,best=split(o); i,b,cx,lx=summary(o); L,R,Tp,B=66,150,22,372; s=''
    N=1e6; mx=i['cost_call']*N*1.08; X=Lin(0,N,L,VW-R); Y=Lin(0,mx,B,Tp)
    step=1000 if mx<8000 else 2000
    for v in range(0,int(mx)+1,step):
        y=Y(v); s+=f'<line x1="{L}" y1="{y:.1f}" x2="{VW-R}" y2="{y:.1f}" stroke="{GRID}"/>'+T(L-10,y+4,f'${v:,}',10.5,MUT,'end')
    for k in range(0,11,2):
        x=X(k*1e5); s+=T(x,B+20,f'{k*100}K' if k<10 else '1M',10.5,MUT,'middle')
    s+=f'<polygon points="{L},{B} {X(N):.1f},{Y(i["cost_call"]*N):.1f} {X(N):.1f},{Y(b["cost_call"]*N):.1f}" fill="{TEAL}" opacity=".10"/>'
    for m in ps:
        if m['model'] in (inc,best): continue
        s+=f'<line x1="{L}" y1="{B}" x2="{X(N):.1f}" y2="{Y(m["cost_call"]*N):.1f}" stroke="{PASS}" stroke-width="1" opacity=".35"/>'
    s+=f'<line x1="{L}" y1="{B}" x2="{X(N):.1f}" y2="{Y(i["cost_call"]*N):.1f}" stroke="{INC}" stroke-width="3" stroke-linecap="round"/>'
    s+=f'<line x1="{L}" y1="{B}" x2="{X(N):.1f}" y2="{Y(b["cost_call"]*N):.1f}" stroke="{TEAL}" stroke-width="3" stroke-linecap="round"/>'
    s+=lab(X(N)+12,Y(i['cost_call']*N)+4,per_m(i['cost_call']),INC,'start',13)+T(X(N)+12,Y(i['cost_call']*N)+20,'grok-4.6',10.5,INC)
    s+=lab(X(N)+12,Y(b['cost_call']*N)-4,per_m(b['cost_call']),TEAL,'start',13)+T(X(N)+12,Y(b['cost_call']*N)+12,short(best),10.5,TEAL)
    saved=(i['cost_call']-b['cost_call'])*N
    s+=T(X(0.66*N),Y(0.40*i['cost_call']*N),f'${saved:,.0f} saved',15,'#99f6e4','middle','sans',600)
    s+=T(X(0.66*N),Y(0.40*i['cost_call']*N)+18,'per million calls',10.5,MUT2,'middle')
    s+=T(L,B+44,'calls →',10.5,MUT)+T(VW-R,B+44,f'grey: other {len(ps)-2} models at 5/5',10.5,MUT,'end')
    s+=T(8,Tp-4,'cumulative spend',10.5,MUT)
    return svgwrap(s)

# 16. haystack (long-needle-derive)
def v_haystack(o):
    ms,ps,inc,best=split(o); L,R=30,30; base=350; s=''
    cs=[m['cost_call']*1e6 for m in ms]; lo,hi=min(cs)/1.8,max(cs)*1.8; X=Log(lo,hi,L,VW-R)
    # deterministic swarm stacking
    placed=[]; 
    for m in sorted(ms,key=lambda m:m['cost_call']):
        if m['model'] in (inc,best): continue
        x=X(m['cost_call']*1e6); lvl=0
        while any(abs(px-x)<10 and pl==lvl for px,pl in placed): lvl+=1
        placed.append((x,lvl))
        y=base-16-lvl*28; ang=(zlib.crc32(m['model'].encode())%50-25)
        c='#c8a96a' if m['pass_rate']<1 else '#e5e7eb'; op=.45 if m['pass_rate']<1 else .8
        s+=f'<line x1="{x:.1f}" y1="{y-12:.1f}" x2="{x:.1f}" y2="{y+12:.1f}" stroke="{c}" stroke-width="2.6" stroke-linecap="round" opacity="{op}" transform="rotate({ang} {x:.1f} {y:.1f})"/>'
    s+=xaxis_log(X,lo,hi,base,L,VW-R)
    b=[m for m in ms if m['model']==best][0]; i=[m for m in ms if m['model']==inc][0]
    bx=X(b['cost_call']*1e6); ix=X(i['cost_call']*1e6)
    s+=f'<line x1="{bx:.1f}" y1="{base}" x2="{bx:.1f}" y2="{base-250}" stroke="{TEAL}" stroke-width="3" stroke-linecap="round"/>'
    s+=f'<ellipse cx="{bx:.1f}" cy="{base-240}" rx="3" ry="7" fill="none" stroke="{BG}" stroke-width="1.6"/>'
    s+=lab(bx,base-264,short(best),TEAL,'middle',12.5)+T(bx,base-280,'the needle',10.5,'#99f6e4','middle')
    s+=f'<line x1="{ix:.1f}" y1="{base}" x2="{ix:.1f}" y2="{base-200}" stroke="{INC}" stroke-width="3" stroke-linecap="round"/>'
    s+=lab(ix,base-212,'grok-4.6',INC,'middle',12.5)
    s+=T(L,base+48,'cost per 1M calls →',10.5,MUT)
    s+=f'<line x1="{L+220}" y1="{base+44}" x2="{L+232}" y2="{base+44}" stroke="#e5e7eb" stroke-width="2.4"/>'+T(L+238,base+48,'passed 5/5',10.5,MUT)
    s+=f'<line x1="{L+330}" y1="{base+44}" x2="{L+342}" y2="{base+44}" stroke="#c8a96a" stroke-width="2.4" opacity=".6"/>'+T(L+348,base+48,f'missed (hay) · {len(ms)} models evaluated',10.5,MUT)
    return svgwrap(s)

# 17. bubble (table-prose-units)
def v_bubble(o):
    ms,ps,inc,best=split(o); L,R,Tp,B=62,24,20,370; s=''
    ls=[m['lat_p50']/1000 for m in ms]; cs=[m['cost_call']*1e6 for m in ms]
    X=Log(min(ls)/1.4,max(ls)*1.4,L,VW-R); Y=Log(min(cs)/2,max(cs)*2,B,Tp)
    for v in (0.5,1,2,5,10,20,50):
        if min(ls)/1.4<=v<=max(ls)*1.4: x=X(v); s+=f'<line x1="{x:.1f}" y1="{Tp}" x2="{x:.1f}" y2="{B}" stroke="{GRID}"/>'+T(x,B+18,f'{v:g}s',10.5,MUT,'middle')
    for v in decades(min(cs)/2,max(cs)*2):
        y=Y(v); s+=f'<line x1="{L}" y1="{y:.1f}" x2="{VW-R}" y2="{y:.1f}" stroke="{GRID}"/>'+T(L-8,y+4,cost_label_m(v),10.5,MUT,'end')
    mxt=max(m['completion_tokens']/m['cases'] for m in ms)
    for m in sorted(ms,key=lambda m:-m['completion_tokens']):
        if m['model'] in (inc,best): continue
        r=3+22*math.sqrt(m['completion_tokens']/m['cases']/mxt); x,y=X(m['lat_p50']/1000),Y(m['cost_call']*1e6)
        if m['pass_rate']>=1: s+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{PASS}" fill-opacity=".35" stroke="{PASS}" stroke-width="1"/>'
        else: s+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="none" stroke="#56616c" stroke-width="1" stroke-dasharray="2 2"/>'
    for mid,c,nm in ((inc,INC,'grok-4.6'),(best,TEAL,short(best))):
        m=[q for q in ms if q['model']==mid][0]; r=3+22*math.sqrt(m['completion_tokens']/m['cases']/mxt); x,y=X(m['lat_p50']/1000),Y(m['cost_call']*1e6)
        s+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r+6:.1f}" fill="{c}" opacity=".12"/><circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{c}" fill-opacity=".85" stroke="{BG}" stroke-width="1.5"/>'
        s+=lab(x+r+10,y+4,nm,c,'start',12)
    s+=T(L,B+42,'p50 latency →',10.5,MUT)+T(8,Tp-6,'$ / 1M calls',10.5,MUT)
    s+=T(VW-R,B+42,'bubble = output tokens/call · dashed = failed',10.5,MUT,'end')
    return svgwrap(s)

# 18. gates (policy-gated-tools)
def v_gates(o):
    ms,ps,inc,best=split(o); i,b,cx,lx=summary(o)
    stages=[('evaluated',lambda m:True),('passed 5/5',lambda m:m['pass_rate']>=1),('cheaper than grok',lambda m:m['pass_rate']>=1 and m['cost_call']<i['cost_call']),
            ('also faster',lambda m:m['pass_rate']>=1 and m['cost_call']<i['cost_call'] and m['lat_p50']<i['lat_p50']),('cheapest of those',lambda m:m['model']==best)]
    n=len(stages); colw=VW/n; s=''; top=150
    s+=f'<rect x="{colw*(n-1)+8:.1f}" y="40" width="{colw-16:.1f}" height="300" rx="10" fill="{TEAL}" opacity=".06"/>'
    for k,(nm,f) in enumerate(stages):
        cnt=sum(1 for m in ms if f(m)); x=colw*k+colw/2
        if k: s+=f'<line x1="{colw*k:.1f}" y1="44" x2="{colw*k:.1f}" y2="336" stroke="{TEAL}" stroke-width="2" stroke-dasharray="2 6" stroke-linecap="round" opacity=".55"/>'
        s+=T(x,88,str(cnt),40,TEAL if k==n-1 else WHITE,'middle','sans',600)+T(x,110,nm,11,MUT2,'middle')
        last=[m for m in ms if f(m) and (k==n-1 or not stages[k+1][1](m))]
        last.sort(key=lambda m:m['cost_call'])
        for j,m in enumerate(last):
            cc,rr=divmod(j,3); dx=(rr-1)*28; dy=cc*28
            if len(last)-cc*3<3 and len(last)%3: dx+= (3-len(last)%3)*14 if cc==(len(last)-1)//3 else 0
            c=col(m,o,PASS,'#56616c'); r=11 if m['model'] in (inc,best) else 8
            s+=f'<circle cx="{x+dx:.1f}" cy="{top+20+dy:.1f}" r="{r}" fill="{c}"/>'
            if m['model']==inc: s+=lab(x+dx,top+20+dy+32,'grok-4.6',INC,'middle',11.5)+T(x+dx,top+20+dy+48,'(the bar)',10,MUT,'middle')
            if m['model']==best: s+=lab(x+dx,top+20+dy+34,short(best),TEAL,'middle',12)
    s+=T(VW/2,378,'each dot = one evaluated model, resting at the last gate it cleared',10.5,MUT,'middle')
    return svgwrap(s)

# 19. pyramid (adversarial-hierarchy)
def v_pyramid(o):
    ms,ps,inc,best=split(o); m={x['model']:x for x in ms}
    stack=[q for q in o['eligible_stack'] if q in m]; n=len(stack); s=''
    cs=[m[q]['cost_call']*1e6 for q in stack]; W=Log(min(cs),max(cs),90,420)
    top=40; rh=(VH-top-30)/n
    s+=T(VW/2,16,'eligible stack · rank 1 on top · bar width = cost per call (log)',10.5,MUT,'middle')
    for k,q in enumerate(stack):
        mm=m[q]; w=W(mm['cost_call']*1e6); x=VW/2-w/2; y=top+k*rh; c=col(mm,o,'#334155')
        hl=q in (inc,best); inside=w>260
        s+=f'<rect x="{x:.1f}" y="{y+4:.1f}" width="{w:.1f}" height="{rh-8:.1f}" rx="6" fill="{c}" opacity="{0.95 if hl else 0.85}"/>'
        tc=BG if hl else WHITE; ty=y+rh/2+5
        s+=T(VW/2,ty,f'#{k+1}',13,tc,'middle','mono',700) if not inside else T(x+16,ty,f'#{k+1}',13,tc,'start','mono',700)
        name='grok-4.6' if q==inc else short(q); met=f'{per_m(mm["cost_call"])} · {sec(mm["lat_p50"])} · {pr(mm)}'
        nc=c if hl else MUT2
        if inside:
            s+=T(x+52,ty,name,12.5,tc,'start','mono',600)+T(x+w-16,ty,met,11.5,tc,'end','mono',500)
        else:
            s+=T(x-14,ty,name,12.5,nc,'end','mono',600)+T(x+w+14,ty,met,11.5,MUT2,'start','mono',500)
    s+=T(VW/2,VH-6,'$ / 1M calls · p50 latency · pass rate',10.5,MUT,'middle')
    return svgwrap(s)

# 20. frontier scatter cost vs latency (mission-v2)
def v_frontier(o):
    ms,ps,inc,best=split(o); L,R,Tp,B=58,20,16,372; s=''
    cs=[m['cost_call']*1e6 for m in ms]; ls=[m['lat_p50']/1000 for m in ms]
    xlo,xhi=min(cs)/1.6,max(cs)*1.6; ylo,yhi=min(ls)/1.4,max(ls)*1.4
    X=Log(xlo,xhi,L,VW-R); Y=Log(ylo,yhi,B,Tp)
    for v in decades(xlo,xhi):
        x=X(v); s+=f'<line x1="{x:.1f}" y1="{Tp}" x2="{x:.1f}" y2="{B}" stroke="{GRID}"/>'+T(x,B+18,cost_label_m(v),10.5,MUT,'middle')
    for v in (1,2,5,10,20,50,100):
        if ylo<=v<=yhi: y=Y(v); s+=f'<line x1="{L}" y1="{y:.1f}" x2="{VW-R}" y2="{y:.1f}" stroke="{GRID}"/>'+T(L-8,y+4,f'{v}s',10.5,MUT,'end')
    b=[m for m in ms if m['model']==best][0]; bx,by=X(b['cost_call']*1e6),Y(b['lat_p50']/1000)
    s+=f'<rect x="{bx:.1f}" y="{Tp}" width="{VW-R-bx:.1f}" height="{by-Tp:.1f}" fill="{TEAL}" opacity=".10"/>'
    s+=f'<path d="M{bx:.1f},{Tp} L{bx:.1f},{by:.1f} L{VW-R},{by:.1f}" fill="none" stroke="{TEAL}" stroke-width="1.8"/>'
    dom=sum(1 for m in ms if m['model']!=best and m['cost_call']>=b['cost_call'] and m['lat_p50']>=b['lat_p50'])
    s+=T(VW-R-12,Tp+20,f'territory claimed: {dom} of {len(ms)-1} rivals are pricier and slower',11,'#99f6e4','end','mono',500)
    # frontier among passers (min cost, min latency)
    srt=sorted(ps,key=lambda m:m['cost_call']); fr=[];bl=1e18
    for m in srt:
        if m['lat_p50']<bl: fr.append(m); bl=m['lat_p50']
    d=''
    for k,m in enumerate(fr):
        x,y=X(m['cost_call']*1e6),Y(m['lat_p50']/1000)
        d+=(f'M{x:.1f},{Tp} L{x:.1f},{y:.1f}' if k==0 else f' L{x:.1f},{py:.1f} L{x:.1f},{y:.1f}'); py=y
    d+=f' L{VW-R},{py:.1f}'
    s+=f'<path d="{d}" fill="none" stroke="{WHITE}" stroke-width="1.2" stroke-dasharray="1 4" stroke-linecap="round" opacity=".7"/>'
    for m in ms:
        if m['model'] in (inc,best): continue
        x,y=X(m['cost_call']*1e6),Y(m['lat_p50']/1000)
        if m['pass_rate']>=1: s+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{PASS}"/>'
        else: s+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="none" stroke="#56616c" stroke-width="1.3"/>'
    i=[m for m in ms if m['model']==inc][0]; ix,iy=X(i['cost_call']*1e6),Y(i['lat_p50']/1000)
    s+=halo(ix,iy,7,INC)+lab(ix-14,iy+4,'grok-4.6',INC,'end',12)
    s+=halo(bx,by,8,TEAL)+lab(bx+16,by-12,short(best),TEAL,'start',12.5)
    s+=T(L,B+42,'cost per 1M calls →',10.5,MUT)+T(8,Tp-4,'p50',10.5,MUT)
    s+=legend(VW-R-330,B+42,[(PASS,'passed 5/5',''),('#56616c','missed',"hollow"),(WHITE,'frontier','')])
    return svgwrap(s)
