"""Build GeoJSON district layers for the suitability outlook (7 states) and 2026 forecast (16 states).

Joins data/suitability_outlook/district_outlook.csv, data/predictor/forecast_2026/forecast_2026.csv,
and data/predictor/forecast_2026/forecast_2026_excluded.csv to data/boundaries/india-districts/output.shp
by boundary_objectid (= shapefile objectid).

  python3 scripts/build_next_year_layers.py --help
  python3 scripts/build_next_year_layers.py --dry-run
  python3 scripts/build_next_year_layers.py
"""
import argparse
import csv
import json
from pathlib import Path
import sys

from osgeo import ogr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.v2 import inputs  # noqa: E402

OUTLOOK_STATES = ('MadhyaPradesh', 'Jharkhand', 'Maharashtra', 'Karnataka', 'Kerala', 'Odisha', 'Chhattisgarh')
OUTLOOK_DIR = ROOT / 'data' / 'suitability_outlook'
FORECAST_DIR = ROOT / 'data' / 'predictor' / 'forecast_2026'


def _load_boundary_polygons():
    """Return {objectid: (statename, distname, geometry_dict)} from the national district shapefile."""
    source = ogr.Open(str(inputs.BOUNDARY))
    layer = source.GetLayer()
    if layer.GetSpatialRef().GetAuthorityCode(None) != '4326':
        raise ValueError('Expected EPSG:4326 national district boundary')
    polygons = {}
    for feature in layer:
        oid = int(feature['objectid'])
        polygons[oid] = (
            feature['statename'].strip(),
            feature['distname'].strip(),
            json.loads(feature.GetGeometryRef().ExportToJson(options=['COORDINATE_PRECISION=5'])),  # 5 decimals = about 1 m
        )
    return polygons


def build_outlook_collections(polygons=None, outlook_dir=None):
    """Build one GeoJSON FeatureCollection dict per outlook state."""
    if polygons is None:
        polygons = _load_boundary_polygons()
    source_dir = Path(outlook_dir) if outlook_dir is not None else OUTLOOK_DIR
    rows_by_state = {state: {} for state in OUTLOOK_STATES}
    with (source_dir / 'district_outlook.csv').open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            state = row['state']
            if state in rows_by_state:
                rows_by_state[state][int(row['boundary_objectid'])] = row

    collections = {}
    for state in OUTLOOK_STATES:
        boundary_state, _, expected_count = inputs.STATES[state]
        state_rows = rows_by_state[state]
        if len(state_rows) != expected_count:
            raise ValueError(f'{state}: expected {expected_count} outlook rows, found {len(state_rows)}')
        features = []
        for oid, (statename, distname, geometry) in polygons.items():
            if statename != boundary_state:
                continue
            row = state_rows.pop(oid)
            if row['district'] != distname:
                raise ValueError(f'{state}: district mismatch for objectid {oid}: {row["district"]} != {distname}')
            properties = {
                'district': distname,
                'state': boundary_state,
                'boundary_objectid': oid,
                'expected_score': float(row['expected_score']) if row['expected_score'] else None,
                'lowest_year': float(row['lowest_year']) if row['lowest_year'] else None,
                'highest_year': float(row['highest_year']) if row['highest_year'] else None,
                'rank_in_state': int(row['rank_in_state']) if row['rank_in_state'] else None,
                'below_90_percent_any_year': row['below_90_percent_any_year'] == 'True',
                'method': row['method'],
                'note': row['note'],
            }
            features.append({'type': 'Feature', 'properties': properties, 'geometry': geometry})
        if state_rows or len(features) != expected_count:
            raise ValueError(f'{state}: outlook boundary join incomplete')
        collections[state] = {'type': 'FeatureCollection', 'features': features}
    return collections


def _add_rank_in_state(features):
    """Add api_rank_in_state (0 to 1): the place of a unit's forecast API among the units of its own state.

    Mid-rank: (units below + half of the units equal) / units, so tied units share one value. A union unit counts
    once. None when every unit of the state has the same value (no ranking is possible). The rank is only for
    colouring a map inside one state; it says nothing about size or about other states."""
    values = {}
    for f in features:
        p = f['properties']
        values[(p['state'], p['boundary_objectid'])] = p['forecast_api']
    by_state = {}
    for (state, _), api in values.items():
        by_state.setdefault(state, []).append(api)
    for f in features:
        p = f['properties']
        group = by_state[p['state']]
        if max(group) == min(group):
            p['api_rank_in_state'] = None
            continue
        below = sum(v < p['forecast_api'] for v in group)
        equal = sum(v == p['forecast_api'] for v in group)
        p['api_rank_in_state'] = round((below + 0.5 * equal) / len(group), 4)


