"""Raster steps for a state suitability pilot (JH-MODEL).

One 1 km grid. Coarse layers must already be on it. Fine layers (30 m, 100 m)
are brought to it in one of two ways:

  block_mean  membership function on every fine cell, then the mean of the fine
              cells whose centre lies in the 1 km cell (NaN cells left out)
  nearest     the one fine cell that contains the 1 km cell centre. This is the
              rule of the existing six-state pipeline (GDAL 'near').

The weighted sum is the same as in scripts/gdal_baseline.py: column-normalised
AHP weights rounded to 4 decimals; a cell needs a valid value in every
criterion; a missing value is never scored as 0.
"""
import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions()
ogr.UseExceptions()
NODATA = -9999.0
RANDOM_INDEX_9 = 1.45   # Saaty random index for 9 criteria, as in the existing models


class Grid:
    """A north-up raster grid: geotransform, size and projection."""

    def __init__(self, ds):
        self.gt = ds.GetGeoTransform()
        self.width, self.height = ds.RasterXSize, ds.RasterYSize
        self.projection = ds.GetProjection()
        if self.gt[2] or self.gt[4]:
            raise ValueError('A north-up grid is required')

    def same_as(self, ds):
        gt = ds.GetGeoTransform()
        return ((ds.RasterXSize, ds.RasterYSize) == (self.width, self.height)
                and all(abs(a - b) <= 1e-9 for a, b in zip(gt, self.gt)))


def same_crs(first, second):
    a, b = osr.SpatialReference(wkt=first), osr.SpatialReference(wkt=second)
    return bool(a.IsSame(b))


def band_index(ds, name):
    """Band number by band name. name None: the only band of a single-band file."""
    if name is None:
        if ds.RasterCount != 1:
            raise KeyError(f'{ds.GetDescription()} has {ds.RasterCount} bands; a band name is required')
        return 1
    for i in range(1, ds.RasterCount + 1):
        if ds.GetRasterBand(i).GetDescription() == name:
            return i
    raise KeyError(f'band {name!r} not found in {ds.GetDescription()}')


def to_float(array, band):
    """float64 with NaN for the NoData tag and for non-finite values."""
    out = array.astype('float64')
    nodata = band.GetNoDataValue()
    if nodata is not None:
        out[out == nodata] = np.nan
    out[~np.isfinite(out)] = np.nan
    return out


def open_raster(path):
    """Open one raster. A list of paths = the tiles of one large Earth Engine export: they are joined."""
    if not isinstance(path, (list, tuple)):
        return gdal.Open(str(path))
    tiles = [gdal.Open(str(p)) for p in path]

    def layout(ds):
        bands = [ds.GetRasterBand(i) for i in range(1, ds.RasterCount + 1)]
        return ([(b.GetDescription(), b.DataType, b.GetNoDataValue()) for b in bands],
                ds.GetGeoTransform()[1], ds.GetGeoTransform()[5], ds.GetProjection())
    if any(layout(t) != layout(tiles[0]) for t in tiles[1:]):
        raise ValueError(f'{path[0]}: the tiles differ in bands, data type, NoData tag, cell size or CRS')
    ds = gdal.BuildVRT('', [str(p) for p in path], resolution='highest')
    if sum(t.RasterXSize * t.RasterYSize for t in tiles) != ds.RasterXSize * ds.RasterYSize:
        raise ValueError(f'{path[0]}: the tiles overlap or leave a gap')
    for i in range(1, tiles[0].RasterCount + 1):
        ds.GetRasterBand(i).SetDescription(tiles[0].GetRasterBand(i).GetDescription())
    return ds


def read_coarse(path, name, grid):
    """Read a band that is already on the grid. No resampling."""
    ds = open_raster(path)
    if not grid.same_as(ds):
        raise ValueError(f'{path} is not on the 1 km grid')
    band = ds.GetRasterBand(band_index(ds, name))
    return to_float(band.ReadAsArray(), band)


def _cell_of_centres(origin_fine, step_fine, count, origin, step, limit):
    """Grid index of each fine cell centre along one axis; -1 outside the grid."""
    centres = origin_fine + (np.arange(count) + 0.5) * step_fine
    index = np.floor((centres - origin) / step).astype('int64')
    index[(index < 0) | (index >= limit)] = -1
    return index


