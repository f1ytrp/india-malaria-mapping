"""Figure 1: national district map of 2025 malaria API (total cases per 1,000), NCVBDC.

Input: maps/interactive/national/india-district-malaria.geojson (field api_2025; one feature per map unit).
Classes: the national QGIS project's pooled 2022-2025 upper class limits, printed in
docs/planning/checks/jk_style_2026-12-06/build_output.txt ("breaks api (pooled 2022-2025, national)").
Zero has its own class (white); no data is grey; the Jammu and Kashmir polygon "DATA NOT AVAILABLE" is hatched.
  .venv/Scripts/python.exe docs/report/figures/fig1_national_api_2025.py
"""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch, Polygon  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / 'maps/interactive/national/india-district-malaria.geojson'
OUT = Path(__file__).with_suffix('.png')
BREAKS = [0.0027, 0.0071, 0.021, 0.088, 57]          # build_output.txt line "breaks api (pooled 2022-2025, national)"
BLUES = ['#cce3fd', '#84b9f3', '#338ced', '#1b64be', '#0e3d7e']   # sequential blue, light -> dark
ZERO, NODATA, EDGE = '#ffffff', '#c9c9c9', '#8a8a8a'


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
        yield poly[0]                                    # outer ring; holes are tiny at this scale


data = json.loads(SRC.read_text(encoding='utf-8'))
fig, ax = plt.subplots(figsize=(7.2, 8.2))
counts = {'no data': 0, 'zero': 0, 'positive': 0, 'no reporting unit': 0}
for f in data['features']:
    p, g = f['properties'], f['geometry']
    v = p.get('api_2025')
    dna = p.get('district') == 'DATA NOT AVAILABLE'
    if dna:
        counts['no reporting unit'] += 1
    else:
        counts['no data' if v is None else 'zero' if v == 0 else 'positive'] += 1
    for ring in rings(g):
        ax.add_patch(Polygon(ring, closed=True, facecolor='#ffffff' if dna else colour(v),
                             edgecolor=EDGE, linewidth=0.15, hatch='////' if dna else None))
ax.autoscale_view()
ax.set_aspect(1 / math.cos(math.radians(23)))          # plate carree at India's mid-latitude
ax.axis('off')
labels = ['0 (reported zero)'] + [f'{lo:g} to {hi:g}' for lo, hi in zip([0] + BREAKS[:-1], BREAKS)]
labels[1] = f'> 0 to {BREAKS[0]:g}'
handles = [Patch(facecolor=ZERO, edgecolor=EDGE, label=labels[0])]
handles += [Patch(facecolor=c, edgecolor=EDGE, label=l) for c, l in zip(BLUES, labels[1:])]
handles += [Patch(facecolor=NODATA, edgecolor=EDGE, label='No data (no validated rate)'),
            Patch(facecolor='#ffffff', edgecolor=EDGE, hatch='////', label='No NCVBDC reporting unit')]
ax.legend(handles=handles, title='API 2025\n(total cases per 1,000 people)', loc='lower left', bbox_to_anchor=(0.50, 0.02),
          fontsize=7.5, title_fontsize=8, frameon=False)
ax.set_title('Reported malaria by district, India, 2025', fontsize=12, color='#191919', loc='left')
fig.text(0.02, 0.012, f'Source: NCVBDC annual malaria report 2025, {len(data["features"])} map units '
         '(maps/interactive/national/india-district-malaria.geojson).\n'
         'Classes: national scale pooled over 2022-2025. District boundaries: data/boundaries/india-districts/output.shp '
         '(mixed vintage;\nnew districts are drawn inside their parent). Script: docs/report/figures/fig1_national_api_2025.py',
         fontsize=5.8, color='#666666')
fig.subplots_adjust(left=0.01, right=0.99, top=0.95, bottom=0.07)
fig.savefig(OUT, dpi=300)
print(f'map units {len(data["features"])}; {counts}; wrote {OUT.relative_to(ROOT).as_posix()}')
