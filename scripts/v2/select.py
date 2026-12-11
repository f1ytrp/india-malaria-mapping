"""V2 development selection (method file 9.1): V1 against V2-H on Madhya Pradesh and Jharkhand 2022-2023.

V2-S is left out under drop rule 1 (DECISIONS.md, 23 November 2026). This script reads only the
development outcomes of Madhya Pradesh and Jharkhand for 2022 and 2023. It keeps, uses and prints no
Maharashtra, Karnataka or Kerala outcome.
The outcome loader (called once per state) parses the whole 2022-2024 observation file into memory, which also
holds 2024 rows of other states. Each call drops every row outside its state and these two years; nothing else
is kept, used or printed.

  /usr/bin/python -m scripts.v2.select --out runs/v2-selection-<stamp>
"""
import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

import numpy as np

from scripts.pilot import core
from scripts.v2 import inputs

ROOT = inputs.ROOT
sys.path.insert(0, str(ROOT / 'scripts' / 'pilot'))
sys.path.insert(0, str(ROOT / 'scripts' / 'observations'))
import jharkhand as jh  # noqa: E402
import evaluate  # noqa: E402

YEARS = (2022, 2023)
ORDER = ('V1', 'V2-H')          # fixed tie order of method file 9.1
MARGIN = 0.05
COVERAGE = 0.90
V1_RUNS = {'Jharkhand': ROOT / 'runs/Jharkhand-malaria-pilot-20261114T190523456091Z',
           'MadhyaPradesh': ROOT / 'runs/MadhyaPradesh-malaria-pilot-20261115T095405089855Z'}
V2H_RUNS = ROOT / 'runs/v2h-2026-11-29'      # built with rule N1 (DECISIONS.md, 26 November 2026)
EXPOSURE = ("The 2024 and 2025 case values of Maharashtra, Karnataka, Odisha, Chhattisgarh, Kerala, Gujarat, "
            "Mizoram and Tripura were opened in the predictor hold-out run of 25 Nov 2026 (run_record.json). "
            "The performance of last year's rate as a forecast in those states is known. V2 candidates and "
            "settings were chosen on Madhya Pradesh and Jharkhand 2022-2023 only and are not changed after "
            "this point.")
ALL_STATES = ('MadhyaPradesh', 'Jharkhand', 'Maharashtra', 'Karnataka', 'Kerala', 'Odisha', 'Chhattisgarh')


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 22), b''):
            digest.update(block)
    return digest.hexdigest()


def v2h_path(state, year):
    return V2H_RUNS / f'{state}-{year}' / 'v2h.tif'


DEV_FILES = ('docs/methods/malaria_method_v2.md', 'scripts/v2/select.py', 'scripts/v2/habitat.py',
             'scripts/v2/streams.py', 'scripts/v2/inputs.py', 'scripts/pilot/evaluate.py',
             'data/observations/crosswalk/crosswalk.csv', 'data/observations/malaria_ncvbdc_2022_2024.csv',
             'maps/interactive/jharkhand-malaria-observations.geojson',
             'maps/interactive/madhya-pradesh-malaria-observations.geojson')


def expected_files():
    """Every path a complete freeze record must list. The verifier compares the record with this set.
    It does not need the export files on disk: the named files are listed from their pattern."""
    v1_scores = [str((V1_RUNS[state] / 'scores' / f'{state}_pilot_old_{year}.tif').relative_to(ROOT))
                 for state in V1_RUNS for year in YEARS]
    return set(DEV_FILES) | set(freeze_inputs(strict=False)) | set(v1_scores) | {'district_values.csv (this folder)'}


def freeze_inputs(strict=True):
    """Every file the later hold-out evaluation depends on (method file 9.2). Hashing reads file bytes; nothing is parsed.
    The four monthly files and the land file of each state are listed by name. With strict=True (writing a record)
    a missing named file raises, and the other export tiles on disk (hydro, soil, extra) are listed too. With
    strict=False (the verifier) only the named files are required, so a stray local tile cannot fail a check."""
    # DECISIONS.md and FILE_MOVES.csv are living files and are not hashed: a later entry would break the guard.
    paths = ['docs/planning/V2_PREFREEZE_DECISIONS.md', 'scripts/v2/reference.py', 'scripts/v2/publish_v2h.py', 'scripts/v2/publish_reference.py',
             'data/observations/malaria_ncvbdc_2025.csv', 'data/observations/crosswalk/population_check.csv',
             str(inputs.BOUNDARY.relative_to(ROOT))]
    modelled = ('madhya-pradesh', 'jharkhand', 'maharashtra', 'karnataka', 'kerala', 'odisha', 'chhattisgarh')
    paths += [f'maps/interactive/{name}-malaria-observations.geojson' for name in modelled]
    paths += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'maps/interactive/malaria-v1-reference').glob('*.tif'))
    for state in ALL_STATES:
        folder = f'exports/gee-exports/{state}'
        named = [f'{folder}/{state}_v2_monthly_{year}.tif' for year in range(2022, 2026)] + [f'{folder}/{state}_v2_land.tif']
        if strict and not all((ROOT / name).is_file() for name in named):
            raise FileNotFoundError(f'{state}: V2 input files missing; the freeze record would be incomplete')
        found = sorted(str(p.relative_to(ROOT)) for p in (ROOT / folder).glob(f'{state}_v2_*.tif')) if strict else []
        paths += sorted(set(named) | set(found))
        for year in range(2022, 2026):
            run = V2H_RUNS / f'{state}-{year}'
            paths += [str(run.relative_to(ROOT) / name) for name in ('v2h.tif', 'climate_filled_mask.tif', 'checks.json')]
    return paths


