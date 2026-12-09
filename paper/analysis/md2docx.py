import re, sys
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
src,dst=sys.argv[1],sys.argv[2]
doc=Document()
st=doc.styles['Normal']; st.font.name='Times New Roman'; st.font.size=Pt(10.5)
for s in doc.sections: s.left_margin=s.right_margin=Inches(0.9); s.top_margin=s.bottom_margin=Inches(0.8)
TEAL=RGBColor(0x0b,0x4f,0x4a)
def inline(p,text):
    for part in re.split(r'(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|<sup>[^<]+</sup>)',text):
        if not part: continue
        if part.startswith('<sup>'): r=p.add_run(part[5:-6]); r.font.superscript=True
        elif part.startswith('**'): r=p.add_run(part[2:-2]); r.bold=True
        elif part.startswith('*'): r=p.add_run(part[1:-1]); r.italic=True
        elif part.startswith('`'): r=p.add_run(part[1:-1]); r.font.name='Courier New'; r.font.size=Pt(9)
        else: p.add_run(part)
lines=open(src).read().splitlines(); i=0
while i<len(lines):
    L=lines[i]
    if L.startswith('# '):
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=p.add_run(L[2:]); r.bold=True; r.font.size=Pt(16); r.font.color.rgb=TEAL
    elif L.startswith('## '):
        h=doc.add_heading(L[3:],level=1)
        for r in h.runs: r.font.color.rgb=TEAL; r.font.size=Pt(13)
    elif L.startswith('### '):
        h=doc.add_heading(L[4:],level=2)
        for r in h.runs: r.font.color.rgb=TEAL; r.font.size=Pt(11)
    elif L.strip()=='---' or L.startswith('<'): pass
    elif L.startswith('!['):
        f=re.search(r'\(([^)]+)\)',L).group(1); doc.add_picture(f,width=Inches(5.0) if 'heatmap' in f else Inches(6.2)); doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    elif L.startswith('|'):
        rows=[]
        while i<len(lines) and lines[i].startswith('|'):
            if not re.match(r'^\|[-| ]+\|$',lines[i]): rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
            i+=1
        t=doc.add_table(rows=len(rows),cols=len(rows[0])); t.style='Table Grid'
        for a,row in enumerate(rows):
            for b,c in enumerate(row):
                cell=t.cell(a,b); cell.text=''; p=cell.paragraphs[0]; inline(p,c if a else f'**{c}**')
                for r in p.runs: r.font.size=Pt(8.5)
        continue
    elif L.startswith('>'):
        q=L[1:].strip()
        if q.startswith('- '): p=doc.add_paragraph(style='List Bullet'); inline(p,q[2:])
        elif q: p=doc.add_paragraph(); inline(p,q)
        else: i+=1; continue
        p.paragraph_format.left_indent=Inches(0.3)
        for r in p.runs: r.font.color.rgb=TEAL if not q.startswith('**Editor') else RGBColor(0x92,0x40,0x0e)
    elif L.startswith('- '):
        p=doc.add_paragraph(style='List Bullet'); inline(p,L[2:])
    elif re.match(r'^\d+\. ',L):
        p=doc.add_paragraph(style='List Number'); inline(p,re.sub(r'^\d+\. ','',L))
    elif L.strip()=='' : pass
    else:
        p=doc.add_paragraph(); inline(p,L)
        if L.lstrip('*').startswith('Troy') : p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        if L.startswith('*Preprint'): p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    i+=1
doc.save(dst)
