"""Build an HTML file (and a PDF with headless Chrome or Edge) from a Markdown report.
Default source docs/report/PROJECT_REPORT.md; another source can be given as the first argument, for example
  .venv/Scripts/python.exe docs/report/build_pdf.py docs/report/final/FINAL_REPORT.md
Lines that start with '<' are copied as raw HTML (title page, page breaks).
With --compact (after the source path), images are copied to a temporary folder, scaled to at most 1800 px wide
and saved as JPEG (quality 85) before printing, which makes the PDF much smaller; the HTML file keeps the originals.

A small Markdown converter for the elements this report uses: headings, paragraphs, tables, nested lists, block
quotes, fenced code, images and inline bold, italic, code and links. No third-party package is needed.
  .venv/Scripts/python.exe docs/report/build_pdf.py            (writes the HTML, then tries the PDF)
"""
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARGS = [a for a in sys.argv[1:] if a != '--compact']
COMPACT = '--compact' in sys.argv
SRC = Path(ARGS[0]).resolve() if ARGS else HERE / 'PROJECT_REPORT.md'
OUT_HTML = SRC.with_suffix('.html')
OUT_PDF = SRC.with_suffix('.pdf')
CSS = """
@page { size: A4; margin: 16mm 14mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 9.8pt; line-height: 1.42; color: #191919; }
h1 { font-size: 16.5pt; margin: 0 0 8pt; }
h2 { font-size: 13pt; margin: 16pt 0 6pt; border-bottom: 1px solid #ccc; page-break-after: avoid; break-after: avoid; }
h3 { font-size: 11pt; margin: 11pt 0 4pt; page-break-after: avoid; break-after: avoid; }
h4 { font-size: 10pt; margin: 8pt 0 3pt; page-break-after: avoid; break-after: avoid; }
h5 { font-size: 9.2pt; margin: 6pt 0 2pt; page-break-after: avoid; break-after: avoid; }
table { border-collapse: collapse; margin: 6pt 0 10pt; font-size: 8.2pt; page-break-inside: auto; width: 100%; }
th, td { border: 1px solid #c8c8c8; padding: 2.5pt 4pt; vertical-align: top; }
th { background: #f0f0f0; text-align: left; } tr { page-break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 8.4pt; background: #f4f4f4; padding: 0 2px; word-break: break-all; }
pre { background: #f4f4f4; padding: 6pt; font-size: 8.4pt; white-space: pre-wrap; }
pre code { background: none; }
blockquote { border-left: 3px solid #b23c17; margin: 8pt 0; padding: 2pt 10pt; background: #fbf4f1; }
img { max-width: 100%; max-height: 120mm; width: auto; height: auto; display: block; margin: 8pt auto 2pt; page-break-inside: avoid; break-inside: avoid; page-break-after: avoid; break-after: avoid; }
figure.single-fig { margin: 8pt 0 8pt; page-break-inside: avoid; break-inside: avoid; }
figure.single-fig img { margin: 0 auto 3pt; }
figure.single-fig figcaption { font-size: 8.8pt; line-height: 1.35; color: #222; margin-top: 2pt; }
p.tbl-caption { page-break-after: avoid; break-after: avoid; margin-bottom: 3pt; }
.img-row { display: flex; flex-wrap: nowrap; gap: 6pt; margin: 5pt 0 7pt; page-break-inside: avoid; align-items: flex-start; }
.img-row figure { flex: 1 1 0; margin: 0; text-align: center; min-width: 0; }
.img-row img { max-width: 100%; max-height: 76mm; width: auto; height: auto; margin: 0 auto 2pt; }
.img-row figcaption { font-size: 7pt; color: #333; word-break: break-word; line-height: 1.2; }
li { margin: 1.5pt 0; }
.pb { page-break-before: always; }
.titlepage { text-align: center; padding-top: 40mm; }
.titlepage h1 { font-size: 22pt; line-height: 1.25; margin-bottom: 14pt; }
.titlepage p { font-size: 11.5pt; margin: 5pt 0; }
.titlepage .sub { font-size: 13pt; color: #444; margin-bottom: 26pt; }
.cap { font-size: 8.6pt; color: #333; margin: 2pt 6pt 12pt; }
.keybox { border: 1px solid #257de0; background: #f2f7fd; padding: 4pt 10pt; margin: 8pt 0; }
img.half { max-width: 49%; display: inline-block; margin: 4pt 0; }
"""


def inline(text):
    parts = re.split(r'(`[^`]*`)', text)
    out = []
    for p in parts:
        if p.startswith('`') and p.endswith('`') and len(p) >= 2:
            out.append(f'<code>{html.escape(p[1:-1])}</code>')
            continue
        s = html.escape(p, quote=False)
        s = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img alt="\1" src="\2">', s)
        s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', s)
        s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
        s = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', s)
        out.append(s)
    return ''.join(out)


def split_row(line):
    line = line.strip().strip('|')
    cells, cur, i = [], '', 0
    while i < len(line):
        if line[i] == '\\' and i + 1 < len(line) and line[i + 1] == '|':
            cur += '|'
            i += 2
            continue
        if line[i] == '|':
            cells.append(cur)
            cur = ''
        else:
            cur += line[i]
        i += 1
    cells.append(cur)
    return [c.strip() for c in cells]


