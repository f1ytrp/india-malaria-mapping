"""HOT-01: district hotspot statistics (global Moran's I and LISA) for malaria API, 2022-2025.

States: Madhya Pradesh, Maharashtra, Karnataka (SLICES.csv HOT-01). Map units and values come from the checked
observation layers maps/interactive/<state>-malaria-observations.geojson (read only). Fixed before any statistic:

- Value: indigenous API = indigenous_cases_<year> / population_000_<year> (per 1,000; the population the layer uses
  after the D5 rules). Maharashtra 2024: total-case API (total_cases / population), because the 2024 indigenous split is
  not reliable (DECISIONS.md D4). A unit with a missing count or population has no value: it is left out and named.
- Scale: log(API + 0.1), the transform of the 2026 forecast, so that one extreme district cannot decide the result.
  Raw API is reported as a sensitivity (global Moran's I only).
- Neighbours: queen contiguity (a shared border or corner) between map units, tested as intersection after a 1e-4 degree
  buffer (about 11 m) so that sliver gaps in the boundary file do not break a link. Row-standardised weights. A unit
  with no neighbour among the units with a value is left out (named) and its links are removed.
- Global Moran's I: I = z'Wz / z'z with z standardised over the units used. Pseudo p from 9,999 random permutations
  (folded: the tail on the side of the observed value; p = (extreme + 1) / (9,999 + 1)).
- LISA: I_i = z_i * sum_j w_ij z_j; conditional permutation (z_i fixed, the neighbour values drawn without replacement
  from the other units), 9,999 draws, folded pseudo p as above. Quadrant from the signs of z_i and its lag: HH, LL,
  HL, LH. A unit is mapped as a cluster or outlier only if its Benjamini-Hochberg q (within the state-year) is <= 0.05;
  otherwise "not significant". The unadjusted count at p <= 0.05 is reported too.
- Seed 20261130 for each state-year (numpy default_rng).

Outputs (new folder, written once): one GeoJSON per state (the layer geometry plus lisa_/p_/q_/value_ fields per year),
summary.csv (global statistics), hot01.json (settings, input hashes, results), and a map sheet PNG.

  python -m scripts.hotspots.hot01 --out docs/planning/checks/hot01_2026-11-30/out
"""
import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from osgeo import ogr

ogr.UseExceptions()
ROOT = Path(__file__).resolve().parents[2]
STATES = {'Madhya Pradesh': 'madhya-pradesh', 'Maharashtra': 'maharashtra', 'Karnataka': 'karnataka'}
YEARS = (2022, 2023, 2024, 2025)
PERMUTATIONS, SEED, ALPHA, OFFSET, BUFFER = 9999, 20261130, 0.05, 0.1, 1e-4


# ---------------- statistics ----------------
def standardise(x):
    x = np.asarray(x, dtype='float64')
    sd = x.std()
    return (x - x.mean()) / sd if sd > 0 else np.zeros_like(x)


def row_standardised(neighbours, n):
    w = np.zeros((n, n))
    for i, js in enumerate(neighbours):
        for j in js:
            w[i, j] = 1.0 / len(js)
    return w


def folded_p(observed, simulated):
    simulated = np.asarray(simulated)
    centre = simulated.mean()
    extreme = (simulated >= observed).sum() if observed >= centre else (simulated <= observed).sum()
    return (extreme + 1) / (len(simulated) + 1)


def global_moran(x, w, rng, permutations=PERMUTATIONS):
    z = standardise(x)
    if not z.any():
        return float('nan'), float('nan')
    observed = float(z @ w @ z / (z @ z))
    simulated = np.empty(permutations)
    for k in range(permutations):
        p = rng.permutation(z)
        simulated[k] = p @ w @ p / (p @ p)
    return observed, float(folded_p(observed, simulated))


def local_moran(x, w, rng, permutations=PERMUTATIONS):
    """Returns (I_i, lag_i, pseudo p_i) per unit; conditional permutation."""
    z = standardise(x)
    n = len(z)
    lag = w @ z
    local = z * lag
    p = np.empty(n)
    for i in range(n):
        k = int((w[i] > 0).sum())
        others = np.delete(z, i)
        draws = np.argsort(rng.random((permutations, n - 1)), axis=1)[:, :k]
        simulated = z[i] * others[draws].mean(axis=1)
        p[i] = folded_p(local[i], simulated)
    return local, lag, p


def benjamini_hochberg(p):
    p = np.asarray(p, dtype='float64')
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    running = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        running = min(running, p[i] * n / rank)
        q[i] = running
    return q


def quadrant(z, lag):
    return ('HH' if lag > 0 else 'HL') if z > 0 else ('LH' if lag > 0 else 'LL')


