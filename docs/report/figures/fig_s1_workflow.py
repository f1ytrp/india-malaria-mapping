"""Supplementary Figure S1: workflow chart of the malaria suitability and forecast study."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_suffix('.png')

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']

fig, ax = plt.subplots(figsize=(6.69, 4.3), dpi=200)
fig.patch.set_facecolor('white')
ax.set_facecolor('white')
ax.set_xlim(0, 100)
ax.set_ylim(1, 61)
ax.axis('off')

# Style groups: (facecolor, edgecolor, textcolor)
OBS_STYLE = ('#eaf2fb', '#2b6cb0', '#1a202c')
MOD_STYLE = ('#eef7f2', '#2f855a', '#1a202c')
VAL_STYLE = ('#fff5eb', '#c05621', '#1a202c')
OUT_STYLE = ('#f5f3ff', '#6b46c1', '#1a202c')

boxes = {}


def add_box(key, cx, cy, w, h, text, style, fontsize=6.4):
    fc, ec, tc = style
    patch = FancyBboxPatch(
        (cx - w / 2, cy - h / 2), w, h,
        boxstyle='round,pad=0.35,rounding_size=1.1',
        facecolor=fc, edgecolor=ec, linewidth=1.0, zorder=3
    )
    ax.add_patch(patch)
    ax.text(cx, cy, text, ha='center', va='center', fontsize=fontsize,
            color=tc, linespacing=1.22, zorder=4)
    boxes[key] = (cx, cy, w, h)


def arrow(src, dst, src_side='right', dst_side='left', offset_src=(0, 0), offset_dst=(0, 0)):
    sx, sy, sw, sh = boxes[src]
    dx, dy, dw, dh = boxes[dst]

    def anchor(x, y, w, h, side):
        if side == 'right':
            return x + w / 2 + 0.35, y
        if side == 'left':
            return x - w / 2 - 0.35, y
        if side == 'top':
            return x, y + h / 2 + 0.35
        if side == 'bottom':
            return x, y - h / 2 - 0.35
        return x, y

    p1 = anchor(sx, sy, sw, sh, src_side)
    p2 = anchor(dx, dy, dw, dh, dst_side)
    p1 = (p1[0] + offset_src[0], p1[1] + offset_src[1])
    p2 = (p2[0] + offset_dst[0], p2[1] + offset_dst[1])
    arr = FancyArrowPatch(
        p1, p2,
        arrowstyle='-|>,head_length=4.0,head_width=2.3',
        color='#4a5568', linewidth=0.95, zorder=2,
        shrinkA=1.0, shrinkB=1.0
    )
    ax.add_patch(arr)


add_box('ncvbdc', 10.0, 53.0, 15.0, 8.8, 'NCVBDC tables\n(2022 to 2025)', OBS_STYLE)
add_box('parse', 31.0, 53.0, 17.0, 8.8, 'Parse and check totals\n(blank vs 0, sums)', OBS_STYLE)
add_box('crosswalk', 55.0, 53.0, 19.0, 8.8, 'Crosswalk to districts\n(682 units, 36 states)', OBS_STYLE)
add_box('obsmaps', 86.0, 53.0, 18.0, 8.8, 'Observation maps\n(national & state)', OBS_STYLE)

add_box('outlook', 10.0, 31.5, 15.0, 8.8, 'Outlook\n(2022-2025\nmean & SD)', OUT_STYLE)
add_box('predtest', 31.0, 31.5, 15.0, 8.8, 'Predictor test\n(5 candidates)', VAL_STYLE)
add_box('forecast', 50.0, 31.5, 15.0, 8.8, '2026 forecast\n(B0, 408 units)', OUT_STYLE)
add_box('areatool', 69.0, 31.5, 15.0, 8.8, 'Area map tool\n(state/district\npacks)', OUT_STYLE)
add_box('hotspots', 91.0, 31.5, 14.5, 8.8, "Hotspots\n(Moran's I\n& LISA)", OUT_STYLE)

add_box('gee', 10.0, 10.0, 15.0, 8.8, 'Earth Engine layers\n(CHIRPS, ERA5,\ncover)', MOD_STYLE)
add_box('scores', 31.0, 10.0, 17.0, 8.8, 'V1 (inherited AHP)\n& V2-H scores', MOD_STYLE)
add_box('freeze', 53.0, 10.0, 16.0, 8.8, 'Freeze\n(SHA-256 selection)', VAL_STYLE)
add_box('holdout', 75.0, 10.0, 17.0, 8.8, "Hold-out test vs\nlast year's rate", VAL_STYLE)

arrow('ncvbdc', 'parse')
arrow('parse', 'crosswalk')
arrow('crosswalk', 'obsmaps')

arrow('gee', 'scores')
arrow('scores', 'freeze')
arrow('freeze', 'holdout')

arrow('scores', 'outlook', 'top', 'bottom', offset_src=(-4.0, 0), offset_dst=(2.5, 0))
arrow('scores', 'predtest', 'top', 'bottom')
arrow('crosswalk', 'predtest', 'bottom', 'top', offset_src=(-4.0, 0), offset_dst=(3.0, 0))
arrow('predtest', 'forecast')
arrow('forecast', 'areatool')

arrow('obsmaps', 'hotspots', 'bottom', 'top', offset_src=(3.5, 0), offset_dst=(0, 0))
arrow('obsmaps', 'holdout', 'bottom', 'top', offset_src=(-2.0, 0), offset_dst=(2.0, 0))

fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
fig.savefig(OUT, dpi=200, facecolor='white')
print(f'boxes={len(boxes)}; wrote {OUT.relative_to(ROOT).as_posix()}')
