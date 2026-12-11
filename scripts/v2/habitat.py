"""Build and check local V2-H habitat suitability from Earth Engine GeoTIFFs."""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from osgeo import gdal

from scripts.gee.fuzzy import trapezoid
from scripts.pilot import core
from scripts.v2 import inputs, streams

BANDS = ('combined', 'rural', 'urban')
LABEL = 'method chosen after the version 1 hold-out result was seen'
COVERAGE = 0.90
CLIMATE_CAP = 20          # rule N1, cells (DECISIONS.md, 26 November 2026)
SCORE_SAMPLES = 32


def fill_climate(raw, inside):
    """Rule N1. A missing value inside the state takes the value of the nearest valid cell inside the same
    state. Distance is Euclidean in cells, at most CLIMATE_CAP. A tie goes to the smaller row, then the
    smaller column. A cell with no donor in range stays NaN."""
    values = raw.copy()
    filled = np.zeros_like(inside)
    donor = inside & np.isfinite(raw)
    for row, col in zip(*np.nonzero(inside & ~np.isfinite(raw))):
        top, left = max(0, row - CLIMATE_CAP), max(0, col - CLIMATE_CAP)
        window = donor[top:row + CLIMATE_CAP + 1, left:col + CLIMATE_CAP + 1]
        rr, cc = np.nonzero(window)             # row-major: smaller row first, then smaller column
        if not rr.size:
            continue
        distance2 = (rr + top - row) ** 2 + (cc + left - col) ** 2
        best = distance2.min()
        if best > CLIMATE_CAP ** 2:
            continue
        pick = int(np.argmax(distance2 == best))    # first tie in row-major order
        values[row, col] = raw[rr[pick] + top, cc[pick] + left]
        filled[row, col] = True
    return values, filled


def coarse_inputs(land, monthly, zone, weights, report):
    inside = zone > 0
    tree, built = None, None
    for name, band in inputs.raster_bands(land, inputs.LAND).items():
        raw = inputs.read_values(band)
        inputs.check_values(raw, inside, name, inputs.LAND[name], report['land']['bands'])
        if name == 'frac_tree':
            tree = raw
        if name == 'frac_builtup':
            built = raw

    filled_cells = np.zeros_like(inside)
    climate_present = np.ones_like(inside)
    monthly_values = {}
    for name, band in inputs.raster_bands(monthly, inputs.MONTHLY).items():
        raw = inputs.read_values(band)
        bands = report['monthly']['bands']
        inputs.check_values(raw, inside, name, inputs.MONTHLY[name], bands)
        if name.startswith('rain'):
            raw, filled = fill_climate(raw, inside)          # rule N1 covers all 36 bands; rain is not in the score
            bands[name]['filled_inside'] = int(filled.sum())
            bands[name]['missing_after_fill_inside'] = int((inside & ~np.isfinite(raw)).sum())
            valid = inside & np.isfinite(raw)
            bands[name]['state_area_weighted_mean_mm'] = area_mean(raw, valid, weights)
            continue
        raw, filled = fill_climate(raw, inside)
        monthly_values[name] = raw
        bands[name]['filled_inside'] = int(filled.sum())
        bands[name]['missing_after_fill_inside'] = int((inside & ~np.isfinite(raw)).sum())
        filled_cells |= filled
        climate_present &= np.isfinite(raw)
    return tree, built, monthly_values, climate_present, filled_cells


def climate_index(values):
    annual = np.zeros_like(values['t2m_C_01'], dtype='float64')
    for month in range(1, 13):
        t = trapezoid(values[f't2m_C_{month:02}'], 18, 24, 28, 32)
        rh = trapezoid(values[f'rh_pct_{month:02}'], 40, 55, 80, 95)
        annual += t * rh
    return annual / 12


def area_mean(values, mask, weights):
    return float(np.average(values[mask], weights=weights[mask])) if mask.any() else None