def read_band(path, grid):
    ds = core.open_raster(path)
    if not grid.same_as(ds):
        raise ValueError(f'{path}: grid differs from the V2-H grid')
    return core.to_float(ds.GetRasterBand(1).ReadAsArray(), ds.GetRasterBand(1))


def district_values(state, year, files):
    """Area-weighted district means of V1 and V2-H on the common mask (method file section 6)."""
    v2h_file = v2h_path(state, year)
    v1_file = V1_RUNS[state] / 'scores' / f'{state}_pilot_old_{year}.tif'
    ds = core.open_raster(v2h_file)
    grid = core.Grid(ds)
    v2h = core.to_float(ds.GetRasterBand(1).ReadAsArray(), ds.GetRasterBand(1))
    if ds.GetRasterBand(1).GetDescription() != 'combined':
        raise ValueError(f'{v2h_file}: band 1 is not the combined V2-H score')
    v1 = read_band(v1_file, grid)
    files.update({str(v2h_file.relative_to(ROOT)): sha256(v2h_file), str(v1_file.relative_to(ROOT)): sha256(v1_file)})
    name, _, count = inputs.STATES[state]
    zone, names = core.zones(grid, inputs.BOUNDARY, 'objectid', 'distname', f"statename = '{name}'")
    if len(names) != count:
        raise ValueError(f'{state}: expected {count} districts')
    latitude = grid.gt[3] + (np.arange(grid.height) + 0.5) * grid.gt[5]
    weights = np.broadcast_to(np.cos(np.deg2rad(latitude))[:, None], zone.shape)
    common = (zone > 0) & np.isfinite(v1) & np.isfinite(v2h)
    rows = []
    for objectid in sorted(names):
        inside = zone == objectid
        valid = inside & common
        coverage = float(weights[valid].sum() / weights[inside].sum())
        row = {'state': state, 'year': year, 'objectid': objectid, 'district': names[objectid],
               'cells_inside': int(inside.sum()), 'common_cells': int(valid.sum()), 'area_coverage': coverage,
               'below_90_percent': coverage < COVERAGE}
        for key, layer in (('V1', v1), ('V2-H', v2h)):
            row[key] = float(np.average(layer[valid], weights=weights[valid])) if valid.any() else None
        rows.append(row)
    return rows, names


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New directory for the selection record')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    files, table, rho = {}, [], {c: {} for c in ORDER}
    for state in ('Jharkhand', 'MadhyaPradesh'):          # jh.use switches once, away from Jharkhand
        jh.use_run(V1_RUNS[state])
        outcomes = evaluate.load_outcomes(YEARS, V1_RUNS[state])
        for year in YEARS:
            rows, names = district_values(state, year, files)
            api = {objectid: record['api'] for objectid, record in outcomes[year].items()}
            for row in rows:
                row['indigenous_api'] = api[row['objectid']]
            table += rows
            kept = {r['objectid'] for r in rows if not r['below_90_percent']}
            for candidate in ORDER:
                score = {r['objectid']: r[candidate] for r in rows if r['objectid'] in kept}
                result = evaluate.correlation(score, {k: v for k, v in api.items() if k in kept}, names)
                result['below_90_percent'] = [r['district'] for r in rows if r['below_90_percent']]
                rho[candidate][f'{state} {year}'] = result
    means = {c: float(np.mean([r['rho'] for r in rho[c].values()])) for c in ORDER}
    best = max(means.values())
    selected = next(c for c in ORDER if means[c] >= best - MARGIN)
    for path in DEV_FILES:
        files[path] = sha256(ROOT / path)
    with (out / 'district_values.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    for path in freeze_inputs():
        files[path] = sha256(ROOT / path)
    files['district_values.csv (this folder)'] = sha256(out / 'district_values.csv')
    record = {
        'written_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'statement': 'Development selection of method file 9.1. Only Madhya Pradesh and Jharkhand 2022-2023 '
                     'outcomes were used. The loader parses whole tables but keeps only these state-years; '
                     'no Maharashtra, Karnataka or Kerala outcome was used or printed.',
        'candidates': list(ORDER),
        'dropped': {'V2-S': 'drop rule 1 (method file 5.3): soil codes without a Table 5 rank cover 44.407% of '
                            'Kerala (more than 10%). User decision, 23 November 2026.'},
        'rule': 'Highest mean Spearman rho of the area-weighted district mean (common mask) with indigenous API '
                'over the four state-years; within 0.05 of the best, the first in the order V1, V2-H wins. '
                'Districts with less than 90% of their area in the common mask are left out.',
        'rho': rho, 'mean_rho': means, 'selected': selected,
        'climate_fill_rule': 'N1 (DECISIONS.md, 26 November 2026): nearest valid cell inside the same state, '
                             'cap 20 cells, tie to the smaller row then column. Mask layer climate_filled_mask.tif '
                             'in each V2-H run folder. Madhya Pradesh and Jharkhand have no missing cell inside the '
                             'state, so N1 does not change their scores.',
        'exposure_statement': EXPOSURE,
        'prior_exposure': 'A broad status search printed case-summary rows from STATE_COVERAGE.csv before the '
                          'freeze (HANDOFF.md, 22 November 2026). The predictor hold-out run of 25 November 2026 '
                          'opened the 2024 and 2025 values of eight states (see exposure_statement). No clean '
                          'hold-out state remains. The V2 hold-out result is a test fixed before the V2 run, '
                          'with this exposure disclosed, not a blind test.',
        'sha256': files,
    }
    (out / 'selection.json').write_text(json.dumps(record, indent=2, allow_nan=False) + '\n')
    for candidate in ORDER:
        print(candidate, {k: round(v['rho'], 3) for k, v in rho[candidate].items()}, 'mean', round(means[candidate], 3))
    print('selected', selected, '|', out / 'selection.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
