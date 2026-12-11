"""Grid and input checks for the local V2 habitat build."""
import numpy as np
from osgeo import gdal, osr

from scripts.pilot import core
from scripts.state_registry import INDIA_DISTRICTS, ROOT

STEP = 0.008983152841195215
SUBDIVISIONS = 12
BOUNDARY = ROOT / INDIA_DISTRICTS
# Pixel boxes from scripts/gee/export_raw_layers.js, independent of the files being checked.
STATES = {
    'MadhyaPradesh': ('Madhya Pradesh', (8236, 2340, 9225, 2998), 50),
    'Jharkhand': ('Jharkhand', (9271, 2440, 9800, 2826), 24),
    'Maharashtra': ('Maharashtra', (8082, 1732, 9012, 2459), 36),
    'Karnataka': ('Karnataka', (8238, 1284, 8755, 2061), 30),
    'Kerala': ('Kerala', (8329, 917, 8624, 1431), 14),
    'Odisha': ('Orissa', (9055, 1977, 9745, 2519), 30),
    'Chhattisgarh': ('Chhatisgarh', (8928, 1975, 9401, 2690), 27),
}
LAND = {name: (0, 1) for name in ('frac_tree', 'frac_cropland', 'frac_builtup', 'frac_water')}
HYDRO = {'upstream_area_km2': (0, np.inf)}
# Monthly air temperature plausibility bounds for the study area, in degrees Celsius.
MONTHLY = {f'{name}_{month:02}': limits for month in range(1, 13)
           for name, limits in (('rain_mm', (0, np.inf)), ('t2m_C', (-60, 60)), ('rh_pct', (0, 100)))}


def locations(state, year):
    folder = ROOT / 'exports' / 'gee-exports' / state
    return (folder / f'{state}_v2_land', folder / f'{state}_v2_hydro',
            folder / f'{state}_v2_monthly_{year}')


def checked_raster(stem, box, bands, report, subdivisions=1):
    """Check a grid nested exactly within the coarse Earth Engine pixel box."""
    box = tuple(value * subdivisions for value in box)
    return checked_layout(stem, box, STEP / subdivisions, bands, report)


def checked_layout(stem, box, step, bands, report, allow_extra=False):
    """Check each tile on an exact EPSG:4326 pixel box before assembling it."""
    single = stem.with_suffix('.tif')
    paths = sorted(stem.parent.glob(f'{stem.name}-*.tif'))
    if single.is_file():
        paths.insert(0, single)
    if not paths:
        raise ValueError(f'No GeoTIFF found for {stem}')

    xmin, ymin, xmax, ymax = box
    width, height = xmax - xmin, ymax - ymin
    left, top = xmin * step, ymax * step
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(4326)
    rectangles = []
    layout = None
    for path in paths:
        ds = gdal.Open(str(path))
        x, dx, rx, y, ry, dy = ds.GetGeoTransform()
        if not ds.GetProjection() or not core.same_crs(ds.GetProjection(), crs.ExportToWkt()):
            raise ValueError(f'{path.name}: expected EPSG:4326')
        if rx or ry or abs(dx - step) > 1e-12 or abs(dy + step) > 1e-12:
            raise ValueError(f'{path.name}: unexpected cell size, direction or rotation')
        col, row = round((x - left) / step), round((top - y) / step)
        right, bottom = col + ds.RasterXSize, row + ds.RasterYSize
        if abs(x - (left + col * step)) > 1e-9 or abs(y - (top - row * step)) > 1e-9:
            raise ValueError(f'{path.name}: origin is off the expected pixel grid')
        if not (0 <= col < right <= width and 0 <= row < bottom <= height):
            raise ValueError(f'{path.name}: tile extends outside the export box')
        if any(col < c1 and right > c0 and row < r1 and bottom > r0
               for c0, r0, c1, r1 in rectangles):
            raise ValueError(f'{path.name}: overlaps another tile')

        raster_bands = [ds.GetRasterBand(i + 1) for i in range(ds.RasterCount)]
        names = [band.GetDescription() for band in raster_bands]
        found, expected = set(names), set(bands)
        if len(names) != len(found) or not expected <= found or (not allow_extra and found != expected):
            raise ValueError(f'{path.name}: unexpected band names {names}')
        current = []
        for band in raster_bands:
            nodata = band.GetNoDataValue()
            if nodata is not None and not np.isfinite(nodata):
                nodata = str(nodata)
            current.append((band.GetDescription(), band.DataType, nodata, band.GetUnitType()))
        if layout is not None and current != layout:
            raise ValueError(f'{path.name}: tiles differ in band order, type, units or NoData tags')
        layout = current
        rectangles.append((col, row, right, bottom))

    if sum((c1 - c0) * (r1 - r0) for c0, r0, c1, r1 in rectangles) != width * height:
        raise ValueError(f'{stem.name}: tiles leave a gap in the expected export box')
    if len(paths) > 1:
        ds = gdal.BuildVRT('', [str(path) for path in paths], resolution='user',
                           xRes=step, yRes=step, strict=True)
        for index, (name, _, _, _) in enumerate(layout, 1):
            ds.GetRasterBand(index).SetDescription(name)
    gt = (left, step, 0, top, 0, -step)
    if (ds.RasterXSize, ds.RasterYSize) != (width, height) or not np.allclose(
            ds.GetGeoTransform(), gt, atol=1e-9, rtol=0):
        raise ValueError(f'{stem.name}: assembled raster differs from the export box')
    report.update(crs='EPSG:4326', size=[width, height], geotransform=gt,
                  tiles={str(path.relative_to(ROOT)): rect for path, rect in zip(paths, rectangles)},
                  bands={name: {'unit_tag': unit or None, 'nodata_tag': nodata}
                         for name, _, nodata, unit in layout})
    return ds


def raster_bands(ds, names):
    return {name: ds.GetRasterBand(core.band_index(ds, name)) for name in names}


def read_values(band, *window):
    """Honor the advertised NoData sentinel, GDAL masks and non-finite values."""
    raw = band.ReadAsArray(*window)
    missing = ~np.isfinite(raw)
    nodata = band.GetNoDataValue()
    if nodata is not None:
        missing |= raw == nodata
    if not band.GetMaskFlags() & gdal.GMF_ALL_VALID:
        missing |= band.GetMaskBand().ReadAsArray(*window) == 0
    if not np.issubdtype(raw.dtype, np.floating):
        raw = raw.astype('float64')
    raw[missing] = np.nan
    return raw


def check_values(raw, inside, name, limits, report, subdivisions=1):
    """Record box ranges and count missing values inside 1 km state footprints."""
    summary = report[name]
    valid = np.isfinite(raw)
    minimum = float(np.min(raw, where=valid, initial=np.inf))
    maximum = float(np.max(raw, where=valid, initial=-np.inf))
    height, width = inside.shape
    missing = (~valid).reshape(height, subdivisions, width, subdivisions).sum(axis=(1, 3))
    summary['missing_inside'] = summary.get('missing_inside', 0) + int(missing[inside].sum())
    summary['cells_inside'] = summary.get('cells_inside', 0) + int(inside.sum()) * subdivisions ** 2
    summary['missing_in_box'] = summary.get('missing_in_box', 0) + int(missing.sum())
    if minimum != np.inf:
        summary['min'] = min(summary.get('min', np.inf), minimum)
        summary['max'] = max(summary.get('max', -np.inf), maximum)
        low, high = limits
        if minimum < low or maximum > high:
            raise ValueError(f'{name}: range {minimum} to {maximum} outside {low} to {high}')
    return missing
