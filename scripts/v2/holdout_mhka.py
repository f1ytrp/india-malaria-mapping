"""MH-MODEL and KA-MODEL: evaluation of the frozen V1 and V2-H scores in Maharashtra and Karnataka.

Design (DECISIONS.md 21 November 2026; method file sections 9.1 to 9.5; evaluate.py; REPORT.md):
Each state is reported alone; districts are never pooled across states.
Years: 2024 and 2025 are the primary hold-out check; 2023 is context only.

Per-state-year primary outcome and baseline rules (matching scripts/predictor/evaluate.py
and docs/predictor/REPORT.md):
  - Maharashtra 2023 (context): primary = indigenous API, baseline = 2022 indigenous API; also total.
  - Maharashtra 2024:           primary = total API, baseline = 2023 total API
                                (2024 indigenous split is unreliable); also indigenous.
  - Maharashtra 2025:           primary = indigenous API, baseline = 2024 total API
                                (2024 indigenous split is unreliable); also total.
  - Karnataka 2023 (context), 2024, 2025:
                                primary = indigenous API, baseline = previous year indigenous API;
                                also total.

Two stages, in this order:
  protocol  uses environmental rasters and boundaries only. Checks the V2 freeze record, writes
            district scores, 1 degree blocks, and protocol.json (plan, outcome rules, exposure
            statement, and SHA-256 hashes). Reads and prints NO case value.
  evaluate  requires protocol.json, verifies every SHA-256 hash and the freeze record again,
            then opens the case values once and writes holdout.json. Refuses to run twice.

Usage:
  python3 -m scripts.v2.holdout_mhka --help
  python3 -m scripts.v2.holdout_mhka protocol --run runs/mhka-holdout-<stamp> --dry-run
  python3 -m scripts.v2.holdout_mhka protocol --run runs/mhka-holdout-<stamp>
  python3 -m scripts.v2.holdout_mhka evaluate --run runs/mhka-holdout-<stamp>
"""
import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from osgeo import ogr

from scripts.pilot import core
from scripts.pilot import stats
from scripts.v2 import inputs, select

ROOT = inputs.ROOT
BOUNDARY_REL = inputs.BOUNDARY.relative_to(inputs.ROOT).as_posix()
STATES = {'Maharashtra': 'maharashtra', 'Karnataka': 'karnataka'}
CANDIDATES = ('V1', 'V2-H')
SELECTED = 'V2-H'
HOLDOUT_YEARS = (2024, 2025)
CONTEXT_YEARS = (2023,)
COVERAGE = 0.90
SEED = 20261116          # method file 9.4
RESAMPLES = 2000
FREEZE = ROOT / 'docs/planning/checks/v2-freeze-2026-11-29/selection.json'
V1_DIR = ROOT / 'maps/interactive/malaria-v1-reference'
V2H_RUNS = select.V2H_RUNS
PROTOCOL = 'protocol.json'
HOLDOUT = 'holdout.json'
TEXT_SUFFIXES = {'.py', '.md', '.json', '.geojson', '.csv', '.txt'}

OUTCOME_RULES = {
    'Maharashtra': {
        '2023': {
            'role': 'context (seen before the freeze)',
            'primary_series': 'indigenous',
            'baseline_series': 'indigenous',
            'also_reported_series': 'total',
            'source': 'scripts/predictor/evaluate.py lines 10, 44; malaria_method_v2.md 9.3 lines 260, 263',
        },
        '2024': {
            'role': 'hold-out check',
            'primary_series': 'total',
            'baseline_series': 'total',
            'also_reported_series': 'indigenous',
            'source': 'scripts/predictor/evaluate.py lines 8, 40-41; docs/predictor/REPORT.md lines 52, 59; malaria_method_v2.md 9.3 lines 258, 263',
        },
        '2025': {
            'role': 'hold-out check',
            'primary_series': 'indigenous',
            'baseline_series': 'total',
            'also_reported_series': 'total',
            'source': 'scripts/predictor/evaluate.py lines 9, 42-43; docs/predictor/REPORT.md line 53; malaria_method_v2.md 9.3 lines 259, 263',
        },
    },
    'Karnataka': {
        '2023': {
            'role': 'context (seen before the freeze)',
            'primary_series': 'indigenous',
            'baseline_series': 'indigenous',
            'also_reported_series': 'total',
            'source': 'scripts/predictor/evaluate.py lines 10, 44; malaria_method_v2.md 9.3 lines 260, 263',
        },
        '2024': {
            'role': 'hold-out check',
            'primary_series': 'indigenous',
            'baseline_series': 'indigenous',
            'also_reported_series': 'total',
            'source': 'scripts/predictor/evaluate.py lines 10, 44; docs/predictor/REPORT.md line 50; malaria_method_v2.md 9.3 lines 260, 263',
        },
        '2025': {
            'role': 'hold-out check',
            'primary_series': 'indigenous',
            'baseline_series': 'indigenous',
            'also_reported_series': 'total',
            'source': 'scripts/predictor/evaluate.py lines 10, 44; docs/predictor/REPORT.md line 51; malaria_method_v2.md 9.3 lines 260, 263',
        },
    },
}

