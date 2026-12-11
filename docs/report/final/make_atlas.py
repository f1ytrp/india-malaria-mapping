"""Make one atlas montage per state from the QGIS map exports in maps/demonstration/ (2023 and 2025, API and total
cases), for the appendix of the final report. Writes docs/report/final/figures/atlas/<state>.png.
  .venv/Scripts/python.exe docs/report/final/make_atlas.py
"""
from pathlib import Path
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / 'maps/demonstration'
OUT = Path(__file__).resolve().parent / 'figures/atlas'
OUT.mkdir(parents=True, exist_ok=True)


def trim(im, pad=12):
    bg = Image.new(im.mode, im.size, (255, 255, 255))
    box = ImageChops.difference(im, bg).getbbox()
    if not box:
        return im
    l, t, r, b = box
    return im.crop((max(0, l - pad), max(0, t - pad), min(im.width, r + pad), min(im.height, b + pad)))


B14 = ROOT / 'docs/planning/checks/b14_2026-12-08/render'
in_b14 = {p.stem[len('sheet_'):].lower().replace('_', '-') for p in B14.glob('sheet_*.png')}
# The B14 sheets already show 2022-2025 for 26 states; montage only the states they do not cover.
states = sorted({p.name.split('-malaria-')[0] for p in SRC.glob('*-malaria-*.png')} - {'india-district'} - in_b14)
for s in states:
    panels = []
    for measure in ('api', 'total-cases'):
        for year in ('2023', '2025'):
            p = SRC / f'{s}-malaria-{year}-{measure}.png'
            if p.exists():
                panels.append(trim(Image.open(p).convert('RGB')))
    # 4 panels: 2023 | 2025 in two rows (API, total). 2 panels (no 2025 export): side by side.
    w = max(p.width for p in panels)
    h = max(p.height for p in panels)
    rows = (len(panels) + 1) // 2
    sheet = Image.new('RGB', (2 * w + 20, rows * h + 20 * (rows - 1)), 'white')
    for i, p in enumerate(panels):
        sheet.paste(p, ((i % 2) * (w + 20), (i // 2) * (h + 20)))
    if sheet.width > 2000:
        sheet = sheet.resize((2000, round(sheet.height * 2000 / sheet.width)), Image.LANCZOS)
    sheet.quantize(colors=96).save(OUT / f'{s}.png', optimize=True)
print(f'B14 sheets: {len(in_b14)}; montaged here: {", ".join(states)}\nstates: {len(states)}; montages written to {OUT.relative_to(ROOT).as_posix()}')