def block_mean(path, name, grid, function, zero_where_valid=None, strip=256):
    """Mean of function(raw) over the fine cells whose centre is in each grid cell.

    Returns (mean, valid fine cells, all fine cells) per grid cell. NaN fine
    cells are left out of the mean. A grid cell with no valid fine cell is NaN.
    zero_where_valid (sensitivity only): name of a second band of the same file;
    a NaN raw value becomes 0 where that band has a value.
    """
    ds = open_raster(path)
    gt = ds.GetGeoTransform()
    if gt[2] or gt[4] or not same_crs(ds.GetProjection(), grid.projection):
        raise ValueError(f'{path}: north-up raster in the grid CRS required')
    band = ds.GetRasterBand(band_index(ds, name))
    other = ds.GetRasterBand(band_index(ds, zero_where_valid)) if zero_where_valid else None
    cols = _cell_of_centres(gt[0], gt[1], ds.RasterXSize, grid.gt[0], grid.gt[1], grid.width)
    rows = _cell_of_centres(gt[3], gt[5], ds.RasterYSize, grid.gt[3], grid.gt[5], grid.height)
    size = grid.width * grid.height
    total, valid, cells = np.zeros(size), np.zeros(size), np.zeros(size)
    for r0 in range(0, ds.RasterYSize, strip):
        h = min(strip, ds.RasterYSize - r0)
        raw = to_float(band.ReadAsArray(0, r0, ds.RasterXSize, h), band)
        if other is not None:
            land = np.isfinite(to_float(other.ReadAsArray(0, r0, ds.RasterXSize, h), other))
            raw[np.isnan(raw) & land] = 0.0
        value = function(raw)
        inside = (rows[r0:r0 + h, None] >= 0) & (cols[None, :] >= 0)
        cell = (rows[r0:r0 + h, None] * grid.width + cols[None, :])[inside]
        value = value[inside]
        ok = np.isfinite(value)
        cells += np.bincount(cell, minlength=size)
        valid += np.bincount(cell[ok], minlength=size)
        total += np.bincount(cell[ok], weights=value[ok], minlength=size)
    with np.errstate(invalid='ignore', divide='ignore'):
        mean = np.where(valid > 0, total / valid, np.nan)
    shape = (grid.height, grid.width)
    return mean.reshape(shape), valid.reshape(shape).astype('int64'), cells.reshape(shape).astype('int64')


def nearest(path, name, grid, function):
    """function(raw) of the fine cell that contains each grid cell centre (GDAL 'near')."""
    ds = open_raster(path)
    gt = ds.GetGeoTransform()
    if gt[2] or gt[4] or not same_crs(ds.GetProjection(), grid.projection):
        raise ValueError(f'{path}: north-up raster in the grid CRS required')
    band = ds.GetRasterBand(band_index(ds, name))

    def index(origin, step, count, origin_fine, step_fine, limit):
        position = (origin + (np.arange(count) + 0.5) * step - origin_fine) / step_fine
        snapped = np.where(np.abs(position - np.round(position)) < 1e-8, np.round(position), position)
        cell = np.floor(snapped).astype('int64')
        cell[(cell < 0) | (cell >= limit)] = -1
        return cell

    cols = index(grid.gt[0], grid.gt[1], grid.width, gt[0], gt[1], ds.RasterXSize)
    rows = index(grid.gt[3], grid.gt[5], grid.height, gt[3], gt[5], ds.RasterYSize)
    out = np.full((grid.height, grid.width), np.nan)
    for i, r in enumerate(rows):
        if r < 0:
            continue
        line = to_float(band.ReadAsArray(0, int(r), ds.RasterXSize, 1), band)[0]
        out[i, cols >= 0] = line[cols[cols >= 0]]
    return function(out)


def ahp_weights(matrix):
    """Column-normalised mean weights rounded to 4 decimals, and the consistency ratio."""
    matrix = np.asarray(matrix, dtype='float64')
    if not np.allclose(matrix * matrix.T, 1):
        raise ValueError('The AHP matrix is not reciprocal')
    weights = (matrix / matrix.sum(axis=0)).mean(axis=1)
    lmax = np.mean((matrix @ weights) / weights)
    n = len(weights)
    ratio = float((lmax - n) / (n - 1) / RANDOM_INDEX_9) if n == 9 else float('nan')
    if n == 9 and ratio >= 0.1:
        raise ValueError(f'AHP consistency check failed: {ratio}')
    return np.round(weights, 4), ratio


