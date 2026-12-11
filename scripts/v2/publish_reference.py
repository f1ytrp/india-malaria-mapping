"""Publish checked V1 rasters and district summaries beside the QGIS projects."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil

from osgeo import ogr

from scripts.v2 import inputs
from scripts.v2.reference import STATES, YEARS


def district_features(state, run):
    """Join model scores to the same boundary IDs and names used in the build."""
    name, _, count = inputs.STATES[state]
    with (run / 'districts.csv').open(newline='') as handle:
        rows = list(csv.DictReader(handle))
    scores = {(int(row['objectid']), int(row['year'])): row for row in rows}
    if len(rows) != len(scores) or len(scores) != count * len(YEARS):
        raise ValueError(f'{state}: unexpected district/year count')

    source = ogr.Open(str(inputs.BOUNDARY))
    districts = source.GetLayer()
    if districts.GetSpatialRef().GetAuthorityCode(None) != '4326':
        raise ValueError('Expected WGS84 district boundaries')
    districts.SetAttributeFilter(f"statename = '{name}'")
    features = []
    for district in districts:
        objectid, label = district['objectid'], district['distname'].strip()
        properties = {'district': label, 'state': name, 'boundary_objectid': objectid}
        for year in YEARS:
            row = scores.pop((objectid, year))
            if row['state'] != name or row['district'] != label:
                raise ValueError(f'{state}: district name does not match boundary ID {objectid}')
            coverage = float(row['coverage'])
            score = float(row['score_mean']) if row['score_mean'] else None
            if not 0 <= coverage <= 1 or (score is not None and not 0 <= score <= 1):
                raise ValueError(f'{label} {year}: score or coverage outside 0–1')
            properties[f'old_{year}'] = score
            properties[f'coverage_pct_{year}'] = coverage * 100
            properties[f'flag_{year}'] = 'Coverage below 90%' if coverage < 0.90 else None
        features.append({'type': 'Feature', 'properties': properties,
                         'geometry': json.loads(district.GetGeometryRef().ExportToJson())})
    if scores or len(features) != count:
        raise ValueError(f'{state}: district boundaries do not match the score table')
    return {'type': 'FeatureCollection', 'features': features}


def publish(run):
    output = inputs.ROOT / 'maps' / 'interactive' / 'malaria-v1-reference'
    output.mkdir(exist_ok=True)
    for state in STATES:
        directory = run / state
        report = json.loads((directory / 'checks.json').read_text())
        for year in YEARS:
            record = report['years'][str(year)]
            source = directory / f'{state}-{year}-V1-OLD.tif'
            path = output / source.name
            if sha256(source.read_bytes()).hexdigest() != record['sha256']:
                raise ValueError(f'{source} differs from the checked run')
            if not path.exists() or sha256(path.read_bytes()).hexdigest() != record['sha256']:
                shutil.copyfile(source, path)
        features = district_features(state, directory)
        (output / f'{state}-district-suitability.geojson').write_text(
            json.dumps(features, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
        print(f'{state}: 4 checked rasters and {len(features["features"])} district features')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    publish(parser.parse_args().run)


if __name__ == '__main__':
    main()