def build_forecast_collections(polygons=None):
    """Build GeoJSON FeatureCollections for forecast_2026.csv and forecast_2026_excluded.csv."""
    if polygons is None:
        polygons = _load_boundary_polygons()

    forecast_features = []
    seen_forecast_oids = set()
    with (FORECAST_DIR / 'forecast_2026.csv').open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            raw_id = row['boundary_objectid'].strip()
            ids = [int(part) for part in raw_id.split(';')]
            union_note = (
                f'Union unit joined to every polygon ({raw_id}: {row["unit"]})'
                if len(ids) > 1 else ''
            )
            for position, oid in enumerate(ids):
                if oid not in polygons:
                    raise ValueError(f'Forecast boundary_objectid {oid} missing from {inputs.BOUNDARY}')
                if oid in seen_forecast_oids:
                    raise ValueError(f'Duplicate forecast polygon objectid {oid}')
                seen_forecast_oids.add(oid)
                _, _, geometry = polygons[oid]
                properties = {
                    'state': row['state'],
                    'unit': row['unit'],
                    'boundary_objectid': raw_id,
                    'polygon_objectid': oid,
                    'outcome_type': row['outcome_type'],
                    'api_2025': float(row['api_2025']),
                    'forecast_api': float(row['forecast_api']),
                    'lower_api': float(row['lower_api']),
                    'upper_api': float(row['upper_api']),
                    'expected_cases_point': float(row['expected_cases_point']),
                    'expected_cases_lower': float(row['expected_cases_lower']),
                    'expected_cases_upper': float(row['expected_cases_upper']),
                    'population_000': float(row['population_000']),
                    'population_basis': row['population_basis'],
                    'flags': row['flags'],
                    'state_lower_api': float(row['state_lower_api']) if row['state_lower_api'] else None,
                    'state_upper_api': float(row['state_upper_api']) if row['state_upper_api'] else None,
                    'method': row['method'],
                    'model_note': row['model_note'],
                    'union_note': union_note,
                    # A union unit carries the same unit values on every polygon. Sum expected cases only where
                    # counted_once = 1, or the cases of a union unit are counted once per polygon.
                    'counted_once': 1 if position == 0 else 0,
                }
                forecast_features.append({'type': 'Feature', 'properties': properties, 'geometry': geometry})

    _add_rank_in_state(forecast_features)

    excluded_features = []
    unallocated_units = []
    seen_excluded_oids = set()
    with (FORECAST_DIR / 'forecast_2026_excluded.csv').open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            raw_id = row['boundary_objectid'].strip()
            if not raw_id:
                unallocated_units.append((row['state'], row['unit'], row['kind'], row['reason']))
                continue
            for oid in (int(part) for part in raw_id.split(';')):
                if oid not in polygons:
                    raise ValueError(f'Excluded boundary_objectid {oid} missing from {inputs.BOUNDARY}')
                if oid in seen_forecast_oids or oid in seen_excluded_oids:
                    raise ValueError(f'Excluded polygon {oid} overlaps another feature')
                seen_excluded_oids.add(oid)
                _, _, geometry = polygons[oid]
                properties = {
                    'state': row['state'],
                    'unit': row['unit'],
                    'boundary_objectid': raw_id,
                    'polygon_objectid': oid,
                    'kind': row['kind'],
                    'reason': row['reason'],
                    'model_note': row['model_note'],
                }
                excluded_features.append({'type': 'Feature', 'properties': properties, 'geometry': geometry})

    return (
        {'type': 'FeatureCollection', 'features': forecast_features},
        {'type': 'FeatureCollection', 'features': excluded_features},
        unallocated_units,
    )


def write_all(output_dir, outlook_dir=None):
    """Write outlook and forecast GeoJSON files under output_dir (maps/interactive)."""
    polygons = _load_boundary_polygons()
    outlook_out = output_dir / 'suitability-outlook'
    outlook_out.mkdir(parents=True, exist_ok=True)
    outlook_paths = {}
    for state, collection in build_outlook_collections(polygons, outlook_dir=outlook_dir).items():
        path = outlook_out / f'{state}-outlook.geojson'
        path.write_text(json.dumps(collection, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
        outlook_paths[state] = path

    forecast_dir = output_dir / 'forecast-2026'
    forecast_dir.mkdir(parents=True, exist_ok=True)
    forecast_fc, excluded_fc, unallocated = build_forecast_collections(polygons)
    forecast_path = forecast_dir / 'forecast-2026.geojson'
    excluded_path = forecast_dir / 'forecast-2026-excluded.geojson'
    forecast_path.write_text(json.dumps(forecast_fc, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    excluded_path.write_text(json.dumps(excluded_fc, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    return outlook_paths, forecast_path, excluded_path, unallocated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='Validate joins without writing GeoJSON files')
    parser.add_argument('--out', type=Path, default=ROOT / 'maps' / 'interactive', help='Output directory')
    parser.add_argument('--outlook-dir', type=Path, default=OUTLOOK_DIR,
                        help='Suitability outlook directory (default: data/suitability_outlook)')
    args = parser.parse_args()
    if args.dry_run:
        polygons = _load_boundary_polygons()
        outlook = build_outlook_collections(polygons, outlook_dir=args.outlook_dir)
        forecast_fc, excluded_fc, unallocated = build_forecast_collections(polygons)
        print(f'DRY RUN outlook: {len(outlook)} states, {sum(len(c["features"]) for c in outlook.values())} polygons')
        print(f'DRY RUN forecast: {len(forecast_fc["features"])} forecast polygons, '
              f'{len(excluded_fc["features"])} excluded polygons, {len(unallocated)} unallocated rows')
        return 0
    outlook_paths, forecast_path, excluded_path, unallocated = write_all(args.out, outlook_dir=args.outlook_dir)
    print(f'Wrote {len(outlook_paths)} outlook GeoJSONs, {forecast_path.name}, {excluded_path.name} '
          f'({len(unallocated)} unallocated excluded rows have no boundary polygon)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
