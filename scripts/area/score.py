"""Score one area: V2-H per year (scripts/v2/habitat.py), the outlook over the years, and the district crop."""
import csv
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from osgeo import gdal

from scripts.pilot import core
from scripts.v2 import habitat, inputs, outlook

gdal.UseExceptions()


class BuildFailed(RuntimeError):
    """One yearly build stopped. Its checks.json stays in the output folder."""


@contextmanager
def registered(key, statename, box, count):
    """Put (statename, box, count) in inputs.STATES for the call, then restore the dictionary."""
    had, old = key in inputs.STATES, inputs.STATES.get(key)
    inputs.STATES[key] = (statename, tuple(box), count)
    try:
        yield
    finally:
        if had:
            inputs.STATES[key] = old
        else:
            del inputs.STATES[key]


def score_year(key, year, scores_dir):
    """habitat.build into a staging folder, then rename to scores/<year> on a pass (the pattern of habitat.main)."""
    scores_dir.mkdir(parents=True, exist_ok=True)
    target = scores_dir / str(year)
    now = datetime.now(timezone.utc)
    report = {'started_utc': now.isoformat()}
    with TemporaryDirectory(prefix=f'.{year}-', dir=scores_dir) as temp:
        stage = Path(temp)
        try:
            habitat.build(key, year, stage, report)
            report['status'] = 'pass'
            habitat.save_report(stage, report)
            stage.rename(target)
        except Exception as exc:            # any failure: keep a checks.json that says what stopped the build
            report.update(status='fail', failure=f'{type(exc).__name__}: {exc}')
            target.mkdir(exist_ok=True)
            habitat.save_report(target, report)
            raise BuildFailed(f'V2-H {key} {year} stopped. {exc}\n{target / "checks.json"}') from exc
    return target


def read_year_rows(scores_dir, years):
    """{year: {objectid: row of scores/<year>/districts.csv}}."""
    rows = {}
    for year in years:
        with open(scores_dir / str(year) / 'districts.csv', newline='') as handle:
            rows[year] = {row['objectid']: row for row in csv.DictReader(handle)}
    return rows


def outlook_table(year_rows):
    """{objectid: {'district', 'years': {year: (combined mean, below 90% flag)}}}, the shape of outlook.read_districts."""
    table = {}
    for year, rows in year_rows.items():
        for objectid, row in rows.items():
            entry = table.setdefault(objectid, {'district': row['district'], 'years': {}})
            mean = row['combined_area_mean']
            entry['years'][year] = (float(mean) if mean not in ('', 'nan') else float('nan'),
                                    row['below_90_percent'] == 'True')
    return table


def district_outlook_rows(state, table, years):
    """The rows of outlook.district_outlook for the chosen years (the same formula; that function fixes 4 years)."""
    ids, values, flagged = outlook.district_arrays(table, years, flag_years=years)
    stack = np.stack([values[y] for y in years])
    mean, low, high = stack.mean(axis=0), stack.min(axis=0), stack.max(axis=0)
    usable = np.isfinite(mean) & ~flagged
    rank, position = {}, 0
    for k in (-mean).argsort():
        if usable[k]:
            position += 1
            rank[k] = position
    return [{'state': state, 'boundary_objectid': objectid, 'district': table[objectid]['district'],
             'expected_score': round(float(mean[k]), 6), 'lowest_year': round(float(low[k]), 6),
             'highest_year': round(float(high[k]), 6), 'rank_in_state': rank.get(k, ''),
             'below_90_percent_any_year': bool(flagged[k])} for k, objectid in enumerate(ids)]


def outlook_rasters(scores_dir, years, out_dir):
    """Write expected-score.tif and score-spread.tif with the functions of scripts/v2/outlook.py."""
    out_dir.mkdir(parents=True, exist_ok=True)
    scores, grid = outlook.load_state('area', years, lambda state, year: scores_dir / str(year))  # band 1; grids must agree
    mean, spread, partial = outlook.climatology([scores[y] for y in years])
    outlook.write_raster(out_dir / 'expected-score.tif', mean, grid)
    outlook.write_raster(out_dir / 'score-spread.tif', spread, grid)
    return {'cells_with_expected_score': int(np.isfinite(mean).sum()), 'cells_valid_in_some_years_only': partial}


def district_cells(raster, statename, objectid):
    """Boolean grid of the cells whose centre is inside the district (the zone rule of habitat.build)."""
    ds = gdal.Open(str(raster))
    zone, _ = core.zones(core.Grid(ds), inputs.BOUNDARY, 'objectid', 'distname',
                         "statename = '{}'".format(statename.replace("'", "''")))
    return zone == objectid


def crop_raster(path, keep):
    """Cut a raster in place to the bounding box of keep. Cells outside keep take the NoData value."""
    rows, cols = np.nonzero(keep)
    r0, r1, c0, c1 = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
    src = gdal.Open(str(path))
    nodata = [src.GetRasterBand(i).GetNoDataValue() for i in range(1, src.RasterCount + 1)]
    if None in nodata:
        raise ValueError(f'{path.name}: a band has no NoData value to fill outside the district')
    gt = src.GetGeoTransform()
    part = keep[r0:r1, c0:c1]
    temp = Path(f'{path}.crop')
    try:
        out = gdal.GetDriverByName('GTiff').Create(str(temp), int(c1 - c0), int(r1 - r0), src.RasterCount,
                                                   src.GetRasterBand(1).DataType, options=['COMPRESS=LZW', 'TILED=YES'])
        out.SetGeoTransform((gt[0] + c0 * gt[1], gt[1], 0, gt[3] + r0 * gt[5], 0, gt[5]))
        out.SetProjection(src.GetProjection())
        out.SetMetadata(src.GetMetadata())
        for i, value in enumerate(nodata, 1):
            band, target = src.GetRasterBand(i), out.GetRasterBand(i)
            data = band.ReadAsArray()[r0:r1, c0:c1]
            target.WriteArray(np.where(part, data, value).astype(data.dtype))
            target.SetNoDataValue(value)
            target.SetDescription(band.GetDescription())
        out.Close()
        out = None
        src = None                              # close the source before it is replaced
        os.replace(temp, path)
    finally:
        out = src = None
        if temp.exists():
            temp.unlink()


def crop_to_district(rasters, keep):
    for path in rasters:
        crop_raster(path, keep)


def keep_district_rows(path, objectid):
    """Rewrite districts.csv with only the row of one district."""
    with path.open(newline='') as handle:
        reader = csv.DictReader(handle)
        rows = [row for row in reader if int(row['objectid']) == objectid]
        names = reader.fieldnames
    with path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)


def mark_scope(scores_dir, years, text):
    """Add a "scope" entry to scores/<year>/checks.json (a district pack uses whole-state scores)."""
    for year in years:
        path = scores_dir / str(year) / 'checks.json'
        report = json.loads(path.read_text())
        report['scope'] = text
        habitat.save_report(path.parent, report)
