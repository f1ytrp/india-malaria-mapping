"""Build presentation/site/data/districts.geojson and presentation/site/data/v2h/ raster PNGs."""
import csv
import json
from math import floor, log10
from pathlib import Path

import numpy as np
from osgeo import gdal, osr
from PIL import Image
from shapely.geometry import mapping, shape

gdal.UseExceptions()

ROOT = Path(__file__).resolve().parents[2]
NATIONAL_SRC = ROOT / 'maps/interactive/national/india-district-malaria.geojson'
FORECAST_SRC = ROOT / 'maps/interactive/forecast-2026/forecast-2026.geojson'
V2H_DIR = ROOT / 'maps/interactive/malaria-v2h'
OUTLOOK_TIF_DIR = ROOT / 'data/suitability_outlook'
OUTLOOK_VEC_DIR = ROOT / 'maps/interactive/suitability-outlook'
RUNS_V2H_DIR = ROOT / 'runs/v2h-2026-11-29'

SITE_DATA = Path(__file__).resolve().parent / 'data'
OUT_FILE = SITE_DATA / 'districts.geojson'
OUT_V2H_DIR = SITE_DATA / 'v2h'
OUT_MANIFEST = OUT_V2H_DIR / 'manifest.json'

YEARS = (2022, 2023, 2024, 2025)
SIMPLIFY_TOL = 0.01
COORD_DIGITS = 4

V2H_STATES = (
    ('Chhattisgarh', 'Chhattisgarh'),
    ('Jharkhand', 'Jharkhand'),
    ('Karnataka', 'Karnataka'),
    ('Kerala', 'Kerala'),
    ('Madhya Pradesh', 'MadhyaPradesh'),
    ('Maharashtra', 'Maharashtra'),
    ('Odisha', 'Odisha'),
)

# White (0) -> ColorBrewer Greens -> dark green (p99)
GREEN_STOPS = (
    (0.00, (255, 255, 255)),
    (0.25, (199, 233, 192)),
    (0.50, (116, 196, 118)),
    (0.75, (35, 139, 69)),
    (1.00, (0, 68, 27)),
)


def norm_oid(value):
    return tuple(sorted(str(value).split(';')))


def round_coords(obj, digits=COORD_DIGITS):
    if isinstance(obj, (list, tuple)):
        return [round_coords(item, digits) for item in obj]
    return round(obj, digits) if isinstance(obj, float) else obj


def load_forecast_properties(path):
    """Read only feature properties from forecast-2026.geojson, keyed by normalized boundary_objectid."""
    with path.open(encoding='utf-8') as handle:
        raw = json.load(handle)
    by_oid = {}
    for feat in raw['features']:
        p = feat['properties']
        key = norm_oid(p['boundary_objectid'])
        if key not in by_oid:
            by_oid[key] = p
    return by_oid


def load_v2h_district_scores():
    """Load district V2-H annual and outlook scores for the 7 modeled states.

    Districts with < 90% valid area coverage are marked not scored (None).
    Union units (such as Chhattisgarh 518;504) use valid-area weights from runs/v2h-2026-11-29
    when present and are never scored if any member polygon is below 90% coverage.
    """
    poly_scores = {}
    for _, slug in V2H_STATES:
        v2h_path = V2H_DIR / f'{slug}-district-suitability.geojson'
        out_path = OUTLOOK_VEC_DIR / f'{slug}-outlook.geojson'
        v2h_data = json.loads(v2h_path.read_text(encoding='utf-8'))
        out_data = json.loads(out_path.read_text(encoding='utf-8'))
        out_by_id = {str(ft['properties']['boundary_objectid']): ft['properties'] for ft in out_data['features']}

        weights_by_year = {}
        for y in YEARS:
            csv_path = RUNS_V2H_DIR / f'{slug}-{y}' / 'districts.csv'
            if csv_path.is_file():
                with csv_path.open(encoding='utf-8', newline='') as f:
                    weights_by_year[y] = {
                        r['objectid']: float(r['valid_area_weight']) for r in csv.DictReader(f)
                    }
            else:
                weights_by_year[y] = {}

        for ft in v2h_data['features']:
            p = ft['properties']
            oid = str(p['boundary_objectid'])
            op = out_by_id.get(oid, {})
            rec = {
                'district': p['district'],
                'outlook_raw': op.get('expected_score'),
                'below_90_any': bool(op.get('below_90_percent_any_year', False)),
            }
            for y in YEARS:
                cov = p.get(f'coverage_pct_{y}')
                flag = p.get(f'flag_{y}') or ''
                below = (cov is not None and cov < 90.0) or ('below 90%' in flag.lower())
                rec[f'v2h_{y}'] = None if below else p.get(f'v2h_{y}')
                rec[f'cov_{y}'] = cov
                rec[f'below_{y}'] = below
                rec[f'w_{y}'] = weights_by_year[y].get(oid, 1.0)
            rec['v2h_outlook'] = None if rec['below_90_any'] else rec['outlook_raw']
            poly_scores[oid] = rec
    return poly_scores


