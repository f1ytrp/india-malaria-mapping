"""Publish checked V2-H rasters and district means for Odisha and Chhattisgarh and merge into manifest.json.

Reuses scripts.v2.publish_v2h without editing it (it is a hashed file in the V2 freeze).

WARNING: `scripts/v2/publish_v2h.py` rebuilds manifest.json from an empty dict. If you rerun it, run this script
afterwards; otherwise the Odisha and Chhattisgarh entries are missing from the manifest.

  python3 -m scripts.v2.publish_v2h_transfer --help
  python3 -m scripts.v2.publish_v2h_transfer --dry-run
  python3 -m scripts.v2.publish_v2h_transfer
"""
import argparse
import json

from osgeo import gdal

from scripts.v2 import publish_v2h
from scripts.v2.select import V2H_RUNS

STATES = ('Odisha', 'Chhattisgarh')


def dry_run():
    """Validate source runs and district joins without writing files."""
    gdal.UseExceptions()
    manifest_path = publish_v2h.FOLDER / 'manifest.json'
    if not manifest_path.is_file():
        raise FileNotFoundError(f'Missing existing manifest: {manifest_path}')
    existing = json.loads(manifest_path.read_text())
    for state in STATES:
        for year in publish_v2h.YEARS:
            run = V2H_RUNS / f'{state}-{year}'
            if json.loads((run / 'checks.json').read_text())['status'] != 'pass':
                raise ValueError(f'{run}: V2-H checks did not pass')
            source = gdal.Open(str(run / 'v2h.tif'))
            if source.GetRasterBand(1).GetDescription() != 'combined':
                raise ValueError(f'{run}: band 1 is not the combined score')
        features = publish_v2h.district_features(state)
        print(f'DRY RUN {state}: 4 rasters pass; {len(features["features"])} district features ready')
    print(f'DRY RUN: would merge 10 entries into {manifest_path} (keeping {len(existing)} existing entries)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='Validate runs and district joins without writing')
    args = parser.parse_args()
    if args.dry_run:
        dry_run()
        return 0

    gdal.UseExceptions()
    manifest_path = publish_v2h.FOLDER / 'manifest.json'
    if not manifest_path.is_file():
        raise FileNotFoundError(f'Missing existing manifest: {manifest_path}')
    manifest = json.loads(manifest_path.read_text())
    existing_keys = {k for k in manifest if not k.startswith(('Odisha-', 'Chhattisgarh-'))}
    before = {k: manifest[k] for k in existing_keys}

    added = {}
    for state in STATES:
        for year in publish_v2h.YEARS:
            publish_v2h.publish_raster(state, year, added)
        features = publish_v2h.district_features(state)
        path = publish_v2h.FOLDER / f'{state}-district-suitability.geojson'
        path.write_text(json.dumps(features, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
        added[path.name] = {'sha256': publish_v2h.digest(path)}
        print(f'{state}: 4 rasters equal the checked runs; {len(features["features"])} district features')

    manifest.update(added)
    for k, v in before.items():
        if manifest[k] != v:
            raise AssertionError(f'Existing manifest entry changed unexpectedly: {k}')
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Merged {len(added)} entries into {manifest_path}; kept {len(before)} existing entries unchanged')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