def overlay(layers, weights, inside=None):
    """Weighted sum. Returns (score with NaN, valid mask). Every layer must be valid in a cell."""
    valid = np.ones(layers[0].shape, dtype=bool) if inside is None else inside.copy()
    for layer in layers:
        ok = np.isfinite(layer)
        if ok.any() and (layer[ok].min() < -1e-6 or layer[ok].max() > 1.000001):
            raise ValueError('A criterion layer has values outside 0-1')
        valid &= ok
    score = np.zeros(layers[0].shape)
    for layer, weight in zip(layers, weights):
        score += np.where(valid, layer, 0.0) * float(weight)
    score[~valid] = np.nan
    return score, valid


def zones(grid, boundary_path, id_field, name_field, where=None):
    """Zone id of each grid cell (cell-centre rule; 0 = outside) and {id: name}.

    id_field None: zone id = feature number + 1.
    """
    source = ogr.Open(str(boundary_path))
    layer = source.GetLayer()
    if where:
        layer.SetAttributeFilter(where)
    target = osr.SpatialReference(wkt=grid.projection)
    target.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    origin = layer.GetSpatialRef().Clone()
    origin.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    conversion = osr.CoordinateTransformation(origin, target)
    memory = ogr.GetDriverByName('MEM').CreateDataSource('')
    copy = memory.CreateLayer('zones', srs=target, geom_type=ogr.wkbUnknown)
    copy.CreateField(ogr.FieldDefn('zone', ogr.OFTInteger))
    names = {}
    for feature in layer:
        zone = int(feature.GetField(id_field)) if id_field else feature.GetFID() + 1
        if zone <= 0 or zone in names:
            raise ValueError(f'Zone id must be positive and unique: {zone}')
        names[zone] = str(feature.GetField(name_field)).strip()
        geometry = feature.GetGeometryRef().Clone()
        geometry.Transform(conversion)
        item = ogr.Feature(copy.GetLayerDefn())
        item.SetGeometry(geometry)
        item.SetField('zone', zone)
        copy.CreateFeature(item)
    if not names:
        raise ValueError('No boundary feature selected')
    raster = gdal.GetDriverByName('MEM').Create('', grid.width, grid.height, 1, gdal.GDT_Int32)
    raster.SetGeoTransform(grid.gt)
    raster.SetProjection(grid.projection)
    raster.GetRasterBand(1).Fill(0)
    if gdal.RasterizeLayer(raster, [1], copy, options=['ATTRIBUTE=zone']) != 0:
        raise RuntimeError('Cannot rasterize the boundaries')
    return raster.ReadAsArray().astype('int64'), names


def zonal(values, zone):
    """{zone id: (cells inside, valid cells, mean of valid cells or None)}."""
    out = {}
    for z in sorted(int(v) for v in np.unique(zone) if v > 0):
        inside = zone == z
        ok = inside & np.isfinite(values)
        out[z] = (int(inside.sum()), int(ok.sum()), float(values[ok].mean()) if ok.any() else None)
    return out


def write_tif(path, array, grid, description):
    """Float32 GeoTIFF; NaN becomes the NoData value -9999."""
    ds = gdal.GetDriverByName('GTiff').Create(str(path), grid.width, grid.height, 1, gdal.GDT_Float32,
                                               options=['COMPRESS=LZW', 'TILED=YES'])
    ds.SetGeoTransform(grid.gt)
    ds.SetProjection(grid.projection)
    band = ds.GetRasterBand(1)
    band.SetNoDataValue(NODATA)
    band.SetDescription(description)
    band.WriteArray(np.where(np.isfinite(array), array, NODATA).astype('float32'))
    ds.FlushCache()
    ds = None


def read_tif(path):
    """Array with NaN for NoData, and the grid."""
    ds = gdal.Open(str(path))
    band = ds.GetRasterBand(1)
    return to_float(band.ReadAsArray(), band), Grid(ds)
