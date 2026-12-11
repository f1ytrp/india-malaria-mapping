"""Bihar 2023 regression check for the pilot code (method file, section 5.5).

  /usr/bin/python scripts/pilot/bihar_check.py [--out file.json]

A. Pipeline. The stored Bihar fuzzy layers go through the pilot overlay code
   (nearest rule, Bihar AHP matrix from state_config.py). The result must equal
   the stored Bihar score raster and the stored district means.
B. Old-method layers. Each layer rule that the Jharkhand OLD candidate uses is
   applied to the Bihar raw export and compared with the stored Bihar fuzzy
   layer. This gives the layer error that Jharkhand carries.
C. Old-method score. The Bihar score is rebuilt from the raw exports with the
   Jharkhand OLD rules and compared with the stored Bihar score. This shows how
   far a reconstructed "old method" is from the real one.

Reads only. It writes nothing unless --out is given.
"""
import argparse
import csv
import importlib
import json
import os
from pathlib import Path
import sys

import numpy as np
from osgeo import gdal

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT / 'scripts' / 'multi-state', ROOT / 'scripts' / 'gee', Path(__file__).resolve().parent):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import compare_bihar      # noqa: E402  (S04A comparison, read only)
import core               # noqa: E402
import jharkhand as jh    # noqa: E402
import stats              # noqa: E402

STORED = ROOT / 'states' / 'Bihar'
EXPORT = ROOT / 'exports' / 'gee-exports' / 'Bihar-2023'
ATLAS_RASTER = ROOT / 'maps' / 'interactive' / 'bihar-malaria-2023.tif'
EXPORT_STEM = {'yearly': 'Bihar_raw_2023', 'static': 'Bihar_raw_static',
               'elevation': 'Bihar_raw_elevation', 'population': 'Bihar_raw_population'}


def bihar_config():
    saved = {k: os.environ.get(k) for k in ('SOP_STATE', 'SOP_YEARS')}
    os.environ.update(SOP_STATE='Bihar', SOP_YEARS='2023')
    sys.modules.pop('state_config', None)
    try:
        return importlib.import_module('state_config')
    finally:
        sys.modules.pop('state_config', None)
        for key, value in saved.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)


def latest_run():
    runs = [p for p in sorted((ROOT / 'runs').glob('Bihar-2023-*')) if (p / 'run.json').is_file()
            and json.loads((p / 'run.json').read_text()).get('status') == 'completed']
    return runs[-1]