def coverage_rows(zone, names, valid, filled, weights):
    rows = []
    for zone_id, name in sorted(names.items()):
        district = zone == zone_id
        present = valid & district
        total = float(weights[district].sum())
        covered = float(weights[present].sum())
        rows.append({
            'objectid': zone_id, 'district': name, 'cells_inside': int(district.sum()),
            'valid_cells': int(present.sum()), 'area_weight_inside': total,
            'valid_area_weight': covered, 'area_coverage': covered / total if total else None,
            'climate_filled_cells': int((filled & district).sum()),
        })
    return rows


def write_scores(path, grid, scores, state, year, label):
    ds = gdal.GetDriverByName('GTiff').Create(
        str(path), grid.width, grid.height, len(BANDS), gdal.GDT_Float32,
        options=['COMPRESS=LZW', 'TILED=YES'])
    ds.SetGeoTransform(grid.gt)
    ds.SetProjection(grid.projection)
    ds.SetMetadata({'STATE': state, 'YEAR': str(year), 'METHOD': 'V2-H', 'METHOD_HISTORY': label})
    for i, (name, values) in enumerate(zip(BANDS, scores), 1):
        band = ds.GetRasterBand(i)
        band.SetDescription(name)
        band.SetNoDataValue(core.NODATA)
        band.WriteArray(np.where(np.isfinite(values), values, core.NODATA).astype('float32'))
    ds.Close()


def climate_fill_report(bands, filled, inside, climate_present):
    """Counts of rule N1 (DECISIONS.md, 26 November 2026). Filled cells are never observed values."""
    group = lambda prefix: sum(v['filled_inside'] for k, v in bands.items() if k.startswith(prefix))
    return {'rule': 'N1', 'cap_cells': CLIMATE_CAP, 'cells_filled_any_band': int(filled.sum()),
            'values_filled_temperature_bands': group('t2m'), 'values_filled_humidity_bands': group('rh'),
            'values_filled_rain_bands': group('rain'),
            'values_left_missing_rain_bands': sum(v['missing_after_fill_inside'] for k, v in bands.items()
                                                  if k.startswith('rain')),
            'cells_left_missing_inside': int((inside & ~climate_present).sum())}


def write_mask(path, grid, filled):
    ds = gdal.GetDriverByName('GTiff').Create(str(path), grid.width, grid.height, 1, gdal.GDT_Byte,
                                              options=['COMPRESS=LZW', 'TILED=YES'])
    ds.SetGeoTransform(grid.gt)
    ds.SetProjection(grid.projection)
    band = ds.GetRasterBand(1)
    band.SetDescription('climate_filled_N1')
    band.SetNoDataValue(255)
    band.WriteArray(filled.astype('uint8'))
    ds.Close()


def check_written_scores(path, grid, expected, scores):
    ds = gdal.Open(str(path))
    if (not grid.same_as(ds) or not core.same_crs(grid.projection, ds.GetProjection())
            or ds.RasterCount != len(BANDS)):
        raise ValueError('Output raster grid or band count differs from the expected grid')
    written = []
    for i, (name, score) in enumerate(zip(BANDS, scores), 1):
        band = ds.GetRasterBand(i)
        values = inputs.read_values(band)
        valid = values[expected]
        if (band.GetDescription() != name or band.GetNoDataValue() != core.NODATA
                or not np.array_equal(np.isfinite(values), expected)
                or not np.array_equal(valid, score[expected].astype('float32'))
                or valid.min() < 0 or valid.max() > 1):
            raise ValueError(f'{name} output failed the range, values or NoData check')
        written.append(values)
    combined, rural, urban = written
    if not np.array_equal(combined[expected], np.maximum(rural[expected], urban[expected])):
        raise ValueError('Combined score does not equal the greater component')
    return written


def scalar_membership(value, a, b, c, d):
    return max(0, min(1, (value - a) / (b - a), (d - value) / (d - c)))


