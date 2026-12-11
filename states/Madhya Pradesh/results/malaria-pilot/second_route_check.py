"""Second route for the Madhya Pradesh hold-out numbers: pandas and SciPy from the observation
tables and the crosswalk. It does not import scripts/pilot/. Run only after holdout.json exists."""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[4]
run = Path(sys.argv[1])
assert (run / 'holdout.json').is_file(), 'the hold-out is not open yet'
STATE = 'Madhya Pradesh'
SEEN = ['Tikamgarh', 'Shajapur', 'Hoshangabad', 'Rewa']        # run notes 1.1 and P11

cross = pd.read_csv(ROOT / 'data/observations/crosswalk/crosswalk.csv')
cross = cross[(cross.source_state == STATE) & (cross.unit_type == 'district')]
cross = cross.assign(boundary_objectid=cross.boundary_objectid.astype(int))     # the column is text in the file
tables = pd.concat([pd.read_csv(ROOT / 'data/observations/malaria_ncvbdc_2022_2024.csv'),
                    pd.read_csv(ROOT / 'data/observations/malaria_ncvbdc_2025.csv')])
tables = tables[(tables.state == STATE) & tables.source_id.str.startswith('ncvbdc_malaria_')]
tables = tables.merge(cross[['source_id', 'source_unit_name', 'boundary_objectid', 'boundary_distname']],
                      on=['source_id', 'source_unit_name'], how='inner')        # the state total row has no crosswalk row
tables['year'] = tables.source_id.str[-4:].astype(int)
tables['people_000'] = np.where(tables.population_unit == 'persons', tables.population / 1000, tables.population)
units = tables.groupby('year').size().to_dict()
polygon = tables.groupby(['year', 'boundary_objectid', 'boundary_distname'], as_index=False).agg(
    indigenous=('indigenous_cases', lambda s: s.sum(min_count=len(s))), tests=('tests_examined', lambda s: s.sum(min_count=len(s))),
    people_000=('people_000', lambda s: s.sum(min_count=len(s))), rows=('indigenous_cases', 'size'))
polygon['api'] = polygon.indigenous / polygon.people_000
polygon['slide'] = polygon.indigenous / polygon.tests * 1000
print('reporting units per year:', units, '; polygons per year:', polygon.groupby('year').size().to_dict())
print('polygons with more than one unit:', polygon[polygon.rows > 1][['year', 'boundary_distname', 'rows']].values.tolist())

scores = pd.read_csv(run / 'district_scores.csv')
record = json.loads((run / 'holdout.json').read_text())
worst = 0.0


def rho(a, b):
    return stats.spearmanr(a, b).statistic


def partial(x, y, z):
    """Correlation of the rank residuals of x and y after a linear fit on the ranks of z."""
    rx, ry, rz = (stats.rankdata(v) for v in (x, y, z))
    ex = rx - np.polyval(np.polyfit(rz, rx, 1), rz)
    ey = ry - np.polyval(np.polyfit(rz, ry, 1), rz)
    return np.corrcoef(ex, ey)[0, 1]


for year in (2024, 2025):
    now = polygon[polygon.year == year].set_index('boundary_objectid')
    before = polygon[polygon.year == year - 1].set_index('boundary_objectid')
    frame = now[['boundary_distname', 'api', 'slide', 'indigenous']].join(before['api'].rename('previous'))
    entry = record['years'][str(year)]
    base = rho(frame.previous, frame.api)
    worst = max(worst, abs(base - entry['baseline_previous_year_api']['api']['rho']))
    top = frame.sort_values('api', ascending=False)
    share = top.indigenous.head(5).sum() / frame.indigenous.sum()
    most = frame.indigenous.nlargest(5).sum() / frame.indigenous.sum()
    print(f'\n{year}: n = {len(frame)}; indigenous cases {int(frame.indigenous.sum())}; API median {frame.api.median():.4f}, '
          f'max {frame.api.max():.3f} ({top.boundary_distname.iloc[0]}); districts with API 0: {int((frame.api == 0).sum())}; '
          f'the 5 districts with the highest API hold {100 * share:.1f}% of the cases; '
          f'the 5 districts with most cases hold {100 * most:.1f}%')
    print(f'  baseline {year - 1} API: rho {base:+.4f}; without the four seen polygons (n = {len(frame) - 4}): '
          f'{rho(*frame[~frame.boundary_distname.isin(SEEN)][["previous", "api"]].values.T):+.4f}')
    for candidate in ('OLD', 'C+'):
        part = scores[(scores.candidate == candidate) & (scores.year == year)].set_index('objectid')
        data = frame.join(part['score_mean'])
        assert len(data) == 50 and data.notna().all().all()
        mine = {'api': rho(data.score_mean, data.api), 'slide_rate': rho(data.score_mean, data.slide),
                'partial': partial(data.score_mean, data.api, data.previous)}
        theirs = entry['candidates'][candidate]
        order = data.sort_values('score_mean', kind='stable')
        quarters = (order.api.tail(12).mean(), order.api.head(12).mean())
        worst = max(worst, abs(mine['api'] - theirs['api']['rho']), abs(mine['slide_rate'] - theirs['slide_rate']['rho']),
                    abs(mine['partial'] - theirs['partial_api_given_previous_api']['rho']),
                    abs(quarters[0] - theirs['top_quarter_mean_api']), abs(quarters[1] - theirs['bottom_quarter_mean_api']))
        rest = data[~data.boundary_distname.isin(SEEN)]
        print(f'  {candidate:3s} rho API {mine["api"]:+.4f}; rho slide rate {mine["slide_rate"]:+.4f}; partial {mine["partial"]:+.4f}; '
              f'top / bottom quarter API {quarters[0]:.4f} / {quarters[1]:.4f}; '
              f'without the four seen polygons (n = {len(rest)}): rho API {rho(rest.score_mean, rest.api):+.4f}, '
              f'partial {partial(rest.score_mean, rest.api, rest.previous):+.4f}')
print(f'\nlargest difference between this route and holdout.json: {worst:.2e}')
