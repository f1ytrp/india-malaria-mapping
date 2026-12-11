"""JH-MODEL: Jharkhand malaria pilot, and the build step for every pilot state.

Method: docs/methods/jharkhand_malaria_method.md (approved 14 November 2026).
This file holds the approved method as data (criteria, AHP matrix, candidates)
and the build step. It reads inputs only. It never reads case data.

Jharkhand is the default state. Another state has a small settings module (for
example madhya_pradesh.py). use() copies its settings over the Jharkhand ones;
the other stages read the state from the manifest of the run (use_run()).

Stages, in this order:
  /usr/bin/python scripts/pilot/jharkhand.py build [--state MadhyaPradesh]   score rasters, district tables
  /usr/bin/python scripts/pilot/evaluate.py select  --run DIR   2022-2023 only; writes selection.json
  /usr/bin/python scripts/pilot/evaluate.py holdout --run DIR   2024 and 2025; needs selection.json
  /usr/bin/python scripts/pilot/publish.py --run DIR            map files and small tables
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
from osgeo import gdal

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT / 'scripts', ROOT / 'scripts' / 'gee', Path(__file__).resolve().parent):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import fuzzy            # noqa: E402  documented old-method functions (scripts/gee, read only)
import state_registry   # noqa: E402
import core             # noqa: E402

# ---- state settings (the names in SETTINGS). A state module replaces all of them through use(). ----
STATE = 'Jharkhand'                    # key in scripts/state_registry.py
NAME = 'Jharkhand'                     # name in the observation tables and in texts
SLICE = 'JH-MODEL'
EXPORTS = ROOT / 'exports' / 'gee-exports' / 'Jharkhand'
DISTRICTS = 24                         # boundary polygons
AREA_KM2 = 79716                       # official state area, for a plausibility check of the district join
VERSION_NOTE = ''                      # a label that every layer and note of the state must carry
ADDED_UNITS = False                    # True: the crosswalk adds some reporting units into one polygon
# Ramasamy 2025: persistent P. vivax hotspot districts. A description, not a test (section 5.4, item 5).
HOTSPOTS = ('Latehar', 'Hazaribagh', 'Palamu', 'Giridih', 'Garhwa', 'Chatra')
SETTINGS = ('STATE', 'NAME', 'SLICE', 'EXPORTS', 'DISTRICTS', 'AREA_KM2', 'VERSION_NOTE', 'ADDED_UNITS',
            'HOTSPOTS', 'CANDIDATES', 'PUBLISH')
STATE_MODULES = {'MadhyaPradesh': 'madhya_pradesh'}

METHOD_FILE = ROOT / 'docs' / 'methods' / 'jharkhand_malaria_method.md'
YEARS = tuple(state_registry.get(STATE).years('pilot_model'))     # (2022, 2023, 2024, 2025), from the registry
SELECTION_YEARS = (2022, 2023)
HOLDOUT_YEARS = (2024, 2025)
COVERAGE_FLAG = 0.90

# ---- method file, section 4: the same matrix and weights for every candidate ----
CRITERIA = ('Rain', 'WaterDist', 'Temperature', 'NDVI', 'NDMI', 'PopDensity',
            'WaterProx_JRC', 'Elevation', 'SeasonalWater')
AHP_MATRIX = np.array([
    # Rain WDist Temp  NDVI  NDMI  Pop   WProx Elev  SeasW
    [1,    1,    1,    1/2,  1/2,  2,    1,    1,    2],     # Rain
    [1,    1,    1/2,  1/2,  1/2,  2,    1,    1/2,  2],     # WaterDist
    [1,    2,    1,    1,    1,    3,    2,    1,    3],     # Temperature
    [2,    2,    1,    1,    1,    3,    2,    1,    3],     # NDVI
    [2,    2,    1,    1,    1,    3,    2,    1,    3],     # NDMI
    [1/2,  1/2,  1/3,  1/3,  1/3,  1,    1/2,  1/3,  1],     # PopDensity
    [1,    1,    1/2,  1/2,  1/2,  2,    1,    1/2,  2],     # WaterProx_JRC
    [1,    2,    1,    1,    1,    3,    2,    1,    3],     # Elevation
    [1/2,  1/2,  1/3,  1/3,  1/3,  1,    1/2,  1/3,  1],     # SeasonalWater
])
# Printed in section 4 (3 decimals) and its consistency ratio. The run stops if the matrix gives other values.
PRINTED_WEIGHTS = {'NDVI': 0.162, 'NDMI': 0.162, 'Temperature': 0.151, 'Elevation': 0.151, 'Rain': 0.103,
                   'WaterDist': 0.087, 'WaterProx_JRC': 0.087, 'PopDensity': 0.049, 'SeasonalWater': 0.049}
PRINTED_CR = 0.0066


# ---- membership functions ----
def temperature_air(celsius):
    """Corrected method, section 3.2: trapezoid 18, 24, 28, 32 deg C."""
    return fuzzy.trapezoid(celsius, 18, 24, 28, 32)


def population_reversed(persons_per_cell):
    """Candidate C-, section 5.3: 1 at no people, 0 at 2000 persons per cell or more."""
    return 1 - fuzzy.population(persons_per_cell)


def water_distance_4903(metres):
    """Old WaterDist, section 3.1: 1 - distance / 4903 m."""
    return fuzzy.distance(metres, 4903.0)


FUNCTIONS = {
    'rain: linear 0-1500 mm': fuzzy.rain_linear,
    'day LST: trapezoid 18/22/30/35 C': fuzzy.lst,
    'air temperature: trapezoid 18/24/28/32 C': temperature_air,
    'NDVI: linear 0.1-0.7': fuzzy.ndvi,
    'NDMI: linear -1 to 1': fuzzy.ndmi,
    'population: persons per cell / 2000': fuzzy.population,
    'population reversed: 1 - persons per cell / 2000': population_reversed,
    'distance: 1 - d / 4903 m': water_distance_4903,
    'distance: 1 - d / 5000 m': fuzzy.distance,
    'elevation: 1 at <=100 m, 0 at >=800 m': fuzzy.elevation,
    'identity': fuzzy.identity,
}
# Physical range of each raw band. A value outside it means a unit error (for example Kelvin).
RAW_RANGE = {'rain_jjas_mm': (0, 6000), 'lstday_cal_C': (-20, 60), 't2m_jjas_C': (-20, 50),
             'ndvi_modis_cal': (-1, 1), 'ndmi_modis_cal': (-1, 1), 'dist_occ50_m': (0, 300000),
             'frac_seas1to6': (0, 1), 'elevation': (-100, 9000), 'population': (0, 5000)}

FILES = {'yearly': '{state}_raw_{year}.tif', 'static': '{state}_raw_static.tif',
         'elevation': '{state}_raw_elevation.tif', 'population': '{state}_raw_population.tif'}
FINE = ('elevation', 'population')      # finer than the 1 km grid

# ---- candidates, section 5.3. A layer = (file kind, band, function name). ----
OLD = {
    'Rain':          ('yearly', 'rain_jjas_mm', 'rain: linear 0-1500 mm'),
    'WaterDist':     ('static', 'dist_occ50_m', 'distance: 1 - d / 4903 m'),
    'Temperature':   ('yearly', 'lstday_cal_C', 'day LST: trapezoid 18/22/30/35 C'),
    'NDVI':          ('yearly', 'ndvi_modis_cal', 'NDVI: linear 0.1-0.7'),
    'NDMI':          ('yearly', 'ndmi_modis_cal', 'NDMI: linear -1 to 1'),
    'PopDensity':    ('population', 'pop2020_gp', 'population: persons per cell / 2000'),
    'WaterProx_JRC': ('static', 'dist_occ50_m', 'distance: 1 - d / 5000 m'),
    'Elevation':     ('elevation', 'elevation', 'elevation: 1 at <=100 m, 0 at >=800 m'),
    'SeasonalWater': ('static', 'frac_seas1to6', 'identity'),
}
# The corrected method changes two layers only (section 3.2).
C_PLUS = {**OLD,
          'Temperature': ('yearly', 't2m_jjas_C', 'air temperature: trapezoid 18/24/28/32 C'),
          'PopDensity':  ('population', 'pop_r2025a_{year}', 'population: persons per cell / 2000')}
C_MINUS = {**C_PLUS,
           'PopDensity': ('population', 'pop_r2025a_{year}', 'population reversed: 1 - persons per cell / 2000')}
CANDIDATES = {'OLD': OLD, 'C+': C_PLUS, 'C-': C_MINUS}
TAG = {'OLD': 'old', 'C+': 'cplus', 'C-': 'cminus'}

# ---- texts of the published layers (scripts/pilot/publish.py) ----
PUBLISH = {
    'group': 'State models - Jharkhand malaria (pilot)',
    'title': 'Jharkhand pilot',
    'method': 'docs/methods/jharkhand_malaria_method.md (approved 14 November 2026)',
    # Method file, section 6 (known limits), shortened for the layer notes.
    'limits': [
        'Limit: 24 districts. Intervals are wide. A correlation of 0.3 may not be distinguishable from 0.',
        'Limit: four of the nine layers (NDVI, NDMI, WaterDist, SeasonalWater) are not exact copies of the earlier '
        'Bihar method. The Jharkhand "old method" is a reconstruction, not a replay.',
        'Limit: none of the 14 papers studies Jharkhand\'s environment. The weights are judgement, written from '
        'evidence in other settings (Mizoram, Assam, Odisha, Africa).',
        'Limit: NDVI and NDMI are MODIS calendar-year means. They may differ from what the older models used.',
        'Limit: NCVBDC counts depend on testing effort and reporting. Read the slide rate beside the API.',
        'Limit: the 2025 population denominator and case definition follow the MAL-2025 notes.',
        'Limit: WorldPop R2025A is an alpha release. Its Jharkhand total is about 20% below the NCVBDC population '
        '(checked locally; no denominator was changed).',
    ],
}

# ---- grid rules (run notes, P1, P2, P7) ----
VARIANTS = {
    'primary':   {'alignment': 'block_mean', 'population_nan': 'stays NaN'},
    'nearest':   {'alignment': 'nearest', 'population_nan': 'stays NaN'},
    'zero_fill': {'alignment': 'block_mean', 'population_nan': '0 persons where pop2020_gp has a value'},
}


def use(key):
    """Switch every stage of this process to another state (settings module in STATE_MODULES)."""
    if key == STATE:
        return
    if STATE != 'Jharkhand':
        raise RuntimeError(f'This process already works on {STATE}')
    module = importlib.import_module(STATE_MODULES[key])
    for name in SETTINGS:
        globals()[name] = getattr(module, name)
    if STATE != key or tuple(state_registry.get(STATE).years('pilot_model')) != YEARS:
        raise ValueError(f'{STATE_MODULES[key]}.py does not describe {key} for the years {YEARS}')


def use_run(run):
    """The state of a run folder, from its manifest."""
    use(json.loads((Path(run) / 'manifest.json').read_text())['state'])


def source(kind, year=None):
    """One export file, or the list of its tiles when Earth Engine split a large export."""
    name = FILES[kind].format(state=STATE, year=year)
    tiles = sorted(EXPORTS.glob(f'{name[:-4]}-*.tif'))
    if (EXPORTS / name).is_file() == bool(tiles):
        raise FileNotFoundError(f'{EXPORTS / name}: need the one file or its tiles, not both and not neither')
    return tiles or EXPORTS / name


def weights():
    rounded, ratio = core.ahp_weights(AHP_MATRIX)
    for name, weight in zip(CRITERIA, rounded):
        if abs(float(weight) - PRINTED_WEIGHTS[name]) > 0.00055:      # 4 decimals against 3 printed decimals
            raise ValueError(f'Weight of {name} ({weight}) differs from the method file ({PRINTED_WEIGHTS[name]})')
    if round(ratio, 4) != PRINTED_CR:
        raise ValueError(f'Consistency ratio {ratio} differs from the method file ({PRINTED_CR})')
    return rounded, ratio


def checked(function, band):
    """The membership function, with a unit check on the raw values first."""
    low, high = RAW_RANGE['population' if band.startswith('pop') else band]

    def apply(raw):
        ok = np.isfinite(raw)
        if ok.any() and (raw[ok].min() < low or raw[ok].max() > high):
            raise ValueError(f'{band}: raw values {raw[ok].min()} to {raw[ok].max()} are outside '
                             f'{low} to {high}. Check the unit.')
        return function(raw)
    return apply


def reference_grid():
    return core.Grid(core.open_raster(source('yearly', YEARS[0])))


def district_zones(grid):
    boundary = state_registry.get(STATE).boundary
    return core.zones(grid, ROOT / boundary.path, 'objectid', 'distname',
                      f"{boundary.state_field} = '{boundary.state_value}'")


def criterion_layer(spec, year, grid, variant, cache):
    """One 0-1 layer on the 1 km grid. Returns (values, share of valid fine cells or None)."""
    kind, band, function_name = spec
    band = band.format(year=year)
    rule = VARIANTS[variant]
    fill = (kind == 'population' and band != 'pop2020_gp' and variant == 'zero_fill')
    key = (kind, band, function_name, rule['alignment'] if kind in FINE else '', fill,
           year if kind == 'yearly' else 0)
    if key not in cache:
        path = source(kind, year)
        function = checked(FUNCTIONS[function_name], band)
        if kind not in FINE:
            cache[key] = (function(core.read_coarse(path, band, grid)), None)
        elif rule['alignment'] == 'block_mean':
            mean, valid, cells = core.block_mean(path, band, grid, function,
                                                 zero_where_valid='pop2020_gp' if fill else None)
            with np.errstate(invalid='ignore', divide='ignore'):
                cache[key] = (mean, np.where(cells > 0, valid / cells, np.nan))
        else:
            cache[key] = (core.nearest(path, band, grid, function), None)
    return cache[key]


def build_scores(variant, grid, zone, cache=None):
    """{(candidate, year): (score, valid, {criterion: layer})} for one grid rule."""
    cache = {} if cache is None else cache
    rounded, _ = weights()
    inside = zone > 0
    out = {}
    for name, candidate in CANDIDATES.items():
        for year in YEARS:
            layers = {c: criterion_layer(candidate[c], year, grid, variant, cache)[0] for c in CRITERIA}
            score, valid = core.overlay([layers[c] for c in CRITERIA], rounded, inside)
            out[(name, year)] = (score, valid, layers)
    return out


def district_rows(scores, zone, names):
    rows = []
    for (candidate, year), (score, _, _) in scores.items():
        for objectid, (cells, valid, mean) in core.zonal(score, zone).items():
            coverage = valid / cells
            rows.append({'year': year, 'candidate': candidate, 'objectid': objectid, 'district': names[objectid],
                         'cells_inside': cells, 'valid_cells': valid, 'coverage': round(coverage, 6),
                         'score_mean': None if mean is None else round(mean, 6),
                         'flag': 'coverage under 90%' if coverage < COVERAGE_FLAG else ''})
    rows.sort(key=lambda r: (r['year'], list(CANDIDATES).index(r['candidate']), r['district']))
    return rows


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def raster_name(candidate, year):
    return f'{STATE}_pilot_{TAG[candidate]}_{year}.tif'


def input_files():
    files = set()
    for kind in FILES:
        for year in YEARS:
            found = source(kind, year)
            files.update(found if isinstance(found, list) else [found])
    return sorted(files)


def build(output):
    """Write score rasters, district tables, sensitivity tables and the manifest. Inputs only."""
    output.mkdir(parents=True, exist_ok=False)
    (output / 'scores').mkdir()
    (output / 'sensitivity').mkdir()
    grid = reference_grid()
    zone, names = district_zones(grid)
    if len(names) != DISTRICTS:
        raise ValueError(f'Expected {DISTRICTS} {NAME} districts, found {len(names)}')
    rounded, ratio = weights()
    cache = {}
    tables = {}
    for variant in VARIANTS:
        scores = build_scores(variant, grid, zone, cache)
        tables[variant] = district_rows(scores, zone, names)
        if any(r['score_mean'] is None for r in tables[variant]):
            raise ValueError(f'{variant}: a district has no valid cell')
        if variant != 'primary':
            write_csv(output / 'sensitivity' / f'district_scores_{variant}.csv', tables[variant])
            continue
        write_csv(output / 'district_scores.csv', tables[variant])
        layer_rows = []
        for (candidate, year), (score, valid, layers) in scores.items():
            core.write_tif(output / 'scores' / raster_name(candidate, year), score, grid,
                           f'{NAME} malaria pilot, {candidate}, {year}: relative suitability 0-1')
            for criterion in CRITERIA:
                for objectid, (_, _, mean) in core.zonal(np.where(valid, layers[criterion], np.nan), zone).items():
                    layer_rows.append({'year': year, 'candidate': candidate, 'objectid': objectid,
                                       'district': names[objectid], 'criterion': criterion,
                                       'layer_mean_on_scored_cells': round(mean, 6)})
        write_csv(output / 'per_layer_district_means.csv', layer_rows)
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    code = [Path(__file__).resolve(), Path(core.__file__).resolve(), ROOT / 'scripts' / 'gee' / 'fuzzy.py',
            ROOT / 'scripts' / 'state_registry.py']       # the files that make the scores
    if STATE in STATE_MODULES:
        code.append(Path(__file__).resolve().parent / f'{STATE_MODULES[STATE]}.py')
    manifest = {
        'slice': SLICE, 'state': STATE, 'disease': 'malaria', 'years': list(YEARS),
        **({'version_note': VERSION_NOTE} if VERSION_NOTE else {}),
        'status': 'built (scores only; no case data read)',
        'built_utc': now(),
        'method_file': {'path': str(METHOD_FILE.relative_to(ROOT)), 'sha256': sha256(METHOD_FILE)},
        'git_head': head,
        'software': {'python': platform.python_version(), 'gdal': gdal.VersionInfo(), 'numpy': np.__version__},
        'grid': {'crs': 'EPSG:4326', 'width': grid.width, 'height': grid.height, 'geotransform': list(grid.gt)},
        'criteria': list(CRITERIA),
        'weights_4_decimals': dict(zip(CRITERIA, [float(w) for w in rounded])),
        'ahp_consistency_ratio': ratio,
        'candidates': {name: {c: list(spec) for c, spec in candidate.items()} for name, candidate in CANDIDATES.items()},
        'grid_rules': VARIANTS,
        'primary_grid_rule': 'primary',
        'nodata_policy': 'A cell needs a valid value in all nine criteria. NaN stays NaN. Cells outside the '
                         f'{DISTRICTS} {NAME} polygons (cell-centre rule) are NoData.',
        'zonal_method': 'cell centres; district mean of valid cell scores; coverage = valid / inside',
        'coverage_flag_below': COVERAGE_FLAG,
        'districts': len(names), 'cells_inside_state': int((zone > 0).sum()),
        'inputs': {str(p.relative_to(ROOT)): sha256(p) for p in input_files()},
        'boundary': {'path': state_registry.get(STATE).boundary.path,
                     'sha256': sha256(ROOT / state_registry.get(STATE).boundary.path)},
        'code': {str(p.relative_to(ROOT)): sha256(p) for p in code},
        'outputs': {str(p.relative_to(output)): sha256(p) for p in sorted(output.rglob('*')) if p.is_file()},
        'limitation': 'Relative environmental suitability. Not a case forecast. Not validated by this step.',
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=('build',))
    parser.add_argument('--out', type=Path, help='Output folder (default: a new folder under runs/)')
    parser.add_argument('--state', default='Jharkhand', choices=('Jharkhand', *STATE_MODULES))
    args = parser.parse_args()
    use(args.state)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = args.out or ROOT / 'runs' / f'{STATE}-malaria-pilot-{stamp}'
    manifest = build(output.resolve())
    print(f'BUILD COMPLETE: {output}')
    print(f'  weights: {manifest["weights_4_decimals"]}')
    print(f'  consistency ratio: {manifest["ahp_consistency_ratio"]:.5f}')
    print(f'  cells inside {NAME}: {manifest["cells_inside_state"]}; districts: {manifest["districts"]}')
    rows = read_csv(output / 'district_scores.csv')
    for candidate in CANDIDATES:
        for year in YEARS:
            part = [r for r in rows if r['candidate'] == candidate and int(r['year']) == year]
            valid, cells = sum(int(r['valid_cells']) for r in part), sum(int(r['cells_inside']) for r in part)
            flagged = sorted(r['district'] for r in part if r['flag'])
            means = [float(r['score_mean']) for r in part]
            print(f'  {candidate:3s} {year}: valid cells {valid}/{cells} ({valid / cells:.4f}); district means '
                  f'{min(means):.4f} to {max(means):.4f}; under 90% coverage: {len(flagged)} {flagged}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
