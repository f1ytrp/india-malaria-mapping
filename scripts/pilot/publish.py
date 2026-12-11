"""Publish one finished pilot run. The state comes from the manifest of the run.

  /usr/bin/python scripts/pilot/publish.py --run runs/<State>-malaria-pilot-<stamp>

Needs selection.json and holdout.json in the run folder. Writes (<state> = jharkhand, madhya-pradesh):
  maps/interactive/<state>-pilot-malaria-<year>-<old|corrected>.tif   8 score rasters
  maps/interactive/<state>-pilot-districts.geojson                     district means, coverage, reported API
  maps/interactive/<state>-pilot-notes.json                            layer list, notes, colour limits, file hashes
  states/<State name>/results/malaria-pilot/                           the small tables and records of the run
scripts/build_qgis_atlas.py reads the notes file and adds the group of the
state. It does not read runs/.
"""
import argparse
import json
import math
from pathlib import Path
import shutil
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import core               # noqa: E402
import evaluate           # noqa: E402
import jharkhand as jh    # noqa: E402

ATLAS = ROOT / 'maps' / 'interactive'
DISPLAY_YEARS = (2025, 2024, 2023, 2022)
DISTRICT_CLASS_WIDTH = 0.025      # district means differ little: narrow classes, one colour each
SMALL_FILES = ('manifest.json', 'selection.json', 'holdout.json', 'holdout_summary.csv', 'holdout_districts.csv',
               'district_scores.csv', 'per_layer_district_means.csv', 'qa.json', 'bihar_regression.json',
               'population_check_worldpop.csv', 'sensitivity/district_scores_nearest.csv',
               'sensitivity/district_scores_zero_fill.csv')


def slug():
    return jh.state_registry.get(jh.STATE).slug


def results():
    return ROOT / 'states' / jh.NAME / 'results' / 'malaria-pilot'


def notes_name():
    return f'{slug()}-pilot-notes.json'


def districts_name():
    return f'{slug()}-pilot-districts.geojson'


def file_name(year, method):
    return f'{slug()}-pilot-malaria-{year}-{method}.tif'


def limits(values, step):
    """Common display limits: 1st to 99th percentile, rounded outward to the step."""
    low, high = np.percentile(values, [1, 99])
    return math.floor(low / step) * step, math.ceil(high / step) * step


def population_check(run, outcomes):
    """Decision D5 sanity check: WorldPop R2025A district sums against the NCVBDC population. Changes nothing."""
    grid = jh.reference_grid()
    zone, names = jh.district_zones(grid)
    rows = []
    for year in jh.YEARS:
        mean, valid, _ = core.block_mean(jh.source('population'), f'pop_r2025a_{year}', grid, lambda v: v)
        persons = np.where(valid > 0, mean * valid, 0.0)
        for objectid in sorted(names, key=names.get):
            worldpop = float(persons[zone == objectid].sum())
            ncvbdc = outcomes[year][objectid]['population_000'] * 1000
            rows.append({'year': year, 'objectid': objectid, 'district': names[objectid],
                         'worldpop_r2025a_persons': round(worldpop), 'ncvbdc_population_persons': round(ncvbdc),
                         'ratio': round(worldpop / ncvbdc, 4)})
    jh.write_csv(run / 'population_check_worldpop.csv', rows)


def facts(run, selection, holdout, corrected, scores):
    """The numbers and conditions behind the sentences of the layer notes.

    'weak' = every score interval includes zero and last year's API is better in every test. Then the
    notes use the fixed Jharkhand reading. Otherwise reading() writes the sentence from the intervals.
    """
    rows = jh.read_csv(run / 'district_scores.csv')

    def share(candidate):
        part = [r for r in rows if r['candidate'] == candidate]
        return sum(int(r['valid_cells']) for r in part) / sum(int(r['cells_inside']) for r in part)
    for year in jh.YEARS if 'C-' in jh.CANDIDATES else ():
        ids = sorted(scores[('C+', year)])
        plus = evaluate.stats.descending_ranks([scores[('C+', year)][i] for i in ids])
        minus = evaluate.stats.descending_ranks([scores[('C-', year)][i] for i in ids])
        if list(plus) != list(minus):
            raise ValueError('C+ and C- no longer rank the districts identically: rewrite the layer notes.')
    weak = True
    for year in jh.HOLDOUT_YEARS:
        entry = holdout['years'][str(year)]['candidates']
        for candidate in ('OLD', corrected):
            low, high = entry[candidate]['api']['ci95']
            gap_high = entry[candidate]['extra_rho_minus_baseline']['ci95'][1]
            weak = weak and low < 0 < high and gap_high < 0
    if not weak and jh.STATE == 'Jharkhand':
        raise ValueError('The fixed Jharkhand reading sentence is not true for this run: rewrite the layer notes.')
    return {'coverage_old': share('OLD'), 'coverage_corrected': share(corrected), 'weak': weak}


