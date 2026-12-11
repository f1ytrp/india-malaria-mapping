"""New-year pipeline wrapper for V2-H suitability, outlook, 2026 forecast scoring and publishing.

  /usr/bin/python -m scripts.newyear 2025 --check
  /usr/bin/python -m scripts.newyear 2026 --check
  /usr/bin/python -m scripts.newyear 2026 --run
  /usr/bin/python -m scripts.newyear 2026 --publish
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from osgeo import gdal

from scripts.state_registry import ROOT
from scripts.v2 import habitat, inputs, select

DEFAULT_ACTUAL_2026 = ROOT / 'data' / 'observations' / 'actual_api_2026.csv'
FROZEN_RECORDS = (
    ROOT / 'docs' / 'planning' / 'checks' / 'v2-freeze-2026-11-29' / 'selection.json',
    ROOT / 'data' / 'predictor' / 'forecast_2026' / 'forecast_freeze.json',
    ROOT / 'data' / 'suitability_outlook' / 'outlook_freeze.json',
)
PYTHON_BIN = '/usr/bin/python' if Path('/usr/bin/python').exists() else sys.executable
OBS_STATE = {
    'MadhyaPradesh': 'Madhya Pradesh',
    'Jharkhand': 'Jharkhand',
    'Maharashtra': 'Maharashtra',
    'Karnataka': 'Karnataka',
    'Kerala': 'Kerala',
    'Odisha': 'Odisha',
    'Chhattisgarh': 'Chhattisgarh',
}
V2H_DATE_DIR = re.compile(r'^v2h-\d{4}-\d{2}-\d{2}$')
V2H_TIF_NAME = re.compile(r'^([A-Za-z]+)-(\d{4})-V2H\.tif$')


def year_at_least_2022(value):
    year = int(value)
    if year < 2022:
        raise argparse.ArgumentTypeError(f'year must be >= 2022, got {year}')
    return year


def relpath(path):
    path = Path(path)
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 22), b''):
            digest.update(block)
    return digest.hexdigest()


def utc_now():
    return subprocess.run(['date', '-u', '+%Y-%m-%dT%H:%M:%SZ'],
                          capture_output=True, text=True, check=True).stdout.strip()


def git_commit():
    result = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else 'unknown'


def hash_frozen(records=FROZEN_RECORDS):
    return {relpath(path): sha256(path) for path in records}


def check_raster_input(stem, box, bands, subdivisions=1):
    """Return ('ok', None), ('missing', None), or ('incomplete', reason) using scripts/v2/inputs.py."""
    report = {}
    try:
        inputs.checked_raster(stem, box, bands, report, subdivisions=subdivisions)
    except (ValueError, RuntimeError, OSError, AttributeError) as exc:
        message = str(exc)
        if message.startswith('No GeoTIFF found for '):
            return 'missing', None
        return 'incomplete', message
    return 'ok', None


def find_built_v2h(state, year, runs_root=None):
    """Return folder name of a passing V2-H run for state/year under runs/v2h-YYYY-MM-DD/, or None."""
    runs_root = runs_root or (ROOT / 'runs')
    if not runs_root.is_dir():
        return None
    candidates = [p for p in runs_root.iterdir() if p.is_dir() and V2H_DATE_DIR.match(p.name)]
    for parent in sorted(candidates, reverse=True):
        run = parent / f'{state}-{year}'
        checks = run / 'checks.json'
        if not ((run / 'v2h.tif').is_file() and (run / 'districts.csv').is_file() and checks.is_file()):
            continue
        try:
            if json.loads(checks.read_text()).get('status') == 'pass':
                return parent.name
        except (OSError, ValueError):
            continue
    return None


def observations_path(year, root=ROOT):
    if year <= 2024:
        return Path(root) / 'data' / 'observations' / 'malaria_ncvbdc_2022_2024.csv'
    return Path(root) / 'data' / 'observations' / f'malaria_ncvbdc_{year}.csv'


def check_observations(year, root=ROOT):
    """Check presence and covered state names in observations CSV without reading case fields."""
    path = observations_path(year, root=root)
    if not path.is_file():
        return path, None, 'missing'
    present = set()
    with path.open(newline='', encoding='utf-8') as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or 'state' not in reader.fieldnames:
            return path, None, 'incomplete: missing state column'
        has_period = 'period_start' in reader.fieldnames
        prefix = f'{year}-'
        for row in reader:
            if has_period and row.get('period_start') and not row['period_start'].startswith(prefix):
                continue
            present.add(row['state'])
    return path, present, 'ok'


def check_actual_api(actual_path):
    """Check 2026 actual-API CSV schema and covered state names without reading API values."""
    path = Path(actual_path)
    if not path.is_file():
        return path, None, 'missing'
    need = {'state', 'boundary_objectid', 'indigenous_api'}
    with path.open(newline='', encoding='utf-8') as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not need <= set(reader.fieldnames):
            return path, None, f'incomplete: needs columns {sorted(need)}'
        present = {row['state'] for row in reader if row.get('state')}
    return path, present, 'ok'


def inspect_year(year, actual_path=None, root=ROOT, states=None):
    """Collect per-state input and output readiness for year without writing any file."""
    obs_file, obs_states, obs_status = check_observations(year, root=root)
    actual_file = (Path(actual_path) if actual_path is not None
                   else (Path(root) / 'data' / 'observations' / 'actual_api_2026.csv')).resolve()
    if year == 2026:
        actual_file, actual_states, actual_status = check_actual_api(actual_file)
    else:
        actual_states, actual_status = None, 'skipped'

    selected = tuple(states) if states is not None else tuple(inputs.STATES)
    rows = []
    reasons = []
    for state in selected:
        _, box, _ = inputs.STATES[state]
        land_stem, hydro_stem, monthly_stem = inputs.locations(state, year)
        if Path(root) != ROOT:
            folder = Path(root) / 'exports' / 'gee-exports' / state
            land_stem = folder / f'{state}_v2_land'
            hydro_stem = folder / f'{state}_v2_hydro'
            monthly_stem = folder / f'{state}_v2_monthly_{year}'

        monthly, m_reason = check_raster_input(monthly_stem, box, inputs.MONTHLY)
        land, l_reason = check_raster_input(land_stem, box, inputs.LAND)
        hydro, h_reason = check_raster_input(hydro_stem, box, inputs.HYDRO, inputs.SUBDIVISIONS)
        for kind, reason in (('monthly', m_reason), ('land', l_reason), ('hydro', h_reason)):
            if reason:
                reasons.append(f'{state} {kind}: {reason}')

        built = find_built_v2h(state, year, runs_root=Path(root) / 'runs')
        obs_name = OBS_STATE[state]
        if obs_status != 'ok':
            state_obs = obs_status
        elif obs_name in obs_states:
            state_obs = 'ok'
        else:
            state_obs = 'missing'

        if year != 2026:
            state_actual = 'skipped'
        elif actual_status != 'ok':
            state_actual = actual_status
        elif obs_name in actual_states:
            state_actual = 'ok'
        else:
            state_actual = 'missing'

        rows.append({
            'state': state,
            'monthly': monthly,
            'land': land,
            'hydro': hydro,
            'v2h_built': f'yes ({built})' if built else 'no',
            'observations': state_obs,
            'actual_api': state_actual,
            'complete': monthly == 'ok' and land == 'ok' and hydro == 'ok',
        })
    return {
        'year': year,
        'rows': rows,
        'reasons': reasons,
        'obs_file': obs_file,
        'obs_status': obs_status,
        'actual_file': actual_file,
        'actual_status': actual_status,
        'complete_count': sum(1 for r in rows if r['complete']),
    }


def format_check_table(report):
    year = report['year']
    rows = report['rows']
    cols = [('state', 'state'), ('monthly', 'monthly'), ('land', 'land'), ('hydro', 'hydro'),
            ('v2h_built', 'v2h_built'), ('observations', 'observations')]
    if year == 2026:
        cols.append(('actual_api', 'actual_api'))
    widths = {key: max(len(title), *(len(r[key]) for r in rows)) for key, title in cols}
    lines = [f'New-year input check for {year}']
    lines.append('  '.join(title.ljust(widths[key]) for key, title in cols))
    lines.append('  '.join('-' * widths[key] for key, _ in cols))
    for row in rows:
        lines.append('  '.join(row[key].ljust(widths[key]) for key, _ in cols))
    lines.append('')
    lines.append(f"{report['complete_count']} of {len(rows)} states complete (monthly, land, hydro ok)")
    lines.append(f"observations CSV ({relpath(report['obs_file'])}): {report['obs_status']}")
    if year == 2026:
        lines.append(f"actual-API CSV ({relpath(report['actual_file'])}): {report['actual_status']}")
    else:
        lines.append(f'no frozen forecast for {year}; scoring skipped')
    if report['reasons']:
        lines.append('')
        lines.append('Incomplete details:')
        lines.extend(f'  {item}' for item in report['reasons'])
    return '\n'.join(lines)


def run_v2h_state(state, year, output):
    """Build one state-year using habitat.build() with the same staging and checks.json as habitat.main()."""
    output = Path(output).resolve()
    now = datetime.now(timezone.utc)
    output.mkdir(parents=True, exist_ok=False)
    report = {'started_utc': now.isoformat()}
    with TemporaryDirectory(prefix=f'.{output.name}-', dir=output.parent) as temp:
        stage = Path(temp)
        try:
            habitat.build(state, year, stage, report)
            report['status'] = 'pass'
            habitat.save_report(stage, report)
            stage.rename(output)
        except Exception as exc:
            report.update(status='fail', failure=str(exc))
            habitat.save_report(output, report)
            return False, str(exc)
    return True, None


def resolve_outlook_year_runs(year, v2h_root, base=ROOT):
    """Map each year in 2022..year to the V2-H run folder that holds all 7 states."""
    if year < 2023:
        return None, None, 'outlook needs at least 2 years (2022..year)'
    years = tuple(range(2022, year + 1))
    year_runs = {year: Path(v2h_root)}
    search_roots = [Path(base) / 'runs'] if Path(base) != ROOT else []
    search_roots.append(ROOT / 'runs')
    for prior in range(2026, year):
        found = None
        for runs_dir in search_roots:
            if not runs_dir.is_dir():
                continue
            for parent in sorted((p for p in runs_dir.iterdir() if p.is_dir() and V2H_DATE_DIR.match(p.name)),
                                 reverse=True):
                if all((parent / f'{s}-{prior}' / 'v2h.tif').is_file()
                       and (parent / f'{s}-{prior}' / 'districts.csv').is_file()
                       for s in select.ALL_STATES):
                    found = parent
                    break
            if found is not None:
                break
        if found is None:
            return None, None, f'missing complete V2-H runs for intermediate year {prior}'
        year_runs[prior] = found
    missing = [s for s in select.ALL_STATES
               if not ((Path(v2h_root) / f'{s}-{year}' / 'v2h.tif').is_file()
                       and (Path(v2h_root) / f'{s}-{year}' / 'districts.csv').is_file())]
    if missing:
        return None, None, f'outlook needs all 7 states for {year}; missing {", ".join(missing)}'
    return years, year_runs, None


def run_year(year, actual_path=None, out_root=None, states=None, command=None, frozen_records=FROZEN_RECORDS):
    """Run steps 3 (V2-H), 4 (Outlook) and 5 (2026 forecast scoring) without modifying frozen records."""
    actual_resolved = Path(actual_path).resolve() if actual_path is not None else None
    check = inspect_year(year, actual_path=actual_resolved, states=states)
    if check['complete_count'] == 0:
        print('New-year run stopped: no state has complete inputs.')
        return 1

    started_utc = utc_now()
    day = started_utc[:10]
    base = Path(out_root).resolve() if out_root is not None else ROOT
    v2h_root = base / 'runs' / f'v2h-{day}'
    outlook_dir = base / 'data' / f'suitability_outlook_{day}'
    record_dir = base / 'runs' / f'newyear-{year}-{day}'
    score_dir = base / 'data' / 'predictor' / 'forecast_2026' / 'score_2026'

    existing = [p for p in (v2h_root, outlook_dir, record_dir) if p.exists()]
    if existing:
        print(f'New-year run stopped: output folder already exists: {existing[0]}')
        return 1

    frozen_before = hash_frozen(frozen_records)
    v2h_root.mkdir(parents=True, exist_ok=False)
    record_dir.mkdir(parents=True, exist_ok=False)

    state_records = {}
    any_v2h_failed = False
    for row in check['rows']:
        state = row['state']
        if not row['complete']:
            state_records[state] = {'status': 'skipped', 'reason': 'incomplete inputs', 'output': None}
            continue
        out_dir = v2h_root / f'{state}-{year}'
        ok, err = run_v2h_state(state, year, out_dir)
        if ok:
            state_records[state] = {'status': 'pass', 'output': relpath(out_dir)}
        else:
            any_v2h_failed = True
            state_records[state] = {'status': 'fail', 'output': relpath(out_dir), 'reason': err}

    outlook_info = {'status': 'skipped', 'dir': relpath(outlook_dir)}
    outlook_years, year_runs, skip_reason = resolve_outlook_year_runs(year, v2h_root, base=base)
    if any_v2h_failed:
        outlook_info['reason'] = 'V2-H build failed for at least one state'
    elif skip_reason:
        outlook_info['reason'] = skip_reason
    else:
        cmd = [
            PYTHON_BIN, '-m', 'scripts.v2.outlook',
            '--out-dir', str(outlook_dir),
            '--years', *(str(y) for y in outlook_years),
            '--run-dir', str(select.V2H_RUNS),
        ]
        for yr, folder in sorted(year_runs.items()):
            cmd += ['--year-run', f'{yr}={folder}']
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if proc.returncode == 0:
            outlook_info.update(status='pass', years=list(outlook_years))
        else:
            outlook_info.update(status='fail', years=list(outlook_years),
                                reason=(proc.stderr or proc.stdout).strip())

    score_info = {'status': 'skipped', 'dir': relpath(score_dir), 'actual': relpath(check['actual_file'])}
    if year != 2026:
        score_info['reason'] = f'no frozen forecast for {year}; scoring skipped'
    elif check['actual_status'] != 'ok':
        score_info['reason'] = f"actual-API CSV {check['actual_status']}: {relpath(check['actual_file'])}"
    elif score_dir.exists() and any(score_dir.iterdir()):
        score_info['reason'] = f'already scored: {relpath(score_dir)}'
    else:
        cmd = [
            PYTHON_BIN, '-m', 'scripts.predictor.score_forecast',
            '--actual', str(check['actual_file']),
            '--year', '2026',
            '--out-dir', str(score_dir),
        ]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if proc.returncode == 0:
            score_info['status'] = 'pass'
        else:
            score_info.update(status='fail', reason=(proc.stderr or proc.stdout).strip())

    frozen_after = hash_frozen(frozen_records)
    frozen_unchanged = frozen_before == frozen_after
    ended_utc = utc_now()
    partial = (
        not any_v2h_failed
        and outlook_info['status'] == 'skipped'
        and score_info['status'] != 'fail'
        and frozen_unchanged
    )
    overall_ok = (
        not any_v2h_failed
        and outlook_info['status'] == 'pass'
        and score_info['status'] != 'fail'
        and frozen_unchanged
    )
    status = 'pass' if overall_ok else ('partial' if partial else 'fail')
    run_record = {
        'command': list(command) if command is not None else sys.argv,
        'year': year,
        'git_commit': git_commit(),
        'started_utc': started_utc,
        'ended_utc': ended_utc,
        'status': status,
        'out_root': str(base) if out_root is not None else None,
        'outputs': {
            'v2h_dir': relpath(v2h_root),
            'outlook_dir': relpath(outlook_dir) if outlook_info['status'] == 'pass' else None,
            'score_dir': relpath(score_dir) if score_info['status'] == 'pass' else None,
            'run_record': relpath(record_dir / 'run.json'),
        },
        'states': state_records,
        'steps': {
            'v2h': {'status': 'fail' if any_v2h_failed else 'pass', 'dir': relpath(v2h_root)},
            'outlook': outlook_info,
            'score_forecast': score_info,
        },
        'frozen_sha256_before': frozen_before,
        'frozen_sha256_after': frozen_after,
    }
    if not frozen_unchanged:
        run_record['frozen_error'] = 'A frozen record changed during the run'
    (record_dir / 'run.json').write_text(json.dumps(run_record, indent=2) + '\n')

    if not frozen_unchanged:
        print(f"New-year run FAILED: a frozen record changed. See {record_dir / 'run.json'}")
        return 1
    if partial:
        print(f"New-year run partial: outlook skipped ({outlook_info['reason']}). See {record_dir / 'run.json'}")
        return 1
    if not overall_ok:
        print(f"New-year run FAILED. See {record_dir / 'run.json'}")
        return 1
    print(f"New-year run passed. {record_dir / 'run.json'}")
    return 0


def resolve_repo_path(path_str, root=ROOT):
    path = Path(path_str)
    return path if path.is_absolute() else Path(root) / path


def find_latest_run_record(year, runs_root):
    """Return the latest runs/newyear-<year>-<date>/run.json path, or None."""
    runs_root = Path(runs_root)
    if not runs_root.is_dir():
        return None
    pattern = re.compile(rf'^newyear-{year}-\d{{4}}-\d{{2}}-\d{{2}}$')
    candidates = [p for p in runs_root.iterdir()
                  if p.is_dir() and pattern.match(p.name) and (p / 'run.json').is_file()]
    if not candidates:
        return None
    return sorted(candidates, key=lambda p: p.name, reverse=True)[0] / 'run.json'


def publish_v2h_raster(state, year, state_run_dir, v2h_maps_dir, manifest):
    """Copy band 1 (combined) of a passing V2-H run into v2h_maps_dir and update manifest."""
    gdal.UseExceptions()
    checks_path = state_run_dir / 'checks.json'
    if not checks_path.is_file() or json.loads(checks_path.read_text(encoding='utf-8')).get('status') != 'pass':
        raise ValueError(f'{state_run_dir}: V2-H checks did not pass')
    source_path = state_run_dir / 'v2h.tif'
    source = gdal.Open(str(source_path))
    if source is None or source.GetRasterBand(1).GetDescription() != 'combined':
        raise ValueError(f'{source_path}: band 1 is not the combined score')
    target = v2h_maps_dir / f'{state}-{year}-V2H.tif'
    gdal.Translate(str(target), source, bandList=[1], creationOptions=['COMPRESS=LZW', 'TILED=YES'])
    copy = gdal.Open(str(target))
    a, b = source.GetRasterBand(1).ReadAsArray(), copy.GetRasterBand(1).ReadAsArray()
    if not np.array_equal(a, b, equal_nan=True) \
            or copy.GetGeoTransform() != source.GetGeoTransform() \
            or copy.GetRasterBand(1).GetNoDataValue() != source.GetRasterBand(1).GetNoDataValue():
        source = None
        copy = None
        raise ValueError(f'{target}: copy differs from the checked run')
    source = None
    copy = None
    manifest[target.name] = {
        'source': relpath(source_path),
        'source_sha256': sha256(source_path),
        'sha256': sha256(target),
    }
    return target


def publish_v2h_districts(state, year, state_run_dir, v2h_maps_dir, manifest):
    """Add v2h_<year>, coverage_pct_<year>, flag_<year> to <State>-district-suitability.geojson."""
    geojson_path = v2h_maps_dir / f'{state}-district-suitability.geojson'
    if not geojson_path.is_file():
        raise FileNotFoundError(f'Missing district GeoJSON: {geojson_path}')
    rows = {}
    with (state_run_dir / 'districts.csv').open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            oid = int(row['objectid'])
            if oid in rows:
                raise ValueError(f'{state} {year}: duplicate objectid {oid} in districts.csv')
            rows[oid] = row

    _, _, expected_count = inputs.STATES[state]
    fc = json.loads(geojson_path.read_text(encoding='utf-8'))
    seen = set()
    for feature in fc['features']:
        props = feature['properties']
        oid = int(props['boundary_objectid'])
        if oid in seen:
            raise ValueError(f'{state}: duplicate boundary_objectid {oid} in {geojson_path.name}')
        seen.add(oid)
        if oid not in rows:
            raise ValueError(f'{state}: boundary_objectid {oid} missing from districts.csv')
        row = rows.pop(oid)
        label = props['district']
        if row['district'] != label:
            raise ValueError(f'{state}: district name {row["district"]!r} != {label!r} for boundary ID {oid}')
        coverage = float(row['area_coverage']) if row['area_coverage'] else 0.0
        score = float(row['combined_area_mean']) if row['combined_area_mean'] else None
        if not 0 <= coverage <= 1 or (score is not None and not 0 <= score <= 1):
            raise ValueError(f'{label} {year}: score or coverage outside 0-1')
        props[f'v2h_{year}'] = score
        props[f'coverage_pct_{year}'] = coverage * 100
        props[f'flag_{year}'] = 'Coverage below 90%' if row['below_90_percent'] == 'True' else None
    if rows or len(fc['features']) != expected_count:
        raise ValueError(f'{state}: district boundaries do not match the score tables')

    geojson_path.write_text(json.dumps(fc, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    manifest[geojson_path.name] = {'sha256': sha256(geojson_path)}
    return geojson_path


def write_v2h_years_json(v2h_maps_dir, left_out=None):
    """Write years.json listing sorted years whose raster exists for all published states.

    If left_out is a dict, it gets {year: [states without that year's raster]} for each year left out.
    """
    published_states = {
        p.name[:-len('-district-suitability.geojson')]
        for p in v2h_maps_dir.glob('*-district-suitability.geojson')
    }
    tif_years = {
        int(match.group(2))
        for p in v2h_maps_dir.iterdir()
        if p.is_file() and (match := V2H_TIF_NAME.match(p.name))
    }
    complete_years = sorted(
        y for y in tif_years
        if published_states and all((v2h_maps_dir / f'{s}-{y}-V2H.tif').is_file() for s in published_states)
    )
    for y in sorted(tif_years - set(complete_years)):
        missing = sorted(s for s in published_states if not (v2h_maps_dir / f'{s}-{y}-V2H.tif').is_file())
        print(f'Year {y} left out of years.json: no raster for {", ".join(missing)}')
        if left_out is not None:
            left_out[y] = missing
    years_path = v2h_maps_dir / 'years.json'
    years_path.write_text(json.dumps({'years': complete_years}, indent=2) + '\n', encoding='utf-8')
    return complete_years


def publish_year(year, maps_root=None, out_root=None, frozen_records=FROZEN_RECORDS):
    """Publish passing V2-H and outlook layers for year and rebuild the QGIS atlas."""
    base = Path(out_root).resolve() if out_root is not None else ROOT
    run_json_path = find_latest_run_record(year, base / 'runs')
    if run_json_path is None:
        print(f'New-year publish stopped: no run record found for {year} in {relpath(base / "runs")}.')
        return 1

    run_record = json.loads(run_json_path.read_text(encoding='utf-8'))
    if run_record.get('year') != year:
        print(f'New-year publish stopped: {relpath(run_json_path)} is for year {run_record.get("year")}, not {year}.')
        return 1
    if run_record.get('frozen_error') or run_record.get('frozen_sha256_before') != run_record.get('frozen_sha256_after'):
        print(f'New-year publish stopped: frozen record error in {relpath(run_json_path)}.')
        return 1

    passed_states = {}
    skipped_states = {}
    for state, info in run_record.get('states', {}).items():
        if info.get('status') != 'pass' or not info.get('output'):
            skipped_states[state] = {
                'status': info.get('status', 'unknown'),
                'reason': info.get('reason') or 'V2-H did not pass',
            }
            continue
        state_run_dir = resolve_repo_path(info['output'])
        checks_file = state_run_dir / 'checks.json'
        if not ((state_run_dir / 'v2h.tif').is_file() and (state_run_dir / 'districts.csv').is_file()
                and checks_file.is_file()):
            skipped_states[state] = {'status': 'fail', 'reason': f'missing V2-H outputs in {relpath(state_run_dir)}'}
            continue
        try:
            checks_status = json.loads(checks_file.read_text(encoding='utf-8')).get('status')
        except (OSError, ValueError):
            checks_status = None
        if checks_status != 'pass':
            skipped_states[state] = {'status': 'fail', 'reason': 'checks.json status is not pass'}
            continue
        passed_states[state] = state_run_dir

    if not passed_states:
        print(f'New-year publish stopped: V2-H did not pass for any state in {relpath(run_json_path)}.')
        return 1

    if skipped_states:
        skipped_desc = ', '.join(f'{s} ({d["status"]}: {d["reason"]})' for s, d in skipped_states.items())
        print(f'Skipped states (V2-H did not pass): {skipped_desc}')

    frozen_before = hash_frozen(frozen_records)
    maps_dir = Path(maps_root).resolve() if maps_root is not None else (ROOT / 'maps' / 'interactive')
    v2h_maps_dir = maps_dir / 'malaria-v2h'
    v2h_maps_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = v2h_maps_dir / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.is_file() else {}

    failed_states = {}
    for state, state_run_dir in passed_states.items():
        try:
            publish_v2h_raster(state, year, state_run_dir, v2h_maps_dir, manifest)
            publish_v2h_districts(state, year, state_run_dir, v2h_maps_dir, manifest)
        except Exception as error:  # keep going: record this state as failed
            failed_states[state] = {'status': 'fail', 'reason': f'{type(error).__name__}: {error}'}
            print(f'Publish failed for {state}: {failed_states[state]["reason"]}')
            for name in (f'{state}-{year}-V2H.tif', f'{state}-district-suitability.geojson'):
                if (v2h_maps_dir / name).is_file():
                    manifest.setdefault(name, {})['sha256'] = sha256(v2h_maps_dir / name)
                else:
                    manifest.pop(name, None)
    published_states = [s for s in passed_states if s not in failed_states]

    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    years_left_out = {}
    years_list = write_v2h_years_json(v2h_maps_dir, years_left_out)

    # With --maps-root the record goes to <maps-root>/publish.json; run.json stays unchanged.
    def write_record(record):
        if maps_root is not None:
            (maps_dir / 'publish.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
        else:
            run_record['publish'] = record
            run_json_path.write_text(json.dumps(run_record, indent=2) + '\n', encoding='utf-8')

    if failed_states:
        record = {
            'published_utc': utc_now(),
            'status': 'partial' if published_states else 'fail',
            'maps_root': relpath(maps_dir),
            'v2h': {
                'published_states': published_states,
                'failed_states': failed_states,
                'skipped_states': skipped_states,
                'years_json': years_list,
                'years_left_out': years_left_out,
            },
            'outlook': {'status': 'skipped', 'reason': 'state publish failed'},
            'atlas_build': {'status': 'skipped', 'reason': 'state publish failed'},
            'atlas_check': {'status': 'skipped', 'reason': 'state publish failed'},
            'frozen_unchanged': frozen_before == hash_frozen(frozen_records),
        }
        write_record(record)
        print(f'New-year publish FAILED for {", ".join(failed_states)}; atlas build not run. '
              f'manifest.json and years.json were written.')
        return 1

    outlook_info = run_record.get('steps', {}).get('outlook', {})
    if outlook_info.get('status') == 'pass':
        outlook_dir_raw = run_record.get('outputs', {}).get('outlook_dir') or outlook_info.get('dir')
        outlook_dir_path = resolve_repo_path(outlook_dir_raw)
        outlook_years = list(outlook_info.get('years') or [])
        proc = subprocess.run(
            [PYTHON_BIN, str(ROOT / 'scripts' / 'build_next_year_layers.py'),
             '--out', str(maps_dir), '--outlook-dir', str(outlook_dir_path)],
            cwd=ROOT, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            outlook_pub = {
                'status': 'fail',
                'outlook_dir': relpath(outlook_dir_path),
                'years': outlook_years,
                'reason': (proc.stderr or proc.stdout).strip(),
            }
        else:
            outlook_meta_dir = maps_dir / 'suitability-outlook'
            outlook_meta_dir.mkdir(parents=True, exist_ok=True)
            (outlook_meta_dir / 'outlook_meta.json').write_text(
                json.dumps({'years': outlook_years, 'outlook_dir': relpath(outlook_dir_path)}, indent=2) + '\n',
                encoding='utf-8',
            )
            outlook_pub = {
                'status': 'pass',
                'outlook_dir': relpath(outlook_dir_path),
                'years': outlook_years,
            }
    else:
        outlook_pub = {
            'status': 'skipped',
            'reason': outlook_info.get('reason') or 'outlook step did not pass',
        }
        meta_path = maps_dir / 'suitability-outlook' / 'outlook_meta.json'
        try:
            shown_years = json.loads(meta_path.read_text(encoding='utf-8'))['years']
        except (OSError, ValueError, KeyError):
            shown_years = None
        shown = f'{min(shown_years)}-{max(shown_years)}' if shown_years else '2022-2025'
        print(f'outlook not published ({outlook_pub["reason"]}); the atlas still shows the outlook of {shown}')

    if maps_root is not None:
        atlas_build = {'status': 'skipped', 'reason': '--maps-root provided'}
        atlas_check = {'status': 'skipped', 'reason': '--maps-root provided'}
    elif outlook_pub['status'] == 'fail':
        atlas_build = {'status': 'skipped', 'reason': 'build_next_year_layers failed'}
        atlas_check = {'status': 'skipped', 'reason': 'build_next_year_layers failed'}
    else:
        build_proc = subprocess.run([PYTHON_BIN, str(ROOT / 'scripts' / 'build_qgis_atlas.py')],
                                    cwd=ROOT, capture_output=True, text=True)
        atlas_build = {
            'status': 'pass' if build_proc.returncode == 0 else 'fail',
            'returncode': build_proc.returncode,
            'output': (build_proc.stdout + build_proc.stderr).strip(),
        }
        if build_proc.returncode == 0:
            check_proc = subprocess.run([PYTHON_BIN, str(ROOT / 'tests' / 'check_qgis_atlas.py')],
                                        cwd=ROOT, capture_output=True, text=True)
            atlas_check = {
                'status': 'pass' if check_proc.returncode == 0 else 'fail',
                'returncode': check_proc.returncode,
                'output': (check_proc.stdout + check_proc.stderr).strip(),
            }
        else:
            atlas_check = {'status': 'skipped', 'reason': 'build_qgis_atlas failed'}

    frozen_after = hash_frozen(frozen_records)
    frozen_unchanged = frozen_before == frozen_after
    overall_ok = (
        frozen_unchanged
        and outlook_pub['status'] != 'fail'
        and atlas_build['status'] != 'fail'
        and atlas_check['status'] != 'fail'
    )
    if overall_ok and outlook_pub['status'] != 'pass':
        status = 'partial'
    else:
        status = 'pass' if overall_ok else 'fail'
    record = {
        'published_utc': utc_now(),
        'status': status,
        'maps_root': relpath(maps_dir),
        'v2h': {
            'published_states': list(passed_states),
            'skipped_states': skipped_states,
            'years_json': years_list,
            'years_left_out': years_left_out,
        },
        'outlook': outlook_pub,
        'atlas_build': atlas_build,
        'atlas_check': atlas_check,
        'frozen_unchanged': frozen_unchanged,
    }
    write_record(record)

    if not frozen_unchanged:
        print(f'New-year publish FAILED: a frozen record changed. See {run_json_path}')
        return 1
    if not overall_ok:
        print(f'New-year publish FAILED. See {run_json_path}')
        return 1
    if status == 'partial':
        print(f'New-year publish PARTIAL (outlook not published). V2-H years {years_list}.')
        return 1
    print(f'New-year publish passed ({len(passed_states)} states, years {years_list}). {run_json_path}')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('year', type=year_at_least_2022, help='Calendar year (>= 2022)')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true', help='Check inputs and outputs per state without writing files')
    mode.add_argument('--run', action='store_true', help='Run V2-H, outlook and (for 2026) forecast scoring')
    mode.add_argument('--publish', action='store_true', help='Publish V2-H and outlook layers from the latest run')
    parser.add_argument('--actual', type=Path, default=None,
                        help='Actual-API CSV for 2026 forecast scoring (default: data/observations/actual_api_2026.csv)')
    parser.add_argument('--out-root', type=Path, default=None,
                        help='Write all new outputs under this root directory instead of the repository root')
    parser.add_argument('--maps-root', type=Path, default=None,
                        help='Publish maps under this directory instead of maps/interactive (skips atlas build)')
    parser.add_argument('--states', nargs='+', choices=inputs.STATES, default=None,
                        help='Optional subset of states to check or run')
    args = parser.parse_args(argv)
    if args.check:
        report = inspect_year(args.year, actual_path=args.actual, states=args.states)
        print(format_check_table(report))
        return 0 if report['complete_count'] > 0 else 1
    if args.publish:
        return publish_year(args.year, maps_root=args.maps_root, out_root=args.out_root)
    cmd = [PYTHON_BIN, '-m', 'scripts.newyear', *(argv if argv is not None else sys.argv[1:])]
    return run_year(args.year, actual_path=args.actual, out_root=args.out_root, states=args.states, command=cmd)


if __name__ == '__main__':
    raise SystemExit(main())
