"""Read existing inputs; write diagnostic JSON to stdout, never alter model data.

Run from the repository root with /usr/bin/python. Uses GDAL pixel-center
district summaries, which can differ slightly from QGIS polygon summaries.
Every ablation retains the full model's common input mask and original weights.
Dividing an ablation by its remaining weight sum would not change its ranks.
"""
import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import sys

import numpy as np
from osgeo import gdal, ogr, osr
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/multi-state'))
gdal.UseExceptions()
ogr.UseExceptions()


def correlation(x, y):
    x, y = np.asarray(x), np.asarray(y)
    good = np.isfinite(x) & np.isfinite(y)
    if good.sum() < 3 or np.unique(x[good]).size < 2 or np.unique(y[good]).size < 2:
        return {'n': int(good.sum()), 'rho': None, 'p': None}
    rho, p = spearmanr(x[good], y[good])
    return {'n': int(good.sum()), 'rho': float(rho), 'p': float(p)}


def review(state):
    os.environ['SOP_STATE'] = state
    with contextlib.redirect_stdout(io.StringIO()):
        import state_config
        c = importlib.reload(state_config)
    m = c.AHP_MATRIX
    weights = (m / m.sum(axis=0)).mean(axis=1)
    rounded = np.round(weights, 4)
    files = {k: Path(c.BASE_FOLDER) / t.format(state=state, year=2023)
             for k, t in {**c.YEARLY_LAYERS, **c.STATIC_LAYERS}.items()}
    ref = gdal.Open(str(files['LST']))
    gt, proj = ref.GetGeoTransform(), ref.GetProjection()
    width, height = ref.RasterXSize, ref.RasterYSize
    bounds = (gt[0], gt[3] + height * gt[5], gt[0] + width * gt[1], gt[3])
    layers = {}
    valid = np.ones((height, width), dtype=bool)
    for k, path in files.items():
        ds = gdal.Warp('', str(path), format='MEM', dstSRS=proj,
                       outputBounds=bounds, width=width, height=height,
                       resampleAlg='near', outputType=gdal.GDT_Float64,
                       dstNodata=-9999, errorThreshold=0, overviewLevel='NONE')
        b = ds.GetRasterBand(1)
        a = b.ReadAsArray()
        ok = (b.GetMaskBand().ReadAsArray() != 0) & np.isfinite(a) & (a != -9999)
        a[~ok] = np.nan
        layers[k] = a
        valid &= ok
    full = sum(layers[k] * w for k, w in zip(c.CRITERIA, rounded))
    completed = []
    for p in (ROOT / 'runs').glob(f'{state}-2023-*/run.json'):
        manifest = json.loads(p.read_text())
        # Early QGIS manifests predate the explicit backend field.
        if manifest.get('status') == 'completed' and manifest.get('backend', 'QGIS') == 'QGIS':
            completed.append(p.parent)
    run = sorted(completed)[-1]
    stored = gdal.Open(str(run / f'{state}_Suitability_AHP_2023.tif'))
    actual = stored.ReadAsArray()
    assert actual.shape == full.shape and np.allclose(stored.GetGeoTransform(), gt, rtol=0, atol=1e-12)
    actual_valid = (stored.GetRasterBand(1).GetMaskBand().ReadAsArray() != 0) & np.isfinite(actual)
    assert np.array_equal(actual_valid, valid), 'Stored output mask differs'
    max_error = float(np.max(np.abs(actual[valid] - full[valid])))
    assert max_error < 1e-6, f'Stored formula mismatch: {max_error}'

    vector = ogr.Open(c.DISTRICT_PATH)
    source = vector.GetLayer()
    target_srs = osr.SpatialReference(wkt=proj)
    target_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    source_srs = source.GetSpatialRef().Clone()
    source_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    conversion = osr.CoordinateTransformation(source_srs, target_srs)
    rows = []
    state_inside = np.zeros_like(valid)
    for feature in source:
        name = str(feature.GetField(c.DISTRICT_FIELD)).strip()
        geometry = feature.GetGeometryRef().Clone()
        geometry.Transform(conversion)
        memory = ogr.GetDriverByName('MEM').CreateDataSource('')
        area = memory.CreateLayer('district', srs=target_srs, geom_type=ogr.wkbUnknown)
        item = ogr.Feature(area.GetLayerDefn())
        item.SetGeometry(geometry)
        area.CreateFeature(item)
        mask_ds = gdal.GetDriverByName('MEM').Create('', width, height, 1, gdal.GDT_Byte)
        mask_ds.SetGeoTransform(gt)
        mask_ds.SetProjection(proj)
        mask_ds.GetRasterBand(1).Fill(0)
        gdal.RasterizeLayer(mask_ds, [1], area, burn_values=[1])
        inside = mask_ds.ReadAsArray().astype(bool)
        state_inside |= inside
        cells = inside & valid
        assert cells.any(), name
        record = c.GOVT_DATA[c.NAME_MAP.get(name, name)]
        tested = record['bsc'] + record['rdt']
        means = {k: float(a[cells].mean()) for k, a in layers.items()}
        score = float(full[cells].mean())
        row = {'district': name, 'full': score,
               'case_rate_per_1000_collected_plus_rdt': record['indigenous_total'] / tested * 1000 if tested > 0 else None,
               'cases_per_1000_people': record['indigenous_total'] / record['pop'] if record['pop'] > 0 else None,
               'means_common_mask': means,
               'without': {k: score - rounded[c.CRITERIA.index(k)] * means[k] for k in c.CRITERIA}}
        rows.append(row)
    samples = valid & state_inside
    stats = {}
    for k in c.CRITERIA:
        a = layers[k][samples]
        district_values = [r['means_common_mask'][k] for r in rows]
        rates = [r['case_rate_per_1000_collected_plus_rdt'] if r['case_rate_per_1000_collected_plus_rdt'] is not None else np.nan for r in rows]
        stats[k] = {'mean': float(a.mean()), 'zero_percent': float(np.mean(a == 0) * 100),
                    'one_percent': float(np.mean(a == 1) * 100),
                    'district_mean_range': [min(district_values), max(district_values)],
                    'weighted_district_sd': float(np.std(district_values) * rounded[c.CRITERIA.index(k)]),
                    'layer_vs_test_rate': correlation(district_values, rates),
                    'without_layer_vs_test_rate': correlation([r['without'][k] for r in rows], rates)}
    rates = [r['case_rate_per_1000_collected_plus_rdt'] if r['case_rate_per_1000_collected_plus_rdt'] is not None else np.nan for r in rows]
    return {'run': str(run.relative_to(ROOT)), 'formula_max_absolute_error': max_error,
            'weights': dict(zip(c.CRITERIA, map(float, rounded))),
            'consistency_ratio': float((np.mean(m @ weights / weights) - 9) / 8 / 1.45),
            'baseline_vs_test_rate': correlation([r['full'] for r in rows], rates),
            'layers': stats, 'districts': rows}


if __name__ == '__main__':
    states = ['HimachalPradesh', 'Bihar', 'Haryana', 'Punjab', 'Rajasthan', 'Uttarakhand']
    output = {state: review(state) for state in states}
    print(json.dumps(output, indent=2, allow_nan=False))