def reading(holdout, corrected):
    """The reading of a run that is not 'weak', written from its intervals only."""
    parts, behind, extra = [], True, []
    for label, candidate in (('Old method', 'OLD'), ('Corrected method', corrected)):
        words = []
        for year in jh.HOLDOUT_YEARS:
            record = holdout['years'][str(year)]['candidates'][candidate]
            low, high = record['api']['ci95']
            words.append(f'{year} the interval ' + ('includes zero' if low < 0 < high else
                                                    f'is above zero, but the link is weak ({record["api"]["rho"]:+.2f})'
                                                    if low >= 0 and record['api']['rho'] < 0.5 else
                                                    'is above zero' if low >= 0 else 'is below zero'))
            behind = behind and record['extra_rho_minus_baseline']['ci95'][1] < 0
            low, high = record['partial_api_given_previous_api']['ci95']
            if not low < 0 < high:
                extra.append(f'{label.lower()} {year}')
        parts.append(f'{label}: in ' + ', in '.join(words) + '.')
    parts.append('After last year\'s API is removed, no interval excludes zero: no score adds detectable information '
                 'to last year\'s API.' if not extra else
                 'After last year\'s API is removed, the interval excludes zero for: ' + ', '.join(extra) + '.')
    parts.append('Last year\'s API is a better guide than either score in both years (the interval of the difference '
                 'is below zero).' if behind else
                 'The interval of (score correlation - last-year correlation) does not exclude zero in every test.')
    return ('Reading: an interval that includes zero shows no clear link; an interval below zero means that '
            'districts with a higher score reported less malaria. ' + ' '.join(parts)
            + ' The score is not a tested predictor of cases. Results are shown as they are.'
            + (f' Label: {jh.VERSION_NOTE}.' if jh.VERSION_NOTE else ''))


def sentence(record):
    return f'{record["rho"]:+.2f} ({record["ci95"][0]:+.2f} to {record["ci95"][1]:+.2f})'


