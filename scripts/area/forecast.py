"""Join the frozen 2026 forecast (persistence of the 2025 rate) to districts by boundary objectid. Nothing is computed."""
import csv

from scripts.v2 import inputs

FORECAST_DIR = inputs.ROOT / 'data' / 'predictor' / 'forecast_2026'
FORECAST = FORECAST_DIR / 'forecast_2026.csv'
EXCLUDED = FORECAST_DIR / 'forecast_2026_excluded.csv'
NO_STATE = 'no 2026 forecast for this state'
FIELDS = ('forecast_status', 'forecast_unit', 'api_2025', 'forecast_api', 'lower_api', 'upper_api',
          'expected_cases_point', 'expected_cases_lower', 'expected_cases_upper', 'forecast_flags', 'forecast_note')


def split_ids(text):
    """Polygon objectids of a unit: boundary_objectid holds one id, or several joined by ';' for a union unit."""
    return [int(part) for part in text.strip().split(';') if part.strip()]


def load(forecast=FORECAST, excluded=EXCLUDED):
    """(forecast rows, excluded rows) as {polygon objectid: row}; a row also gets 'ids', the ids of its unit."""
    tables = []
    for path in (forecast, excluded):
        by_id = {}
        with open(path, newline='', encoding='utf-8') as handle:
            for row in csv.DictReader(handle):
                ids = split_ids(row['boundary_objectid'])      # an excluded row can have no polygon: no ids
                for oid in ids:
                    if oid in by_id:
                        raise ValueError(f'{path.name}: polygon {oid} appears in two units')
                    by_id[oid] = dict(row, ids=ids)
        tables.append(by_id)
    if set(tables[0]) & set(tables[1]):
        raise ValueError('A polygon is in both the forecast and the excluded table')
    return tuple(tables)


def join(objectid, state_objectids, tables):
    """The forecast columns (FIELDS) of one district.

    state_objectids = all polygon ids of the district's state. When the state has no row in either table the note
    says so. A district of a covered state that is in neither table is not given a value."""
    forecast, excluded = tables
    out = dict.fromkeys(FIELDS, '')
    if objectid in forecast:
        row = forecast[objectid]
        out.update(forecast_status='forecast', forecast_unit=row['unit'], forecast_flags=row['flags'],
                   forecast_note=f"{row['method']}: last year's rate with an empirical 80% range, not a mechanistic model")
        for name in FIELDS[2:9]:
            out[name] = row[name]
        if len(row['ids']) > 1:
            out['forecast_note'] += (f"; union unit {row['unit']} (polygons {';'.join(map(str, row['ids']))}): "
                                     'the values are for the whole unit, repeated on each polygon; do not add them')
    elif objectid in excluded:
        row = excluded[objectid]
        out.update(forecast_status='excluded', forecast_unit=row['unit'], forecast_note=row['reason'])
        if len(row['ids']) > 1:
            out['forecast_note'] += f"; union unit {row['unit']} (polygons {';'.join(map(str, row['ids']))})"
    else:
        covered = any(oid in forecast or oid in excluded for oid in state_objectids)
        out.update(forecast_status='none',
                   forecast_note=('this district is in neither 2026 forecast table, although other districts of its state are'
                                  if covered else NO_STATE))
    return out
