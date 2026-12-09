"""paper.md -> print-ready HTML. Usage: md2html.py paper.md out.html FONT_DIR

Figures referenced as fig*.png are inlined from the matching .svg next to paper.md, so the PDF stays vector and
uses the document fonts. Needs `markdown`. Print with Chrome (see ../build.sh).
"""
import html as htmllib, os, re, sys, markdown

src, dst, fonts = sys.argv[1], sys.argv[2], sys.argv[3]
base = os.path.dirname(os.path.abspath(src))

FACES = [('Inter Tight', 'inter-tight', [(400, 'normal'), (500, 'normal'), (600, 'normal'), (700, 'normal'), (400, 'italic')]),
         ('Source Serif 4', 'source-serif-4', [(400, 'normal'), (400, 'italic'), (600, 'normal'), (600, 'italic')]),
         ('JetBrains Mono', 'jetbrains-mono', [(400, 'normal'), (500, 'normal')])]
GREEK = 'U+0370-03FF'
face_css = ''
for fam, slug, variants in FACES:
    for w, st in variants:
        for sub in ('latin', 'greek'):
            f = os.path.join(fonts, f'{slug}-{sub}-{w}-{st}.ttf')
            if os.path.exists(f):
                rng = f' unicode-range: {GREEK};' if sub == 'greek' else ''
                face_css += (f"@font-face {{ font-family: '{fam}'; font-weight: {w}; font-style: {st};"
                             f" src: url('file://{os.path.abspath(f)}');{rng} }}\n")

