"""Pilot calculation checks (method file, section 5.5, and extra checks). Inputs and scores only.
The state comes from the manifest of the run.

  /usr/bin/python scripts/pilot/qa.py --run runs/<State>-malaria-pilot-<stamp>

The cell spot-check does not use the model code. It reads the raw input cells
again, applies its own scalar formulas and its own copy of the weights, and
compares the result with the written raster.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np
from osgeo import gdal, ogr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import core               # noqa: E402
import jharkhand as jh    # noqa: E402
import stats              # noqa: E402

SAMPLES = 25
EARTH_RADIUS_KM = 6371.0088


# ---- independent scalar formulas (not shared with the model code) ----
def s_linear(x, low, high):
    return min(1.0, max(0.0, (x - low) / (high - low)))


def s_trapezoid(x, a, b, c, d):
    if x < a or x > d:
        return 0.0
    if x < b:
        return (x - a) / (b - a)
    if x <= c:
        return 1.0
    return (d - x) / (d - c)


S_OLD = [   # criterion, file kind, band, scalar formula, weight (4 decimals, method file section 4)
    ('Rain', 'yearly', 'rain_jjas_mm', lambda v: s_linear(v, 0, 1500), 0.1032),
    ('WaterDist', 'static', 'dist_occ50_m', lambda v: min(1.0, max(0.0, 1 - v / 4903)), 0.0865),
    ('Temperature', 'yearly', 'lstday_cal_C', lambda v: s_trapezoid(v, 18, 22, 30, 35), 0.1509),
    ('NDVI', 'yearly', 'ndvi_modis_cal', lambda v: s_linear(v, 0.1, 0.7), 0.1620),
    ('NDMI', 'yearly', 'ndmi_modis_cal', lambda v: s_linear(v, -1, 1), 0.1620),
    ('PopDensity', 'population', 'pop2020_gp', lambda v: min(1.0, max(0.0, v / 2000)), 0.0490),
    ('WaterProx_JRC', 'static', 'dist_occ50_m', lambda v: min(1.0, max(0.0, 1 - v / 5000)), 0.0865),
    ('Elevation', 'elevation', 'elevation', lambda v: min(1.0, max(0.0, 1 - (v - 100) / 700)), 0.1509),
    ('SeasonalWater', 'static', 'frac_seas1to6', lambda v: v, 0.0490),
]


def scalar_spec(candidate):
    spec = list(S_OLD)
    if candidate != 'OLD':
        spec[2] = ('Temperature', 'yearly', 't2m_jjas_C', lambda v: s_trapezoid(v, 18, 24, 28, 32), 0.1509)
        if candidate == 'C+':
            spec[5] = ('PopDensity', 'population', 'pop_r2025a_{year}', lambda v: min(1.0, max(0.0, v / 2000)), 0.0490)
        else:
            spec[5] = ('PopDensity', 'population', 'pop_r2025a_{year}', lambda v: 1 - min(1.0, max(0.0, v / 2000)), 0.0490)
    return spec


def open_band(kind, band, year):
    ds = core.open_raster(jh.source(kind, year))
    return ds, ds.GetRasterBand(core.band_index(ds, band.format(year=year)))


def fine_window(ds, grid, row, col):
    """Fine cells whose centre lies in the 1 km cell (row, col): (x offset, y offset, x size, y size)."""
    gt = ds.GetGeoTransform()
    left, top = grid.gt[0] + col * grid.gt[1], grid.gt[3] + row * grid.gt[5]
    right, bottom = left + grid.gt[1], top + grid.gt[5]
    j0 = math.ceil((left - gt[0]) / gt[1] - 0.5)
    j1 = math.ceil((right - gt[0]) / gt[1] - 0.5) - 1
    i0 = math.ceil((gt[3] - top) / -gt[5] - 0.5)
    i1 = math.ceil((gt[3] - bottom) / -gt[5] - 0.5) - 1
    return j0, i0, j1 - j0 + 1, i1 - i0 + 1


def cell_value(kind, band, formula, year, grid, row, col):
    """Independent 1 km value of one criterion in one cell (None if no valid input)."""
    ds, raster = open_band(kind, band, year)
    if kind not in jh.FINE:
        value = float(raster.ReadAsArray(col, row, 1, 1)[0, 0])
        return formula(value) if math.isfinite(value) else None
    window = raster.ReadAsArray(*fine_window(ds, grid, row, col)).astype('float64').ravel()
    scores = [formula(v) for v in window.tolist() if math.isfinite(v)]
    return sum(scores) / len(scores) if scores else None


def spot_check(run, grid):
    """At least 25 cells per raster: written value against the independent calculation."""
    report, worst = {}, 0.0
    for candidate in jh.CANDIDATES:
        for year in jh.YEARS:
            score, score_grid = core.read_tif(run / 'scores' / jh.raster_name(candidate, year))
            assert score_grid.same_as(core.open_raster(jh.source('static')))
            cells = np.argwhere(np.isfinite(score))
            cells = cells[np.linspace(0, len(cells) - 1, SAMPLES, dtype=int)]
            largest = 0.0
            for row, col in cells:
                expected = 0.0
                for _, kind, band, formula, weight in scalar_spec(candidate):
                    value = cell_value(kind, band, formula, year, grid, int(row), int(col))
                    assert value is not None, (candidate, year, row, col, band)
                    expected += weight * value
                largest = max(largest, abs(expected - float(score[row, col])))
            assert largest < 1e-6, (candidate, year, largest)
            report[f'{candidate} {year}'] = {'cells': int(len(cells)), 'largest_difference': largest}
            worst = max(worst, largest)
    return {'rasters': len(report), 'cells_per_raster': SAMPLES, 'largest_difference': worst, 'detail': report}


def separate_district_masks(grid):
    """Each district rasterized alone (cell-centre rule): how many districts claim each cell."""
    boundary = jh.state_registry.get(jh.STATE).boundary
    source = ogr.Open(str(ROOT / boundary.path))
    layer = source.GetLayer()
    layer.SetAttributeFilter(f"{boundary.state_field} = '{boundary.state_value}'")
    claims = np.zeros((grid.height, grid.width), dtype='int64')
    for feature in layer:
        memory = ogr.GetDriverByName('MEM').CreateDataSource('')
        single = memory.CreateLayer('one', srs=layer.GetSpatialRef(), geom_type=ogr.wkbUnknown)
        item = ogr.Feature(single.GetLayerDefn())
        item.SetGeometry(feature.GetGeometryRef().Clone())
        single.CreateFeature(item)
        mask = gdal.GetDriverByName('MEM').Create('', grid.width, grid.height, 1, gdal.GDT_Byte)
        mask.SetGeoTransform(grid.gt)
        mask.SetProjection(grid.projection)
        gdal.RasterizeLayer(mask, [1], single, burn_values=[1])
        claims += mask.ReadAsArray()
    return claims


def mask_check(run, grid, zone):
    """Score NoData = outside the state, or a missing input. Recomputed without the model code."""
    inside = zone > 0
    report = {}
    elevation_file = core.open_raster(jh.source('elevation'))
    elevation = elevation_file.GetRasterBand(1)
    assert elevation.GetNoDataValue() is None and elevation.DataType == gdal.GDT_Int16   # every elevation cell has a value
    for candidate in jh.CANDIDATES:
        for year in jh.YEARS:
            expected = inside.copy()
            missing = {}
            for _, kind, band, _, _ in scalar_spec(candidate):
                if kind == 'elevation':
                    continue
                ds, raster = open_band(kind, band, year)
                raw = raster.ReadAsArray()
                if kind == 'population':
                    ok = np.isfinite(raw).reshape(grid.height, 10, grid.width, 10).any(axis=(1, 3))
                else:
                    ok = np.isfinite(raw)
                missing[band.format(year=year)] = int((inside & ~ok).sum())
                expected &= ok
            score, _ = core.read_tif(run / 'scores' / jh.raster_name(candidate, year))
            valid = np.isfinite(score)
            assert np.array_equal(valid, expected), (candidate, year, 'NoData mask differs from the input masks')
            assert not (valid & ~inside).any()
            assert score[valid].min() > 0 and score[valid].max() <= 1, (candidate, year)   # no score is exactly 0
            report[f'{candidate} {year}'] = {
                'valid_cells': int(valid.sum()), 'nodata_cells_inside_state': int((inside & ~valid).sum()),
                'cells_with_a_missing_input_inside_state': {k: v for k, v in missing.items() if v},
                'score_min': float(score[valid].min()), 'score_max': float(score[valid].max())}
    return report


def grid_check(grid):
    """Real data: the block mean keeps totals and does not shift values."""
    report = {}
    path = jh.source('population')
    ds = core.open_raster(path)
    for index in range(1, ds.RasterCount + 1):
        band = ds.GetRasterBand(index)
        name = band.GetDescription()
        mean, valid, cells = core.block_mean(path, name, grid, lambda v: v)
        raw = band.ReadAsArray().astype('float64')
        fine_sum, block_sum = float(np.nansum(raw)), float(np.nansum(mean * valid))
        assert abs(fine_sum - block_sum) <= 1e-9 * fine_sum, name
        assert int(cells.sum()) == raw.size and (cells == 100).all()
        report[name] = {'sum_of_100m_cells': fine_sum, 'sum_after_block_mean': block_sum,
                        'valid_100m_cells': int(valid.sum()), 'all_100m_cells': int(cells.sum())}
    path = jh.source('elevation')
    mean, valid, cells = core.block_mean(path, 'elevation', grid, lambda v: v)
    near = core.nearest(path, 'elevation', grid, lambda v: v)
    assert set(np.unique(cells).tolist()) <= {33 * 33, 33 * 34, 34 * 34} and (valid == cells).all()
    shifts = {}
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            a = mean[1:-1, 1:-1].ravel()
            b = near[1 + dy:near.shape[0] - 1 + dy, 1 + dx:near.shape[1] - 1 + dx].ravel()
            shifts[f'dx={dx},dy={dy}'] = float(np.corrcoef(a, b)[0, 1])
    best = max(shifts, key=shifts.get)
    assert best == 'dx=0,dy=0', shifts
    report['elevation'] = {
        'fine_cells_per_1km_cell': sorted(int(v) for v in np.unique(cells)),
        'mean_of_block_mean_minus_nearest_m': float((mean - near).mean()),
        'mean_absolute_difference_m': float(np.abs(mean - near).mean()),
        'correlation_block_mean_with_nearest_by_shift_in_cells': shifts,
        'highest_correlation_at': best}
    return report


def rule_effect(run):
    """Effect of the grid rule and of the population NoData rule on the district scores (no case data)."""
    primary = {(r['candidate'], r['year'], r['objectid']): r for r in jh.read_csv(run / 'district_scores.csv')}
    report = {}
    for variant in ('nearest', 'zero_fill'):
        other = {(r['candidate'], r['year'], r['objectid']): r
                 for r in jh.read_csv(run / 'sensitivity' / f'district_scores_{variant}.csv')}
        assert set(other) == set(primary)
        report[variant] = {}
        for candidate in jh.CANDIDATES:
            for year in jh.YEARS:
                keys = sorted(k for k in primary if k[0] == candidate and int(k[1]) == year)
                a = np.array([float(primary[k]['score_mean']) for k in keys])
                b = np.array([float(other[k]['score_mean']) for k in keys])
                coverage = np.array([float(other[k]['coverage']) for k in keys])
                report[variant][f'{candidate} {year}'] = {
                    'largest_difference_of_district_mean': float(np.abs(a - b).max()),
                    'mean_absolute_difference': float(np.abs(a - b).mean()),
                    'spearman_with_primary_district_scores': stats.spearman(a, b),
                    'lowest_district_coverage': float(coverage.min()),
                    'districts_under_90_percent': int((coverage < jh.COVERAGE_FLAG).sum())}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--run', type=Path, required=True)
    run = parser.parse_args().run.resolve()
    jh.use_run(run)
    grid = jh.reference_grid()
    zone, names = jh.district_zones(grid)
    claims = separate_district_masks(grid)
    assert np.array_equal(claims > 0, zone > 0) and claims.max() == 1, 'A cell belongs to no district or to two'
    latitude = np.radians(grid.gt[3] + (np.arange(grid.height) + 0.5) * grid.gt[5])
    cell_km2 = (math.radians(grid.gt[1]) * EARTH_RADIUS_KM) ** 2 * np.cos(latitude)
    area = float((cell_km2[:, None] * (zone > 0)).sum())
    assert abs(area / jh.AREA_KM2 - 1) < 0.02, area
    sizes = {names[z]: int((zone == z).sum()) for z in names}
    rows = jh.read_csv(run / 'district_scores.csv')
    assert len(rows) == jh.DISTRICTS * len(jh.CANDIDATES) * len(jh.YEARS) and len({(r['year'], r['candidate'], r['objectid']) for r in rows}) == len(rows)
    for row in rows:
        assert sizes[row['district']] == int(row['cells_inside']) and 0 < float(row['score_mean']) <= 1
    report = {
        'written_utc': jh.now(),
        'districts': {'count': len(names), 'cells_inside_state': int((zone > 0).sum()),
                      'cells_claimed_by_two_districts': int((claims > 1).sum()),
                      'area_km2_of_cells_inside': round(area, 1), 'official_area_km2': jh.AREA_KM2,
                      'smallest_district_cells': min(sizes.items(), key=lambda kv: kv[1]),
                      'largest_district_cells': max(sizes.items(), key=lambda kv: kv[1])},
        'grid': grid_check(grid),
        'nodata': mask_check(run, grid, zone),
        'spot_check': spot_check(run, grid),
        'rule_effect_on_district_scores': rule_effect(run),
    }
    (run / 'qa.json').write_text(json.dumps(report, indent=2) + '\n')
    d = report['districts']
    print(f'PASS district join: {d["count"]} districts; {d["cells_inside_state"]} cells; 0 cells in two districts; '
          f'area {d["area_km2_of_cells_inside"]} km2 (official {d["official_area_km2"]}); '
          f'smallest {d["smallest_district_cells"]}, largest {d["largest_district_cells"]}')
    for name, item in report['grid'].items():
        if name == 'elevation':
            print(f'PASS elevation block mean: {item["fine_cells_per_1km_cell"]} fine cells per 1 km cell; '
                  f'mean (block mean - nearest) {item["mean_of_block_mean_minus_nearest_m"]:+.3f} m; '
                  f'mean absolute difference {item["mean_absolute_difference_m"]:.2f} m; highest correlation at '
                  f'{item["highest_correlation_at"]} '
                  f'({item["correlation_block_mean_with_nearest_by_shift_in_cells"]["dx=0,dy=0"]:.4f}; '
                  f'best shifted {max(v for k, v in item["correlation_block_mean_with_nearest_by_shift_in_cells"].items() if k != "dx=0,dy=0"):.4f})')
        else:
            print(f'PASS population sum kept, {name}: {item["sum_of_100m_cells"]:.0f} persons before, '
                  f'{item["sum_after_block_mean"]:.0f} after; valid 100 m cells {item["valid_100m_cells"]} of {item["all_100m_cells"]}')
    for name, item in report['nodata'].items():
        print(f'PASS NoData {name}: valid {item["valid_cells"]}; NoData inside the state {item["nodata_cells_inside_state"]} '
              f'= cells with a missing input {item["cells_with_a_missing_input_inside_state"]}; '
              f'score {item["score_min"]:.4f} to {item["score_max"]:.4f}')
    s = report['spot_check']
    print(f'PASS spot check: {s["rasters"]} rasters x {s["cells_per_raster"]} cells; largest difference {s["largest_difference"]:.2e}')
    for variant, items in report['rule_effect_on_district_scores'].items():
        for name, item in items.items():
            print(f'INFO {variant} against primary, {name}: largest district difference '
                  f'{item["largest_difference_of_district_mean"]:.4f}; mean {item["mean_absolute_difference"]:.4f}; '
                  f'Spearman of district scores {item["spearman_with_primary_district_scores"]:.4f}; lowest coverage '
                  f'{item["lowest_district_coverage"]:.3f}; under 90%: {item["districts_under_90_percent"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