PLAN = [
    'Candidates: V1 (frozen Jharkhand OLD reference maps in maps/interactive/malaria-v1-reference/<State>-<year>-V1-OLD.tif, '
    'hashed in the V2 freeze record) and V2-H (selected in the V2 freeze record, scores in runs/v2h-2026-11-29/<State>-<year>/v2h.tif '
    'built under rule N1). No change to criteria, functions, or weights.',
    'District value: area-weighted (cos latitude) mean of each score on the common mask (cells where V1 and V2-H both have a '
    'finite value), as in scripts/v2/select.py. Any unit with less than 90% of its area in the common mask is left out and named '
    '(Mumbai + Mumbai Suburban in Maharashtra). Map unit = one feature of the checked observation GeoJSON: Mumbai + Mumbai Suburban '
    '(366;376) is one union map unit with one score over both polygons and its block is the 1 degree square of the union centroid; '
    'municipal corporation units are aggregated exactly as in the checked observation layer.',
    'Outcome and baseline rules per state-year (matching scripts/predictor/evaluate.py and docs/predictor/REPORT.md): '
    'Maharashtra 2024 uses total-case API with 2023 total-case API as baseline (2024 indigenous split is unreliable; indigenous API also reported); '
    'Maharashtra 2025 uses indigenous API with 2024 total-case API as baseline (total-case API also reported); '
    'Maharashtra 2023 (context) and Karnataka 2023 (context), 2024, 2025 use indigenous API with previous year indigenous API as baseline '
    '(total-case API also reported). A missing count, missing or unvalidated population (D5 rules), or <90% coverage leaves the unit out and named, never set to 0.',
    'Limits noted in advance: Karnataka has low indigenous counts (245 in 2024 in the SLICES KA-MODEL note) and a documented 2025 '
    'indigenous split source mismatch. Maharashtra 2025 denominators for Pune, Nagpur, and Thane exclude overlapping Mc# populations '
    'as built into the checked observation layer.',
    'Years: 2024 and 2025 are the primary hold-out check; 2023 is context only (seen before the freeze). Each state is evaluated '
    'and reported alone; districts are never pooled across states.',
    'District set per state-year: units with both scores (V1, V2-H), >=90% common-mask area, valid outcome, and valid baseline. '
    'All statistics of that state-year use this one set.',
    'Statistics per state-year: Spearman rho with a 95% percentile district bootstrap interval; partial rank correlation given the '
    'baseline; mean API of the top and bottom quarter of units by score. A constant column gives "not defined", never 0.',
    'Per state, over 2024 and 2025: mean rho of each score; mean differences "V2-H minus V1" and "V2-H minus baseline". '
    '95% interval: paired block bootstrap, block = 1 x 1 degree square of the unit centroid, blocks resampled inside the state, '
    'a unit keeps its two years together, 2000 resamples, seed 20261116. Plain district bootstrap is also reported.',
    'Reading (method file 9.5, applied per state): "better than V1 shown" only if the mean difference is above 0 and its block '
    'interval is fully above 0; the same rule against the baseline. If a year has no rho, the mean is incomplete and no claim is made. '
    'All results are reported, weak or negative.',
]


# ---------------- helpers ----------------
def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 22), b''):
            digest.update(block)
    return digest.hexdigest()


def sha256_candidates(path):
    """Exact byte SHA-256, plus LF/CRLF equivalents for text files (matching verify_freeze.py)."""
    path = Path(path)
    if path.suffix.lower() not in TEXT_SUFFIXES:
        return [sha256(path)]
    data = path.read_bytes()
    found = [hashlib.sha256(data).hexdigest()]
    if data.count(b'\r') == data.count(b'\r\n'):
        lf = data.replace(b'\r\n', b'\n')
        found += [hashlib.sha256(lf).hexdigest(), hashlib.sha256(lf.replace(b'\n', b'\r\n')).hexdigest()]
    return found


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def rel(path):
    return Path(path).resolve().relative_to(Path(ROOT).resolve()).as_posix()


