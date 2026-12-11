"""Pilot evaluation (method file, section 5). The state comes from the manifest of the run. Two stages, in this order:

  select   compares the candidates with the 2022 and 2023 API only and
           writes selection.json. It cannot read a 2024 or 2025 value.
  holdout  needs selection.json. It reports 2024 and 2025 for every candidate
           and for the baseline (last year's API). It selects nothing.

Usage:
  /usr/bin/python scripts/pilot/evaluate.py select  --run runs/<State>-malaria-pilot-<stamp>
  /usr/bin/python scripts/pilot/evaluate.py holdout --run runs/<State>-malaria-pilot-<stamp>
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT / 'scripts' / 'observations', Path(__file__).resolve().parent):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import observations as obs     # noqa: E402  (read only: table reader and the state-total row type)
import jharkhand as jh         # noqa: E402
import stats                   # noqa: E402

TABLES = {2022: 'data/observations/malaria_ncvbdc_2022_2024.csv', 2023: 'data/observations/malaria_ncvbdc_2022_2024.csv',
          2024: 'data/observations/malaria_ncvbdc_2022_2024.csv', 2025: 'data/observations/malaria_ncvbdc_2025.csv'}
CROSSWALK = ROOT / 'data' / 'observations' / 'crosswalk' / 'crosswalk.csv'
ORDER = ('OLD', 'C+', 'C-')          # least change from the old method first (section 5.3)
MARGIN = 0.05
SELECTION_FILE, HOLDOUT_FILE = 'selection.json', 'holdout.json'


def layer():
    """The checked MAL-MAP layer of the state."""
    return ROOT / 'maps' / 'interactive' / f'{jh.state_registry.get(jh.STATE).slug}-malaria-observations.geojson'


def order():
    """The candidates of the state, least change from the old method first."""
    return tuple(c for c in ORDER if c in jh.CANDIDATES)


# ---------------- selection rule ----------------
def pick(means, candidates=ORDER):
    """Section 5.3, literal reading. Returns (candidate, reason).

    Highest mean wins. If the best and the second best are within 0.05 (0.05
    counts as within), the one of these two that changes least wins.
    """
    if any(not np.isfinite(means[c]) for c in candidates):
        raise ValueError(f'A correlation is undefined: {means}')
    ranked = sorted(candidates, key=lambda c: (-means[c], ORDER.index(c)))
    if len(ranked) == 1:
        return ranked[0], f'{ranked[0]} is the only candidate'
    best, second = ranked[0], ranked[1]
    if round(means[best] - means[second], 10) <= MARGIN:
        chosen = min((best, second), key=ORDER.index)
        return chosen, (f'the two best ({best} {means[best]:.4f}, {second} {means[second]:.4f}) are within '
                        f'{MARGIN}; {chosen} changes least from the old method')
    return best, f'{best} has the highest mean ({means[best]:.4f}); the next ({second} {means[second]:.4f}) is more than {MARGIN} lower'


def pick_wider(means, candidates=ORDER):
    """Other reading, for information: first in the order among ALL candidates within 0.05 of the best."""
    top = max(means[c] for c in candidates)
    return next(c for c in ORDER if c in candidates and round(top - means[c], 10) <= MARGIN)


# ---------------- outcomes ----------------
def load_outcomes(years, run):
    """{year: {objectid: record}} for the requested years only.

    Refuses 2024 and 2025 until the run has selection.json (leakage guard).
    Primary outcome: indigenous API = indigenous cases / population (thousands)
    used by the MAL-MAP layer after the D5 rules. Secondary: indigenous cases
    per 1,000 tests examined. A missing value stays None. Reporting units that
    the crosswalk puts in one polygon are added (a missing part makes the sum
    missing); only a state with jh.ADDED_UNITS may have them.
    """
    years = tuple(years)
    if set(years) & set(jh.HOLDOUT_YEARS) and not (Path(run) / SELECTION_FILE).is_file():
        raise PermissionError('2024 and 2025 outcomes are closed until selection.json is written (method file 5.2).')
    features = json.loads(layer().read_text())['features']
    rules = {(r['source_id'], r['source_unit_name']): r['boundary_objectid']
             for r in jh.read_csv(CROSSWALK) if r['source_state'] == jh.NAME and r['unit_type'] == 'district'}

    def add(table, objectid, value):
        table[objectid] = value if objectid not in table else (
            None if value is None or table[objectid] is None else table[objectid] + value)
    out = {}
    for year in years:
        source = f'ncvbdc_malaria_{year}'
        tests, cases, people, seen = {}, {}, {}, set()
        for row in obs.read(ROOT / TABLES[year]):
            if row['state'] != jh.NAME or row['source_id'] != source or row['unit_type'] == obs.TOTAL_TYPE:
                continue
            if row['source_unit_name'] in seen:
                raise ValueError(f'{year}: the reporting unit {row["source_unit_name"]} has two rows')
            seen.add(row['source_unit_name'])
            objectid = int(rules[(source, row['source_unit_name'])])
            if objectid in tests and not jh.ADDED_UNITS:
                raise ValueError(f'{year}: two reporting units map to polygon {objectid}')
            add(tests, objectid, int(row['tests_examined']) if row['tests_examined'] != '' else None)
            add(cases, objectid, int(row['indigenous_cases']) if row['indigenous_cases'] != '' else None)
            thousands = {'thousand persons': 1, 'persons': 1000}[row['population_unit']]
            add(people, objectid, float(row['population']) / thousands if row['population'] != '' else None)
        records = {}
        for feature in features:
            p = feature['properties']
            objectid = int(p['boundary_objectid'])
            indigenous, used = p[f'indigenous_cases_{year}'], p[f'population_000_{year}']
            if indigenous != cases[objectid]:
                raise ValueError(f'{year} {p["district"]}: layer indigenous cases differ from the observation table')
            if p[f'population_000_source_{year}'] is None or people[objectid] is None \
                    or abs(p[f'population_000_source_{year}'] - people[objectid]) > 1e-6:
                raise ValueError(f'{year} {p["district"]}: layer source population differs from the observation table')
            api = indigenous / used if indigenous is not None and used else None
            layer_api = p[f'api_{year}']          # total cases per 1,000, 4 significant digits
            total = p[f'total_cases_{year}']      # checks the population used, also where cases were imported
            total_api = total / used if total is not None and used else None
            if (total_api is None) != (layer_api is None):
                raise ValueError(f'{year} {p["district"]}: API availability differs from the layer')
            if total_api is not None and abs(total_api - layer_api) > 5.1e-4 * abs(total_api):
                raise ValueError(f'{year} {p["district"]}: API {total_api} differs from the layer value {layer_api}')
            examined = tests[objectid]
            records[objectid] = {
                'district': p['district'], 'indigenous_cases': indigenous, 'population_000': used,
                'tests_examined': examined, 'api': api,
                'slide_rate': indigenous / examined * 1000 if indigenous is not None and examined else None,
                'flags': p[f'flags_{year}'],
            }
        if len(records) != jh.DISTRICTS or set(records) != set(tests):
            raise ValueError(f'{year}: expected {jh.DISTRICTS} districts joined to the polygons, got {len(records)}')
        out[year] = records
    return out


def score_table(path):
    """{(candidate, year): {objectid: district mean score}} from a district score CSV."""
    table = {}
    for row in jh.read_csv(path):
        table.setdefault((row['candidate'], int(row['year'])), {})[int(row['objectid'])] = float(row['score_mean'])
    return table


def columns(*maps):
    """Districts with a value in every map, as aligned arrays. Returns (ids, arrays, left out ids)."""
    ids = sorted(set.intersection(*(set(m) for m in maps)))
    keep = [i for i in ids if all(m[i] is not None and np.isfinite(m[i]) for m in maps)]
    return keep, [np.array([m[i] for i in keep], dtype='float64') for m in maps], [i for i in ids if i not in keep]


def field(records, name):
    return {objectid: record[name] for objectid, record in records.items()}


def correlation(score, outcome, names):
    """Spearman with its bootstrap interval; districts with a missing value are left out and listed."""
    ids, (x, y), left_out = columns(score, outcome)
    low, high, used = stats.interval(stats.spearman, [x, y], stats.resample_indices(len(ids)))
    return {'rho': stats.spearman(x, y), 'ci95': [low, high], 'n': len(ids), 'resamples_used': used,
            'left_out': [names[i] for i in left_out]}


def selection_numbers(scores, outcomes, names):
    table = {c: {str(y): correlation(scores[(c, y)], field(outcomes[y], 'api'), names) for y in jh.SELECTION_YEARS}
             for c in order()}
    means = {c: float(np.mean([table[c][str(y)]['rho'] for y in jh.SELECTION_YEARS])) for c in order()}
    return table, means


# ---------------- stage: select ----------------
def select(run):
    target = run / SELECTION_FILE
    if target.exists() or (run / HOLDOUT_FILE).exists():
        # Also closed when only holdout.json is left: the hold-out years of this run were opened.
        raise FileExistsError(f'{run} has a selection or a hold-out record. The selection is made once per run.')
    names = {int(r['objectid']): r['district'] for r in jh.read_csv(run / 'district_scores.csv')}
    outcomes = load_outcomes(jh.SELECTION_YEARS, run)          # 2022 and 2023 only
    table, means = selection_numbers(score_table(run / 'district_scores.csv'), outcomes, names)
    overall, reason = pick(means, order())
    corrected, corrected_reason = pick(means, order()[1:])
    sensitivity = {}
    for variant in ('nearest', 'zero_fill'):
        _, variant_means = selection_numbers(score_table(run / 'sensitivity' / f'district_scores_{variant}.csv'),
                                             outcomes, names)
        sensitivity[variant] = {'mean_rho': variant_means, 'rule_would_select': pick(variant_means, order())[0],
                                'rule_would_select_corrected': pick(variant_means, order()[1:])[0]}
    result = {
        'written_utc': jh.now(),
        'statement': 'This file was written before any 2024 or 2025 outcome value was read. '
                     'The loader refuses those years until this file exists.',
        'rule': 'Method file 5.3: Spearman rho of the district score with the 2022 API and with the 2023 API; '
                'highest mean of the two; if the two best are within 0.05, the one that changes least '
                f'({", then ".join(order())}).',
        'outcome': 'indigenous API, cases per 1,000 population (NCVBDC population, D5 rules)',
        'years': list(jh.SELECTION_YEARS),
        'rho': table,
        'mean_rho': means,
        'selected': overall, 'reason': reason,
        'selected_corrected': corrected, 'selected_corrected_reason': corrected_reason,
        'wider_reading_for_information': pick_wider(means, order()),
        'context_baseline_2023': correlation(field(outcomes[2022], 'api'), field(outcomes[2023], 'api'), names),
        'sensitivity_for_information': sensitivity,
        'district_scores_sha256': jh.sha256(run / 'district_scores.csv'),
        'manifest_sha256': jh.sha256(run / 'manifest.json'),
        'code': {name: jh.sha256(Path(__file__).resolve().parent / name) for name in ('evaluate.py', 'stats.py')},
        'bootstrap': {'resamples': stats.RESAMPLES, 'seed': stats.SEED, 'interval': '95% percentile'},
    }
    target.write_text(json.dumps(result, indent=2) + '\n')
    print(f'SELECTION WRITTEN {result["written_utc"]}: {target}')
    print(f'  Spearman rho, district score against indigenous API (95% interval), n = {len(names)}')
    for c in order():
        parts = [f'{y}: {table[c][str(y)]["rho"]:+.4f} ({table[c][str(y)]["ci95"][0]:+.2f} to {table[c][str(y)]["ci95"][1]:+.2f})'
                 for y in jh.SELECTION_YEARS]
        print(f'  {c:3s} {"; ".join(parts)}; mean {means[c]:+.4f}; left out: '
              f'{sorted(set(sum((table[c][str(y)]["left_out"] for y in jh.SELECTION_YEARS), [])))}')
    print(f'  SELECTED: {overall}. Reason: {reason}')
    print(f'  Selected corrected candidate: {corrected}. Reason: {corrected_reason}')
    print(f'  Wider reading (information only) would select: {result["wider_reading_for_information"]}')
    base = result['context_baseline_2023']
    print(f'  Context: 2022 API against 2023 API: rho {base["rho"]:+.4f} ({base["ci95"][0]:+.2f} to {base["ci95"][1]:+.2f})')
    for variant, numbers in sensitivity.items():
        text = ', '.join(f'{c} {numbers["mean_rho"][c]:+.4f}' for c in order())
        print(f'  Sensitivity {variant} (information only): mean rho {text}; rule would select {numbers["rule_would_select"]}')
    return result


# ---------------- stage: holdout ----------------
def holdout(run):
    target = run / HOLDOUT_FILE
    if target.exists():
        raise FileExistsError(f'{target} exists.')
    selection = json.loads((run / SELECTION_FILE).read_text())       # must exist
    if selection['district_scores_sha256'] != jh.sha256(run / 'district_scores.csv'):
        raise ValueError('district_scores.csv changed after the selection was written.')
    names = {int(r['objectid']): r['district'] for r in jh.read_csv(run / 'district_scores.csv')}
    if not set(jh.HOTSPOTS) <= set(names.values()):
        raise ValueError('A hotspot district name is not in the boundary names.')
    scores = score_table(run / 'district_scores.csv')
    outcomes = load_outcomes(jh.YEARS, run)
    result = {'written_utc': jh.now(), 'selection_written_utc': selection['written_utc'],
              'selection_sha256': jh.sha256(run / SELECTION_FILE),
              'selected': selection['selected'], 'selected_corrected': selection['selected_corrected'],
              'code': {name: jh.sha256(Path(__file__).resolve().parent / name) for name in ('evaluate.py', 'stats.py')},
              'outcomes': {'api': 'indigenous cases per 1,000 population',
                           'slide_rate': 'indigenous cases per 1,000 tests examined (slides + RDT)'},
              'bootstrap': {'resamples': stats.RESAMPLES, 'seed': stats.SEED, 'interval': '95% percentile'},
              'years': {}}
    rows, district_rows = [], []
    for year in jh.HOLDOUT_YEARS:
        api, rate = field(outcomes[year], 'api'), field(outcomes[year], 'slide_rate')
        previous = field(outcomes[year - 1], 'api')
        base = {'api': correlation(previous, api, names), 'slide_rate': correlation(previous, rate, names)}
        ids, (p, a), _ = columns(previous, api)
        base['top_quarter_mean_api'], base['bottom_quarter_mean_api'], base['quarter_size'] = stats.quarter_means(p, a)
        entry = {'baseline_previous_year_api': base, 'candidates': {}}
        rows.append({'year': year, 'score': f'baseline: {year - 1} API', 'n': base['api']['n'],
                     'rho_api': base['api']['rho'], 'rho_api_low': base['api']['ci95'][0], 'rho_api_high': base['api']['ci95'][1],
                     'rho_slide_rate': base['slide_rate']['rho'], 'rho_slide_low': base['slide_rate']['ci95'][0],
                     'rho_slide_high': base['slide_rate']['ci95'][1],
                     'partial_rho_api_given_previous': '', 'partial_low': '', 'partial_high': '',
                     'top_quarter_mean_api': base['top_quarter_mean_api'],
                     'bottom_quarter_mean_api': base['bottom_quarter_mean_api'],
                     'rho_minus_baseline': '', 'difference_low': '', 'difference_high': ''})
        for candidate in order():
            score = scores[(candidate, year)]
            ids, (s, a, p), left_out = columns(score, api, previous)
            indices = stats.resample_indices(len(ids))
            partial = stats.partial_spearman(s, a, p)
            partial_ci = stats.interval(stats.partial_spearman, [s, a, p], indices)

            def difference(x, y, z):
                return stats.spearman(x, y) - stats.spearman(z, y)
            gap, gap_ci = difference(s, a, p), stats.interval(difference, [s, a, p], indices)
            top, bottom, size = stats.quarter_means(s, a)
            everyone = sorted(score)        # all districts, also one with a missing outcome
            ranks = dict(zip((names[i] for i in everyone),
                             stats.descending_ranks([score[i] for i in everyone]).tolist()))
            record = {
                'api': correlation(score, api, names), 'slide_rate': correlation(score, rate, names),
                'partial_api_given_previous_api': {'rho': partial, 'ci95': list(partial_ci[:2]), 'n': len(ids),
                                                   'resamples_used': partial_ci[2],
                                                   'left_out': [names[i] for i in left_out]},
                'top_quarter_mean_api': top, 'bottom_quarter_mean_api': bottom, 'quarter_size': size,
                'extra_rho_minus_baseline': {'difference': gap, 'ci95': list(gap_ci[:2])},
            }
            if jh.HOTSPOTS:
                record[f'hotspot_ranks_of_{len(names)}'] = {name: ranks.get(name) for name in jh.HOTSPOTS}
            entry['candidates'][candidate] = record
            rows.append({'year': year, 'score': candidate, 'n': record['api']['n'],
                         'rho_api': record['api']['rho'], 'rho_api_low': record['api']['ci95'][0],
                         'rho_api_high': record['api']['ci95'][1],
                         'rho_slide_rate': record['slide_rate']['rho'], 'rho_slide_low': record['slide_rate']['ci95'][0],
                         'rho_slide_high': record['slide_rate']['ci95'][1],
                         'partial_rho_api_given_previous': partial, 'partial_low': partial_ci[0], 'partial_high': partial_ci[1],
                         'top_quarter_mean_api': top, 'bottom_quarter_mean_api': bottom,
                         'rho_minus_baseline': gap, 'difference_low': gap_ci[0], 'difference_high': gap_ci[1]})
        result['years'][str(year)] = entry
        for objectid in sorted(names, key=names.get):
            record = outcomes[year][objectid]
            district_rows.append({
                'year': year, 'objectid': objectid, 'district': names[objectid],
                **{f'score_{jh.TAG[c]}': scores[(c, year)][objectid] for c in order()},
                'indigenous_cases': record['indigenous_cases'], 'population_000': record['population_000'],
                'tests_examined': record['tests_examined'],
                'api': None if record['api'] is None else round(record['api'], 6),
                'slide_rate': None if record['slide_rate'] is None else round(record['slide_rate'], 6),
                'previous_year_api': None if previous[objectid] is None else round(previous[objectid], 6),
                **({'ramasamy_2025_hotspot': 'yes' if names[objectid] in jh.HOTSPOTS else ''} if jh.HOTSPOTS else {}),
            })
    target.write_text(json.dumps(result, indent=2) + '\n')
    jh.write_csv(run / 'holdout_summary.csv',
                 [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()} for row in rows])
    jh.write_csv(run / 'holdout_districts.csv', district_rows)
    print(f'HOLD-OUT WRITTEN {result["written_utc"]} (selection written {selection["written_utc"]}): {target}')
    for year in jh.HOLDOUT_YEARS:
        entry = result['years'][str(year)]
        base = entry['baseline_previous_year_api']
        print(f'\n  {year}, n = {base["api"]["n"]} districts')
        print(f'  {"score":22s} {"rho API (95%)":26s} {"rho slide rate (95%)":26s} {"partial | last year":26s} '
              f'{"top / bottom quarter API":26s} rho - baseline (95%)')

        def cell(value, ci):
            return f'{value:+.3f} ({ci[0]:+.2f} to {ci[1]:+.2f})'
        print(f'  {"baseline " + str(year - 1) + " API":22s} {cell(base["api"]["rho"], base["api"]["ci95"]):26s} '
              f'{cell(base["slide_rate"]["rho"], base["slide_rate"]["ci95"]):26s} {"":26s} '
              f'{base["top_quarter_mean_api"]:.3f} / {base["bottom_quarter_mean_api"]:.3f}')
        for candidate in order():
            r = entry['candidates'][candidate]
            part = r['partial_api_given_previous_api']
            gap = r['extra_rho_minus_baseline']
            quarters = f'{r["top_quarter_mean_api"]:.3f} / {r["bottom_quarter_mean_api"]:.3f}'
            print(f'  {candidate:22s} {cell(r["api"]["rho"], r["api"]["ci95"]):26s} '
                  f'{cell(r["slide_rate"]["rho"], r["slide_rate"]["ci95"]):26s} {cell(part["rho"], part["ci95"]):26s} '
                  f'{quarters:26s} {cell(gap["difference"], gap["ci95"])}')
        for candidate in order() if jh.HOTSPOTS else ():
            ranks = entry['candidates'][candidate][f'hotspot_ranks_of_{len(names)}']
            print(f'  hotspot ranks on {candidate} (1 = highest score of {len(names)}): '
                  + ', '.join(f'{name} {rank}' for name, rank in ranks.items()))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=('select', 'holdout'))
    parser.add_argument('--run', type=Path, required=True)
    args = parser.parse_args()
    jh.use_run(args.run)
    {'select': select, 'holdout': holdout}[args.stage](args.run.resolve())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
