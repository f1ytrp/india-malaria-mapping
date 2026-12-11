"""Suitability outlook for the next year, from the V2-H scores of 2022-2025 (climate only, no case data).

This is NOT a weather forecast. The climate of the next year is not known, so the expected suitability of a
cell is its mean V2-H score over the years on disk (the climatology of 2022-2025). The same layer holds for
2026 and for any later year until another year of climate is added. A second layer gives the spread of the
yearly scores, so a reader can see how far one year can differ from the mean.

Method (chosen before the backtest numbers were seen; there is no dated record of that):
1. Expected score of a cell = mean of the yearly combined scores (band 1 of v2h.tif); a cell that is not valid in
   every year is left empty. Spread = standard deviation of the yearly scores (population form, 4 values).
2. District expected score = mean of the yearly area-weighted district means in districts.csv (the same values the
   V2 freeze used). District spread = lowest and highest yearly mean. A district below 90% valid area in any
   year is flagged.
3. Backtest (no case data): predict the scores of year Y (2023, 2024, 2025) from the years before Y with two
   predictors, last year (Y-1) and the mean of the earlier years. Report, per state and for the mean over
   states: Spearman rho and mean absolute error of the score, for the cells and for the districts.
   The expected layer uses the mean of all four years. The backtest can only test a mean of the earlier years (three
   years for target 2025), not the four-year mean, and it does not select the choice. A district below 90% valid area
   in any year up to Y is left out of the district test of year Y.

  python3 -m scripts.v2.outlook --help
  python3 -m scripts.v2.outlook --dry-run
  python3 -m scripts.v2.outlook --out-dir data/suitability_outlook
"""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from osgeo import gdal
from scipy import stats

from scripts.v2 import select

gdal.UseExceptions()

ROOT = select.ROOT
STATES = select.ALL_STATES
YEARS = (2022, 2023, 2024, 2025)
TARGETS = (2023, 2024, 2025)
NODATA = -9999.0
DEFAULT_OUT = ROOT / 'data/suitability_outlook'
NOTE = ('Expected suitability = mean V2-H score of 2022-2025 (climatology). Not a weather forecast and not a '
        'forecast of cases. Climate of the next year is not used.')


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 22), b''):
            digest.update(block)
    return digest.hexdigest()


def make_run_dir(default_dir=select.V2H_RUNS, year_dirs=None):
    overrides = {int(year): Path(folder) for year, folder in (year_dirs or {}).items()}
    return lambda state, year: overrides.get(year, default_dir) / f'{state}-{year}'


def run_dir(state, year):
    return select.V2H_RUNS / f'{state}-{year}'


def outlook_note(years):
    years = tuple(years)
    if years == YEARS:
        return NOTE
    return (f'Expected suitability = mean V2-H score of {years[0]}-{years[-1]} '
            f'(climatology; mean of all {len(years)} years (DECISIONS.md, 11 December 2026)). '
            'Not a weather forecast and not a forecast of cases. Climate of the next year is not used.')


def read_score(state, year, run_dir=run_dir):
    """Band 1 (combined) of a V2-H run as float64 with NaN for no data; plus the grid description."""
    ds = gdal.Open(str(run_dir(state, year) / 'v2h.tif'))
    band = ds.GetRasterBand(1)
    if band.GetDescription() != 'combined':
        raise ValueError(f'{state} {year}: band 1 is not the combined score')
    values = band.ReadAsArray().astype('float64')
    nodata = band.GetNoDataValue()
    if nodata is not None:
        values[values == nodata] = np.nan
    values[~np.isfinite(values)] = np.nan
    grid = (ds.RasterXSize, ds.RasterYSize, ds.GetGeoTransform(), ds.GetProjection())
    return values, grid


def load_state(state, years=YEARS, run_dir=run_dir):
    scores, grid = {}, None
    for year in years:
        values, this = read_score(state, year, run_dir)
        if grid is None:
            grid = this
        elif this != grid:
            raise ValueError(f'{state} {year}: grid differs from {years[0]}')
        scores[year] = values
    return scores, grid


