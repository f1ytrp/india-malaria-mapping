"""Build map sheets for the frozen Jharkhand OLD model using local raw exports."""
import argparse
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from osgeo import gdal

from scripts.pilot import jharkhand as v1
from scripts.pilot import qa
from scripts.v2 import inputs

STATES = ('Maharashtra', 'Karnataka', 'Kerala')
YEARS = (2022, 2023, 2024, 2025)
LABEL = 'Jharkhand weights, not justified for this state (version 1)'
NOTE = 'Environmental suitability. No local outcome validation.'
SCORE_SAMPLES = 32


def source(state, box, kind, year, evidence):
    """Validate both the coverage and the position of every Earth Engine tile."""
    stem = inputs.ROOT / 'exports' / 'gee-exports' / state / v1.FILES[kind].format(
        state=state, year=year)
    step = inputs.STEP
    if kind == 'population':
        step /= 10
        box = tuple(10 * value for value in box)
    if kind == 'elevation':
        # Earth Engine exports pixels intersecting the region. The region is
        # inset by 1% of a coarse pixel on each side (export_raw_layers.js).
        step = 0.00026949458523585647
        edges = [(value + (0.01 if i < 2 else -0.01)) * inputs.STEP / step
                 for i, value in enumerate(box)]
        # Avoid an extra pixel when the inset lands exactly on a grid line.
        edges = [round(edge) if abs(edge - round(edge)) < 1e-8 else edge for edge in edges]
        box = tuple((math.floor if i < 2 else math.ceil)(edge) for i, edge in enumerate(edges))
    names = {name for source_kind, name, _ in v1.OLD.values() if source_kind == kind}
    ds = inputs.checked_layout(stem.with_suffix(''), box, step, names, evidence, allow_extra=True)
    paths = [inputs.ROOT / path for path in evidence['tiles']]
    return ds, paths[0] if len(paths) == 1 else paths


def independent_scores(sources, grid, mask, raster):
    """Check 32 raw-input cells with the pilot's independent scalar formulas."""
    cells = np.flatnonzero(mask)
    sample = np.random.default_rng(20261122).choice(cells, SCORE_SAMPLES, replace=False)
    largest = 0.0
    for index in sample:
        row, col = divmod(int(index), grid.width)
        components = []
        for _, kind, band_name, membership, weight in qa.S_OLD:
            ds = sources[kind]
            band = ds.GetRasterBand(v1.core.band_index(ds, band_name))
            window = qa.fine_window(ds, grid, row, col) if kind in v1.FINE else (col, row, 1, 1)
            raw = inputs.read_values(band, *window)
            values = [membership(float(value)) for value in raw[np.isfinite(raw)]]
            if not values:
                raise ValueError(f'{band_name}: no valid input for output cell {row}, {col}')
            components.append(weight * math.fsum(values) / len(values))
        largest = max(largest, abs(float(raster[row, col]) - math.fsum(components)))
    if largest > 1e-6:
        raise ValueError(f'Independent cell calculation differs by {largest:.6g}')
    return largest


def build_state(state, years, directory):
    name, box, count = inputs.STATES[state]
    print(f'Checking inputs and building {name}', flush=True)
    report = {'state': name, 'candidate': 'V1 OLD', 'label': LABEL, 'inputs': {}, 'years': {}}
    evidence = report['inputs']
    static, sources, paths = {}, {}, {}
    for kind in ('static', 'population', 'elevation'):
        evidence[kind] = {}
        sources[kind], paths[kind] = source(state, box, kind, None, evidence[kind])
    yearly = {}
    for year in years:
        evidence[str(year)] = {}
        yearly[year], _ = source(state, box, 'yearly', year, evidence[str(year)])
    grid = v1.core.Grid(yearly[years[0]])
    zone, districts = v1.core.zones(grid, inputs.BOUNDARY, 'objectid', 'distname', f"statename = '{name}'")
    inside = zone > 0
    if len(districts) != count or set(np.unique(zone[inside])) != set(districts):
        raise ValueError(f'{name}: expected {count} district polygons with cell centres')

    for criterion, (kind, band, func) in v1.OLD.items():
        if kind == 'yearly':
            continue
        membership = v1.checked(v1.FUNCTIONS[func], band)
        if kind in v1.FINE:
            static[criterion], _, _ = v1.core.block_mean(paths[kind], band, grid, membership)
        else:
            raster = sources[kind].GetRasterBand(v1.core.band_index(sources[kind], band))
            static[criterion] = membership(v1.core.to_float(raster.ReadAsArray(), raster))

    weights, _ = v1.weights()
    rows, maps = [], {}
    for year, raw in yearly.items():
        layers = static.copy()
        for criterion, (kind, band, func) in v1.OLD.items():
            if kind == 'yearly':
                raster = raw.GetRasterBand(v1.core.band_index(raw, band))
                layers[criterion] = v1.checked(v1.FUNCTIONS[func], band)(
                    v1.core.to_float(raster.ReadAsArray(), raster))
        score, mask = v1.core.overlay([layers[key] for key in v1.CRITERIA], weights, inside)
        path = directory / f'{state}-{year}-V1-OLD.tif'
        v1.core.write_tif(path, score, grid, f'{name} {year} malaria suitability. {LABEL}')
        saved, saved_grid = v1.core.read_tif(path)
        if (saved_grid.gt != grid.gt or not v1.core.same_crs(saved_grid.projection, grid.projection)
                or not np.array_equal(np.isfinite(saved), mask)
                or not np.array_equal(saved[mask], score[mask].astype('float32'))
                or not mask.any() or saved[mask].min() < 0 or saved[mask].max() > 1):
            raise ValueError(f'{name} {year}: exported raster failed grid, mask or value check')
        error = independent_scores({**sources, 'yearly': raw}, grid, mask, saved)
        zonal = v1.core.zonal(score, zone)
        written_zonal = v1.core.zonal(saved, zone)
        flagged = []
        for district, (total, valid, avg) in zonal.items():
            w_total, w_valid, w_avg = written_zonal[district]
            if (total, valid) != (w_total, w_valid) or (valid and abs(avg - w_avg) > 1e-7):
                raise ValueError(f'{name} {year}: district summary differs from the exported raster')
            coverage = valid / total
            if coverage < v1.COVERAGE_FLAG:
                flagged.append(districts[district])
            rows.append(dict(state=name, year=year, objectid=district, district=districts[district],
                             cells_inside=total, valid_cells=valid, coverage=coverage,
                             score_mean=avg, below_90_percent=coverage < v1.COVERAGE_FLAG, method=LABEL))
        report['years'][year] = {
            'raster': path.name, 'districts': len(zonal), 'state_cells': int(inside.sum()),
            'valid_cells': int(mask.sum()), 'districts_below_90_percent': sorted(flagged),
            'input_nodata_cells_inside': {key: int((inside & ~np.isfinite(layer)).sum())
                                          for key, layer in layers.items()},
            'independent_sample_cells': SCORE_SAMPLES, 'maximum_sample_error': error,
            'score_min': float(saved[mask].min()), 'score_max': float(saved[mask].max()),
            'sha256': v1.sha256(path),
        }
        maps[year] = saved
        print(f'{name} {year}: {int(mask.sum())}/{int(inside.sum())} cells, '
              f'{len(flagged)} districts below 90%, max check error {error:.2g}', flush=True)
    v1.write_csv(directory / 'districts.csv', rows)
    (directory / 'checks.json').write_text(json.dumps(report, indent=2) + '\n')
    return name, grid, zone, maps