# ---------------- data ----------------
def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(slug):
    path = ROOT / 'maps/interactive' / f'{slug}-malaria-observations.geojson'
    ds = ogr.Open(str(path))
    layer = ds.GetLayer()
    units = []
    for feature in layer:
        props = json.loads(feature.ExportToJson())['properties']
        units.append({'key': str(props['boundary_objectid']), 'district': props['district'], 'props': props,
                      'geometry': feature.GetGeometryRef().Clone(), 'geojson': json.loads(feature.ExportToJson())['geometry']})
    return path, units


def adjacency(units):
    buffered = [u['geometry'].Buffer(BUFFER) for u in units]
    out = [set() for _ in units]
    for i in range(len(units)):
        for j in range(i + 1, len(units)):
            if buffered[i].Intersects(units[j]['geometry']):
                out[i].add(j)
                out[j].add(i)
    return out


def value(props, state, year):
    cases = props[f'total_cases_{year}'] if (state == 'Maharashtra' and year == 2024) else props[f'indigenous_cases_{year}']
    pop = props[f'population_000_{year}']
    return cases / pop if cases is not None and pop else None


def run_state(state, slug):
    path, units = load(slug)
    links = adjacency(units)
    result = {'input': str(path.relative_to(ROOT)).replace('\\', '/'), 'input_sha256': sha256(path),
              'units': len(units), 'links': sum(len(s) for s in links) // 2, 'years': {}}
    fields = {u['key']: {} for u in units}
    for year in YEARS:
        values = [value(u['props'], state, year) for u in units]
        keep = [i for i, v in enumerate(values) if v is not None]
        no_value = [units[i]['district'] for i, v in enumerate(values) if v is None]
        while True:      # drop units whose neighbours all lack a value (repeat: a drop can isolate another unit)
            isolated = [i for i in keep if not (links[i] & set(keep))]
            if not isolated:
                break
            keep = [i for i in keep if i not in isolated]
        no_neighbour = [units[i]['district'] for i in range(len(units)) if values[i] is not None and i not in keep]
        index = {i: k for k, i in enumerate(keep)}
        w = row_standardised([[index[j] for j in links[i] if j in index] for i in keep], len(keep))
        api = np.array([values[i] for i in keep])
        logged = np.log(api + OFFSET)
        rng = np.random.default_rng(SEED)
        i_log, p_log = global_moran(logged, w, rng)
        i_raw, p_raw = global_moran(api, w, rng)
        local, lag, p = local_moran(logged, w, rng)
        q = benjamini_hochberg(p)
        z = standardise(logged)
        classes = {}
        for k, i in enumerate(keep):
            label = quadrant(z[k], lag[k]) if q[k] <= ALPHA else 'not significant'
            classes[units[i]['key']] = label
            fields[units[i]['key']].update({f'value_{year}': round(float(api[k]), 6), f'lisa_{year}': label,
                                            f'quadrant_{year}': quadrant(z[k], lag[k]),
                                            f'p_{year}': round(float(p[k]), 4), f'q_{year}': round(float(q[k]), 4)})
        for i in range(len(units)):
            if i not in index:
                fields[units[i]['key']].update({f'value_{year}': values[i], f'quadrant_{year}': None,
                                                f'p_{year}': None, f'q_{year}': None,
                                                f'lisa_{year}': 'no value' if values[i] is None else 'no neighbour'})
        counts = {c: list(classes.values()).count(c) for c in ('HH', 'LL', 'HL', 'LH', 'not significant')}
        result['years'][str(year)] = {
            'value': 'total-case API' if (state == 'Maharashtra' and year == 2024) else 'indigenous API',
            'n': len(keep), 'left_out_no_value': no_value, 'left_out_no_neighbour': no_neighbour,
            'moran_log': {'I': i_log, 'p': p_log}, 'moran_raw': {'I': i_raw, 'p': p_raw},
            'expected_I': -1 / (len(keep) - 1), 'lisa_counts_fdr': counts,
            'lisa_unadjusted_p_le_0.05': int((p <= ALPHA).sum()),
            'hh_districts': sorted(units[i]['district'] for k, i in enumerate(keep) if classes[units[i]['key']] == 'HH'),
            'll_districts': sorted(units[i]['district'] for k, i in enumerate(keep) if classes[units[i]['key']] == 'LL'),
            'outliers': sorted(f"{units[i]['district']} ({classes[units[i]['key']]})" for i in keep
                               if classes[units[i]['key']] in ('HL', 'LH')),
        }
    features = [{'type': 'Feature', 'geometry': u['geojson'],
                 'properties': {'state': state, 'district': u['district'], 'boundary_objectid': u['key'], **fields[u['key']]}}
                for u in units]
    return result, {'type': 'FeatureCollection', 'features': features}, units


COLOURS = {'HH': '#d7191c', 'LL': '#2c7bb6', 'HL': '#fdae61', 'LH': '#abd9e9', 'not significant': '#eeeeee',
           'no value': '#ffffff', 'no neighbour': '#bbbbbb'}


def map_sheet(collections, results, path):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.patches import Patch, Polygon as Patch2

    fig = Figure(figsize=(16, 12), facecolor='white', layout='constrained')
    FigureCanvasAgg(fig)
    axes = fig.subplots(len(collections), len(YEARS), squeeze=False)
    for row, (state, fc) in enumerate(collections.items()):
        for col, year in enumerate(YEARS):
            ax = axes[row][col]
            for f in fc['features']:
                g = f['geometry']
                polygons = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
                for poly in polygons:
                    ax.add_patch(Patch2(poly[0], closed=True, facecolor=COLOURS[f['properties'][f'lisa_{year}']],
                                        edgecolor='#555555', linewidth=0.4))
            ax.autoscale_view()
            ax.set_aspect(1 / math.cos(math.radians(np.mean(ax.get_ylim()))))
            ax.set_xticks([])
            ax.set_yticks([])
            y = results[state]['years'][str(year)]
            ax.set_title(f"{state} {year}\nMoran's I {y['moran_log']['I']:+.2f} (p {y['moran_log']['p']:.4f}), n {y['n']}",
                         fontsize=9)
    fig.legend(handles=[Patch(facecolor=c, edgecolor='#555555', label=k) for k, c in COLOURS.items()],
               loc='lower center', ncol=7, fontsize=9)
    fig.suptitle('Malaria API hotspots (LISA, queen contiguity, log(API + 0.1), BH q <= 0.05)\n'
                 'Indigenous API; Maharashtra 2024 total-case API. Reported cases, not risk.', fontsize=12)
    fig.savefig(path, dpi=130)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, required=True, help='New folder')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    results, collections, rows = {}, {}, []
    for state, slug in STATES.items():
        result, fc, _ = run_state(state, slug)
        results[state], collections[state] = result, fc
        (out / f'{slug}-hotspots.geojson').write_text(json.dumps(fc) + '\n')
        for year, y in result['years'].items():
            rows.append({'state': state, 'year': year, 'value': y['value'], 'n': y['n'],
                         'moran_I_log': round(y['moran_log']['I'], 4), 'p_log': round(y['moran_log']['p'], 4),
                         'moran_I_raw': round(y['moran_raw']['I'], 4), 'p_raw': round(y['moran_raw']['p'], 4),
                         'expected_I': round(y['expected_I'], 4), **{f'lisa_{k}': v for k, v in y['lisa_counts_fdr'].items()},
                         'lisa_unadjusted': y['lisa_unadjusted_p_le_0.05'],
                         'left_out': '; '.join(y['left_out_no_value'] + y['left_out_no_neighbour'])})
    with open(out / 'summary.csv', 'w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    record = {'written_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
              'settings': {'permutations': PERMUTATIONS, 'seed': SEED, 'alpha_fdr': ALPHA, 'log_offset': OFFSET,
                           'contiguity': 'queen, 1e-4 degree buffer', 'weights': 'row-standardised'},
              'code_sha256': sha256(Path(__file__)), 'states': results}
    (out / 'hot01.json').write_text(json.dumps(record, indent=2, allow_nan=False) + '\n')
    map_sheet(collections, results, out / 'hotspots-map-sheet.png')
    for state, result in results.items():
        print(f'\n{state}: {result["units"]} map units, {result["links"]} neighbour links')
        for year, y in result['years'].items():
            print(f"  {year} ({y['value']}), n {y['n']}: Moran's I log {y['moran_log']['I']:+.4f} (p {y['moran_log']['p']:.4f}); "
                  f"raw {y['moran_raw']['I']:+.4f} (p {y['moran_raw']['p']:.4f}); E[I] {y['expected_I']:+.4f}")
            print(f"    LISA (BH q <= 0.05): {y['lisa_counts_fdr']}; unadjusted p <= 0.05: {y['lisa_unadjusted_p_le_0.05']}")
            print(f"    HH: {y['hh_districts']}; LL: {y['ll_districts']}; outliers: {y['outliers']}")
            if y['left_out_no_value'] or y['left_out_no_neighbour']:
                print(f"    left out: no value {y['left_out_no_value']}; no neighbour {y['left_out_no_neighbour']}")
    print(f'\nOutputs: {out}')


if __name__ == '__main__':
    main()