def climatology(arrays):
    """Mean and standard deviation over years; a cell must be valid in every year."""
    stack = np.stack(arrays)
    full = np.isfinite(stack).all(axis=0)
    mean = np.where(full, stack.mean(axis=0), np.nan)
    spread = np.where(full, stack.std(axis=0), np.nan)
    return mean, spread, int(np.isfinite(stack).any(axis=0).sum() - full.sum())


def spearman(a, b):
    both = np.isfinite(a) & np.isfinite(b)
    if both.sum() < 3:
        return float('nan')
    return float(stats.spearmanr(a[both], b[both])[0])


def mae(a, b):
    both = np.isfinite(a) & np.isfinite(b)
    return float(np.abs(a[both] - b[both]).mean()) if both.any() else float('nan')


def predictors(by_year, target):
    """Predictions of the target year that use only earlier years."""
    earlier = [by_year[y] for y in sorted(by_year) if y < target]
    if not earlier:
        raise ValueError('no earlier year')
    last = by_year[target - 1]
    mean, _, _ = climatology(earlier)
    return {'last_year': last, 'mean_of_earlier_years': mean}


def read_districts(state, years=YEARS, run_dir=run_dir):
    table = {}
    for year in years:
        with open(run_dir(state, year) / 'districts.csv', newline='') as handle:
            for row in csv.DictReader(handle):
                table.setdefault(row['objectid'], {'district': row['district'], 'years': {}})
                table[row['objectid']]['years'][year] = (float(row['combined_area_mean']) if row['combined_area_mean'] not in ('', 'nan') else float('nan'),
                                                          row['below_90_percent'] == 'True')
    return table


def district_arrays(table, years, flag_years=YEARS):
    ids = sorted(table, key=int)
    values = {y: np.array([table[i]['years'][y][0] for i in ids]) for y in years}
    flagged = np.array([any(table[i]['years'][y][1] for y in flag_years) for i in ids])
    return ids, values, flagged


def district_outlook(state, table, years=YEARS, note=None):
    years = tuple(years)
    note = outlook_note(years) if note is None else note
    ids, values, flagged = district_arrays(table, years, flag_years=years)
    stack = np.stack([values[y] for y in years])
    mean, low, high = stack.mean(axis=0), stack.min(axis=0), stack.max(axis=0)
    usable = np.isfinite(mean) & ~flagged
    order = (-mean).argsort()
    rank = {}
    position = 0
    for k in order:
        if usable[k]:
            position += 1
            rank[k] = position
    rows = []
    for k, objectid in enumerate(ids):
        rows.append({'state': state, 'boundary_objectid': objectid, 'district': table[objectid]['district'],
                     'expected_score': round(float(mean[k]), 6), 'lowest_year': round(float(low[k]), 6),
                     'highest_year': round(float(high[k]), 6), 'rank_in_state': rank.get(k, ''),
                     'below_90_percent_any_year': bool(flagged[k]),
                     'method': f'mean of {years[0]}-{years[-1]} V2-H district means', 'note': note})
    return rows


def backtest_state(state, scores, table, years=YEARS, targets=None):
    years = tuple(years)
    targets = years[1:] if targets is None else tuple(targets)
    rows = []
    for target in targets:
        ids, dvalues, flagged = district_arrays(table, years, flag_years=[y for y in years if y <= target])
        keep = ~flagged
        cell_pred = predictors(scores, target)
        dist_pred = predictors(dvalues, target)
        for name in ('last_year', 'mean_of_earlier_years'):
            rows.append({'state': state, 'target_year': target, 'predictor': name,
                         'years_used': target - years[0] if name == 'mean_of_earlier_years' else 1,
                         'cell_rho': spearman(cell_pred[name], scores[target]),
                         'cell_mae': mae(cell_pred[name], scores[target]),
                         'district_rho': spearman(dist_pred[name][keep], dvalues[target][keep]),
                         'district_mae': mae(dist_pred[name][keep], dvalues[target][keep]),
                         'districts_used': int((keep & np.isfinite(dvalues[target])).sum()),
                         'sd_of_actual_districts': float(np.nanstd(dvalues[target][keep]))})
    return rows