def map_sheet(name, grid, zones, maps, label=LABEL, note=NOTE):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    fig = Figure(figsize=(10.8, 9.8), facecolor='#f8fafb', layout='constrained')
    FigureCanvasAgg(fig)
    axes = list(fig.subplots(2, 2, squeeze=False).flat)
    left, step, _, top, _, _ = grid.gt
    right, bottom = left + step * grid.width, top - step * grid.height
    extent = left, right, bottom, top
    aspect = 1 / math.cos(math.radians((top + bottom) / 2))
    # District outlines from changes in the rasterized IDs. State margins are
    # retained so valid zero scores and NoData have distinct background colours.
    edge = np.zeros_like(zones, dtype=bool)
    edge[:, 1:] = (zones[:, 1:] != zones[:, :-1]) & (zones[:, 1:] != 0)
    edge[1:, :] |= (zones[1:, :] != zones[:-1, :]) & (zones[1:, :] != 0)
    outlines = np.zeros((*zones.shape, 4), dtype='float32')
    outlines[..., 3][edge] = 0.22
    for ax, (year, score) in zip(axes, maps.items()):
        ax.set_facecolor('#e9edf0')
        image = ax.imshow(score, extent=extent, aspect=aspect, interpolation='nearest',
                          cmap='viridis', vmin=0, vmax=1)
        ax.imshow(outlines, extent=extent, aspect=aspect, interpolation='nearest')
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.tick_params(labelsize=8, colors='#39434b')
        ax.set_title(f'{year}', fontweight='bold', loc='left', color='#162b34')
        ax.set(xlabel='Longitude (°E)', ylabel='Latitude (°N)')
    for ax in axes[len(maps):]:
        ax.set_visible(False)
    fig.suptitle(f'{name} | Malaria environmental suitability\n{label}',
                 fontsize=15, color='#162b34')
    fig.colorbar(image, ax=list(fig.axes), location='bottom', shrink=0.72, pad=0.035,
                 label=f'Relative suitability (0–1)  •  Grey: NoData or outside state\n{note}')
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New directory for the state maps and checks')
    parser.add_argument('--states', nargs='+', choices=STATES, default=STATES)
    parser.add_argument('--years', nargs='+', type=int, choices=YEARS, default=YEARS)
    args = parser.parse_args()
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    gdal.SetCacheMax(128 * 1024 ** 2)
    from matplotlib.backends.backend_pdf import PdfPages

    with TemporaryDirectory(prefix=f'.{output.name}-', dir=output.parent) as temp:
        stage = Path(temp)
        with PdfPages(stage / 'malaria-suitability-maps.pdf') as pdf:
            for state in dict.fromkeys(args.states):
                directory = stage / state
                directory.mkdir()
                sheet = map_sheet(*build_state(state, sorted(set(args.years)), directory))
                sheet.savefig(directory / f'{state}-malaria-suitability.png', dpi=180)
                pdf.savefig(sheet)
                sheet.clear()
        os.rename(stage, output)
    print(f'Maps and checks: {output}')


if __name__ == '__main__':
    main()
