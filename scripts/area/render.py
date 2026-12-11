"""One map sheet (map.png, map.pdf): expected suitability, spread, newest-year score and 2026 forecast."""
import math
import textwrap

import numpy as np
from matplotlib import colormaps
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath
from osgeo import gdal, ogr

from scripts.v2 import inputs

ogr.UseExceptions()
gdal.UseExceptions()
GREY = '#c8c8c8'
V2H_LIMITS = (0.0, 0.60)        # the QGIS atlas shows V2-H on this fixed scale for every state (build_qgis_atlas.py)


def read_layer(path, band=1):
    """(values with NaN for NoData, extent left/right/bottom/top) of one band."""
    ds = gdal.Open(str(path))
    b = ds.GetRasterBand(band)
    values = b.ReadAsArray().astype('float64')
    nodata = b.GetNoDataValue()
    values[~np.isfinite(values) | (values == nodata)] = np.nan
    left, step, _, top, _, down = ds.GetGeoTransform()
    return values, (left, left + ds.RasterXSize * step, top + ds.RasterYSize * down, top)


def polygon_paths(objectids):
    """({objectid: compound path}, {objectid: (x, y) point inside the polygon}) of boundary polygons."""
    wanted = set(objectids)
    source = ogr.Open(str(inputs.BOUNDARY))
    paths, points = {}, {}
    for feature in source.GetLayer():
        oid = int(feature['objectid'])
        if oid not in wanted:
            continue
        geometry = feature.GetGeometryRef()
        polygons = [geometry.GetGeometryRef(i) for i in range(geometry.GetGeometryCount())] \
            if geometry.GetGeometryName() == 'MULTIPOLYGON' else [geometry]
        parts = []
        for polygon in polygons:
            for i in range(polygon.GetGeometryCount()):
                ring = np.array(polygon.GetGeometryRef(i).GetPoints())[:, :2]
                parts.append(MplPath(ring, closed=True))
        paths[oid] = MplPath.make_compound_path(*parts)
        points[oid] = geometry.PointOnSurface().GetPoint_2D()
    return paths, points


def _frame(ax, paths, aspect):
    """Common axes limits from the polygons, a 3% margin, and the lon/lat aspect of habitat.render."""
    vertices = np.vstack([p.vertices for p in paths.values()])
    (x0, y0), (x1, y1) = vertices.min(axis=0), vertices.max(axis=0)
    mx, my = 0.03 * (x1 - x0), 0.03 * (y1 - y0)
    ax.set_xlim(x0 - mx, x1 + mx)
    ax.set_ylim(y0 - my, y1 + my)
    ax.set_aspect(aspect)
    ax.set_xlabel('Longitude (°E)')
    ax.tick_params(labelsize=8)


def _outlines(ax, paths, width=0.6):
    for path in paths.values():
        ax.add_patch(PathPatch(path, facecolor='none', edgecolor='black', linewidth=width))