def summary_text(back_rows, notes, years=YEARS, targets=None, note=None):
    years = tuple(years)
    targets = years[1:] if targets is None else tuple(targets)
    note = outlook_note(years) if note is None else note
    lines = ['Suitability outlook backtest (V2-H scores only, no case data)', note, '',
             'Predict the score of year Y from the years before Y. rho = Spearman rank correlation with the actual score; '
             'MAE = mean absolute error of the score (the score runs from 0 to about 0.75).', '']
    lines.append('Mean over the 7 states')
    lines.append('target  predictor               years  cell_rho  cell_MAE  district_rho  district_MAE  SD of districts')
    for target in targets:
        for name in ('last_year', 'mean_of_earlier_years'):
            sel = [r for r in back_rows if r['target_year'] == target and r['predictor'] == name]
            lines.append(f"{target}    {name:22s}  {sel[0]['years_used']:>5d}  "
                         f"{np.nanmean([r['cell_rho'] for r in sel]):8.4f}  {np.nanmean([r['cell_mae'] for r in sel]):8.4f}  "
                         f"{np.nanmean([r['district_rho'] for r in sel]):12.4f}  {np.nanmean([r['district_mae'] for r in sel]):12.4f}  "
                         f"{np.nanmean([r['sd_of_actual_districts'] for r in sel]):15.4f}")
    last_target = targets[-1]
    lines += ['', f'Per state, target {last_target} (the longest history), predictor mean of {years[0]}-{last_target - 1}',
              'state            cell_rho  cell_MAE  district_rho  district_MAE  districts']
    for r in back_rows:
        if r['target_year'] == last_target and r['predictor'] == 'mean_of_earlier_years':
            lines.append(f"{r['state']:16s} {r['cell_rho']:8.4f}  {r['cell_mae']:8.4f}  {r['district_rho']:12.4f}  "
                         f"{r['district_mae']:12.4f}  {r['districts_used']:>9d}")
    lines += ['', 'Checks'] + notes
    return '\n'.join(lines) + '\n'


def write_raster(path, values, grid):
    width, height, transform, projection = grid
    out = gdal.GetDriverByName('GTiff').Create(str(path), width, height, 1, gdal.GDT_Float32,
                                               options=['COMPRESS=LZW', 'TILED=YES'])
    out.SetGeoTransform(transform)
    out.SetProjection(projection)
    band = out.GetRasterBand(1)
    band.SetNoDataValue(NODATA)
    band.WriteArray(np.where(np.isfinite(values), values, NODATA).astype('float32'))
    out.FlushCache()
    out = None


