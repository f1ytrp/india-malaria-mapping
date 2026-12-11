"""Build the map pack of one area: resolve, check exports, score, outlook, forecast, outputs."""
import shutil
import tempfile
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path

from scripts.area import forecast, gee_script, render, report, resolve, score
from scripts.v2 import inputs

OK, BUILD_FAILED, BAD_NAME, EXPORTS_MISSING = 0, 1, 2, 3
YEARS = (2022, 2023, 2024, 2025)
EARTH_ENGINE = 'earth_engine'


def resolve_area(state_query, district_query=None):
    """Area description: boundary state name, key, pixel box, district count and the district polygon if asked."""
    statename = resolve.resolve_state(state_query)
    key = resolve.state_key(statename)
    count = len(resolve.state_rows(statename))
    if key in inputs.STATES:
        name, box, expected = inputs.STATES[key]
        if (name, expected) != (statename, count):
            raise ValueError(f'{key}: inputs.STATES says {expected} districts in {name}; the boundary file has {count}')
    else:
        box = resolve.state_box(statename)
    district = resolve.resolve_district(statename, district_query) if district_query else None
    return {'state': statename, 'key': key, 'box': tuple(box), 'count': count, 'district': district,
            'known_state': key in inputs.STATES}


def export_status(key, years):
    """{task name: found file paths} for every export the years need."""
    return {name: gee_script.found_files(stem) for name, stem in gee_script.needed_exports(key, years).items()}


def planned_outputs(area, years):
    names = ['area_districts.csv', 'map.png', 'map.pdf', 'README.md', 'manifest.json',
             'outlook/expected-score.tif', 'outlook/score-spread.tif']
    for year in years:
        names += [f'scores/{year}/{n}' for n in ('v2h.tif', 'districts.csv', 'climate_filled_mask.tif', 'checks.json')]
        if not area['district']:
            names.append(f'scores/{year}/preview.png')
    return names


def output_problem(out):
    """Text when the output folder cannot be used, else None. A folder that holds only the earth_engine files this
    tool wrote in an earlier run is allowed."""
    if not out.exists():
        return None
    if not out.is_dir():
        return f'{out} exists and is not a folder'
    names = sorted(p.name for p in out.iterdir())
    if names and (names != [EARTH_ENGINE] or not out_earth_engine_is_ours(out / EARTH_ENGINE)):
        return f'{out} exists and is not empty'
    return None


def out_earth_engine_is_ours(folder):
    """True when the folder holds only the two files that write_earth_engine makes."""
    return folder.is_dir() and all(p.is_file() and (p.name == 'HOW_TO_EXPORT.md' or p.name.endswith('_v2_exports.js'))
                                   for p in folder.iterdir())


def describe(area, years, status):
    lines = [f"State: {area['state']} ({area['count']} districts), key {area['key']}"
             + ('' if area['known_state'] else ' (new key, not in inputs.STATES)'),
             f"Pixel box [xmin, ymin, xmax, ymax]: {list(area['box'])}"]
    if area['district']:
        d = area['district']
        lines.append(f"District: {d['district']} (objectid {d['objectid']}); scores come from the whole-state build")
    lines.append(f'Years: {report.year_label(years)}')
    lines.append('Earth Engine exports:')
    for name, paths in status.items():
        lines.append(f'  {name}: ' + (f'{len(paths)} file(s) found' if paths else 'MISSING'))
    return lines


def write_earth_engine(out, area, years, missing, command):
    folder = out / EARTH_ENGINE
    folder.mkdir(parents=True, exist_ok=True)
    key = area['key']
    (folder / f'{key}_v2_exports.js').write_text(gee_script.build_js(key, area['box'], missing))
    how = gee_script.build_how_to(key, area['box'], missing, command)
    (folder / 'HOW_TO_EXPORT.md').write_text(how)
    return folder, how


def run(area, years, out, command):
    """Whole pipeline. The pack is built in a staging folder next to out and renamed to out only on success.
    Returns an exit code."""
    key = area['key']
    status = export_status(key, years)
    missing = [name for name, paths in status.items() if not paths]
    problem = output_problem(out)
    if problem:
        print(problem)
        return BAD_NAME
    if missing:
        folder, how = write_earth_engine(out, area, years, missing, command)
        print(f'Exports missing for {key} ({len(missing)}): {", ".join(missing)}')
        print(f"Pixel box: {list(area['box'])}\n\n{how}\nFiles written in {folder}")
        return EXPORTS_MISSING
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f'.{out.name}-staging-', dir=out.parent))
    try:
        build_pack(area, years, stage, out, command, status)
    except Exception as exc:                  # any failure: keep the staging folder, leave out free
        print(f'{exc}' if isinstance(exc, score.BuildFailed) else f'Stopped. {type(exc).__name__}: {exc}')
        print(f'Staging folder kept: {stage}')
        return BUILD_FAILED
    shutil.rmtree(out / EARTH_ENGINE, ignore_errors=True)        # the files of an earlier run that found exports missing
    if out.exists():
        out.rmdir()                                              # empty by output_problem
    stage.rename(out)
    print(f'Pack written to {out}')
    return OK