def check_samples(grid, hydro, land, monthly, values, valid, filled, inside, written, sensitivity, report):
    """Re-read raw cells and use a direct fine-grid search and scalar formulas."""
    rng = np.random.default_rng(streams.SEED)
    cells = np.flatnonzero(valid)
    count = min(SCORE_SAMPLES, len(cells))
    if count < 25:
        raise ValueError('Fewer than 25 valid cells for recalculation')
    selected = rng.choice(cells, size=count, replace=False)
    if (valid & filled).any() and not filled.flat[selected].any():
        selected[0] = rng.choice(np.flatnonzero(valid & filled))
    land_bands = inputs.raster_bands(land, inputs.LAND)
    climate = inputs.raster_bands(monthly, inputs.MONTHLY)
    errors = np.zeros(4)
    for index in selected:
        row, col = divmod(int(index), grid.width)

        def pixel(band):
            return float(inputs.read_values(band, col, row, 1, 1)[0, 0])

        def climate_pixel(name):
            band = climate[name]
            original = pixel(band)
            if math.isfinite(original):
                return original
            top, left = max(0, row - CLIMATE_CAP), max(0, col - CLIMATE_CAP)
            bottom = min(grid.height, row + CLIMATE_CAP + 1)
            right = min(grid.width, col + CLIMATE_CAP + 1)
            window = inputs.read_values(band, left, top, right - left, bottom - top)
            donors = np.isfinite(window) & inside[top:bottom, left:right]
            rr, cc = np.nonzero(donors)             # row-major order, so the first tie is the N1 pick
            distances = (rr + top - row) ** 2 + (cc + left - col) ** 2
            nearest = distances.min(initial=CLIMATE_CAP ** 2 + 1)
            filled_value = values[name][row, col]
            if nearest > CLIMATE_CAP ** 2:
                raise ValueError(f'{name}: climate fill found no donor inside the state within {CLIMATE_CAP} cells')
            pick = int(np.argmax(distances == nearest))
            if filled_value != window[rr[pick], cc[pick]]:
                raise ValueError(f'{name}: climate fill differs from the rule N1 donor')
            return float(filled_value)

        months = []
        for month in range(1, 13):
            temp = climate_pixel(f't2m_C_{month:02}')
            humidity = climate_pixel(f'rh_pct_{month:02}')
            months.append(scalar_membership(temp, 18, 24, 28, 32)
                          * scalar_membership(humidity, 40, 55, 80, 95))
        annual = math.fsum(months) / 12
        tree = pixel(land_bands['frac_tree'])
        urban = annual * pixel(land_bands['frac_builtup'])
        shape = inputs.SUBDIVISIONS
        top, left, upstream = streams.local_window(hydro, grid, row * shape, col * shape, shape)
        primary, alternative = (
            annual * (tree + streams.direct_proximity(upstream, top, left, grid,
                                                      row * shape, col * shape, limit)) / 2
            for limit in (10, 1))
        expected = [max(primary, urban), primary, urban, max(alternative, urban)]
        actual = [layer[row, col] for layer in (*written, sensitivity)]
        errors = np.maximum(errors, np.abs(np.asarray(expected) - actual))
    report.update(cells=count, cells_with_climate_fill=int(filled.flat[selected].sum()),
                  absolute_tolerance=1e-6,
                  errors=dict(zip((*BANDS, 'sensitivity_1km2'), errors.tolist())),
                  pass_check=bool(errors.max() <= 1e-6))
    if not report['pass_check']:
        raise ValueError('Independent sample score calculation failed')