SANS = "'Inter Tight', 'Helvetica Neue', Arial, sans-serif"
SERIF = "'Source Serif 4', Charter, Georgia, serif"
MONO = "'JetBrains Mono', Menlo, monospace"
CSS = face_css + f"""
@page {{ size: Letter; margin: 0.95in 1.08in 0.85in;
  /* Margin boxes print blank if their font face is not also used in the body, so stay on weights 400/600. */
  @top-left {{ content: "__RUNNING_HEAD__"; font: 400 7.4pt {SANS}; color: #525252; vertical-align: bottom;
    padding-bottom: 14pt; }}
  @top-right {{ content: "BenchRouter · Preprint · December 2026"; font: 400 7.4pt {SANS}; color: #a3a3a3;
    vertical-align: bottom; padding-bottom: 14pt; }}
  @bottom-right {{ content: counter(page); font: 400 7.4pt {SANS}; color: #525252; vertical-align: top; padding-top: 14pt; }}
}}
@page :first {{ margin-top: 0.72in; @top-left {{ content: none; }} @top-right {{ content: none; }} }}
html {{ font-size: 10.3pt; }}
body {{ margin: 0; font-family: {SERIF}; color: #262626; line-height: 1.52; text-align: justify; hyphens: auto;
  font-variant-numeric: lining-nums; -webkit-font-smoothing: antialiased; }}
p {{ margin: 0 0 7.5pt; orphans: 3; widows: 3; }}
strong, b {{ font-weight: 600; color: #171717; }}
em {{ font-style: italic; }}
sup {{ font-size: 0.72em; line-height: 0; }}
code {{ font-family: {MONO}; font-variant-ligatures: none; font-size: 0.8em; color: #134e4a; hyphens: none; overflow-wrap: anywhere; }}
a {{ color: inherit; text-decoration: none; }}

header.title {{ padding-bottom: 14pt; margin-bottom: 0; }}
.eyebrow {{ font: 600 7.4pt {SANS}; letter-spacing: 0.14em; text-transform: uppercase; color: #0f766e; margin: 0 0 13pt; }}
h1 {{ font: 600 27pt/1.05 {SANS}; letter-spacing: -0.028em; color: #0a0a0a; margin: 0; text-align: left; hyphens: none; text-wrap: balance; }}
.subtitle {{ font: 400 14pt/1.3 {SANS}; letter-spacing: -0.012em; color: #525252; margin: 7pt 0 15pt; text-align: left; text-wrap: balance; }}
.standfirst {{ font: 400 11.4pt/1.5 {SERIF}; color: #262626; text-align: left; hyphens: manual; text-wrap: pretty; margin: 0 0 14pt; }}
.authors {{ font: 600 9.2pt/1.4 {SANS}; color: #171717; margin: 0; text-align: left; }}
.meta {{ font: 400 8pt/1.5 {SANS}; color: #737373; margin: 3pt 0 0; text-align: left; hyphens: manual; }}
.meta em {{ font-style: normal; }}

.stats {{ display: grid; grid-template-columns: repeat(4, 1fr); margin: 4pt 0 17pt; border-top: 1.4pt solid #0f766e;
  border-bottom: 0.6pt solid #e5e5e5; break-inside: avoid; }}
.stat {{ padding: 10pt 10pt 11pt 0; }}
.stat + .stat {{ padding-left: 11pt; border-left: 0.6pt solid #e5e5e5; }}
.stat b {{ display: block; font: 600 21pt/1.05 {SANS}; letter-spacing: -0.025em; color: #0f766e;
  font-variant-numeric: tabular-nums; }}
.stat span {{ display: block; font: 400 7.6pt/1.38 {SANS}; color: #525252; margin-top: 5pt; text-align: left; hyphens: none; }}

section.abstract {{ margin: 0 0.32in 18pt; }}
section.abstract h2, .label {{ font: 600 7.4pt {SANS}; letter-spacing: 0.14em; text-transform: uppercase; color: #0f766e;
  margin: 0 0 6pt; border: 0; padding: 0; }}
section.abstract p {{ font-size: 9.6pt; line-height: 1.52; }}

aside.keyresults {{ background: #f0fdfa; border-radius: 3pt; padding: 12pt 15pt 5pt; margin: 0 0 20pt;
  break-inside: avoid; font-size: 9.3pt; line-height: 1.5; }}
aside.keyresults ul {{ margin: 0; padding-left: 12pt; }}
aside.keyresults li {{ margin: 0 0 6pt; padding-left: 2pt; }}
aside.keyresults li::marker {{ color: #0d9488; }}
aside.keyresults p {{ margin: 0; }}
aside.note {{ background: #fffbeb; border-left: 2pt solid #f59e0b; padding: 8pt 12pt; margin: 12pt 0;
  font: 400 8.4pt/1.5 {SANS}; color: #78350f; text-align: left; break-inside: avoid; }}
aside.note strong {{ color: #78350f; }}
aside.note p {{ margin: 0; }}

h2 {{ font: 600 13.4pt/1.25 {SANS}; letter-spacing: -0.012em; color: #0a0a0a; margin: 19pt 0 7pt; text-align: left;
  hyphens: none; break-after: avoid; }}
h3 {{ font: 600 10.4pt/1.3 {SANS}; letter-spacing: -0.005em; color: #171717; margin: 14pt 0 5pt; text-align: left;
  hyphens: none; break-after: avoid; }}
h2 .num, h3 .num {{ color: #0d9488; font-variant-numeric: tabular-nums; display: inline-block; }}
h2 .num {{ margin-right: 0.32em; }}
h3 .num {{ margin-right: 0.28em; }}
h2 + p, h3 + p {{ break-before: avoid; }}

ul, ol {{ margin: 0 0 7pt; padding-left: 15pt; }}
li {{ margin: 0 0 2.5pt; padding-left: 2pt; }}
li::marker {{ color: #737373; }}
ol li::marker {{ font: 500 0.88em {SANS}; color: #0d9488; }}

figure {{ margin: 14pt 0 15pt; break-inside: avoid; }}
figure svg {{ display: block; width: 100%; height: auto; }}
figcaption {{ font: 400 8.1pt/1.48 {SANS}; color: #525252; margin-top: 7pt; text-align: left; hyphens: none; }}
figcaption b {{ color: #171717; font-weight: 600; margin-right: 0.25em; }}
figcaption em {{ font-style: italic; }}

table {{ width: 100%; border-collapse: collapse; margin: 13pt 0 15pt; font: 400 8.0pt/1.38 {SANS};
  font-variant-numeric: tabular-nums; break-inside: avoid; border-bottom: 1pt solid #171717; }}
caption {{ caption-side: top; text-align: left; font: 400 8.1pt/1.48 {SANS}; color: #525252; padding: 0 0 7pt;
  border-bottom: 1pt solid #171717; hyphens: none; }}
caption b {{ color: #171717; font-weight: 600; margin-right: 0.25em; }}
th {{ white-space: normal !important; hyphens: none; font-weight: 600; color: #171717; text-align: left; vertical-align: bottom; padding: 5.5pt 4.5pt 4pt;
  border-bottom: 0.6pt solid #737373; }}
td {{ padding: 4pt 4.5pt; vertical-align: top; text-align: left; border-bottom: 0.4pt solid #ebebeb; hyphens: none; }}
th:first-child, td:first-child {{ padding-left: 2pt; }}
th:last-child, td:last-child {{ padding-right: 2pt; }}
tr:last-child td {{ border-bottom: 0; }}
table.data td:not(:first-child), table.data th:not(:first-child) {{ text-align: right; white-space: nowrap; }}
tr.ours td {{ background: #f0fdfa; color: #0f766e; }}
tr.ours td strong {{ color: #0f766e; }}
table.claims td:first-child {{ width: 42%; color: #171717; }}
table.claims td {{ line-height: 1.45; }}

section.data {{ break-inside: avoid; }}
section.data p, section.data ul {{ font-size: 9.2pt; line-height: 1.48; text-align: left; hyphens: none; }}
section.appendix {{ margin-top: 20pt; }}
section.appendix > h2 {{ margin-top: 0; }}
section.appendix > p {{ font-size: 9.4pt; line-height: 1.48; text-align: left; hyphens: none; margin-bottom: 10pt; }}
section.appendix .case {{ border-left: 1.5pt solid #d4d4d4; padding: 1pt 0 1pt 10pt; margin: 11pt 0 13pt; break-inside: avoid; }}
section.appendix .case h3 {{ margin: 0 0 5pt; font-size: 9.8pt; }}
section.appendix .case ul {{ margin: 0; padding-left: 13pt; }}
section.appendix .case li {{ text-align: left; hyphens: none; font-size: 8.9pt; line-height: 1.46; margin-bottom: 3.5pt; }}
section.appendix .case li:last-child {{ margin-bottom: 0; }}
section.appendix code {{ font-size: 0.78em; background: #f5f5f5; padding: 0.5pt 2.5pt; border-radius: 2pt; }}
section.appendix strong.pass-lbl {{ color: #0f766e; }}
section.appendix strong.fail-lbl {{ color: #b45309; }}
"""