def draw(png, pdf, ctx):
    """ctx: title, years, expected, spread, newest (raster paths), newest_year, rows (area_districts rows),
    labels (bool), footnote (text), date (text)."""
    expected, extent = read_layer(ctx['expected'])
    spread, _ = read_layer(ctx['spread'])
    newest, _ = read_layer(ctx['newest'])
    paths, points = polygon_paths([int(r['boundary_objectid']) for r in ctx['rows']])
    latitudes = np.vstack([p.vertices for p in paths.values()])[:, 1]
    aspect = 1 / math.cos(math.radians((latitudes.min() + latitudes.max()) / 2))

    xs, ys = np.vstack([p.vertices for p in paths.values()]).T
    tall = (xs.max() - xs.min()) / ((ys.max() - ys.min()) * aspect) < 0.9     # four panels in a row for a tall area
    if tall:
        fig = Figure(figsize=(19, 8.6), layout='constrained')
        grid = fig.add_gridspec(2, 4, height_ratios=[1, 0.2])
        panels = [fig.add_subplot(grid[0, i]) for i in range(4)]
        foot = fig.add_subplot(grid[1, :])
    else:
        fig = Figure(figsize=(14, 11.5), layout='constrained')
        grid = fig.add_gridspec(3, 2, height_ratios=[1, 1, 0.22])
        panels = [fig.add_subplot(grid[i // 2, i % 2]) for i in range(4)]
        foot = fig.add_subplot(grid[2, :])
    FigureCanvasAgg(fig)
    foot.axis('off')

    shared = Normalize(*V2H_LIMITS)
    suitability = 'Relative suitability (score 0 to 1; scale ends at 0.60)'
    years = ctx['years']
    span = f'{years[0]}-{years[-1]}' if years == list(range(years[0], years[-1] + 1)) else ', '.join(map(str, years))
    spread_norm = Normalize(0, max(np.nanmax(spread), 1e-9))
    layers = [
        (expected, 'viridis', shared, f'Expected suitability: mean V2-H score {span}', suitability),
        (spread, 'magma', spread_norm, 'Spread between years (standard deviation)',
         f'Standard deviation of the yearly score (scale 0 to {spread_norm.vmax:.3f})'),
        (newest, 'viridis', shared, f'V2-H score of {ctx["newest_year"]} (single year)', suitability),
    ]
    for ax, (values, cmap, norm, title, label) in zip(panels, layers):
        image = ax.imshow(values, extent=extent, cmap=cmap, norm=norm, interpolation='nearest', aspect=aspect)
        _outlines(ax, paths)
        ax.set_title(title, fontsize=10)
        fig.colorbar(image, ax=ax, shrink=0.8, label=label, **({'extend': 'max'} if norm is shared else {}))
        _frame(ax, paths, aspect)
    for ax in panels[:1] if tall else panels[::2]:
        ax.set_ylabel('Latitude (°N)')
    if ctx['labels']:
        for row in ctx['rows']:
            x, y = points[int(row['boundary_objectid'])]
            panels[0].text(x, y, row['district'], fontsize=5.5, ha='center', va='center', color='white',
                           bbox={'boxstyle': 'round,pad=0.1', 'facecolor': 'black', 'alpha': 0.35, 'linewidth': 0})

    ax = panels[3]
    api = {int(r['boundary_objectid']): float(r['forecast_api']) for r in ctx['rows'] if r['forecast_api'] != ''}
    norm = Normalize(0, max(api.values()) if api and max(api.values()) > 0 else 1)
    single = len(ctx['rows']) == 1 and api          # one district: scale to its 80% range, say the numbers in text
    if single:
        row = ctx['rows'][0]
        norm = Normalize(0, max(float(row['upper_api']), 1e-9))
    cmap = colormaps['YlOrRd']
    for oid, path in paths.items():
        ax.add_patch(PathPatch(path, facecolor=cmap(norm(api[oid])) if oid in api else GREY,
                               edgecolor='black', linewidth=0.6))
    _frame(ax, paths, aspect)
    ax.set_title("2026 forecast: last year's rate (API per 1,000 people)", fontsize=10)
    if api:
        fig.colorbar(ScalarMappable(norm, cmap), ax=ax, shrink=0.8, label='Forecast annual parasite incidence (per 1,000)')
    grey = sum(1 for oid in paths if oid not in api)
    if single:
        ax.text(0.01, 0.99, f"Forecast {float(row['forecast_api']):.4g} per 1,000 (80% range {float(row['lower_api']):.4g} "
                f"to {float(row['upper_api']):.4g})\nExpected cases {float(row['expected_cases_point']):.0f} "
                f"({float(row['expected_cases_lower']):.0f} to {float(row['expected_cases_upper']):.0f}); colour scale ends at the "
                'upper end of the range', transform=ax.transAxes, fontsize=8, va='top',
                bbox={'facecolor': 'white', 'edgecolor': GREY, 'boxstyle': 'round,pad=0.25'})
    if grey:
        note = (f'Grey: no 2026 forecast ({grey} of {len(paths)} districts)' if api
                else 'No 2026 forecast for this state')
        ax.text(0.01, 0.01, note, transform=ax.transAxes, fontsize=8, va='bottom',
                bbox={'facecolor': 'white', 'edgecolor': GREY, 'boxstyle': 'round,pad=0.25'})

    fig.suptitle(f'{ctx["title"]}\nMalaria vector habitat suitability (V2-H), outlook and 2026 forecast', fontsize=13)
    foot.text(0, 1, '\n'.join(textwrap.fill(line, 205 if tall else 190, subsequent_indent='   ') for line in ctx['footnote']),
              va='top', ha='left', fontsize=7.2, transform=foot.transAxes)
    fig.savefig(png, dpi=150)
    fig.savefig(pdf)