def build_pack(area, years, out, final, command, status):
    """Write the whole pack into out (the staging folder). final = the path the pack will have."""
    key, statename = area['key'], area['state']
    scores_dir = out / 'scores'
    registration = nullcontext() if area['known_state'] else score.registered(key, statename, area['box'], area['count'])
    with registration:
        for year in years:
            score.score_year(key, year, scores_dir)
    if area['district']:
        score.mark_scope(scores_dir, years, f'whole state {statename}; district pack cropped afterwards')

    outlook_info = score.outlook_rasters(scores_dir, years, out / 'outlook')
    print(f'Outlook: {outlook_info}')
    if not outlook_info['cells_with_expected_score']:
        raise ValueError('No cell is valid in every chosen year, so the outlook is empty')
    year_rows = score.read_year_rows(scores_dir, years)
    table = score.outlook_table(year_rows)
    outlook_rows = {r['boundary_objectid']: r for r in score.district_outlook_rows(statename, table, list(years))}
    tables = forecast.load()
    state_ids = [r['objectid'] for r in resolve.state_rows(statename)]
    rows = []
    for polygon in resolve.state_rows(statename):
        oid = polygon['objectid']
        row = {'state': statename, 'state_key': key, 'boundary_objectid': oid, 'district': polygon['district']}
        for year in years:
            source = year_rows[year][str(oid)]
            row[f'v2h_combined_mean_{year}'] = source['combined_area_mean']
            row[f'valid_area_coverage_{year}'] = source['area_coverage']
            row[f'below_90_percent_{year}'] = source['below_90_percent']
        o = outlook_rows[str(oid)]
        row.update(outlook_expected_score=o['expected_score'], outlook_lowest_year_mean=o['lowest_year'],
                   outlook_highest_year_mean=o['highest_year'], rank_in_state=o['rank_in_state'],
                   below_90_percent_any_year=o['below_90_percent_any_year'])
        row.update(forecast.join(oid, state_ids, tables))
        late = [str(y) for y in years if year_rows[y][str(oid)]['below_90_percent'] == 'True']
        row['notes'] = f"below 90% valid area in {', '.join(late)}; not ranked" if late else ''
        rows.append(row)

    rasters = [out / 'outlook' / n for n in ('expected-score.tif', 'score-spread.tif')]
    rasters += [scores_dir / str(y) / n for y in years for n in ('v2h.tif', 'climate_filled_mask.tif')]
    if area['district']:
        oid = area['district']['objectid']
        keep = score.district_cells(scores_dir / str(years[0]) / 'v2h.tif', statename, oid)
        if not keep.any():
            raise ValueError(f"No cell centre inside {area['district']['district']}; the district is smaller than one cell")
        score.crop_to_district(rasters, keep)
        for year in years:
            score.keep_district_rows(scores_dir / str(year) / 'districts.csv', oid)
            (scores_dir / str(year) / 'preview.png').unlink()     # a whole-state picture
        rows = [r for r in rows if r['boundary_objectid'] == oid]

    now = datetime.now(timezone.utc)
    ctx = {'area': area, 'years': list(years), 'command': command, 'date': now.strftime('%Y-%m-%d'),
           'inputs': [*inputs_read(key, years, status)], 'final': final}
    report.write_districts(out / 'area_districts.csv', rows)
    title = resolve.area_title(statename, area['district'] and area['district']['district'])
    foot = [report.SOURCES, f"Made {now.strftime('%Y-%m-%d %H:%M UTC')} by scripts.area; pack folder {final.name}.",
            'Limits: ' + ' '.join(f'({i}) {t}' for i, t in enumerate(report.limits(years, statename), 1))]
    render.draw(out / 'map.png', out / 'map.pdf',
                {'title': title, 'years': list(years), 'expected': rasters[0], 'spread': rasters[1],
                 'newest': scores_dir / str(years[-1]) / 'v2h.tif', 'newest_year': years[-1], 'rows': rows,
                 'labels': 1 < len(rows) <= 20, 'footnote': foot})
    (out / 'README.md').write_text(report.readme(ctx))
    report.write_manifest(out, ctx)


def inputs_read(key, years, status):
    """Every file the run read: boundary files, export files, forecast tables."""
    boundary = [p for p in inputs.BOUNDARY.parent.iterdir() if p.stem == inputs.BOUNDARY.stem]
    exports = [p for paths in status.values() for p in paths]
    return [*boundary, *exports, forecast.FORECAST, forecast.EXCLUDED]
