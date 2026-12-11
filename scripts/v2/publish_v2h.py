"""Publish the checked V2-H rasters (combined score, band 1) and district means beside the QGIS projects.

  /usr/bin/python -m scripts.v2.publish_v2h
"""
import csv
from hashlib import sha256
import json

import numpy as np
from osgeo import gdal, ogr

from scripts.v2 import inputs
from scripts.v2.select import V2H_RUNS

STATES = ('MadhyaPradesh', 'Jharkhand', 'Maharashtra', 'Karnataka', 'Kerala')
YEARS = (2022, 2023, 2024, 2025)
FOLDER = inputs.ROOT / 'maps' / 'interactive' / 'malaria-v2h'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def publish_raster(state, year, manifest):
    run = V2H_RUNS / f'{state}-{year}'
    if json.loads((run / 'checks.json').read_text())['status'] != 'pass':
        raise ValueError(f'{run}: V2-H checks did not pass')
    source = gdal.Open(str(run / 'v2h.tif'))
    if source.GetRasterBand(1).GetDescription() != 'combined':
        raise ValueError(f'{run}: band 1 is not the combined score')
    target = FOLDER / f'{state}-{year}-V2H.tif'
    gdal.Translate(str(target), source, bandList=[1], creationOptions=['COMPRESS=LZW', 'TILED=YES'])
    copy = gdal.Open(str(target))
    a, b = source.GetRasterBand(1).ReadAsArray(), copy.GetRasterBand(1).ReadAsArray()
    if not np.array_equal(a, b, equal_nan=True) or copy.GetGeoTransform() != source.GetGeoTransform() \
            or copy.GetRasterBand(1).GetNoDataValue() != source.GetRasterBand(1).GetNoDataValue():
        raise ValueError(f'{target}: copy differs from the checked run')
    manifest[target.name] = {'source': str((run / 'v2h.tif').relative_to(inputs.ROOT)),
                             'source_sha256': digest(run / 'v2h.tif'), 'sha256': digest(target)}


def district_features(state):
    name, _, count = inputs.STATES[state]
    rows = {}
    for year in YEARS:
        with (V2H_RUNS / f'{state}-{year}' / 'districts.csv').open(newline='') as handle:
            for row in csv.DictReader(handle):
                rows[(int(row['objectid']), year)] = row
    source = ogr.Open(str(inputs.BOUNDARY))
    layer = source.GetLayer()
    layer.SetAttributeFilter(f"statename = '{name}'")
    features = []
    for district in layer:
        objectid, label = district['objectid'], district['distname'].strip()
        properties = {'district': label, 'state': name, 'boundary_objectid': objectid}
        for year in YEARS:
            row = rows.pop((objectid, year))
            if row['district'] != label:
                raise ValueError(f'{state}: district name does not match boundary ID {objectid}')
            coverage = float(row['area_coverage']) if row['area_coverage'] else 0.0
            score = float(row['combined_area_mean']) if row['combined_area_mean'] else None
            if not 0 <= coverage <= 1 or (score is not None and not 0 <= score <= 1):
                raise ValueError(f'{label} {year}: score or coverage outside 0-1')
            properties[f'v2h_{year}'] = score
            properties[f'coverage_pct_{year}'] = coverage * 100
            properties[f'flag_{year}'] = 'Coverage below 90%' if row['below_90_percent'] == 'True' else None
        features.append({'type': 'Feature', 'properties': properties,
                         'geometry': json.loads(district.GetGeometryRef().ExportToJson())})
    if rows or len(features) != count:
        raise ValueError(f'{state}: district boundaries do not match the score tables')
    return {'type': 'FeatureCollection', 'features': features}


def main():
    gdal.UseExceptions()
    FOLDER.mkdir(exist_ok=True)
    manifest = {}
    for state in STATES:
        for year in YEARS:
            publish_raster(state, year, manifest)
        features = district_features(state)
        path = FOLDER / f'{state}-district-suitability.geojson'
        path.write_text(json.dumps(features, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
        manifest[path.name] = {'sha256': digest(path)}
        print(f'{state}: 4 rasters equal the checked runs; {len(features["features"])} district features')
    (FOLDER / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    main()
