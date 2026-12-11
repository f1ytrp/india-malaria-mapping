"""Supplementary Figure S5: Odisha 2025 comparison of V1 (OLD), V2-H, and reported indigenous API."""
import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import colormaps  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.colors import Normalize  # noqa: E402
from matplotlib.patches import Patch, Polygon  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
HOLDOUT_CSV = ROOT / 'docs/planning/checks/b9_2026-11-30/transfer/holdout_districts.csv'
V2H_GJ = ROOT / 'maps/interactive/malaria-v2h/Odisha-district-suitability.geojson'
NAT_GJ = ROOT / 'maps/interactive/national/india-district-malaria.geojson'
OUT = Path(__file__).with_suffix('.png')

API_BREAKS = [0.1, 0.3, 1.0, 5.0, 10.0]
BLUES = ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e']
EDGE = '#444444'
SUIT_LIMITS = (0.10, 0.70)

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']


def rings(geom):
    polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
    for poly in polys:
        yield poly[0]


def api_colour(v):
    for b, c in zip(API_BREAKS, BLUES):
        if v <= b:
            return c
    return BLUES[-1]


scores = {}
with HOLDOUT_CSV.open(encoding='utf-8') as f:
    for row in csv.DictReader(f):
        if row['state'] == 'Odisha' and row['year'] == '2025':
            scores[int(row['objectid'])] = {
                'district': row['district'],
                'used': row['used'] == 'True',
                'v1': float(row['score_v1']),
                'v2h': float(row['score_v2h']),
                'ind_api': float(row['indigenous_api']),
            }

# Cross-check with V2-H GeoJSON and national GeoJSON (GeoJSON uses all V2-H valid cells;
# holdout_districts.csv uses the V1+V2-H common mask so V1 and V2-H share identical pixels)
v2h_gj = json.loads(V2H_GJ.read_text(encoding='utf-8'))
nat_gj = json.loads(NAT_GJ.read_text(encoding='utf-8'))
nat_odisha = {
    int(f['properties']['boundary_objectid']): f['properties']
    for f in nat_gj['features']
    if f['properties'].get('state') == 'Odisha'
}

for feat in v2h_gj['features']:
    oid = int(feat['properties']['boundary_objectid'])
    assert oid in scores
    assert abs(nat_odisha[oid]['api_2025'] - scores[oid]['ind_api']) < 1e-3

v1_vals = [v['v1'] for v in scores.values()]
v2_vals = [v['v2h'] for v in scores.values()]
api_vals = [v['ind_api'] for v in scores.values()]
print(f'Odisha 2025 districts={len(scores)} (used={sum(v["used"] for v in scores.values())})')
print(f'V1 range: {min(v1_vals):.4f} to {max(v1_vals):.4f}')
print(f'V2-H range: {min(v2_vals):.4f} to {max(v2_vals):.4f}')
print(f'Indigenous API range: {min(api_vals):.4f} to {max(api_vals):.4f}')

fig, axes = plt.subplots(1, 3, figsize=(6.69, 3.35), dpi=200)
fig.patch.set_facecolor('white')

suit_norm = Normalize(*SUIT_LIMITS)
suit_cmap = colormaps['viridis']

xs_all, ys_all = [], []
for feat in v2h_gj['features']:
    for r in rings(feat['geometry']):
        xs_all.extend([pt[0] for pt in r])
        ys_all.extend([pt[1] for pt in r])
xmin, xmax = min(xs_all), max(xs_all)
ymin, ymax = min(ys_all), max(ys_all)
dx, dy = 0.03 * (xmax - xmin), 0.03 * (ymax - ymin)
aspect = 1 / math.cos(math.radians(0.5 * (ymin + ymax)))

panels = [
    ('a', 'V1 (OLD) score', 'v1'),
    ('b', 'V2-H score', 'v2h'),
    ('c', 'Reported indigenous API', 'ind_api'),
]

for ax, (letter, title, key) in zip(axes, panels):
    for feat in v2h_gj['features']:
        oid = int(feat['properties']['boundary_objectid'])
        rec = scores[oid]
        if key in ('v1', 'v2h'):
            fc = suit_cmap(suit_norm(rec[key]))
            hatch = '////' if not rec['used'] else None
        else:
            fc = api_colour(rec[key])
            hatch = None
        for r in rings(feat['geometry']):
            ax.add_patch(Polygon(
                r, closed=True, facecolor=fc, edgecolor=EDGE,
                linewidth=0.35, hatch=hatch
            ))
    ax.set_xlim(xmin - dx, xmax + dx)
    ax.set_ylim(ymin - dy, ymax + dy)
    ax.set_aspect(aspect)
    ax.axis('off')
    ax.text(0.02, 0.97, f'({letter})', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top', ha='left', color='#191919')
    ax.set_title(title, fontsize=9, color='#191919', pad=4)

# Shared suitability colorbar under panels (a) and (b)
cax = fig.add_axes([0.05, 0.14, 0.54, 0.04])
sm = ScalarMappable(norm=suit_norm, cmap=suit_cmap)
cb = fig.colorbar(sm, cax=cax, orientation='horizontal')
cb.ax.tick_params(labelsize=7)
cb.set_label('Suitability score (V1 and V2-H shared scale; hatched: Puri <90% mask)', fontsize=7, color='#191919')

# API legend under panel (c)
api_labels = [
    '<= 0.1',
    '0.1 to 0.3',
    '0.3 to 1.0',
    '1.0 to 5.0',
    '5.0 to 10.0',
]
handles = [Patch(facecolor=c, edgecolor=EDGE, linewidth=0.4, label=lbl) for c, lbl in zip(BLUES, api_labels)]
fig.legend(
    handles=handles,
    title='Indigenous API (per 1,000)',
    loc='lower right', bbox_to_anchor=(0.985, 0.02),
    ncol=2, fontsize=6.4, title_fontsize=7, frameon=False,
    handlelength=1.2, columnspacing=0.8, handletextpad=0.4
)

fig.subplots_adjust(left=0.015, right=0.985, top=0.90, bottom=0.25, wspace=0.06)
fig.savefig(OUT, dpi=200, facecolor='white')
print(f'suit_limits={SUIT_LIMITS}; api_breaks={API_BREAKS}; wrote {OUT.relative_to(ROOT).as_posix()}')
