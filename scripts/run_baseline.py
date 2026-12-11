"""Run the existing 2023 multi-state malaria workflow in a fresh output folder."""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / 'scripts' / 'multi-state'
sys.path.insert(0, str(ROOT / 'scripts'))
from state_registry import MODEL_STATES as STATES  # states with a 2023 malaria model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', choices=STATES, default='HimachalPradesh')
    parser.add_argument('--check', action='store_true', help='Check software and input files only')
    parser.add_argument('--backend', choices=('auto', 'qgis', 'gdal'), default='auto')
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / 'scripts'))
    from check_runtime import main as check_runtime
    if check_runtime(backend='gdal'):
        return 1
    backend = args.backend
    if backend == 'auto':
        try:
            import qgis.core
            backend = 'qgis'
        except ImportError as exc:
            print(f'QGIS cannot load: {exc}\nUsing the GDAL calculation backend.')
            backend = 'gdal'
    if backend == 'qgis' and check_runtime(backend='qgis'):
        return 1

    os.environ['SOP_STATE'] = args.state
    os.environ['SOP_YEARS'] = '2023'
    sys.path.insert(0, str(PIPELINE))
    # Ensure this run does not use a configuration imported by another caller.
    sys.modules.pop('state_config', None)
    import state_config as config

    paths = [Path(config.BASE_FOLDER) / template.format(state=config.STATE, year=2023)
             for template in {**config.YEARLY_LAYERS, **config.STATIC_LAYERS}.values()]
    paths.append(Path(config.DISTRICT_PATH))
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError('Missing inputs:\n' + '\n'.join(missing))
    if not config.GOVT_DATA:
        raise ValueError('Government data could not be loaded. Check the Excel headers.')
    print(f'Input paths: OK ({len(paths)} files); government districts: {len(config.GOVT_DATA)}')
    if args.check:
        print(f'Selected backend: {backend}')
        return 0

    if backend == 'gdal':
        from gdal_baseline import run
        return run(config, ROOT, PIPELINE)

    # Keep the standalone run's profile inside this workspace.
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['QT_QPA_PLATFORMTHEME'] = ''
    os.environ['QT_STYLE_OVERRIDE'] = 'Fusion'
    from qgis.core import QgsApplication, QgsProject, QgsRasterLayer, QgsReferencedRectangle
    profile = ROOT / '.cache' / 'qgis'
    profile.mkdir(parents=True, exist_ok=True)
    app = QgsApplication([], False, str(profile))
    app.initQgis()
    try:
        # This workflow needs native algorithms only. Avoid loading unrelated
        # desktop/Python providers into the standalone batch application.
        from qgis.analysis import QgsNativeAlgorithms
        registry = QgsApplication.processingRegistry()
        if not registry.providerById('native'):
            registry.addProvider(QgsNativeAlgorithms())
        if not QgsApplication.processingRegistry().algorithmById('native:zonalstatisticsfb'):
            raise RuntimeError('QGIS native:zonalstatisticsfb is unavailable')
        for path in paths[:-1]:
            if not QgsRasterLayer(str(path), path.stem).isValid():
                raise ValueError(f'QGIS cannot read raster: {path}')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        output = ROOT / 'runs' / f'{args.state}-2023-{stamp}'
        output.mkdir(parents=True, exist_ok=False)
        config.OUTPUT_FOLDER = str(output)
        os.environ['SOP_OUTPUT_DIR'] = str(output)
        # These scripts contain the project's original AHP and zonal workflow.
        for name in ('ahp_derive_weights.py', 'qgis_apply_weights.py', 'extract_per_layer_stats.py'):
            print(f'\nRUN {name}', flush=True)
            runpy.run_path(str(PIPELINE / name), run_name='__main__')
        district_csv = output / f'{args.state}_Suitability_ByDistrict_2023.csv'
        with district_csv.open(newline='') as stream:
            district_rows = list(csv.DictReader(stream))
        if not district_rows or len({row['district'] for row in district_rows}) != len(district_rows):
            raise ValueError('District output is empty or contains duplicate names')
        for row in district_rows:
            value = float(row['suit_mean'])
            if not math.isfinite(value) or not 0 <= value <= 1.001:
                raise ValueError(f'Invalid suitability value for {row["district"]}: {value}')
        unmatched = [row['district'] for row in district_rows
                     if config.NAME_MAP.get(row['district'], row['district']) not in config.GOVT_DATA]
        if unmatched:
            raise ValueError(f'Districts without government records: {unmatched}')
        project = QgsProject.instance()
        raster = next(layer for layer in project.mapLayers().values()
                      if layer.name() == f'{args.state}_Suitability_AHP_2023')
        project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(raster.extent(), raster.crs()))
        project_path = output / 'baseline.qgz'
        if not project.write(str(project_path)):
            raise RuntimeError(f'Cannot save QGIS project: {project_path}')
        old_argv = sys.argv[:]
        sys.argv = ['spearman_validate.py', '2023']
        try:
            runpy.run_path(str(PIPELINE / 'spearman_validate.py'), run_name='__main__')
        finally:
            sys.argv = old_argv
        manifest = {
            'state': args.state, 'year': 2023, 'disease': 'malaria', 'backend': 'QGIS',
            'python': sys.version, 'inputs': [str(p.relative_to(ROOT)) for p in paths],
            'government_workbook': f'{args.state}_gov.xlsx',
            'grid_reference': 'LST input extent, CRS, width and height',
            'weight_precision': '4 decimal places, as in the existing raster formula',
            'resampling': 'exact nearest neighbor onto the LST grid; source overviews disabled',
            'nodata_policy': 'Every criterion must have a finite, valid input value',
            'status': 'completed',
            'district_rows': len(district_rows),
            'unmatched_districts': unmatched,
            'limitation': 'A completed run is not independent scientific validation.',
        }
        (output / 'run.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(f'\nRUN COMPLETE\nOpen in QGIS: {project_path}\nOutputs: {output}')
    finally:
        QgsProject.instance().clear()
        app.exitQgis()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