def convert(md):
    lines = md.split('\n')
    out, i = [], 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        if line.startswith('<'):
            out.append(line)
            i += 1
            continue
        if line.startswith('```'):
            j = i + 1
            while j < len(lines) and not lines[j].startswith('```'):
                j += 1
            out.append('<pre><code>' + html.escape('\n'.join(lines[i + 1:j])) + '</code></pre>')
            i = j + 1
            continue
        m = re.match(r'^(#{1,5}) (.*)', line)
        if m:
            n = len(m.group(1))
            out.append(f'<h{n}>{inline(m.group(2))}</h{n}>')
            i += 1
            continue
        if line.startswith('>'):
            block = []
            while i < len(lines) and lines[i].startswith('>'):
                block.append(lines[i][1:].lstrip(' ') if len(lines[i]) > 1 else '')
                i += 1
            out.append('<blockquote>' + convert('\n'.join(block)) + '</blockquote>')
            continue
        if line.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append(lines[i])
                i += 1
            head = split_row(rows[0])
            body = [split_row(r) for r in rows[2:]] if len(rows) > 1 and re.match(r'^\|[\s:|-]+\|?$', rows[1]) else \
                [split_row(r) for r in rows[1:]]
            t = '<table><thead><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in head) + '</tr></thead><tbody>'
            t += ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in body)
            out.append(t + '</tbody></table>')
            continue
        if re.match(r'^\s*([-*]|\d+\.) ', line):
            block = []
            while i < len(lines) and lines[i].strip() and (re.match(r'^\s*([-*]|\d+\.) ', lines[i]) or
                                                          lines[i].startswith('  ')):
                block.append(lines[i].rstrip())
                i += 1
            out.append(list_html(block))
            continue
        para = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r'^(#|\||>|```|\s*([-*]|\d+\.) )', lines[i]):
            para.append(lines[i].rstrip())
            i += 1
        text = ' '.join(para)
        img_lines = [re.fullmatch(r'!\[([^\]]*)\]\(([^)]+)\)', p.strip()) for p in para]
        if all(img_lines) and (len(para) >= 2 or not img_lines[0].group(1).startswith('Figure ')):
            figs = ''.join(
                f'<figure><img alt="{html.escape(m.group(1), quote=True)}" '
                f'src="{html.escape(m.group(2), quote=True)}">'
                f'<figcaption>{html.escape(m.group(1))}</figcaption></figure>'
                for m in img_lines
            )
            out.append(f'<div class="img-row">{figs}</div>')
        elif len(para) == 1 and img_lines[0] and img_lines[0].group(1).startswith('Figure '):
            img_html = inline(text)
            cap_html = ''
            k = i
            while k < len(lines) and not lines[k].strip():
                k += 1
            if k < len(lines) and re.match(r'^Figure \d+\.', lines[k].strip()):
                cap_para = [lines[k].rstrip()]
                k += 1
                while k < len(lines) and lines[k].strip() and not re.match(r'^(#|\||>|```|\s*([-*]|\d+\.) )', lines[k]):
                    cap_para.append(lines[k].rstrip())
                    k += 1
                cap_html = f'<figcaption>{inline(" ".join(cap_para))}</figcaption>'
                i = k
            out.append(f'<figure class="single-fig">{img_html}{cap_html}</figure>')
        else:
            if text.startswith('!['):
                out.append(inline(text))
            elif re.match(r'^Table \d+\.', text):
                out.append(f'<p class="tbl-caption">{inline(text)}</p>')
            else:
                out.append(f'<p>{inline(text)}</p>')
    return '\n'.join(out)


def list_html(block):
    indent = len(block[0]) - len(block[0].lstrip())
    tag = 'ol' if re.match(r'^\s*\d+\.', block[0]) else 'ul'
    items, cur = [], None
    for line in block:
        ind = len(line) - len(line.lstrip())
        m = re.match(r'^\s*([-*]|\d+\.) (.*)', line)
        if m and ind == indent:
            cur = [m.group(2), []]
            items.append(cur)
        elif cur is not None:
            cur[1].append(line)
    out = f'<{tag}>'
    for text, sub in items:
        out += f'<li>{inline(text)}'
        if sub and re.match(r'^\s*([-*]|\d+\.) ', sub[0]):
            out += list_html(sub)
        elif sub:
            out += ' ' + inline(' '.join(s.strip() for s in sub))
        out += '</li>'
    return out + f'</{tag}>'


body = convert(SRC.read_text(encoding='utf-8'))
OUT_HTML.write_text(f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>Project report</title><style>{CSS}'
                    f'</style></head><body>{body}</body></html>', encoding='utf-8')
print(f'wrote {OUT_HTML.name}')
print_html = OUT_HTML
if COMPACT:
    from PIL import Image
    tmp = Path(tempfile.mkdtemp(prefix='report_print_'))
    html_text = OUT_HTML.read_text(encoding='utf-8')
    for k, src in enumerate(sorted(set(re.findall(r'src="([^"]+)"', html_text)))):
        im = Image.open((SRC.parent / src).resolve()).convert('RGB')
        if im.width > 1800:
            im = im.resize((1800, round(im.height * 1800 / im.width)), Image.LANCZOS)
        dst = tmp / f'img{k:03d}.jpg'
        im.save(dst, quality=85, optimize=True)
        html_text = html_text.replace(f'src="{src}"', f'src="{dst.as_uri()}"')
    print_html = tmp / OUT_HTML.name
    print_html.write_text(html_text, encoding='utf-8')
    print(f'compact images in {tmp}')
browsers = [shutil.which('chromium'), shutil.which('chrome'), shutil.which('google-chrome'), '/usr/bin/chromium',
            r'C:\Program Files\Google\Chrome\Application\chrome.exe',
            r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe']
for b in browsers:
    if b and Path(b).exists():
        with tempfile.TemporaryDirectory() as udir:
            subprocess.run([b, '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
                            f'--user-data-dir={udir}',
                            f'--print-to-pdf={OUT_PDF}', print_html.as_uri()], check=True, capture_output=True, timeout=300)
        print(f'wrote {OUT_PDF.name} with {Path(b).name}')
        break
else:
    print('no Chrome or Edge found: open the HTML in a browser and print to PDF')
