"""Supplementary Figure S2: national district malaria API, 2022 to 2025."""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.patches import Patch, Polygon  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / 'maps/interactive/national/india-district-malaria.geojson'
OUT = Path(__file__).with_suffix('.png')

YEARS = (2022, 2023, 2024, 2025)
BREAKS = [0.0027, 0.0071, 0.021, 0.088, 57]
BLUES = ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e']
ZERO, NODATA, EDGE = '#ffffff', '#c9c9c9', '#8a8a8a'

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']


def colour(v):
    if v is None:
        return NODATA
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


data = json.loads(SRC.read_text(encoding='utf-8'))
features = data['features']

fig, axes = plt.subplots(2, 2, figsize=(6.69, 7.35), dpi=200)
fig.patch.set_facecolor('white')
aspect = 1 / math.cos(math.radians(23))

geom_rings = []
all_x, all_y = [], []
for f in features:
    p = f['properties']
    dna = p.get('district') == 'DATA NOT AVAILABLE'
    rlist = list(rings(f['geometry']))
    for r in rlist:
        xs = [pt[0] for pt in r]
        ys = [pt[1] for pt in r]
        all_x.extend([min(xs), max(xs)])
        all_y.extend([min(ys), max(ys)])
    geom_rings.append((p, dna, rlist))

xmin, xmax = min(all_x), max(all_x)
ymin, ymax = min(all_y), max(all_y)
dx = 0.02 * (xmax - xmin)
dy = 0.02 * (ymax - ymin)

for idx, (ax, year) in enumerate(zip(axes.flat, YEARS)):
    letter = chr(ord('a') + idx)
    counts = {'no data': 0, 'zero': 0, 'positive': 0, 'no reporting unit': 0}
    patches = []
    facecolors = []
    hatched = []

    for p, dna, rlist in geom_rings:
        v = p.get(f'api_{year}')
        if dna:
            counts['no reporting unit'] += 1
        else:
            counts['no data' if v is None else 'zero' if v == 0 else 'positive'] += 1
        fc = '#ffffff' if dna else colour(v)
        for r in rlist:
            poly = Polygon(r, closed=True)
            if dna:
                hatched.append(Polygon(r, closed=True, facecolor='#ffffff', edgecolor=EDGE,
                                       linewidth=0.12, hatch='////'))
            else:
                patches.append(poly)
                facecolors.append(fc)

    pc = PatchCollection(patches, facecolor=facecolors, edgecolor=EDGE, linewidth=0.12)
    ax.add_collection(pc)
    for hp in hatched:
        ax.add_patch(hp)

    ax.set_xlim(xmin - dx, xmax + dx)
    ax.set_ylim(ymin - dy, ymax + dy)
    ax.set_aspect(aspect)
    ax.axis('off')
    ax.text(0.02, 0.97, f'({letter})', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top', ha='left', color='#191919')
    ax.set_title(f'{year}', fontsize=9.5, color='#191919', pad=3)
    print(f'{year}: units={len(features)}, {counts}')

labels = ['0 (reported zero)', f'> 0 to {BREAKS[0]:g}'] + [
    f'{lo:g} to {hi:g}' for lo, hi in zip(BREAKS[:-1], BREAKS[1:])
]
handles = [Patch(facecolor=ZERO, edgecolor=EDGE, linewidth=0.5, label=labels[0])]
handles += [Patch(facecolor=c, edgecolor=EDGE, linewidth=0.5, label=lbl) for c, lbl in zip(BLUES, labels[1:])]
handles += [
    Patch(facecolor=NODATA, edgecolor=EDGE, linewidth=0.5, label='No data (unvalidated)'),
    Patch(facecolor='#ffffff', edgecolor=EDGE, linewidth=0.5, hatch='////', label='No NCVBDC unit'),
]

fig.legend(
    handles=handles,
    title='API (total cases per 1,000 people; national pooled 2022 to 2025 classes)',
    loc='lower center', bbox_to_anchor=(0.5, 0.01),
    ncol=4, fontsize=6.8, title_fontsize=7.4, frameon=False,
    handlelength=1.4, columnspacing=1.0, handletextpad=0.5
)
fig.subplots_adjust(left=0.01, right=0.99, top=0.96, bottom=0.11, wspace=0.03, hspace=0.08)
fig.savefig(OUT, dpi=200, facecolor='white')
print(f'breaks={BREAKS}; wrote {OUT.relative_to(ROOT).as_posix()}')