def clean(value):
    """JSON without NaN: an undefined number is None."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, (float, np.floating)):
        return None if not math.isfinite(value) else float(value)
    if isinstance(value, np.integer):
        return int(value)
    return value


def write_csv(path, rows):
    with open(path, 'w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with open(path, newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def v1_path(state, year):
    return V1_DIR / f'{state}-{year}-V1-OLD.tif'


def v2h_path(state, year):
    return V2H_RUNS / f'{state}-{year}' / 'v2h.tif'


def check_freeze(run=None):
    """Runs scripts.v2.verify_freeze strictly on the freeze record. Stops unless it prints PASS."""
    result = subprocess.run(
        [sys.executable, '-m', 'scripts.v2.verify_freeze', str(FREEZE)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    text = result.stdout + result.stderr
    if run is not None:
        (run / f'verify_freeze_{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")}.txt').write_text(text)
    first = text.splitlines()[0] if text else ''
    if result.returncode != 0 or 'PASS' not in first:
        raise RuntimeError(f'The V2 freeze record does not verify: {first}')
    if json.loads(FREEZE.read_text(encoding='utf-8'))['selected'] != SELECTED:
        raise RuntimeError('The freeze record does not select V2-H')
    return first


def read_exposure_statement():
    """Read exposure_statement from the V2 freeze record (contains no Maharashtra/Karnataka outcome)."""
    return json.loads(FREEZE.read_text(encoding='utf-8'))['exposure_statement']


# ---------------- map units (structure only, no case data) ----------------
def layer_path(state):
    return ROOT / 'maps/interactive' / f'{STATES[state]}-malaria-observations.geojson'


def units(state):
    """{unit key: [polygon objectids]} reading ONLY boundary_objectid from the observation GeoJSON."""
    name, _, count = inputs.STATES[state]
    source = ogr.Open(str(inputs.BOUNDARY))
    layer = source.GetLayer()
    layer.SetAttributeFilter(f"statename = '{name}'")
    polygons = {int(feature.GetField('objectid')) for feature in layer}
    groups = {}
    for feature in json.loads(layer_path(state).read_text(encoding='utf-8'))['features']:
        key = str(feature['properties']['boundary_objectid'])
        groups[key] = [int(part) for part in key.split(';')]
    used = [i for ids in groups.values() for i in ids]
    if len(used) != len(set(used)) or not set(used) <= polygons:
        raise ValueError(f'{state}: a polygon is in two map units or not in the boundary file')
    for objectid in sorted(polygons - set(used)):
        groups[str(objectid)] = [objectid]
    if len(polygons) != count:
        raise ValueError(f'{state}: expected {count} polygons, found {len(polygons)}')
    return groups


# ---------------- district scores (no case data) ----------------
def district_values(state, year, v1_file, v2h_file, groups=None):
    """Area-weighted district means of V1 and V2-H on the common mask (matching select.district_values)."""
    ds = core.open_raster(v2h_file)
    grid = core.Grid(ds)
    band = ds.GetRasterBand(1)
    if band.GetDescription() != 'combined':
        raise ValueError(f'{v2h_file}: band 1 is not the combined V2-H score')
    v2h = core.to_float(band.ReadAsArray(), band)
    v1 = select.read_band(v1_file, grid)
    name, _, count = inputs.STATES[state]
    zone, names = core.zones(grid, inputs.BOUNDARY, 'objectid', 'distname', f"statename = '{name}'")
    if len(names) != count:
        raise ValueError(f'{state}: expected {count} districts, found {len(names)}')
    latitude = grid.gt[3] + (np.arange(grid.height) + 0.5) * grid.gt[5]
    weights = np.broadcast_to(np.cos(np.deg2rad(latitude))[:, None], zone.shape)
    common = (zone > 0) & np.isfinite(v1) & np.isfinite(v2h)
    if groups is None:
        groups = {objectid: [objectid] for objectid in names}
    rows = []
    for unit_key in sorted(groups, key=lambda k: groups[k]):
        inside = np.isin(zone, groups[unit_key])
        valid = inside & common
        coverage = float(weights[valid].sum() / weights[inside].sum())
        row = {
            'state': state,
            'year': year,
            'objectid': unit_key,
            'district': ' + '.join(names[i] for i in groups[unit_key]),
            'cells_inside': int(inside.sum()),
            'common_cells': int(valid.sum()),
            'area_coverage': coverage,
            'below_90_percent': coverage < COVERAGE,
        }
        for cand, layer in (('V1', v1), ('V2-H', v2h)):
            row[cand] = float(np.average(layer[valid], weights=weights[valid])) if valid.any() else None
        rows.append(row)
    return rows


def blocks(state, groups):
    """{unit key: (district, centroid lon, centroid lat, block)}; 1 x 1 degree square of centroid."""
    name = inputs.STATES[state][0]
    source = ogr.Open(str(inputs.BOUNDARY))
    layer = source.GetLayer()
    layer.SetAttributeFilter(f"statename = '{name}'")
    srs = layer.GetSpatialRef()
    if srs is None or srs.GetAuthorityCode(None) not in ('4326', None) or not srs.IsGeographic():
        raise ValueError('The district boundary is not in geographic coordinates')
    geometry, names = {}, {}
    for feature in layer:
        objectid = int(feature.GetField('objectid'))
        geometry[objectid] = feature.GetGeometryRef().Clone()
        names[objectid] = feature.GetField('distname')
    out = {}
    for unit_key, ids in groups.items():
        shape = geometry[ids[0]]
        for objectid in ids[1:]:
            shape = shape.Union(geometry[objectid])
        centroid = shape.Centroid()
        lon, lat = centroid.GetX(), centroid.GetY()
        out[unit_key] = (' + '.join(names[i] for i in ids), lon, lat, f'{math.floor(lon)}E_{math.floor(lat)}N')
    return out


# ---------------- outcomes (evaluate stage only) ----------------
def load_outcomes(state, years, run):
    """{year: {objectid: {'indigenous_api', 'total_api', ...}}} from the checked observation layer.

    Evaluate stage only: refuses to read case values until protocol.json exists.
    """
    if not (run / PROTOCOL).is_file():
        raise PermissionError('Case values are closed until protocol.json is written.')
    features = json.loads(layer_path(state).read_text(encoding='utf-8'))['features']
    out = {}
    for year in years:
        records = {}
        for feature in features:
            p = feature['properties']
            objectid = str(p['boundary_objectid'])
            if objectid in records:
                raise ValueError(f'{state} {year}: polygon {objectid} has two features')
            indigenous = p[f'indigenous_cases_{year}']
            total = p[f'total_cases_{year}']
            used = p[f'population_000_{year}']
            ind_api = indigenous / used if indigenous is not None and used else None
            total_api = total / used if total is not None and used else None
            layer_api = p[f'api_{year}']          # total cases per 1,000, 4 significant digits
            if (total_api is None) != (layer_api is None):
                raise ValueError(f'{state} {year} {p["district"]}: API availability differs from the layer')
            if total_api is not None and abs(total_api - layer_api) > 5.1e-4 * abs(total_api):
                raise ValueError(f'{state} {year} {p["district"]}: API {total_api} differs from layer {layer_api}')
            records[objectid] = {
                'district': p['district'],
                'indigenous_cases': indigenous,
                'total_cases': total,
                'population_000': used,
                'indigenous_api': ind_api,
                'total_api': total_api,
                'flags': p[f'flags_{year}'],
            }
        out[year] = records
    return out


# ---------------- statistics ----------------
def correlation_set(scores, outcome, previous, keep):
    """The one district set of a state-year and the reason each other district is left out."""
    used, left_out = [], {}
    for objectid in sorted(keep):
        if not keep[objectid]:
            left_out[objectid] = 'below 90% of its area in the common mask'
        elif outcome.get(objectid) is None:
            left_out[objectid] = 'no outcome value (missing count, or missing or unvalidated population)'
        elif previous.get(objectid) is None:
            left_out[objectid] = 'no baseline value (previous year)'
        elif any(scores[c].get(objectid) is None for c in CANDIDATES):
            left_out[objectid] = 'no score'
        else:
            used.append(objectid)
    return used, left_out


def state_year(scores, outcome, previous, also_reported, ids, also_label='total', rng_seed=SEED):
    """All statistics of one state-year on one district set."""
    x = {c: np.array([scores[c][i] for i in ids]) for c in CANDIDATES}
    y = np.array([outcome[i] for i in ids])
    p = np.array([previous[i] for i in ids])
    indices = stats.resample_indices(len(ids), RESAMPLES, rng_seed)
    result = {'n': len(ids)}
    for key, column in (*x.items(), ('baseline', p)):
        low, high, used = stats.interval(stats.spearman, [column, y], indices)
        top, bottom, size = stats.quarter_means(column, y)
        result[key] = {
            'rho': stats.spearman(column, y),
            'ci95': [low, high],
            'resamples_used': used,
            'top_quarter_mean_api': top,
            'bottom_quarter_mean_api': bottom,
            'quarter_size': size,
        }
        if key != 'baseline':
            plow, phigh, pused = stats.interval(stats.partial_spearman, [column, y, p], indices)
            result[key]['partial_given_baseline'] = {
                'rho': stats.partial_spearman(column, y, p),
                'ci95': [plow, phigh],
                'resamples_used': pused,
            }
    aids = [i for i in ids if also_reported.get(i) is not None]
    a_arr = np.array([also_reported[i] for i in aids])
    result['also_reported'] = {
        'series': also_label,
        'n': len(aids),
        **{c: stats.spearman(np.array([scores[c][i] for i in aids]), a_arr) for c in CANDIDATES},
    }
    return result


def mean_differences(per_year):
    """(mean V2-H minus V1, mean V2-H minus baseline) over the years; NaN if any rho is undefined."""
    first = [d['V2-H'] - d['V1'] for d in per_year]
    second = [d['V2-H'] - d['baseline'] for d in per_year]
    return float(np.mean(first)), float(np.mean(second))


def rhos(scores, outcome, previous, ids):
    y = np.array([outcome[i] for i in ids])
    out = {c: stats.spearman(np.array([scores[c][i] for i in ids]), y) for c in CANDIDATES}
    out['baseline'] = stats.spearman(np.array([previous[i] for i in ids]), y)
    return out


def paired_bootstrap(units_list, members, years_data, rng):
    """Interval of the two mean differences; a district keeps its years together."""
    values, dropped = [], 0
    unit_list = list(units_list)
    for _ in range(RESAMPLES):
        draw = rng.integers(0, len(unit_list), size=len(unit_list))
        chosen = [i for u in draw for i in members[unit_list[u]]]
        per_year = []
        for scores, outcome, previous, ids in years_data:
            kept = set(ids)
            sample = [i for i in chosen if i in kept]
            per_year.append(
                rhos(scores, outcome, previous, sample)
                if len(sample) >= 3
                else dict.fromkeys((*CANDIDATES, 'baseline'), float('nan'))
            )
        pair = mean_differences(per_year)
        if all(math.isfinite(v) for v in pair):
            values.append(pair)
        else:
            dropped += 1
    if not values:
        return {
            'resamples_used': 0,
            'resamples_dropped': dropped,
            'v2h_minus_v1_ci95': [None, None],
            'v2h_minus_baseline_ci95': [None, None],
        }
    array = np.array(values)
    return {
        'resamples_used': len(values),
        'resamples_dropped': dropped,
        'v2h_minus_v1_ci95': np.percentile(array[:, 0], [2.5, 97.5]).tolist(),
        'v2h_minus_baseline_ci95': np.percentile(array[:, 1], [2.5, 97.5]).tolist(),
    }


def reading(difference, interval, complete):
    if not complete:
        return 'incomplete: a year has no rho; no claim'
    low = interval[0]
    if low is not None and difference > 0 and low > 0:
        return 'shown (mean above 0 and block interval fully above 0)'
    return 'not shown'


# ---------------- stage: protocol ----------------
def _compute_protocol_data(check_run=None):
    """Compute district scores, blocks, and SHA-256 inventory using environmental rasters and boundaries only."""
    freeze_line = check_freeze(check_run)
    exposure = read_exposure_statement()
    files = {}
    table, block_rows = [], []
    for state in STATES:
        groups = units(state)
        for year in (*CONTEXT_YEARS, *HOLDOUT_YEARS):
            v1_file, v2h_file = v1_path(state, year), v2h_path(state, year)
            for path in (v1_file, v2h_file):
                files[rel(path)] = sha256(path)
            v2h_checks = v2h_file.parent / 'checks.json'
            v2h_mask = v2h_file.parent / 'climate_filled_mask.tif'
            for extra in (v2h_checks, v2h_mask):
                if extra.is_file():
                    files[rel(extra)] = sha256(extra)
            table += district_values(state, year, v1_file, v2h_file, groups)
        for objectid, (district, lon, lat, block) in sorted(blocks(state, groups).items()):
            block_rows.append({
                'state': state,
                'objectid': objectid,
                'district': district,
                'centroid_lon': lon,
                'centroid_lat': lat,
                'block': block,
            })
        obs_path = layer_path(state)
        files[rel(obs_path)] = sha256(obs_path)

    for path in (
        'scripts/v2/holdout_mhka.py',
        'scripts/v2/reference.py',
        'scripts/pilot/stats.py',
        'scripts/pilot/core.py',
        'scripts/v2/select.py',
        'scripts/v2/inputs.py',
        'scripts/v2/verify_freeze.py',
        BOUNDARY_REL,
        Path(BOUNDARY_REL).with_suffix('.dbf').as_posix(),
    ):
        files[path] = sha256(Path(ROOT) / path)
    files[rel(FREEZE)] = sha256(FREEZE)
    return freeze_line, exposure, table, block_rows, files


def _print_protocol_summary(record, table, block_rows, target_label):
    below = [
        (r['state'], r['year'], r['objectid'], r['district'], r['common_cells'], r['cells_inside'], round(r['area_coverage'], 4))
        for r in table
        if r['below_90_percent']
    ]
    print(f'PROTOCOL {target_label} ({record["written_utc"]})')
    print(f'  freeze: {record["freeze_check"]}')
    print(f'  district rows: {len(table)}; below 90% common-mask area rows: {len(below)}')
    for item in below:
        print(f'    below_90_percent: state={item[0]} year={item[1]} id={item[2]} district={item[3]} cells={item[4]}/{item[5]} coverage={item[6]:.4f}')
    for state in STATES:
        counts = {}
        for row in block_rows:
            if row['state'] == state:
                counts[row['block']] = counts.get(row['block'], 0) + 1
        print(f'  {state}: {sum(counts.values())} map units in {len(counts)} blocks {dict(sorted(counts.items()))}')


def protocol(run, dry_run=False):
    if dry_run:
        with tempfile.TemporaryDirectory() as tmp:
            freeze_line, exposure, table, block_rows, files = _compute_protocol_data(Path(tmp))
        record = {
            'written_utc': now(),
            'statement': 'Dry run only (no file written). Environmental rasters and boundaries only; no case value read.',
            'exposure_statement': exposure,
            'freeze_record': rel(FREEZE),
            'freeze_check': freeze_line,
            'plan': PLAN + [f'Exposure: {exposure}'],
            'outcome_rules': OUTCOME_RULES,
            'candidates': list(CANDIDATES),
            'selected': SELECTED,
            'holdout_years': list(HOLDOUT_YEARS),
            'context_years': list(CONTEXT_YEARS),
            'coverage_rule': COVERAGE,
            'bootstrap': {'resamples': RESAMPLES, 'seed': SEED, 'interval': '95% percentile'},
            'sha256': files,
        }
        _print_protocol_summary(record, table, block_rows, 'DRY RUN (no files written)')
        return record

    if run.exists():
        raise FileExistsError(f'{run} exists. The protocol is written once, in a new folder.')
    run.mkdir(parents=True)
    freeze_line, exposure, table, block_rows, files = _compute_protocol_data(run)
    write_csv(run / 'district_values.csv', table)
    write_csv(run / 'blocks.csv', block_rows)
    for name in ('district_values.csv', 'blocks.csv'):
        files[f'{name} (this folder)'] = sha256(run / name)
    record = {
        'written_utc': now(),
        'statement': 'Written before any outcome of Maharashtra or Karnataka was opened in this check. '
                     'This stage uses environmental rasters and boundaries only.',
        'exposure_statement': exposure,
        'freeze_record': rel(FREEZE),
        'freeze_check': freeze_line,
        'plan': PLAN + [f'Exposure: {exposure}'],
        'outcome_rules': OUTCOME_RULES,
        'candidates': list(CANDIDATES),
        'selected': SELECTED,
        'holdout_years': list(HOLDOUT_YEARS),
        'context_years': list(CONTEXT_YEARS),
        'coverage_rule': COVERAGE,
        'bootstrap': {'resamples': RESAMPLES, 'seed': SEED, 'interval': '95% percentile'},
        'sha256': files,
    }
    (run / PROTOCOL).write_text(json.dumps(clean(record), indent=2, allow_nan=False) + '\n', encoding='utf-8')
    _print_protocol_summary(record, table, block_rows, f'WRITTEN: {run / PROTOCOL}')
    return record


# ---------------- stage: evaluate ----------------
def evaluate(run):
    if (run / HOLDOUT).exists():
        raise FileExistsError(f'{run / HOLDOUT} exists. The hold-out check is opened once.')
    if not (run / PROTOCOL).is_file():
        raise FileNotFoundError(f'{run / PROTOCOL} is missing. Run protocol first.')
    record = json.loads((run / PROTOCOL).read_text(encoding='utf-8'))
    changed = []
    for name, frozen in record['sha256'].items():
        path = run / name.split(' (this folder)')[0] if '(this folder)' in name else ROOT / name
        if not path.is_file() or frozen not in sha256_candidates(path):
            changed.append(name)
    if changed:
        raise RuntimeError(f'Files changed after protocol.json was written: {changed}')
    freeze_line = check_freeze(run)
    rules_by_state = record['outcome_rules']
    if rules_by_state != OUTCOME_RULES:
        raise RuntimeError('outcome_rules in protocol.json differ from code')

    table = read_csv(run / 'district_values.csv')
    block_table = read_csv(run / 'blocks.csv')
    result = {
        'written_utc': now(),
        'protocol_written_utc': record['written_utc'],
        'protocol_sha256': sha256(run / PROTOCOL),
        'freeze_check': freeze_line,
        'exposure_statement': record['exposure_statement'],
        'plan': record['plan'],
        'states': {},
    }
    summary, district_rows = [], []
    rng_by_state = {state: np.random.default_rng(SEED) for state in STATES}
    for state in STATES:
        outcomes = load_outcomes(state, (2022, *CONTEXT_YEARS, *HOLDOUT_YEARS), run)
        entry = {'years': {}}
        years_data = []
        for year in (*CONTEXT_YEARS, *HOLDOUT_YEARS):
            rule = rules_by_state[state][str(year)]
            prim_field = 'indigenous_api' if rule['primary_series'] == 'indigenous' else 'total_api'
            base_field = 'indigenous_api' if rule['baseline_series'] == 'indigenous' else 'total_api'
            also_field = 'indigenous_api' if rule['also_reported_series'] == 'indigenous' else 'total_api'

            rows = [r for r in table if r['state'] == state and int(r['year']) == year]
            names = {r['objectid']: r['district'] for r in rows}
            keep = {r['objectid']: r['below_90_percent'] == 'False' for r in rows}
            scores = {
                c: {r['objectid']: float(r[c]) if r[c] not in ('', 'None') else None for r in rows}
                for c in CANDIDATES
            }
            outcome = {i: (outcomes[year].get(i) or {}).get(prim_field) for i in names}
            previous = {i: (outcomes[year - 1].get(i) or {}).get(base_field) for i in names}
            also_vals = {i: (outcomes[year].get(i) or {}).get(also_field) for i in names}

            ids, left_out = correlation_set(scores, outcome, previous, keep)
            numbers = state_year(scores, outcome, previous, also_vals, ids, also_label=rule['also_reported_series'])
            numbers['left_out'] = {names[i]: why for i, why in left_out.items()}
            numbers['no_observation_feature'] = sorted(names[i] for i in names if i not in outcomes[year])
            numbers['role'] = rule['role']
            numbers['primary_outcome'] = rule['primary_series']
            numbers['baseline_series'] = rule['baseline_series']
            entry['years'][str(year)] = numbers
            if year in HOLDOUT_YEARS:
                years_data.append((scores, outcome, previous, ids))
            for key in (*CANDIDATES, 'baseline'):
                n = numbers[key]
                summary.append({
                    'state': state,
                    'year': year,
                    'role': numbers['role'],
                    'primary_outcome': rule['primary_series'],
                    'baseline_series': rule['baseline_series'],
                    'score': key if key != 'baseline' else f'baseline {year - 1} {rule["baseline_series"]} API',
                    'n': numbers['n'],
                    'rho': n['rho'],
                    'rho_low': n['ci95'][0],
                    'rho_high': n['ci95'][1],
                    'partial_given_baseline': n.get('partial_given_baseline', {}).get('rho'),
                    'partial_low': (n.get('partial_given_baseline', {}).get('ci95') or [None])[0],
                    'partial_high': (n.get('partial_given_baseline', {}).get('ci95') or [None, None])[1],
                    'top_quarter_mean_api': n['top_quarter_mean_api'],
                    'bottom_quarter_mean_api': n['bottom_quarter_mean_api'],
                    'also_reported_series': rule['also_reported_series'],
                    'rho_also_reported': numbers['also_reported'].get(key),
                })
            for i in sorted(names, key=names.get):
                o = outcomes[year].get(i) or {}
                district_rows.append({
                    'state': state,
                    'year': year,
                    'objectid': i,
                    'district': names[i],
                    'used': i in ids,
                    'left_out_reason': left_out.get(i, ''),
                    'score_v1': scores['V1'][i],
                    'score_v2h': scores['V2-H'][i],
                    'primary_outcome_series': rule['primary_series'],
                    'primary_outcome_api': outcome[i],
                    'baseline_series': rule['baseline_series'],
                    'baseline_api': previous[i],
                    'indigenous_cases': o.get('indigenous_cases'),
                    'total_cases': o.get('total_cases'),
                    'population_000': o.get('population_000'),
                    'indigenous_api': o.get('indigenous_api'),
                    'total_case_api': o.get('total_api'),
                    'flags': o.get('flags'),
                })

        per_year = [{k: entry['years'][str(y)][k]['rho'] for k in (*CANDIDATES, 'baseline')} for y in HOLDOUT_YEARS]
        complete = all(math.isfinite(v) for d in per_year for v in d.values())
        means = {k: float(np.mean([d[k] for d in per_year])) for k in (*CANDIDATES, 'baseline')}
        diff_v1, diff_base = mean_differences(per_year)
        block_of = {r['objectid']: r['block'] for r in block_table if r['state'] == state}
        union = sorted({i for *_, ids in years_data for i in ids})
        members = {}
        for i in union:
            members.setdefault(block_of[i], []).append(i)
        rng = rng_by_state[state]
        block = paired_bootstrap(sorted(members), members, years_data, rng)
        plain = paired_bootstrap(union, {i: [i] for i in union}, years_data, rng)
        entry['holdout'] = {
            'mean_rho': means,
            'complete': complete,
            'v2h_minus_v1': diff_v1,
            'v2h_minus_baseline': diff_base,
            'blocks': {'count': len(members), 'districts': len(union)},
            'block_bootstrap': block,
            'district_bootstrap': plain,
            'better_than_v1': reading(diff_v1, block['v2h_minus_v1_ci95'], complete),
            'better_than_baseline': reading(diff_base, block['v2h_minus_baseline_ci95'], complete),
        }
        result['states'][state] = entry

    (run / HOLDOUT).write_text(json.dumps(clean(result), indent=2, allow_nan=False) + '\n', encoding='utf-8')
    write_csv(
        run / 'holdout_summary.csv',
        [{k: (round(v, 4) if isinstance(v, float) and math.isfinite(v) else v) for k, v in row.items()} for row in summary],
    )
    write_csv(run / 'holdout_districts.csv', district_rows)
    report(result)
    return result


def report(result):
    def cell(value, ci=None):
        if value is None or (isinstance(value, float) and not math.isfinite(value)):
            return 'not defined'
        text = f'{value:+.3f}'
        if ci and ci[0] is not None:
            text += f' ({ci[0]:+.2f} to {ci[1]:+.2f})'
        return text

    print(f'HOLDOUT CHECK WRITTEN {result["written_utc"]} (protocol written {result["protocol_written_utc"]})')
    for state, entry in result['states'].items():
        for year, n in entry['years'].items():
            print(f'\n  {state} {year} [{n["primary_outcome"]} API; baseline {n["baseline_series"]}] ({n["role"]}), n = {n["n"]}; left out: {n["left_out"]}')
            for key in (*CANDIDATES, 'baseline'):
                r = n[key]
                partial = r.get('partial_given_baseline')
                print(
                    f'    {key:9s} rho {cell(r["rho"], r["ci95"]):28s} partial | baseline '
                    f'{cell(partial["rho"], partial["ci95"]) if partial else "-":28s} top/bottom quarter API '
                    f'{r["top_quarter_mean_api"]:.3f} / {r["bottom_quarter_mean_api"]:.3f}'
                )
            also = n['also_reported']
            print(f'    also reported ({also["series"]} API, n {also["n"]}): V1 {cell(also["V1"])}, V2-H {cell(also["V2-H"])}')
        tr = entry['holdout']
        b, p = tr['block_bootstrap'], tr['district_bootstrap']
        print(
            f'\n  {state} 2024-2025: mean rho V1 {cell(tr["mean_rho"]["V1"])}, V2-H {cell(tr["mean_rho"]["V2-H"])}, '
            f'baseline {cell(tr["mean_rho"]["baseline"])}; {tr["blocks"]["districts"]} units in {tr["blocks"]["count"]} blocks'
        )
        print(
            f'    V2-H minus V1:       {cell(tr["v2h_minus_v1"], b["v2h_minus_v1_ci95"])} block; '
            f'{cell(tr["v2h_minus_v1"], p["v2h_minus_v1_ci95"])} district -> {tr["better_than_v1"]}'
        )
        print(
            f'    V2-H minus baseline: {cell(tr["v2h_minus_baseline"], b["v2h_minus_baseline_ci95"])} block; '
            f'{cell(tr["v2h_minus_baseline"], p["v2h_minus_baseline_ci95"])} district -> {tr["better_than_baseline"]}'
        )
        print(
            f'    resamples used: block {b["resamples_used"]} (dropped {b["resamples_dropped"]}), '
            f'district {p["resamples_used"]} (dropped {p["resamples_dropped"]})'
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=('protocol', 'evaluate'))
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--dry-run', action='store_true', help='Compute protocol in memory without writing files (protocol stage only).')
    args = parser.parse_args(argv)
    if args.dry_run and args.stage != 'protocol':
        parser.error('--dry-run is only supported for the protocol stage')
    if args.stage == 'protocol':
        protocol(args.run.resolve(), dry_run=args.dry_run)
    else:
        evaluate(args.run.resolve())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
