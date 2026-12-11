"""Supplementary Figure S4: V2-H cell suitability scores in 2025 across all seven states."""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import colormaps  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.colors import Normalize  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402
import numpy as np  # noqa: E402
from osgeo import gdal  # noqa: E402

gdal.UseExceptions()

ROOT = Path(__file__).resolve().parents[3]
DIR = ROOT / 'maps/interactive/malaria-v2h'
OUT = Path(__file__).with_suffix('.png')

STATES = [
    ('MadhyaPradesh', 'Madhya Pradesh'),
    ('Maharashtra', 'Maharashtra'),
    ('Odisha', 'Odisha'),
    ('Chhattisgarh', 'Chhattisgarh'),
    ('Jharkhand', 'Jharkhand'),
    ('Karnataka', 'Karnataka'),
    ('Kerala', 'Kerala'),
]
VMIN, VMAX = 0.0, 0.60
EDGE = '#555555'

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']


def read_tif(path):
    ds = gdal.Open(str(path))
    band = ds.GetRasterBand(1)
    arr = band.ReadAsArray().astype('float64')
    nd = band.GetNoDataValue()
    mask = ~np.isfinite(arr)
    if nd is not None:
        mask |= (arr == nd)
    arr[mask] = np.nan
    left, step, _, top, _, down = ds.GetGeoTransform()
    extent = (left, left + ds.RasterXSize * step, top + ds.RasterYSize * down, top)
    return arr, extent


def rings(geom):
    polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
    for poly in polys:
        yield poly[0]


fig = plt.figure(figsize=(6.69, 6.9), dpi=200)
fig.patch.set_facecolor('white')
gs = fig.add_gridspec(3, 3, left=0.03, right=0.98, top=0.94, bottom=0.04, wspace=0.10, hspace=0.18)

norm = Normalize(vmin=VMIN, vmax=VMAX)
cmap = colormaps['viridis'].copy()
cmap.set_bad('white', alpha=0.0)

axes = [fig.add_subplot(gs[i // 3, i % 3]) for i in range(9)]

for idx, (slug, label) in enumerate(STATES):
    ax = axes[idx]
    letter = chr(ord('a') + idx)
    arr, extent = read_tif(DIR / f'{slug}-2025-V2H.tif')
    gj = json.loads((DIR / f'{slug}-district-suitability.geojson').read_text(encoding='utf-8'))

    mid_lat = 0.5 * (extent[2] + extent[3])
    aspect = 1 / math.cos(math.radians(mid_lat))

    ax.imshow(arr, extent=extent, cmap=cmap, norm=norm, interpolation='nearest', aspect=aspect)

    patches = []
    xs_all, ys_all = [], []
    for feat in gj['features']:
        for r in rings(feat['geometry']):
            patches.append(Polygon(r, closed=True))
            xs_all.extend([pt[0] for pt in r])
            ys_all.extend([pt[1] for pt in r])
    pc = PatchCollection(patches, facecolor='none', edgecolor=EDGE, linewidth=0.3)
    ax.add_collection(pc)

    xmin, xmax = min(xs_all), max(xs_all)
    ymin, ymax = min(ys_all), max(ys_all)
    dx, dy = 0.03 * (xmax - xmin), 0.03 * (ymax - ymin)
    ax.set_xlim(xmin - dx, xmax + dx)
    ax.set_ylim(ymin - dy, ymax + dy)
    ax.set_aspect(aspect)
    ax.axis('off')

    # Align panel letter and title to the uniform grid cell top in each row
    cell = gs[idx // 3, idx % 3].get_position(fig)
    y_lbl = cell.y1 + 0.010
    fig.text(cell.x0 + 0.005, y_lbl, f'({letter})', fontsize=8.8,
             fontweight='bold', va='bottom', ha='left', color='#191919')
    fig.text(0.5 * (cell.x0 + cell.x1) + 0.015, y_lbl, label, fontsize=9,
             va='bottom', ha='center', color='#191919')

    valid = arr[np.isfinite(arr)]
    print(f'{label}: districts={len(gj["features"])}, min={valid.min():.4f}, max={valid.max():.4f}')

# Hide the 2 unused panels and place the shared legend there
axes[7].axis('off')
axes[8].axis('off')

cax = fig.add_axes([0.39, 0.16, 0.54, 0.026])
sm = ScalarMappable(norm=norm, cmap=cmap)
cb = fig.colorbar(sm, cax=cax, orientation='horizontal', extend='max')
cb.ax.tick_params(labelsize=7.5)
cb.set_label('V2-H suitability score 2025 (scale 0 to 0.60, clipped at 0.60)', fontsize=7.8, color='#191919')

line_handle = [Line2D([0], [0], color=EDGE, lw=0.8, label='District boundary')]
axes[7].legend(handles=line_handle, loc='upper left', bbox_to_anchor=(0.05, 0.72),
               fontsize=7.5, frameon=False)

fig.savefig(OUT, dpi=200, facecolor='white')
print(f'scale=({VMIN}, {VMAX}); wrote {OUT.relative_to(ROOT).as_posix()}')