def check_districts(path, zone, weights, written, sensitivity):
    """Read the output table and verify cell counts, coverage and weighted means."""
    with path.open(newline='') as handle:
        rows = list(csv.DictReader(handle))
    worst = 0.0
    for row in rows:
        rr, cc = np.where(zone == int(row['objectid']))
        valid = np.isfinite(written[0][rr, cc])
        total = math.fsum(weights[rr, cc])
        w = weights[rr[valid], cc[valid]]
        covered = math.fsum(w)
        if len(rr) != int(row['cells_inside']) or len(w) != int(row['valid_cells']):
            raise ValueError(f'{row["district"]}: district counts differ from the raster')
        area = covered / total if total else None
        if total and abs(float(row['area_coverage']) - area) > 1e-12:
            raise ValueError(f'{row["district"]}: area coverage differs from the raster')
        if row['below_90_percent'] != str(area is None or area < COVERAGE):
            raise ValueError(f'{row["district"]}: coverage flag differs from the raster')
        if not covered:
            continue
        for name, layer in zip((*BANDS, 'score_1km2_sensitivity'), (*written, sensitivity)):
            values = layer[rr[valid], cc[valid]]
            actual = math.fsum(w * values) / covered
            worst = max(worst, abs(actual - float(row[f'{name}_area_mean'])))
    if worst > 1e-7:
        raise ValueError(f'District means differ from the scored cells by up to {worst}')
    return {'districts': len(rows), 'maximum_mean_difference': worst}


def render(path, grid, state, year, label, written):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(12, 4), layout='constrained')
    FigureCanvasAgg(fig)
    axes = fig.subplots(1, 3, sharey=True)
    left, step, _, top, _, _ = grid.gt
    bottom = top - grid.height * step
    extent = (left, left + grid.width * step, bottom, top)
    for ax, name, layer in zip(axes, BANDS, written):
        image = ax.imshow(layer, extent=extent, cmap='viridis', vmin=0, vmax=1,
                          interpolation='nearest', aspect=1 / math.cos(math.radians((top + bottom) / 2)))
        ax.set_title(name.capitalize())
        ax.set_xlabel('Longitude (°E)')
    axes[0].set_ylabel('Latitude (°N)')
    fig.colorbar(image, ax=axes, label='Relative habitat suitability')
    fig.suptitle(f'{state} {year} · V2-H\n{label}')
    fig.savefig(path, dpi=150)