def summarize_unit_v2h(state_name, boundary_objectid, poly_scores):
    """Return V2-H properties for a national map unit."""
    modeled_states = {name for name, _ in V2H_STATES}
    if state_name not in modeled_states:
        return {'v2h_modeled': False}

    parts = [s.strip() for s in str(boundary_objectid).split(';') if s.strip()]
    members = [poly_scores[p] for p in parts if p in poly_scores]
    if len(members) != len(parts) or not members:
        return {'v2h_modeled': False}

    out = {'v2h_modeled': True}
    if len(members) == 1:
        m = members[0]
        for y in YEARS:
            out[f'v2h_{y}'] = None if m[f'v2h_{y}'] is None else round(m[f'v2h_{y}'], 6)
        out['v2h_outlook'] = None if m['v2h_outlook'] is None else round(m['v2h_outlook'], 6)
        below_years = [str(y) for y in YEARS if m[f'below_{y}']]
        if below_years:
            cov_min = min(m[f'cov_{y}'] for y in YEARS if m[f'cov_{y}'] is not None)
            out['v2h_flag'] = f'not scored (valid area coverage {cov_min:.1f}% < 90% in {", ".join(below_years)})'
        else:
            out['v2h_flag'] = ''
        out['v2h_note'] = ''
        return out

    # Union unit (e.g. Mumbai 366;376 or Raigarh + Baloda Bazar 518;504)
    any_below = False
    for y in YEARS:
        if any(m[f'v2h_{y}'] is None for m in members):
            out[f'v2h_{y}'] = None
            any_below = True
        else:
            w_sum = sum(m[f'w_{y}'] for m in members)
            val = sum(m[f'v2h_{y}'] * m[f'w_{y}'] for m in members) / w_sum
            out[f'v2h_{y}'] = round(val, 6)

    if any_below or any(m['v2h_outlook'] is None for m in members):
        out['v2h_outlook'] = None
        cov_desc = ', '.join(f"{m['district']} {m['cov_2025']:.1f}%" for m in members if m['cov_2025'] is not None)
        out['v2h_flag'] = f'not scored (valid area coverage < 90%: {cov_desc})'
        out['v2h_note'] = ''
    else:
        w_sum = sum(m['w_2025'] for m in members)
        out['v2h_outlook'] = round(sum(m['v2h_outlook'] * m['w_2025'] for m in members) / w_sum, 6)
        out['v2h_flag'] = ''
        part_text = '; '.join(
            f"{m['district']} 2025={m['v2h_2025']:.4f}, mean={m['v2h_outlook']:.4f}"
            for m in members
        )
        out['v2h_note'] = f'Valid-area weighted mean across union polygons ({part_text}).'
    return out


def compute_breaks(values, digits=2):
    """Match scripts/observations/build_malaria_layers.py breaks(values, 2)."""
    positive = sorted(v for v in values if v is not None and v > 0)
    if not positive:
        return []

    def rounded(x):
        if x == 0:
            return 0
        shift = digits - 1 - floor(log10(abs(x)))
        return round(x, shift) if shift > 0 else int(round(x, shift))

    edges = []
    for q in (0.2, 0.4, 0.6, 0.8):
        edge = rounded(positive[min(len(positive) - 1, int(q * len(positive)))])
        if (not edges or edge > edges[-1]) and edge < positive[-1]:
            edges.append(edge)
    return edges + [rounded(positive[-1]) if rounded(positive[-1]) >= positive[-1] else positive[-1]]


def open_epsg4326(tif_path):
    """Open raster and warp in memory to EPSG:4326 if needed."""
    ds = gdal.Open(str(tif_path))
    if ds is None:
        raise RuntimeError(f'Cannot open {tif_path}')
    srs = ds.GetSpatialRef()
    epsg = srs.GetAuthorityCode(None) if srs else None
    if str(epsg) != '4326':
        target_srs = osr.SpatialReference()
        target_srs.ImportFromEPSG(4326)
        ds = gdal.Warp('', ds, format='MEM', dstSRS=target_srs.ExportToWkt())
    band = ds.GetRasterBand(1)
    arr = band.ReadAsArray().astype(np.float32)
    nodata = band.GetNoDataValue()
    gt = ds.GetGeoTransform()
    xsize, ysize = ds.RasterXSize, ds.RasterYSize
    west = gt[0]
    north = gt[3]
    east = west + xsize * gt[1] + ysize * gt[2]
    south = north + xsize * gt[4] + ysize * gt[5]
    bounds = [[round(south, 6), round(west, 6)], [round(north, 6), round(east, 6)]]
    valid_mask = np.isfinite(arr)
    if nodata is not None:
        valid_mask &= (arr != nodata)
    return arr, valid_mask, bounds