def compare_scores(score, valid, stored, zone, names, stored_means):
    stored_valid = np.isfinite(stored)
    both = valid & stored_valid
    difference = np.abs(score[both] - stored[both])
    means = core.zonal(score, zone)
    pairs = [(means[z][2], stored_means[names[z]]) for z in sorted(names)]
    mine, old = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
    return {'cells_valid_here': int(valid.sum()), 'cells_valid_stored': int(stored_valid.sum()),
            'cells_valid_in_one_only': int((valid ^ stored_valid).sum()),
            'cell_largest_difference': float(difference.max()), 'cell_mean_absolute_difference': float(difference.mean()),
            'cell_pearson_r': float(np.corrcoef(score[both], stored[both])[0, 1]),
            'districts': len(pairs), 'district_largest_difference': float(np.abs(mine - old).max()),
            'district_mean_absolute_difference': float(np.abs(mine - old).mean()),
            'district_spearman': stats.spearman(mine, old)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    config = bihar_config()
    run = latest_run()
    files = {key: STORED / template.format(state='Bihar', year=2023)
             for key, template in {**config.YEARLY_LAYERS, **config.STATIC_LAYERS}.items()}
    grid = core.Grid(gdal.Open(str(files['LST'])))                 # the pipeline's reference grid
    rounded, ratio = core.ahp_weights(config.AHP_MATRIX)
    stored, _ = core.read_tif(run / 'Bihar_Suitability_AHP_2023.tif')
    zone, names = core.zones(grid, config.DISTRICT_PATH, None, config.DISTRICT_FIELD)
    with (run / 'Bihar_Suitability_ByDistrict_2023.csv').open(newline='') as stream:
        stored_means = {r['district']: float(r['suit_mean']) for r in csv.DictReader(stream)}
    assert set(stored_means) == set(names.values()) and len(names) == 38
    report = {'stored_run': str(run.relative_to(ROOT)), 'stored_raster_sha256': jh.sha256(run / 'Bihar_Suitability_AHP_2023.tif'),
              'atlas_raster_is_the_same_file': jh.sha256(ATLAS_RASTER) == jh.sha256(run / 'Bihar_Suitability_AHP_2023.tif'),
              'bihar_weights_4_decimals': dict(zip(config.CRITERIA, rounded.tolist())), 'bihar_consistency_ratio': ratio}

    # A. the stored fuzzy layers through the pilot overlay (nearest rule = the existing pipeline)
    layers = [core.nearest(files[c], None, grid, lambda v: v) for c in config.CRITERIA]
    score, valid = core.overlay(layers, rounded)
    report['A_pipeline'] = compare_scores(score, valid, stored, zone, names, stored_means)
    a = report['A_pipeline']
    assert a['cells_valid_in_one_only'] == 0 and a['cell_largest_difference'] < 1e-6, a
    assert a['district_largest_difference'] < 1e-5, a
    print(f'PASS A. Bihar 2023 through the pilot code equals the stored raster ({report["stored_run"]}): '
          f'{a["cells_valid_here"]} valid cells in both, 0 cells valid in one only; largest cell difference '
          f'{a["cell_largest_difference"]:.2e}; {a["districts"]} district means, largest difference '
          f'{a["district_largest_difference"]:.2e}')
    print(f'       atlas raster maps/interactive/bihar-malaria-2023.tif is the same file: {report["atlas_raster_is_the_same_file"]}')

    # B. each Jharkhand OLD layer rule against the stored Bihar fuzzy layer
    report['B_old_layers'] = {}
    for criterion, (kind, band, function_name) in jh.OLD.items():
        key = 'LST' if criterion == 'Temperature' else criterion
        export = compare_bihar.open_export(EXPORT, EXPORT_STEM[kind])
        result = compare_bihar.compare(gdal.Open(str(files[key])), export, core.band_index(export, band),
                                       jh.FUNCTIONS[function_name])
        report['B_old_layers'][criterion] = {'band': band, 'function': function_name, **{
            k: result.get(k) for k in ('grid', 'n_valid', 'export_nan_in_stored_mask', 'mae', 'max_abs',
                                       'share_within_0_01', 'pearson_r')}}
        print(f'INFO B. {criterion:14s} {band:16s} MAE {result["mae"]:.4f}; largest {result["max_abs"]:.4f}; '
              f'within 0.01: {result["share_within_0_01"]:.3f}; r {result["pearson_r"]}; cells {result["n_valid"]}')
    export = compare_bihar.open_export(EXPORT, 'Bihar_r2_2023')
    result = compare_bihar.compare(gdal.Open(str(files['Rain'])), export, core.band_index(export, 'rain_jjas_end0930_mm'),
                                   jh.FUNCTIONS[jh.OLD['Rain'][2]])
    report['B_rain_function_with_the_old_end_date'] = {'band': 'rain_jjas_end0930_mm', 'mae': result['mae'], 'max_abs': result['max_abs']}
    print(f'INFO B. Rain function with the old end date (rain_jjas_end0930_mm): MAE {result["mae"]:.4f}; largest {result["max_abs"]:.4f}')
    exact = [c for c, r in report['B_old_layers'].items() if r['mae'] == 0 and r['max_abs'] == 0]
    assert set(exact) >= {'Temperature', 'Elevation', 'PopDensity'}, exact
    assert result['mae'] == 0 and result['max_abs'] == 0
    print(f'PASS B. exact layers: {exact}; rain rule exact with the old end date')

    # C. Bihar score rebuilt from raw exports with the Jharkhand OLD rules, Bihar weights
    layers = []
    for criterion in config.CRITERIA:
        kind, band, function_name = jh.OLD['Temperature' if criterion == 'LST' else criterion]
        path = EXPORT / f'{EXPORT_STEM[kind]}.tif'
        layers.append(core.nearest(path, band, grid, jh.checked(jh.FUNCTIONS[function_name], band)))
    rebuilt, rebuilt_valid = core.overlay(layers, rounded, np.isfinite(stored))
    report['C_reconstructed_old_score'] = compare_scores(rebuilt, rebuilt_valid, stored, zone, names, stored_means)
    c = report['C_reconstructed_old_score']
    print(f'INFO C. Bihar score rebuilt with the Jharkhand OLD rules against the stored score: cell MAE '
          f'{c["cell_mean_absolute_difference"]:.4f}, largest {c["cell_largest_difference"]:.4f}, r {c["cell_pearson_r"]:.4f}; '
          f'district means: MAE {c["district_mean_absolute_difference"]:.4f}, largest '
          f'{c["district_largest_difference"]:.4f}, Spearman {c["district_spearman"]:.4f} (n = {c["districts"]}); '
          f'cells valid in one only: {c["cells_valid_in_one_only"]}')
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + '\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