def build(state, year, output, report):
    name, box, count = inputs.STATES[state]
    label = LABEL if state in ('MadhyaPradesh', 'Jharkhand') else 'Environmental habitat prototype'
    report.update(state=state, year=year, method='V2-H', method_history=label,
                  stream_spacing='WGS84 centre-to-centre spacing at each latitude-band centre',
                  units_source='scripts/gee/export_raw_layers.js', inputs={})
    data = report['inputs']
    land_path, hydro_path, monthly_path = inputs.locations(state, year)
    for kind in ('land', 'hydro', 'monthly'):
        data[kind] = {}
    land = inputs.checked_raster(land_path, box, inputs.LAND, data['land'])
    hydro = inputs.checked_raster(hydro_path, box, inputs.HYDRO, data['hydro'], inputs.SUBDIVISIONS)
    monthly = inputs.checked_raster(monthly_path, box, inputs.MONTHLY, data['monthly'])
    grid = core.Grid(land)
    zone, names = core.zones(grid, inputs.BOUNDARY, 'objectid', 'distname', f"statename = '{name}'")
    inside = zone > 0
    if len(names) != count or set(np.unique(zone[inside])) != set(names):
        raise ValueError(f'Expected {count} districts with cell centres in {name}')
    latitude = grid.gt[3] + (np.arange(grid.height) + 0.5) * grid.gt[5]
    weights = np.broadcast_to(np.cos(np.deg2rad(latitude))[:, None], inside.shape)
    tree, built, monthly_values, climate_present, filled = coarse_inputs(land, monthly, zone, weights, data)
    band = hydro.GetRasterBand(1)
    complete = streams.inspect_hydro(band, inside, data['hydro']['bands'])
    valid = inside & np.isfinite(tree) & np.isfinite(built) & climate_present & complete
    report['input_coverage_only'] = {
        'boundary': str(inputs.BOUNDARY.relative_to(inputs.ROOT)),
        'cells_inside': int(inside.sum()), 'cells_with_all_v2h_inputs': int(valid.sum()),
        'climate_filled_cells': int(filled.sum()),
        'required_hydro_subcells_per_cell': inputs.SUBDIVISIONS ** 2,
        'districts': coverage_rows(zone, names, valid, filled, weights),
    }
    report['input_checks'] = 'pass'
    report['climate_fill'] = climate_fill_report(report['inputs']['monthly']['bands'], filled, inside,
                                                 climate_present)
    write_mask(output / 'climate_filled_mask.tif', grid, filled)
    print(f"{state} {year} climate fill (rule N1, cap {CLIMATE_CAP} cells): {report['climate_fill']}")
    report['stream_distance_geodesic'] = {}
    rows, cols = streams.sample_fine(inside & complete)
    proximity, sampled = streams.stream_layers(band, grid, complete, rows, cols)
    streams.geodesic_check(band, grid, rows, cols, sampled, report['stream_distance_geodesic'])
    if not valid.any():
        raise ValueError('No state cells have all required V2-H inputs')

    climate = climate_index(monthly_values)
    rural = climate * (tree + proximity[10]) / 2
    urban = climate * built
    scores = [np.where(valid, part, np.nan) for part in (np.maximum(rural, urban), rural, urban)]
    sensitivity = np.where(valid, np.maximum(climate * (tree + proximity[1]) / 2, urban), np.nan)
    raster = output / 'v2h.tif'
    write_scores(raster, grid, scores, state, year, label)
    written = check_written_scores(raster, grid, valid, scores)
    report['raster_check'] = {key: {'min': float(values[valid].min()), 'max': float(values[valid].max())}
                              for key, values in zip(BANDS, written)}
    report['sample_score_check'] = {}
    check_samples(grid, band, land, monthly, monthly_values, valid, filled, inside,
                  written, sensitivity, report['sample_score_check'])

    district_rows = coverage_rows(zone, names, valid, filled, weights)
    for row in district_rows:
        selected = valid & (zone == row['objectid'])
        row.update(state=state, year=year, method_history=label,
                   below_90_percent=row['area_coverage'] is None or row['area_coverage'] < COVERAGE)
        for key, layer in zip((*BANDS, 'score_1km2_sensitivity'), (*scores, sensitivity)):
            row[f'{key}_area_mean'] = area_mean(layer, selected, weights)
    table = output / 'districts.csv'
    with table.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(district_rows[0]))
        writer.writeheader()
        writer.writerows(district_rows)
    report['district_check'] = check_districts(table, zone, weights, written, sensitivity)
    report['district_check']['below_90_percent'] = [
        row['district'] for row in district_rows if row['below_90_percent']]
    render(output / 'preview.png', grid, name, year, label, written)


def save_report(output, report):
    (output / 'checks.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', required=True, choices=inputs.STATES)
    parser.add_argument('--year', required=True, type=int, choices=range(2022, 2026))
    parser.add_argument('--out', type=Path, help='New output directory. Defaults to a dated run under runs/.')
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    stamp = now.strftime('%Y%m%dT%H%M%S%fZ')
    output = (args.out or inputs.ROOT / 'runs' / f'{args.state}-v2h-{args.year}-{stamp}').resolve()
    try:
        output.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        print(f'V2-H could not start. {exc}')
        return 1
    report = {'started_utc': now.isoformat()}
    with TemporaryDirectory(prefix=f'.{output.name}-', dir=output.parent) as temp:
        stage = Path(temp)
        try:
            build(args.state, args.year, stage, report)
            report['status'] = 'pass'
            save_report(stage, report)
            stage.rename(output)
        except (ValueError, RuntimeError, OSError) as exc:
            report.update(status='fail', failure=str(exc))
            save_report(output, report)
            print(f'V2-H stopped. {exc}\n{output / "checks.json"}')
            return 1
    print(f'V2-H build passed. {output}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