def colorize_rgba(arr, valid_mask, vmin, vmax):
    """Map values in [vmin, vmax] to white-to-dark-green RGBA with transparent nodata."""
    rgba = np.zeros((arr.shape[0], arr.shape[1], 4), dtype=np.uint8)
    if not np.any(valid_mask):
        return rgba

    t = np.zeros_like(arr, dtype=np.float32)
    span = vmax - vmin if vmax > vmin else 1.0
    t[valid_mask] = np.clip((arr[valid_mask] - vmin) / span, 0.0, 1.0)

    r = np.zeros_like(t, dtype=np.float32)
    g = np.zeros_like(t, dtype=np.float32)
    b = np.zeros_like(t, dtype=np.float32)

    for i in range(len(GREEN_STOPS) - 1):
        t0, c0 = GREEN_STOPS[i]
        t1, c1 = GREEN_STOPS[i + 1]
        in_seg = valid_mask & (t >= t0) & (t <= t1 if i == len(GREEN_STOPS) - 2 else t < t1)
        if not np.any(in_seg):
            continue
        f = (t[in_seg] - t0) / (t1 - t0)
        r[in_seg] = c0[0] + f * (c1[0] - c0[0])
        g[in_seg] = c0[1] + f * (c1[1] - c0[1])
        b[in_seg] = c0[2] + f * (c1[2] - c0[2])

    rgba[valid_mask, 0] = np.clip(np.round(r[valid_mask]), 0, 255).astype(np.uint8)
    rgba[valid_mask, 1] = np.clip(np.round(g[valid_mask]), 0, 255).astype(np.uint8)
    rgba[valid_mask, 2] = np.clip(np.round(b[valid_mask]), 0, 255).astype(np.uint8)
    rgba[valid_mask, 3] = 255
    return rgba