def publish(run):
    selection = json.loads((run / 'selection.json').read_text())
    holdout = json.loads((run / 'holdout.json').read_text())
    if holdout['selection_sha256'] != jh.sha256(run / 'selection.json'):
        raise ValueError('holdout.json does not belong to this selection.json')
    corrected = selection['selected_corrected']
    methods = {'old': 'OLD', 'corrected': corrected}
    scores = evaluate.score_table(run / 'district_scores.csv')
    coverage = {(r['candidate'], int(r['year']), int(r['objectid'])): float(r['coverage'])
                for r in jh.read_csv(run / 'district_scores.csv')}
    outcomes = evaluate.load_outcomes(jh.YEARS, run)
    checked = facts(run, selection, holdout, corrected, scores)
    population_check(run, outcomes)
    if not (run / 'bihar_regression.json').is_file():
        raise FileNotFoundError(f'Run first: /usr/bin/python scripts/pilot/bihar_check.py --out {run}/bihar_regression.json')
    ATLAS.mkdir(parents=True, exist_ok=True)

    # 1. rasters
    pooled, hashes = [], {}
    for year in DISPLAY_YEARS:
        for method, candidate in methods.items():
            source = run / 'scores' / jh.raster_name(candidate, year)
            target = ATLAS / file_name(year, method)
            shutil.copyfile(source, target)
            hashes[target.name] = jh.sha256(target)
            values, _ = core.read_tif(target)
            pooled.append(values[np.isfinite(values)])
    raster_low, raster_high = limits(np.concatenate(pooled), 0.05)

    # 2. district layer: geometry of the checked MAL-MAP layer, joined by boundary_objectid
    features = []
    for feature in json.loads(evaluate.layer().read_text())['features']:
        objectid = int(feature['properties']['boundary_objectid'])
        properties = {'district': feature['properties']['district'], 'state': jh.NAME, 'boundary_objectid': objectid}
        for year in jh.YEARS:
            record = outcomes[year][objectid]
            for method, candidate in methods.items():
                properties[f'{method}_{year}'] = round(scores[(candidate, year)][objectid], 4)
                share = coverage[(candidate, year, objectid)]
                properties[f'coverage_pct_{method}_{year}'] = round(100 * share, 1)
            properties[f'flag_{year}'] = ('corrected method: under 90% of cells have a score'
                                         if coverage[(corrected, year, objectid)] < jh.COVERAGE_FLAG else None)
            properties[f'api_{year}'] = None if record['api'] is None else float(f'{record["api"]:.4g}')
            properties[f'slide_rate_{year}'] = (None if record['slide_rate'] is None
                                                else float(f'{record["slide_rate"]:.4g}'))
            properties[f'indigenous_cases_{year}'] = record['indigenous_cases']
        features.append({'type': 'Feature', 'properties': properties, 'geometry': feature['geometry']})
    if len(features) != jh.DISTRICTS:
        raise ValueError(f'Expected {jh.DISTRICTS} districts')
    districts = districts_name()
    with (ATLAS / districts).open('w', encoding='utf-8') as stream:
        json.dump({'type': 'FeatureCollection', 'features': features}, stream, ensure_ascii=False)
        stream.write('\n')
    hashes[districts] = jh.sha256(ATLAS / districts)
    means = [f['properties'][f'{m}_{y}'] for f in features for m in methods for y in jh.YEARS]
    district_low = round(math.floor(min(means) / DISTRICT_CLASS_WIDTH) * DISTRICT_CLASS_WIDTH, 3)
    district_high = round(math.ceil(max(means) / DISTRICT_CLASS_WIDTH) * DISTRICT_CLASS_WIDTH, 3)

    # 3. notes
    flagged = sorted(f['properties']['district'] for f in features if f['properties']['flag_2024'])
    rho = selection['mean_rho']
    common = [
        'What this is: relative environmental suitability for malaria, 0 to 1, from nine map layers and fixed '
        'weights. It is NOT a case count, NOT a forecast and NOT a probability of infection.',
        f'Selection (2022 and 2023 only, written {selection["written_utc"]} before 2024 and 2025 were opened): mean '
        'rank correlation with the reported API: ' + ', '.join(f'{c} {rho[c]:+.3f}' for c in evaluate.order()) + '. '
        f'The rule selected {selection["selected"]}. The corrected score shown here is {corrected}. '
        + ('C+ and C- rank the districts identically, so the pilot cannot say which population direction is right.'
           if 'C-' in jh.CANDIDATES else
           'C- (reversed population) was not run, so this run does not test the population direction.'),
    ]
    for year in jh.HOLDOUT_YEARS:
        entry = holdout['years'][str(year)]
        old, new = entry['candidates']['OLD'], entry['candidates'][corrected]
        common.append(
            f'Hold-out result {year}, rank correlation with the reported API (95% interval, {old["api"]["n"]} districts): '
            f'old method {sentence(old["api"])}; corrected method {sentence(new["api"])}; '
            f'last year\'s API alone {sentence(entry["baseline_previous_year_api"]["api"])}. '
            f'After last year\'s API is removed: old {sentence(old["partial_api_given_previous_api"])}; '
            f'corrected {sentence(new["partial_api_given_previous_api"])}.')
    common.append('Reading: neither score ranks the districts like the reported malaria rates. Every score interval '
                  'includes zero. Last year\'s API is a far better guide. Weak results are shown as they are.'
                  if checked['weak'] else reading(holdout, corrected))
    common += jh.PUBLISH['limits']
    common += [
        f'No data: a cell needs a value in all nine layers. A missing value is never scored as 0. The old method has '
        f'a score in {100 * checked["coverage_old"]:.1f}% of the {jh.NAME} cells. The corrected method has a score in '
        f'{100 * checked["coverage_corrected"]:.1f}%: WorldPop R2025A has no value where it maps no settlement. Districts under 90% for the corrected method ({len(flagged)}): '
        f'{", ".join(flagged)}.',
        f'Colours: the same limits for all layers of this group ({raster_low:.2f} to {raster_high:.2f} for cells, '
        f'{district_low:.3f} to {district_high:.3f} for district means), so old and corrected can be compared. '
        'They are not comparable with the six other state models (other weights).',
        'Grid: 1 km. The 30 m elevation and 100 m population scores are averaged inside each 1 km cell. '
        'District mean = mean of the valid cells whose centre is in the district.',
        f'Method: {jh.PUBLISH["method"]}. Run notes and tables: '
        f'{results().relative_to(ROOT)}/. Run: {run.name}.',
    ]
    method_text = {
        'old': 'OLD method: the documented nine-layer rules (day land-surface temperature, calendar year, trapezoid '
               '18/22/30/35 C; static WorldPop 2020 population).',
        'corrected': f'CORRECTED method ({corrected}): the same layers and weights, with two changes: 2 m air temperature, '
                     'June to September, trapezoid 18/24/28/32 C; year-matched WorldPop R2025A population'
                     + (' in the old direction.' if corrected == 'C+' else ' in the reversed direction.'),
    }
    label = {'old': 'OLD method', 'corrected': f'CORRECTED method ({corrected})'}
    layers = []
    for year in DISPLAY_YEARS:
        for kind in ('raster', 'district'):
            for method in methods:
                held = 'hold-out year' if year in jh.HOLDOUT_YEARS else 'selection year'
                first = (f'{jh.NAME} malaria pilot, {year} ({held}). {method_text[method]} '
                         + ('Layer: score of each 1 km cell.' if kind == 'raster' else
                            'Layer: district mean score. Use Identify Features or the map tip to read the score, '
                            'the share of cells with a score and the reported API.'))
                layers.append({
                    'kind': kind, 'year': year, 'method': method,
                    'title': f'{jh.PUBLISH["title"]} | {year} | {label[method]} | '
                             + ('suitability score, 1 km' if kind == 'raster' else 'district mean score')
                             + (f' | {jh.VERSION_NOTE}' if jh.VERSION_NOTE else ''),
                    'file': file_name(year, method) if kind == 'raster' else districts,
                    'field': None if kind == 'raster' else f'{method}_{year}',
                    'notes': [first] + ([f'Label: {jh.VERSION_NOTE}.'] if jh.VERSION_NOTE else []) + common,
                })
    notes = {
        'group': jh.PUBLISH['group'], 'run': run.name, 'published_utc': jh.now(),
        'summary': f'The group {jh.PUBLISH["group"]} shows an old and a corrected suitability '
                   'score for 2022-2025 on one colour scale. '
                   + ('Its held-out test (2024, 2025) found no clear link '
                      'between either score and reported district malaria; read the layer notes. ' if checked['weak'] else
                      'Its held-out test (2024, 2025) is reported in the layer notes; the score is not a tested '
                      'predictor of cases. '),
        **({'outline': jh.PUBLISH['outline']} if 'outline' in jh.PUBLISH else {}),
        **({'label': jh.VERSION_NOTE} if jh.VERSION_NOTE else {}),
        'selected': selection['selected'], 'selected_corrected': corrected,
        'selection_written_utc': selection['written_utc'], 'holdout_written_utc': holdout['written_utc'],
        'raster_limits': [round(raster_low, 2), round(raster_high, 2)],
        'district_limits': [district_low, district_high], 'district_class_width': DISTRICT_CLASS_WIDTH,
        'features': len(features), 'flagged_districts_corrected': flagged,
        'files_sha256': hashes, 'layers': layers,
    }
    (ATLAS / notes_name()).write_text(json.dumps(notes, indent=1, ensure_ascii=False) + '\n')

    # 4. small tables beside the run notes
    RESULTS = results()
    RESULTS.mkdir(parents=True, exist_ok=True)
    for name in SMALL_FILES:
        target = RESULTS / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(run / name, target)
    print(f'PUBLISHED {run.name}: {len(hashes) - 1} rasters and {districts} in maps/interactive/; '
          f'{len(layers)} layer definitions; cell colour limits {notes["raster_limits"]}, district limits '
          f'{notes["district_limits"]}; {len(SMALL_FILES)} tables in {RESULTS.relative_to(ROOT)}/')
    return notes


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--run', type=Path, required=True)
    run = parser.parse_args().run.resolve()
    jh.use_run(run)
    publish(run)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