md = open(src).read()
html = markdown.markdown(md, extensions=['tables', 'smarty'])

m = re.match(r'\s*<h1>(.*?)</h1>\s*(?:<p><strong>(.*?)</strong></p>\s*)?<p>(.*?)</p>\s*<p><em>(.*?)</em></p>', html, re.S)
title, _, subtitle = m.group(1).partition(': ')
standfirst = f'<p class="standfirst">{m.group(2)}</p>' if m.group(2) else ''
html = (f'<header class="title"><div class="eyebrow">BenchRouter Research · Preprint</div><h1>{title}</h1>'
        f'<div class="subtitle">{subtitle.replace(", ", ",<br>", 1)}</div>{standfirst}'
        f'<p class="authors">{m.group(3)}</p><p class="meta">{m.group(4)}</p></header>') + html[m.end():]

html = re.sub(r'<h2>Abstract</h2>\s*(<p>.*?</p>)', r'<section class="abstract"><h2>Abstract</h2>\1</section>', html, count=1, flags=re.S)
html = re.sub(r'<blockquote>\s*<p><strong>Key results</strong></p>(.*?)</blockquote>',
              r'<aside class="keyresults"><div class="label">Key results</div>\1</aside>', html, count=1, flags=re.S)
html = re.sub(r'<blockquote>\s*(<p><strong>Editor.*?)</blockquote>', r'<aside class="note">\1</aside>', html, flags=re.S)
html = re.sub(r'<h2>(\d+)\. (.*?)</h2>', r'<h2 id="s\1"><span class="num">\1</span> \2</h2>', html)
html = re.sub(r'<h3>(\d+\.\d+|A\.\d+) (.*?)</h3>', r'<h3><span class="num">\1</span> \2</h3>', html)
html = re.sub(r'(<h2>Data and code</h2>.*?)(?=<h2>Appendix|\Z)', r'<section class="data">\1</section>', html, flags=re.S)
html = re.sub(r'(<h2>Appendix:.*?)$', r'<section class="appendix">\1</section>', html, flags=re.S)
html = re.sub(r'(<h3><span class="num">A\.\d+</span>.*?</ul>)', r'<div class="case">\1</div>', html, flags=re.S)
html = html.replace('<strong>Pass —', '<strong class="pass-lbl">Pass —').replace('<strong>Fail —', '<strong class="fail-lbl">Fail —')


def svg(name):
    s = open(os.path.join(base, name[:-4] + '.svg')).read()
    s = re.sub(r'<\?xml.*?\?>|<!DOCTYPE.*?>', '', s, flags=re.S)
    return re.sub(r'<svg([^>]*?) width="[^"]+" height="[^"]+"', r'<svg\1', s, count=1)


html = re.sub(r'<p><img alt="Figure \d+" src="([^"]+)"\s*/?></p>\s*<p><em>(Figure \d+)\. (.*?)</em></p>',
              lambda m: f'<figure>{svg(m.group(1))}<figcaption><b>{m.group(2)}.</b>{m.group(3)}</figcaption></figure>',
              html, flags=re.S)


def table(m):
    body, cap = m.group(1), m.group(2)
    ncol = len(re.findall(r'<th[ >]', body.split('</tr>')[0]))
    cls = 'claims' if ncol == 2 else 'data'
    body = re.sub(r'<tr>(\s*<td><strong>BenchRouter)', r'<tr class="ours">\1', body)
    caption = ''
    if cap:
        c = re.match(r'<p><em>(Table \d+)\. (.*?)</em></p>', cap, re.S)
        caption = f'<caption><b>{c.group(1)}.</b>{c.group(2)}</caption>'
    return f'<table class="{cls}">{caption}{body}</table>'


html = re.sub(r'<table>(.*?)</table>\s*(<p><em>Table \d+\..*?</em></p>)?', table, html, flags=re.S)
html = re.sub(r'<th style="[^"]*">', '<th>', html); html = re.sub(r'<td style="[^"]*">', '<td>', html)
html = html.replace('(p50 / p95)</th>', '<span style="white-space:nowrap">(p50 / p95)</span></th>')

open(dst, 'w').write(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{htmllib.unescape(re.sub("<[^>]+>", "", title + ": " + subtitle))}</title>'
                     f'<meta name="author" content="Troy Simpson, Nav Patel"><style>{CSS.replace("__RUNNING_HEAD__", htmllib.unescape(title))}</style></head>'
                     f'<body>{html}</body></html>')
