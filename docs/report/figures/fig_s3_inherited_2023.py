"""Supplementary Figure S3: inherited 2023 AHP suitability maps for six states."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_suffix('.png')

STATES = [
    ('Bihar', 'Bihar_suitability_map.png'),
    ('Haryana', 'Haryana_suitability_map.png'),
    ('Himachal Pradesh', 'HimachalPradesh_suitability_map.png'),
    ('Punjab', 'Punjab_suitability_map.png'),
    ('Rajasthan', 'Rajasthan_suitability_map.png'),
    ('Uttarakhand', 'Uttarakhand_suitability_map.png'),
]

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']


def crop_map(path):
    arr = np.array(Image.open(path).convert('RGB'))
    nonwhite = np.any(arr < 248, axis=2)
    row_has = nonwhite.any(axis=1)
    h = arr.shape[0]
    # Find the blank gap between top title and map body (around 3% to 18% of height)
    blank_rows = [r for r in range(int(h * 0.03), int(h * 0.18)) if not row_has[r]]
    top_cut = blank_rows[-1] - 4 if blank_rows else int(h * 0.10)
    sub = arr[top_cut:, :, :]
    nw = np.any(sub < 248, axis=2)
    ys, xs = np.where(nw)
    pad = 8
    y0 = max(0, int(ys.min()) - pad)
    y1 = min(sub.shape[0], int(ys.max()) + pad + 1)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(sub.shape[1], int(xs.max()) + pad + 1)
    return sub[y0:y1, x0:x1], (arr.shape[1], arr.shape[0]), (x1 - x0, y1 - y0)


fig, axes = plt.subplots(3, 2, figsize=(6.69, 8.1), dpi=200)
fig.patch.set_facecolor('white')

for idx, (ax, (name, fname)) in enumerate(zip(axes.flat, STATES)):
    letter = chr(ord('a') + idx)
    cropped, orig_sz, crop_sz = crop_map(ROOT / 'maps/multi-state' / fname)
    ax.imshow(cropped, interpolation='bilinear')
    ax.axis('off')
    ax.text(0.01, 1.03, f'({letter})', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='bottom', ha='left', color='#191919')
    ax.set_title(name, fontsize=9.5, color='#191919', pad=4)
    print(f'{name}: orig={orig_sz}, cropped={crop_sz}')

fig.text(
    0.5, 0.012,
    'Shared legend: YlOrRd colour ramp from low (pale yellow) to high (dark red) suitability;\n'
    'each inherited 2023 map keeps its own state score range.',
    ha='center', va='bottom', fontsize=6.8, color='#444444', linespacing=1.25
)
fig.subplots_adjust(left=0.015, right=0.985, top=0.96, bottom=0.06, wspace=0.05, hspace=0.14)
fig.savefig(OUT, dpi=200, facecolor='white')
print(f'panels={len(STATES)}; wrote {OUT.relative_to(ROOT).as_posix()}')
