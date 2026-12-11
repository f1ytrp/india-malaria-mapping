"""Publish the V2-H map packs of runs/area-shared/ beside the QGIS project.

  /usr/bin/python -m scripts.publish_area_shared

The packs were built by `scripts.area` for states outside the V2-H test (work item B19, 11 December 2026).
For each state and year: band 1 (combined score) of scores/<year>/v2h.tif becomes
maps/interactive/malaria-v2h-more/<Key>-<year>-V2H.tif. One <Key>-district-suitability.geojson per state
holds v2h_<year>, coverage_pct_<year> and flag_<year>, in the same form as maps/interactive/malaria-v2h/.
The suitability outlook (mean and spread of the yearly scores, scripts/v2/outlook.py functions) goes to
maps/interactive/suitability-outlook-more/, in the same form as the outlook of the seven V2-H states.
"""
import csv
import json
import math

import numpy as np

from osgeo import gdal, ogr

from scripts.newyear import publish_v2h_raster, sha256
from scripts.v2 import inputs, outlook

PACKS = inputs.ROOT / 'runs' / 'area-shared'
FOLDER = inputs.ROOT / 'maps' / 'interactive' / 'malaria-v2h-more'
OUTLOOK_FOLDER = inputs.ROOT / 'maps' / 'interactive' / 'suitability-outlook-more'
YEARS = (2022, 2023, 2024, 2025)
# State key (folder in runs/area-shared/) and its name in the boundary file.
STATES = {'UttarPradesh': 'Uttar Pradesh', 'Bihar': 'Bihar', 'Rajasthan': 'Rajasthan', 'Haryana': 'Haryana',
          'Punjab': 'Punjab', 'HimachalPradesh': 'Himachal Pradesh', 'Uttarakhand': 'Uttarakhand'}


def district_features(key, statename, years=YEARS, packs=PACKS):
    """District outlines of one state with the yearly district means of its pack."""
    rows = {}
    for year in years:
        with (packs / key / 'scores' / str(year) / 'districts.csv').open(newline='', encoding='utf-8') as handle:
            for row in csv.DictReader(handle):
                if (int(row['objectid']), year) in rows:
                    raise ValueError(f'{key} {year}: duplicate objectid {row["objectid"]}')
                rows[(int(row['objectid']), year)] = row
    source = ogr.Open(str(inputs.BOUNDARY))
    layer = source.GetLayer()
    layer.SetAttributeFilter(f"statename = '{statename}'")
    features = []
    for district in layer:
        objectid, label = district['objectid'], district['distname'].strip()
        properties = {'district': label, 'state': statename, 'boundary_objectid': objectid}
        for year in years:
            row = rows.pop((objectid, year), None)
            if row is None:
                raise ValueError(f'{key} {year}: no score row for boundary ID {objectid} ({label})')
            if row['district'] != label:
                raise ValueError(f'{key}: district name does not match boundary ID {objectid}')
            coverage = float(row['area_coverage']) if row['area_coverage'] else 0.0
            score = float(row['combined_area_mean']) if row['combined_area_mean'] else None
            if not 0 <= coverage <= 1 or (score is not None and not 0 <= score <= 1):
                raise ValueError(f'{label} {year}: score or coverage outside 0-1')
            properties[f'v2h_{year}'] = score
            properties[f'coverage_pct_{year}'] = coverage * 100
            properties[f'flag_{year}'] = 'Coverage below 90%' if row['below_90_percent'] == 'True' else None
        features.append({'type': 'Feature', 'properties': properties,
                         'geometry': json.loads(district.GetGeometryRef().ExportToJson())})
    if rows or not features:
        raise ValueError(f'{key}: score rows without a boundary district: {sorted(rows)[:5]}')
    return {'type': 'FeatureCollection', 'features': features}


def pack_run_dir(state, year, packs=PACKS):
    return packs / state / 'scores' / str(year)


def outlook_features(key, statename, years=YEARS, packs=PACKS):
    """District outlook of one state (outlook.district_outlook) joined to the boundary outlines."""
    table = outlook.read_districts(key, years, run_dir=lambda s, y: pack_run_dir(s, y, packs))
    rows = {int(row['boundary_objectid']): row for row in outlook.district_outlook(key, table, years)}
    source = ogr.Open(str(inputs.BOUNDARY))
    layer = source.GetLayer()
    layer.SetAttributeFilter(f"statename = '{statename}'")
    features = []
    for district in layer:
        objectid, label = district['objectid'], district['distname'].strip()
        row = rows.pop(objectid, None)
        if row is None or row['district'] != label:
            raise ValueError(f'{key}: no outlook row for boundary ID {objectid} ({label})')
        properties = {'district': label, 'state': statename, 'boundary_objectid': objectid}
        for name in ('expected_score', 'lowest_year', 'highest_year'):
            properties[name] = None if math.isnan(row[name]) else row[name]
        properties['rank_in_state'] = row['rank_in_state'] or None
        properties['below_90_percent_any_year'] = row['below_90_percent_any_year']
        properties['method'], properties['note'] = row['method'], row['note']
        features.append({'type': 'Feature', 'properties': properties,
                         'geometry': json.loads(district.GetGeometryRef().ExportToJson(
                             options=['COORDINATE_PRECISION=5']))})
    if rows or not features:
        raise ValueError(f'{key}: outlook rows without a boundary district: {sorted(rows)[:5]}')
    return {'type': 'FeatureCollection', 'features': features}


def publish_outlook(key, statename, manifest, years=YEARS):
    """Expected score and spread rasters plus the district outlook GeoJSON of one state."""
    scores, grid = outlook.load_state(key, years, run_dir=pack_run_dir)
    mean, spread, partial = outlook.climatology([scores[year] for year in years])
    for name, values in (('expected-score', mean), ('score-spread', spread)):
        path = OUTLOOK_FOLDER / f'{key}-{name}.tif'
        outlook.write_raster(path, values, grid)
        manifest[path.name] = {'sha256': sha256(path)}
    path = OUTLOOK_FOLDER / f'{key}-outlook.geojson'
    features = outlook_features(key, statename, years)
    path.write_text(json.dumps(features, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    manifest[path.name] = {'sha256': sha256(path)}
    return int(np.isfinite(mean).sum()), partial, len(features['features'])


def main():
    gdal.UseExceptions()
    FOLDER.mkdir(exist_ok=True)
    manifest = {}
    for key, statename in STATES.items():
        for year in YEARS:
            publish_v2h_raster(key, year, PACKS / key / 'scores' / str(year), FOLDER, manifest)
        features = district_features(key, statename)
        path = FOLDER / f'{key}-district-suitability.geojson'
        path.write_text(json.dumps(features, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
        manifest[path.name] = {'sha256': sha256(path)}
        print(f'{key}: {len(YEARS)} rasters equal the pack; {len(features["features"])} district features')
    (FOLDER / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    OUTLOOK_FOLDER.mkdir(exist_ok=True)
    manifest = {}
    for key, statename in STATES.items():
        cells, partial, count = publish_outlook(key, statename, manifest)
        print(f'{key} outlook: {cells} cells with an expected score; {partial} cells valid in some years only '
              f'(left empty); {count} district features')
    (OUTLOOK_FOLDER / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    main()
