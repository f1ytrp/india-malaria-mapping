"""Check a real GDAL run against native input pixels and exported district values."""
from pathlib import Path
import csv
import json
import math
import sys

import numpy as np
from osgeo import gdal

ROOT = Path(__file__).resolve().parents[1]


def main():
    gdal.UseExceptions()
    folder = Path(sys.argv[1]).resolve()
    metadata = json.loads((folder / 'run.json').read_text())
    assert metadata['status'] == 'completed' and metadata['backend'] == 'GDAL'
    raster = gdal.Open(str(folder / f'{metadata["state"]}_Suitability_AHP_2023.tif'))
    values = raster.ReadAsArray()
    valid = values != raster.GetRasterBand(1).GetNoDataValue()
    assert valid.sum() == metadata['valid_cells']
    assert np.isfinite(values[valid]).all()
    assert values[valid].min() >= 0 and values[valid].max() <= 1.001
    # Independent point sampling: read one native pixel per criterion directly.
    # Do not use the GDAL Warp calculation from the model implementation.
    indices = np.argwhere(valid)
    samples = indices[np.linspace(0, len(indices) - 1, 25, dtype=int)]
    transform = raster.GetGeoTransform()
    expected = np.zeros(len(samples))
    for key, source_path in metadata['inputs'].items():
        source = gdal.Open(str(ROOT / source_path))
        assert source.GetProjection() == raster.GetProjection(), 'Test supports matching source CRS only'
        inverse = gdal.InvGeoTransform(source.GetGeoTransform())
        for i, (row, col) in enumerate(samples):
            x, y = gdal.ApplyGeoTransform(transform, float(col) + 0.5, float(row) + 0.5)
            source_x, source_y = gdal.ApplyGeoTransform(inverse, x, y)
            # Exact pixel edges can round just below an integer in the inverse transform.
            if abs(source_x - round(source_x)) < 1e-8:
                source_x = round(source_x)
            if abs(source_y - round(source_y)) < 1e-8:
                source_y = round(source_y)
            native = float(source.ReadAsArray(math.floor(source_x), math.floor(source_y), 1, 1)[0, 0])
            expected[i] += native * metadata['weights'][key]
    actual = np.array([values[row, col] for row, col in samples])
    np.testing.assert_allclose(actual, expected, rtol=1e-6, atol=1e-7)
    with (folder / f'{metadata["state"]}_Suitability_ByDistrict_2023.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == metadata['district_rows']
    assert all(int(row['valid_pixels']) > 0 for row in rows)
    features = json.loads((folder / 'district_suitability.geojson').read_text())['features']
    lookup = {row['district']: float(row['suit_mean']) for row in rows}
    assert len(features) == len(rows)
    for feature in features:
        name = feature['properties']['dtname'].strip()
        assert feature['properties']['suit_mean'] == lookup[name]
    stats = json.loads((folder / 'validation.json').read_text())
    assert stats['matched_districts'] == len(rows)
    assert stats['ir']['n'] + len(stats['excluded_ir_districts']) == len(rows)
    if metadata['state'] == 'HimachalPradesh':
        assert stats['ir']['n'] == 11 and stats['api']['n'] == 12
        assert stats['ir']['rho'] is not None
        assert stats['excluded_ir_districts'] == ['Lahul & Spiti']
    for metric in ('ir', 'api'):
        assert stats[metric]['rho'] is None or math.isfinite(stats[metric]['rho'])
    assert (folder / 'suitability.png').stat().st_size > 10000
    print(f'PASS: 25 native pixel calculations; {len(rows)} district joins; raster, map and statistics outputs')


if __name__ == '__main__':
    main()