def write_csv(path, rows):
    with open(path, 'w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def _rel_or_str(path):
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def build(out_dir, years=YEARS, run_dir=run_dir, targets=None):
    years = tuple(years)
    targets = years[1:] if targets is None else tuple(targets)
    note = outlook_note(years)
    out_dir.mkdir(parents=True, exist_ok=True)
    district_rows, back_rows, notes, inputs = [], [], [], []
    for state in STATES:
        scores, grid = load_state(state, years=years, run_dir=run_dir)
        mean, spread, partial = climatology([scores[y] for y in years])
        write_raster(out_dir / f'{state}-expected-score.tif', mean, grid)
        write_raster(out_dir / f'{state}-score-spread.tif', spread, grid)
        table = read_districts(state, years=years, run_dir=run_dir)
        district_rows += district_outlook(state, table, years=years, note=note)
        back_rows += backtest_state(state, scores, table, years=years, targets=targets)
        notes.append(f'{state}: {int(np.isfinite(mean).sum())} cells with an expected score; {partial} cells valid in some '
                     f'years but not all (left empty); score range {np.nanmin(mean):.4f} to {np.nanmax(mean):.4f}; '
                     f'largest spread {np.nanmax(spread):.4f}')
        for year in years:
            inputs += [run_dir(state, year) / 'v2h.tif', run_dir(state, year) / 'districts.csv']
    write_csv(out_dir / 'district_outlook.csv', district_rows)
    write_csv(out_dir / 'backtest_scores.csv', [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for r in back_rows])
    (out_dir / 'backtest_summary.txt').write_text(summary_text(back_rows, notes, years=years, targets=targets, note=note))
    outputs = sorted(p for p in out_dir.iterdir() if p.name != 'outlook_freeze.json')
    record = {'written_utc': subprocess.run(['date', '-u', '+%Y-%m-%dT%H:%M:%SZ'], capture_output=True, text=True).stdout.strip(),
              'statement': note, 'method_summary': __doc__.split('Method (chosen before the backtest numbers were seen; there is no dated record of that):')[1].split('  python3')[0].strip(),
              'script': {_rel_or_str(Path(__file__).resolve()): sha256(Path(__file__))},
              'inputs_sha256': {_rel_or_str(p): sha256(p) for p in inputs},
              'outputs_sha256': {p.name: sha256(p) for p in outputs}}
    (out_dir / 'outlook_freeze.json').write_text(json.dumps(record, indent=2) + '\n')
    return back_rows


def parse_years(values):
    years = tuple(values)
    if len(years) < 2 or years != tuple(sorted(set(years))) or any(b - a != 1 for a, b in zip(years, years[1:])):
        raise SystemExit(f'--years must be at least two consecutive ascending years, got {list(values)}')
    return years


def parse_year_runs(specs, years=None):
    year_dirs = {}
    for spec in specs:
        if '=' not in spec:
            raise SystemExit(f'--year-run must be YEAR=DIR, got {spec!r}')
        raw_year, raw_dir = spec.split('=', 1)
        try:
            year = int(raw_year)
        except ValueError as exc:
            raise SystemExit(f'--year-run year must be an integer, got {raw_year!r}') from exc
        if years is not None and year not in years:
            raise SystemExit(f'--year-run year {year} is not in --years {list(years)}')
        if year in year_dirs:
            raise SystemExit(f'duplicate --year-run for {year}')
        year_dirs[year] = Path(raw_dir)
    return year_dirs


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT)
    parser.add_argument('--years', nargs='+', type=int, default=list(YEARS),
                        help='Consecutive V2-H years to average (default: 2022 2023 2024 2025)')
    parser.add_argument('--run-dir', type=Path, default=select.V2H_RUNS,
                        help='Base V2-H runs directory (default: runs/v2h-2026-11-29)')
    parser.add_argument('--year-run', action='append', default=[], metavar='YEAR=DIR',
                        help='Override V2-H runs directory for one year (repeatable)')
    parser.add_argument('--dry-run', action='store_true', help='Check the inputs and print what would be written')
    parser.add_argument('--force', action='store_true', help='Replace an existing outlook_freeze.json')
    args = parser.parse_args()
    years = parse_years(args.years)
    year_dirs = parse_year_runs(args.year_run, years=years)
    resolve_run = make_run_dir(args.run_dir, year_dirs)
    missing = [str(resolve_run(s, y) / n) for s in STATES for y in years for n in ('v2h.tif', 'districts.csv')
               if not (resolve_run(s, y) / n).is_file()]
    if missing:
        raise SystemExit(f'inputs missing: {missing[:3]} ... ({len(missing)} files)')
    if args.dry_run:
        source = _rel_or_str(args.run_dir)
        if year_dirs:
            overrides = ', '.join(f'{y}:{_rel_or_str(d)}' for y, d in sorted(year_dirs.items()))
            source = f'{source} ({overrides})'
        print(f'{len(STATES)} states x {len(years)} years found in {source}')
        print(f'would write {2 * len(STATES)} rasters, district_outlook.csv, backtest_scores.csv, backtest_summary.txt, '
              f'outlook_freeze.json to {args.out_dir}')
        return 0
    if (args.out_dir / 'outlook_freeze.json').exists() and not args.force:
        raise SystemExit(f'{args.out_dir}/outlook_freeze.json already exists. It is a frozen record; nothing was written. '
                         'Use --out-dir for a check, or --force to replace it.')
    build(args.out_dir, years=years, run_dir=resolve_run, targets=years[1:])
    print((args.out_dir / 'backtest_summary.txt').read_text())
    return 0


if __name__ == '__main__':
    sys.exit(main())