def build_v2h_rasters():
    """Render all 7 states x (2022..2025 + outlook) GeoTIFFs to transparent PNGs on one fixed ramp."""
    rasters = []
    annual_valid_values = []

    for state_name, slug in V2H_STATES:
        for y in YEARS:
            tif = V2H_DIR / f'{slug}-{y}-V2H.tif'
            arr, mask, bounds = open_epsg4326(tif)
            annual_valid_values.append(arr[mask])
            rasters.append((state_name, slug, str(y), f'{slug}-{y}-V2H.png', arr, mask, bounds))
        out_tif = OUTLOOK_TIF_DIR / f'{slug}-expected-score.tif'
        arr, mask, bounds = open_epsg4326(out_tif)
        rasters.append((state_name, slug, 'outlook', f'{slug}-outlook.png', arr, mask, bounds))

    merged = np.concatenate(annual_valid_values)
    vmin = 0.0
    p99_exact = float(np.percentile(merged, 99))
    vmax = round(p99_exact, 4)

    OUT_V2H_DIR.mkdir(parents=True, exist_ok=True)
    manifest_states = {}
    png_logs = []

    for state_name, slug, key, filename, arr, mask, bounds in rasters:
        rgba = colorize_rgba(arr, mask, vmin, vmax)
        out_png = OUT_V2H_DIR / filename
        Image.fromarray(rgba, mode='RGBA').save(out_png, optimize=True)
        size_bytes = out_png.stat().st_size
        manifest_states.setdefault(state_name, {'slug': slug, 'bounds': bounds, 'layers': {}})
        manifest_states[state_name]['layers'][key] = filename
        png_logs.append((out_png.relative_to(ROOT).as_posix(), size_bytes, bounds))

    manifest = {
        'ramp_min': vmin,
        'ramp_max': vmax,
        'p99_exact': round(p99_exact, 6),
        'total_annual_cells': int(merged.size),
        'stops': [{'t': t, 'rgb': list(rgb)} for t, rgb in GREEN_STOPS],
        'states': manifest_states,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest, png_logs


def build_geojson():
    forecast_by_oid = load_forecast_properties(FORECAST_SRC)
    poly_scores = load_v2h_district_scores()
    with NATIONAL_SRC.open(encoding='utf-8') as handle:
        national = json.load(handle)

    out_features = []
    with_forecast = 0
    with_v2h = 0

    for feat in national['features']:
        src = feat['properties']
        props = {
            'boundary_objectid': src['boundary_objectid'],
            'district': src['district'],
            'state': src['state'],
        }
        for y in YEARS:
            props[f'total_cases_{y}'] = src.get(f'total_cases_{y}')
            props[f'indigenous_cases_{y}'] = src.get(f'indigenous_cases_{y}')
            props[f'api_{y}'] = src.get(f'api_{y}')
            props[f'population_000_{y}'] = src.get(f'population_000_{y}')
            props[f'api_basis_{y}'] = src.get(f'api_basis_{y}')
            props[f'flags_{y}'] = src.get(f'flags_{y}') or ''
            props[f'source_units_{y}'] = src.get(f'source_units_{y}')

        fc = forecast_by_oid.get(norm_oid(src['boundary_objectid']))
        if fc is not None:
            with_forecast += 1
            props['has_forecast'] = True
            props['fc_api'] = fc.get('forecast_api')
            props['fc_lower'] = fc.get('lower_api')
            props['fc_upper'] = fc.get('upper_api')
            props['fc_api_2025'] = fc.get('api_2025')
            props['fc_cases'] = fc.get('expected_cases_point')
            props['fc_cases_lower'] = fc.get('expected_cases_lower')
            props['fc_cases_upper'] = fc.get('expected_cases_upper')
            props['fc_pop_000'] = fc.get('population_000')
            props['fc_pop_basis'] = fc.get('population_basis') or ''
            props['fc_state_lower'] = fc.get('state_lower_api')
            props['fc_state_upper'] = fc.get('state_upper_api')
            props['fc_flags'] = fc.get('flags') or ''
            props['fc_union_note'] = fc.get('union_note') or ''
            props['fc_method'] = fc.get('method') or ''
            props['fc_model_note'] = fc.get('model_note') or ''
            props['fc_outcome_type'] = fc.get('outcome_type') or ''
        else:
            props['has_forecast'] = False

        v2h_props = summarize_unit_v2h(src['state'], src['boundary_objectid'], poly_scores)
        if v2h_props.get('v2h_modeled'):
            with_v2h += 1
        props.update(v2h_props)

        geom = shape(feat['geometry']).simplify(SIMPLIFY_TOL, preserve_topology=True)
        out_features.append({
            'type': 'Feature',
            'properties': props,
            'geometry': round_coords(mapping(geom)),
        })

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {'type': 'FeatureCollection', 'features': out_features}
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return out_features, with_forecast, with_v2h


def main():
    out_features, with_forecast, with_v2h = build_geojson()
    size_bytes = OUT_FILE.stat().st_size
    print(f'Source observations: {NATIONAL_SRC.relative_to(ROOT)}')
    print(f'Source forecast (properties only): {FORECAST_SRC.relative_to(ROOT)}')
    print(f'Output file: {OUT_FILE.relative_to(ROOT)} ({size_bytes} bytes, {size_bytes / (1024 * 1024):.2f} MB)')
    print(f'Geometry simplify tolerance: {SIMPLIFY_TOL} deg, coord digits: {COORD_DIGITS}')
    print(f'Units written: {len(out_features)}')
    for y in YEARS:
        n_total = sum(1 for f in out_features if f['properties'][f'total_cases_{y}'] is not None)
        n_ind = sum(1 for f in out_features if f['properties'][f'indigenous_cases_{y}'] is not None)
        n_api = sum(1 for f in out_features if f['properties'][f'api_{y}'] is not None)
        print(f'Year {y}: units with total_cases={n_total}, indigenous_cases={n_ind}, api={n_api}')
    print(f'Units with 2026 forecast: {with_forecast}')
    print(f'Units in V2-H modeled states: {with_v2h}')
    for field in ('api', 'total_cases'):
        pooled = [f['properties'][f'{field}_{y}'] for f in out_features for y in YEARS]
        print(f'Pooled breaks ({field}, 2022-2025): {compute_breaks(pooled, 2)}')

    manifest, png_logs = build_v2h_rasters()
    print('')
    print(f'V2-H colour ramp limits: min={manifest["ramp_min"]}, max={manifest["ramp_max"]} (exact 99th percentile across {manifest["total_annual_cells"]} annual cells: {manifest["p99_exact"]})')
    print(f'V2-H manifest: {OUT_MANIFEST.relative_to(ROOT)}')
    print(f'V2-H PNGs written: {len(png_logs)}')
    for rel_path, bsize, bounds in png_logs:
        print(f'  {rel_path} | {bsize} bytes | bounds(S,W,N,E)={bounds[0][0]}, {bounds[0][1]}, {bounds[1][0]}, {bounds[1][1]}')


if __name__ == '__main__':
    main()
