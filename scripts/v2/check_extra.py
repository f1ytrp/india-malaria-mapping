"""Input check of <State>_v2_extra.tif (method section 8; inputs only). Usage: /usr/bin/python -m scripts.v2.check_extra <out.json>"""
import json, sys
import numpy as np
from scripts.pilot import core
from scripts.v2 import inputs
ROOT = inputs.ROOT
legend = {int(l.split('\t')[0]): l.split('\t')[2].strip()
          for l in (ROOT / 'papers/v2/openlandmap_grtgroup_legend.tsv').read_text().splitlines()[1:]}
BANDS = {'soil_grtgroup_usda': (0, 500), 'ndvi_nov_2012_2014': (-1, 1), 'ndvi_nov_valid_n': (0, 1000)}
out = {}
for state in ['MadhyaPradesh', 'Jharkhand', 'Maharashtra', 'Karnataka', 'Kerala']:
    name, box, count = inputs.STATES[state]
    rep = {}
    land = inputs.checked_raster(ROOT / f'exports/gee-exports/{state}/{state}_v2_land', box, inputs.LAND, {})
    grid = core.Grid(land)
    zone, names = core.zones(grid, inputs.BOUNDARY, 'objectid', 'distname', f"statename = '{name}'")
    inside = zone > 0
    ds = inputs.checked_raster(ROOT / f'exports/gee-exports/{state}/{state}_v2_extra', box, BANDS, rep, 4)
    rep['bands'] = {k: {} for k in BANDS}
    fine_inside = np.repeat(np.repeat(inside, 4, 0), 4, 1)
    vals = {}
    for b, band in inputs.raster_bands(ds, BANDS).items():
        raw = inputs.read_values(band)
        inputs.check_values(raw, inside, b, BANDS[b], rep['bands'], 4)
        vals[b] = raw
    soil = vals['soil_grtgroup_usda'][fine_inside]
    soil = soil[np.isfinite(soil)].astype(int)
    codes, n = np.unique(soil, return_counts=True)
    rep['soil_codes_not_in_legend'] = {int(c): int(k) for c, k in zip(codes, n) if c not in legend}
    rep['soil_share_not_in_legend_pct'] = round(100 * sum(rep['soil_codes_not_in_legend'].values()) / soil.size, 3)
    rep['soil_code_0_NODATA_pct'] = round(100 * int((soil == 0).sum()) / soil.size, 3)
    top = sorted(zip(n, codes), reverse=True)[:6]
    rep['soil_top_groups_pct'] = {legend.get(int(c), f'code {c}'): round(100 * k / soil.size, 2) for k, c in top}
    vn = vals['ndvi_nov_valid_n'][fine_inside]
    rep['ndvi_no_valid_composite_pct'] = round(100 * float((vn == 0).sum()) / vn.size, 3)
    out[state] = rep
    print(state, 'grid PASS', 'soil not in legend %', rep['soil_share_not_in_legend_pct'],
          'NDVI no composite %', rep['ndvi_no_valid_composite_pct'], flush=True)
json.dump(out, open(sys.argv[1], 'w'), indent=2, default=float)
