"""Supplementary Figure S8: hotspot map sheet cropped to half an A4 page."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / 'docs/planning/checks/hot01_2026-11-30/out/hotspots-map-sheet.png'
OUT = Path(__file__).with_suffix('.png')

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']

arr = np.array(Image.open(SRC).convert('RGB'))
nonwhite = np.any(arr < 248, axis=2)
row_has = nonwhite.any(axis=1)
h = arr.shape[0]

# Find the first blank gap right below the two-line top figure title (around rows 55-75)
in_text = False
gaps = []
gap_start = None
for r in range(int(h * 0.10)):
    if row_has[r]:
        in_text = True
        if gap_start is not None:
            gaps.append((gap_start, r - 1))
            gap_start = None
    elif in_text and gap_start is None:
        gap_start = r
# Pick the first substantial gap (>= 8 px) below the two-line header
big_gaps = [g for g in gaps if g[1] - g[0] >= 8]
top_cut = (big_gaps[0][0] + big_gaps[0][1]) // 2 if big_gaps else 66

cropped = arr[top_cut:, :, :]
nw = np.any(cropped < 248, axis=2)
ys, xs = np.where(nw)
pad = 4
y0 = max(0, int(ys.min()) - pad)
y1 = min(cropped.shape[0], int(ys.max()) + pad + 1)
x0 = max(0, int(xs.min()) - pad)
x1 = min(cropped.shape[1], int(xs.max()) + pad + 1)
trimmed = cropped[y0:y1, x0:x1]

ch, cw = trimmed.shape[:2]
width_in = 6.69
height_in = width_in * (ch / cw)

fig = plt.figure(figsize=(width_in, height_in), dpi=200)
fig.patch.set_facecolor('white')
ax = fig.add_axes([0, 0, 1, 1])
ax.imshow(trimmed, interpolation='bilinear')
ax.axis('off')
fig.savefig(OUT, dpi=200, facecolor='white')

print(f'orig={(arr.shape[1], arr.shape[0])}, cropped={(cw, ch)}, '
      f'size_cm=({width_in * 2.54:.1f}, {height_in * 2.54:.1f}); wrote {OUT.relative_to(ROOT).as_posix()}')
