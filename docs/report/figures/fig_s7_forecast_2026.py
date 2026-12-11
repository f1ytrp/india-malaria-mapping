"""Supplementary Figure S7: 2026 persistence forecast API across 408 units in 16 states."""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.patches import Patch, Polygon  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
FC_GJ = ROOT / 'maps/interactive/forecast-2026/forecast-2026.geojson'
NAT_GJ = ROOT / 'maps/interactive/national/india-district-malaria.geojson'
OUT = Path(__file__).with_suffix('.png')

BREAKS = [0.0027, 0.0071, 0.021, 0.088, 57]
BLUES = ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e']
ZERO, OTHER, EDGE = '#ffffff', '#dcdcdc', '#7a7a7a'

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']


def colour(v):
    if v is None:
        return OTHER
    if v == 0:
        return ZERO
    for b, c in zip(BREAKS, BLUES):
        if v <= b:
            return c
    return BLUES[-1]


def rings(geom):
    polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
    for poly in polys:
        yield poly[0]


nat = json.loads(NAT_GJ.read_text(encoding='utf-8'))
fc = json.loads(FC_GJ.read_text(encoding='utf-8'))

bg_patches = []
dna_patches = []
xs_all, ys_all = [], []
for f in nat['features']:
    dna = f['properties'].get('district') == 'DATA NOT AVAILABLE'
    for r in rings(f['geometry']):
        if dna:
            dna_patches.append(Polygon(r, closed=True, facecolor='#ffffff', edgecolor=EDGE, linewidth=0.18, hatch='////'))
        else:
            bg_patches.append(Polygon(r, closed=True))
        xs_all.extend([pt[0] for pt in r])
        ys_all.extend([pt[1] for pt in r])

fc_patches = []
fc_colors = []
unique_units = {}
for f in fc['features']:
    p = f['properties']
    oid = p['boundary_objectid']
    val = p.get('forecast_api')
    unique_units[oid] = (p['state'], val)
    c = colour(val)
    for r in rings(f['geometry']):
        fc_patches.append(Polygon(r, closed=True))
        fc_colors.append(c)

states = sorted(set(s for s, _ in unique_units.values()))
vals = [v for _, v in unique_units.values() if v is not None]
n_zero = sum(1 for v in vals if v == 0)
n_pos = sum(1 for v in vals if v > 0)
print(f'forecast units={len(unique_units)}, polygons={len(fc["features"])}, states={len(states)}, '
      f'zero={n_zero}, positive={n_pos}, min={min(vals):.4f}, max={max(vals):.4f}')

fig, ax = plt.subplots(figsize=(6.69, 6.3), dpi=200)
fig.patch.set_facecolor('white')
aspect = 1 / math.cos(math.radians(23))

ax.add_collection(PatchCollection(bg_patches, facecolor=OTHER, edgecolor='#b0b0b0', linewidth=0.16, zorder=1))
for dp in dna_patches:
    dp.set_zorder(2)
    ax.add_patch(dp)
ax.add_collection(PatchCollection(fc_patches, facecolor=fc_colors, edgecolor=EDGE, linewidth=0.22, zorder=3))

xmin, xmax = min(xs_all), max(xs_all)
ymin, ymax = min(ys_all), max(ys_all)
dx, dy = 0.02 * (xmax - xmin), 0.02 * (ymax - ymin)
ax.set_xlim(xmin - dx, xmax + dx)
ax.set_ylim(ymin - dy, ymax + dy)
ax.set_aspect(aspect)
ax.axis('off')
ax.text(0.02, 0.97, '(a)', transform=ax.transAxes, fontsize=9.5,
        fontweight='bold', va='top', ha='left', color='#191919')
ax.set_title('2026 point forecast API (408 units in 16 states)', fontsize=9.8, color='#191919', pad=4)

labels = ['0 (forecast zero)', f'> 0 to {BREAKS[0]:g}'] + [
    f'{lo:g} to {hi:g}' for lo, hi in zip(BREAKS[:-1], BREAKS[1:])
]
handles = [Patch(facecolor=ZERO, edgecolor=EDGE, linewidth=0.5, label=labels[0])]
handles += [Patch(facecolor=c, edgecolor=EDGE, linewidth=0.5, label=lbl) for c, lbl in zip(BLUES, labels[1:])]
handles += [
    Patch(facecolor=OTHER, edgecolor='#b0b0b0', linewidth=0.5, label='Not in 16-state forecast'),
    Patch(facecolor='#ffffff', edgecolor=EDGE, linewidth=0.5, hatch='////', label='No NCVBDC unit'),
]

ax.legend(
    handles=handles,
    title='Forecast API 2026\n(per 1,000 people; national classes)',
    loc='lower right', bbox_to_anchor=(0.98, 0.02),
    fontsize=7.2, title_fontsize=7.8, frameon=True, facecolor='white', edgecolor='#dddddd',
    framealpha=0.95
)

fig.subplots_adjust(left=0.02, right=0.98, top=0.94, bottom=0.02)
fig.savefig(OUT, dpi=200, facecolor='white')
print(f'breaks={BREAKS}; wrote {OUT.relative_to(ROOT).as_posix()}')
