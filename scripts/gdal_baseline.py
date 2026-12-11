"""GDAL alternative for the existing AHP weighted overlay, without Qt."""
import contextlib
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import runpy
import sys

import numpy as np
from osgeo import gdal, ogr, osr


def run(config, root, pipeline):
    gdal.UseExceptions()
    ogr.UseExceptions()
    state, year = config.STATE, 2023
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = root / 'runs' / f'{state}-{year}-{stamp}'
    output.mkdir(parents=True, exist_ok=False)
    config.OUTPUT_FOLDER = str(output)
    files = {key: Path(config.BASE_FOLDER) / template.format(state=state, year=year)
             for key, template in {**config.YEARLY_LAYERS, **config.STATIC_LAYERS}.items()}
    matrix = config.AHP_MATRIX
    weights = (matrix / matrix.sum(axis=0)).mean(axis=1)
    rounded = np.round(weights, 4)
    lmax = np.mean((matrix @ weights) / weights)
    cr = float((lmax - len(weights)) / (len(weights) - 1) / 1.45)
    if cr >= 0.1:
        raise ValueError(f'AHP consistency check failed: {cr}')
    ref = gdal.Open(str(files['LST']))
    transform, projection = ref.GetGeoTransform(), ref.GetProjection()
    width, height = ref.RasterXSize, ref.RasterYSize
    if transform[2] or transform[4]:
        raise ValueError('This runner requires a north-up reference raster')
    bounds = (transform[0], transform[3] + height * transform[5],
              transform[0] + width * transform[1], transform[3])
    layers, valid = {}, np.ones((height, width), dtype=bool)
    for key in config.CRITERIA:
        source = gdal.Open(str(files[key]))
        warped = gdal.Warp('', source, format='MEM', dstSRS=projection,
                           outputBounds=bounds, width=width, height=height,
                           resampleAlg='near', outputType=gdal.GDT_Float64,
                           dstNodata=-9999, errorThreshold=0, overviewLevel='NONE')
        band = warped.GetRasterBand(1)
        values = band.ReadAsArray()
        mask = (band.GetMaskBand().ReadAsArray() != 0) & np.isfinite(values) & (values != -9999)
        if mask.any() and (values[mask].min() < -1e-6 or values[mask].max() > 1.000001):
            raise ValueError(f'{key} contains values outside the fuzzy 0-1 range')
        values[~mask] = np.nan
        layers[key] = values
        valid &= mask
        print(f'Loaded {key}: {int(mask.sum())} valid cells', flush=True)
    score = sum(layers[key] * weight for key, weight in zip(config.CRITERIA, rounded))
    score[~valid] = np.nan
    if not valid.any():
        raise ValueError('The input layers have no common valid cells')
    tif = output / f'{state}_Suitability_AHP_{year}.tif'
    ds = gdal.GetDriverByName('GTiff').Create(str(tif), width, height, 1, gdal.GDT_Float32,
                                           options=['COMPRESS=LZW', 'TILED=YES'])
    ds.SetGeoTransform(transform)
    ds.SetProjection(projection)
    ds.GetRasterBand(1).SetNoDataValue(-9999)
    ds.GetRasterBand(1).WriteArray(np.where(valid, score, -9999))
    ds.FlushCache()
    ds = None

    # Use pixel centers, documented explicitly; QGIS small-polygon handling can differ.
    vector = ogr.Open(config.DISTRICT_PATH)
    source_layer = vector.GetLayer()
    target_srs = osr.SpatialReference(wkt=projection)
    target_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    source_srs = source_layer.GetSpatialRef().Clone()
    source_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    conversion = osr.CoordinateTransformation(source_srs, target_srs)
    rows = []
    for feature in source_layer:
        name = str(feature.GetField(config.DISTRICT_FIELD)).strip()
        geometry = feature.GetGeometryRef().Clone()
        geometry.Transform(conversion)
        memory = ogr.GetDriverByName('MEM').CreateDataSource('')
        area = memory.CreateLayer('district', srs=target_srs, geom_type=ogr.wkbUnknown)
        item = ogr.Feature(area.GetLayerDefn())
        item.SetGeometry(geometry)
        area.CreateFeature(item)
        mask_ds = gdal.GetDriverByName('MEM').Create('', width, height, 1, gdal.GDT_Byte)
        mask_ds.SetGeoTransform(transform)
        mask_ds.SetProjection(projection)
        mask_ds.GetRasterBand(1).Fill(0)
        if gdal.RasterizeLayer(mask_ds, [1], area, burn_values=[1]) != 0:
            raise RuntimeError(f'Cannot rasterize district: {name}')
        inside = mask_ds.ReadAsArray().astype(bool)
        cells = inside & valid
        if not cells.any():
            raise ValueError(f'No common valid raster cells in district: {name}')
        row = {'district': name, 'suit_mean': round(float(score[cells].mean()), 6),
               'valid_pixels': int(cells.sum())}
        for key in config.CRITERIA:
            row[key] = round(float(np.nanmean(layers[key][inside])), 6)
        rows.append(row)
    if len({row['district'] for row in rows}) != len(rows):
        raise ValueError('Duplicate district names in boundaries')
    unmatched = [row['district'] for row in rows
                 if config.NAME_MAP.get(row['district'], row['district']) not in config.GOVT_DATA]
    if unmatched:
        raise ValueError(f'Districts without government records: {unmatched}')
    rows.sort(key=lambda row: row['district'])
    with (output / f'{state}_Suitability_ByDistrict_{year}.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['district', 'suit_mean', 'valid_pixels'], extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    columns = [key + f'_{year}' if key in config.YEARLY_LAYERS else key for key in config.CRITERIA]
    with (output / 'per_layer_district_means.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['District'] + columns)
        writer.writerows([[row['district']] + [row[key] for key in config.CRITERIA] for row in rows])
    old_argv = sys.argv[:]
    sys.argv = ['spearman_validate.py', str(year)]
    try:
        with (output / 'validation.txt').open('w') as log, contextlib.redirect_stdout(log):
            runpy.run_path(str(pipeline / 'spearman_validate.py'), run_name='__main__')
    finally:
        sys.argv = old_argv
    print((output / 'validation.txt').read_text())
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import geopandas as gpd
    districts = gpd.read_file(config.DISTRICT_PATH).to_crs(projection)
    fig, ax = plt.subplots(figsize=(10, 8))
    image = ax.imshow(np.ma.masked_invalid(score), extent=(bounds[0], bounds[2], bounds[1], bounds[3]), origin='upper',
                      cmap='YlOrRd', vmin=0, vmax=1, interpolation='nearest')
    districts.boundary.plot(ax=ax, color='#444444', linewidth=0.55)
    ax.set_title(f'{state} | Malaria environmental suitability | {year}\nExisting AHP model; regenerated from source rasters')
    ax.set_xlabel('Longitude' if target_srs.IsGeographic() else 'Easting')
    ax.set_ylabel('Latitude' if target_srs.IsGeographic() else 'Northing')
    fig.colorbar(image, ax=ax, label='Relative suitability (0-1)')
    fig.text(0.5, 0.015, 'Not reported case incidence or infection probability. Blank areas lack complete input coverage.',
             ha='center', fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(output / 'suitability.png', dpi=160)
    plt.close(fig)
    summary = {row['district']: row['suit_mean'] for row in rows}
    districts['suit_mean'] = districts[config.DISTRICT_FIELD].str.strip().map(summary)
    districts.to_crs('EPSG:4326').to_file(output / 'district_suitability.geojson', driver='GeoJSON')
    manifest = {'status': 'completed', 'backend': 'GDAL', 'state': state, 'year': year,
                'disease': 'malaria', 'python': platform.python_version(), 'gdal': gdal.VersionInfo(),
                'district_rows': len(rows), 'unmatched_districts': unmatched,
                'grid': {'width': width, 'height': height, 'geotransform': transform},
                'ahp_consistency_ratio': cr, 'weights': dict(zip(config.CRITERIA, rounded.tolist())),
                'valid_cells': int(valid.sum()),
                'score_range': [float(score[valid].min()), float(score[valid].max())],
                'inputs': {key: str(path.relative_to(root)) for key, path in files.items()},
                'resampling': 'nearest neighbor onto the LST grid',
                'warp_error_threshold': 0,
                'source_overviews': 'disabled; sample original raster values',
                'zonal_method': 'pixel centers; requires every input valid for suitability',
                'limitation': 'Same weighted formula; raster grid and zonal method may differ from historical QGIS outputs. Not independent scientific validation.'}
    (output / 'run.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'RUN COMPLETE\nMap: {output / "suitability.png"}\nOutputs: {output}')
    return 0
