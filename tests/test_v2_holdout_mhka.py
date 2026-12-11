"""Unit tests for scripts/v2/holdout_mhka.py (synthetic data and 2022 environmental rasters only)."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

try:
    from scripts.v2 import holdout_mhka as hm
except ImportError as error:
    raise unittest.SkipTest(f'scripts.v2 needs GDAL: {error}')

ROOT = hm.ROOT
_ev_spec = importlib.util.spec_from_file_location('predictor_evaluate', ROOT / 'scripts/predictor/evaluate.py')
pred_ev = importlib.util.module_from_spec(_ev_spec)
_ev_spec.loader.exec_module(pred_ev)


def _fake_geojson(path, features_props):
    gj = {
        'type': 'FeatureCollection',
        'features': [{'type': 'Feature', 'properties': p, 'geometry': None} for p in features_props],
    }
    path.write_text(json.dumps(gj), encoding='utf-8')


def _make_fake_stage2_workspace(tmp_root):
    """Create a complete self-contained fake workspace with synthetic case data (no real hold-out read)."""
    run = tmp_root / 'run'
    run.mkdir(parents=True)
    obs_dir = tmp_root / 'maps/interactive'
    obs_dir.mkdir(parents=True)
    code_file = tmp_root / 'dummy_code.py'
    code_file.write_text('# fake\n', encoding='utf-8')

    rng = np.random.default_rng(2026)
    table, block_rows = [], []

    for state, slug, n_units in (('Maharashtra', 'maharashtra', 12), ('Karnataka', 'karnataka', 10)):
        gj_props = []
        for idx in range(1, n_units + 1):
            oid = '366;376' if (state == 'Maharashtra' and idx == 1) else str(100 + idx)
            dist = 'Mumbai + Mumbai Suburban' if oid == '366;376' else f'{state}_D{idx}'
            below90 = oid == '366;376'
            block = f'{73 + (idx % 4)}E_{15 + (idx % 3)}N'
            block_rows.append({
                'state': state,
                'objectid': oid,
                'district': dist,
                'centroid_lon': 73.5 + (idx % 4),
                'centroid_lat': 15.5 + (idx % 3),
                'block': block,
            })

            # Synthetic 2022-2025 observations
            pop = None if (state == 'Karnataka' and idx == n_units) else 1000.0
            prop = {'boundary_objectid': oid, 'district': dist}
            base_signal = float(idx) / n_units
            for yr in (2022, 2023, 2024, 2025):
                # Make V2-H correlate positively with primary outcome, V1 noisy
                v2h_score = 0.2 + 0.6 * base_signal + float(rng.normal(0, 0.02))
                v1_score = float(rng.uniform(0.2, 0.8))
                if yr in (2023, 2024, 2025):
                    table.append({
                        'state': state,
                        'year': yr,
                        'objectid': oid,
                        'district': dist,
                        'cells_inside': 100,
                        'common_cells': 82 if below90 else 100,
                        'area_coverage': 0.82 if below90 else 1.0,
                        'below_90_percent': below90,
                        'V1': v1_score,
                        'V2-H': v2h_score,
                    })

                if pop is None:
                    ind = 5.0
                    tot = 7.0
                    api_val = None
                    flag = 'rate unvalidated'
                else:
                    # For Maharashtra 2024: scramble indigenous_cases while keeping total_cases aligned to signal
                    if state == 'Maharashtra' and yr == 2024:
                        tot = round((base_signal * 2.0 + 0.1) * pop, 2)
                        ind = round((1.0 - base_signal) * 50.0, 2)
                    else:
                        ind = round((base_signal * 1.5 + 0.05 * (yr - 2021)) * pop, 2)
                        tot = round(ind * 1.2 + 10.0, 2)
                    api_val = float(f'{tot / pop:.4g}')
                    flag = None

                prop[f'indigenous_cases_{yr}'] = ind
                prop[f'total_cases_{yr}'] = tot
                prop[f'population_000_{yr}'] = pop
                prop[f'api_{yr}'] = api_val
                prop[f'flags_{yr}'] = flag
            gj_props.append(prop)
        _fake_geojson(obs_dir / f'{slug}-malaria-observations.geojson', gj_props)

    hm.write_csv(run / 'district_values.csv', table)
    hm.write_csv(run / 'blocks.csv', block_rows)

    sha_map = {
        'district_values.csv (this folder)': hm.sha256(run / 'district_values.csv'),
        'blocks.csv (this folder)': hm.sha256(run / 'blocks.csv'),
        'dummy_code.py': hm.sha256(code_file),
        'maps/interactive/maharashtra-malaria-observations.geojson': hm.sha256(
            obs_dir / 'maharashtra-malaria-observations.geojson'
        ),
        'maps/interactive/karnataka-malaria-observations.geojson': hm.sha256(
            obs_dir / 'karnataka-malaria-observations.geojson'
        ),
    }
    proto = {
        'written_utc': '2026-11-29T00:00:00Z',
        'statement': 'Synthetic test protocol.',
        'exposure_statement': 'Synthetic exposure statement.',
        'freeze_record': 'synthetic',
        'freeze_check': 'PASS (synthetic)',
        'plan': hm.PLAN,
        'outcome_rules': hm.OUTCOME_RULES,
        'candidates': list(hm.CANDIDATES),
        'selected': hm.SELECTED,
        'holdout_years': list(hm.HOLDOUT_YEARS),
        'context_years': list(hm.CONTEXT_YEARS),
        'coverage_rule': hm.COVERAGE,
        'bootstrap': {'resamples': hm.RESAMPLES, 'seed': hm.SEED, 'interval': '95% percentile'},
        'sha256': sha_map,
    }
    (run / hm.PROTOCOL).write_text(json.dumps(proto, indent=2), encoding='utf-8')
    return tmp_root, run


class StructureAndEnvironmentalTests(unittest.TestCase):
    def test_units_and_union_mumbai_coverage_on_2022_rasters(self):
        v1 = hm.v1_path('Maharashtra', 2022)
        v2h = hm.v2h_path('Maharashtra', 2022)
        if not (v1.is_file() and v2h.is_file()):
            self.skipTest('Maharashtra 2022 rasters not present on disk')
        groups = hm.units('Maharashtra')
        self.assertEqual(len(groups), 35)
        self.assertEqual(sum(len(ids) for ids in groups.values()), 36)
        self.assertEqual(groups['366;376'], [366, 376])

        single = {r['objectid']: r for r in hm.district_values('Maharashtra', 2022, v1, v2h)}
        joined = {r['objectid']: r for r in hm.district_values('Maharashtra', 2022, v1, v2h, groups)}
        mumbai = joined['366;376']
        self.assertEqual(mumbai['common_cells'], single[366]['common_cells'] + single[376]['common_cells'])
        self.assertEqual(mumbai['cells_inside'], single[366]['cells_inside'] + single[376]['cells_inside'])
        self.assertTrue(mumbai['below_90_percent'])

        ka_groups = hm.units('Karnataka')
        self.assertEqual(len(ka_groups), 30)
        ka_blocks = hm.blocks('Karnataka', ka_groups)
        self.assertEqual(set(ka_blocks), set(ka_groups))

    def test_units_reads_only_boundary_objectid_no_case_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            obs_dir = tmp_root / 'maps/interactive'
            obs_dir.mkdir(parents=True)
            # Only boundary_objectid exists; no case/api/population keys at all
            _fake_geojson(obs_dir / 'karnataka-malaria-observations.geojson', [
                {'boundary_objectid': '320'},
                {'boundary_objectid': '327'},
            ])
            with mock.patch.object(hm, 'ROOT', tmp_root):
                groups = hm.units('Karnataka')
            self.assertEqual(len(groups), 30)
            self.assertEqual(groups['320'], [320])


class OutcomeRuleTests(unittest.TestCase):
    def test_outcome_rules_match_predictor_evaluate(self):
        for state in ('Maharashtra', 'Karnataka'):
            for year in ('2024', '2025'):
                spec = pred_ev.outcome_specs(state, year)
                rule = hm.OUTCOME_RULES[state][year]
                self.assertEqual(rule['primary_series'], spec[0][1])
                self.assertEqual(rule['baseline_series'], spec[0][2])
                self.assertEqual(rule['also_reported_series'], spec[1][1])


class GuardAndNoLeakageTests(unittest.TestCase):
    def test_case_values_closed_before_protocol(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(PermissionError):
                hm.load_outcomes('Maharashtra', (2024,), Path(folder))

    def test_evaluate_refuses_without_protocol_and_refuses_twice(self):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            with self.assertRaises(FileNotFoundError):
                hm.evaluate(run)
            (run / hm.HOLDOUT).write_text('{}', encoding='utf-8')
            with self.assertRaises(FileExistsError):
                hm.evaluate(run)

    def test_evaluate_refuses_when_hashed_file_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root, run = _make_fake_stage2_workspace(Path(tmp))
            # Tamper a hashed file after protocol.json was written
            (tmp_root / 'dummy_code.py').write_text('# tampered\n', encoding='utf-8')
            with mock.patch.object(hm, 'ROOT', tmp_root), \
                 mock.patch.object(hm, 'check_freeze', return_value='PASS (synthetic)'):
                with self.assertRaises(RuntimeError) as cm:
                    hm.evaluate(run)
                self.assertIn('dummy_code.py', str(cm.exception))

    def test_stage1_protocol_reads_and_prints_no_case_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            obs_dir = tmp_root / 'maps/interactive'
            obs_dir.mkdir(parents=True)
            # GeoJSONs with ONLY boundary_objectid (no case/api/population fields exist at all)
            _fake_geojson(obs_dir / 'maharashtra-malaria-observations.geojson', [
                {'boundary_objectid': '366;376'},
                {'boundary_objectid': '367'},
            ])
            _fake_geojson(obs_dir / 'karnataka-malaria-observations.geojson', [
                {'boundary_objectid': '320'},
            ])

            # Minimal files for hashing
            for rel_path in (
                'scripts/v2/holdout_mhka.py', 'scripts/v2/reference.py', 'scripts/pilot/stats.py',
                'scripts/pilot/core.py', 'scripts/v2/select.py', 'scripts/v2/inputs.py',
                'scripts/v2/verify_freeze.py', 'data/boundaries/india-districts/output.shp',
                'data/boundaries/india-districts/output.dbf',
            ):
                p = tmp_root / rel_path
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text('stub\n', encoding='utf-8')

            freeze_file = tmp_root / 'selection.json'
            freeze_file.write_text(json.dumps({'exposure_statement': 'EXPOSURE_OK', 'selected': 'V2-H'}), encoding='utf-8')

            for st in ('Maharashtra', 'Karnataka'):
                for yr in (2023, 2024, 2025):
                    v1 = tmp_root / f'maps/interactive/malaria-v1-reference/{st}-{yr}-V1-OLD.tif'
                    v2h = tmp_root / f'runs/v2h/{st}-{yr}/v2h.tif'
                    v1.parent.mkdir(parents=True, exist_ok=True)
                    v2h.parent.mkdir(parents=True, exist_ok=True)
                    v1.write_bytes(b'v1')
                    v2h.write_bytes(b'v2h')

            def fake_units(state):
                return {'366;376': [366, 376], '367': [367]} if state == 'Maharashtra' else {'320': [320]}

            def fake_dvals(state, year, v1_file, v2h_file, groups=None):
                if state == 'Maharashtra':
                    return [
                        {'state': state, 'year': year, 'objectid': '366;376', 'district': 'Mumbai + Mumbai Suburban',
                         'cells_inside': 100, 'common_cells': 80, 'area_coverage': 0.80, 'below_90_percent': True,
                         'V1': 0.5, 'V2-H': 0.6},
                        {'state': state, 'year': year, 'objectid': '367', 'district': 'Pune',
                         'cells_inside': 100, 'common_cells': 100, 'area_coverage': 1.0, 'below_90_percent': False,
                         'V1': 0.4, 'V2-H': 0.7},
                    ]
                return [
                    {'state': state, 'year': year, 'objectid': '320', 'district': 'Bagalkot',
                     'cells_inside': 100, 'common_cells': 100, 'area_coverage': 1.0, 'below_90_percent': False,
                     'V1': 0.3, 'V2-H': 0.5},
                ]

            def fake_blocks(state, groups):
                return {k: (k, 75.5, 18.5, '75E_18N') for k in groups}

            run = tmp_root / 'runs/mhka-test'
            buf = io.StringIO()
            with mock.patch.object(hm, 'ROOT', tmp_root), \
                 mock.patch.object(hm, 'FREEZE', freeze_file), \
                 mock.patch.object(hm, 'V1_DIR', tmp_root / 'maps/interactive/malaria-v1-reference'), \
                 mock.patch.object(hm, 'V2H_RUNS', tmp_root / 'runs/v2h'), \
                 mock.patch.object(hm, 'check_freeze', return_value='PASS (mock)'), \
                 mock.patch.object(hm, 'units', side_effect=fake_units), \
                 mock.patch.object(hm, 'district_values', side_effect=fake_dvals), \
                 mock.patch.object(hm, 'blocks', side_effect=fake_blocks), \
                 mock.patch.object(hm, 'load_outcomes', side_effect=AssertionError('must not read outcomes in stage 1')), \
                 contextlib.redirect_stdout(buf):
                record = hm.protocol(run)

            self.assertTrue((run / hm.PROTOCOL).is_file())
            self.assertEqual(record['exposure_statement'], 'EXPOSURE_OK')
            out_text = buf.getvalue()
            self.assertNotIn('indigenous_cases', out_text)
            self.assertNotIn('total_cases', out_text)
            self.assertNotIn('population_000', out_text)
            with self.assertRaises(FileExistsError):
                hm.protocol(run)


class SyntheticStage2DryRunTests(unittest.TestCase):
    def test_synthetic_stage2_evaluate_respects_maharashtra_and_karnataka_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root, run = _make_fake_stage2_workspace(Path(tmp))
            buf = io.StringIO()
            with mock.patch.object(hm, 'ROOT', tmp_root), \
                 mock.patch.object(hm, 'check_freeze', return_value='PASS (synthetic)'), \
                 contextlib.redirect_stdout(buf):
                result = hm.evaluate(run)

            self.assertTrue((run / hm.HOLDOUT).is_file())
            self.assertTrue((run / 'holdout_summary.csv').is_file())
            self.assertTrue((run / 'holdout_districts.csv').is_file())

            mh = result['states']['Maharashtra']
            self.assertEqual(mh['years']['2024']['primary_outcome'], 'total')
            self.assertEqual(mh['years']['2024']['baseline_series'], 'total')
            self.assertEqual(mh['years']['2024']['also_reported']['series'], 'indigenous')
            self.assertEqual(mh['years']['2024']['n'], 11)  # 12 - 1 (Mumbai + Mumbai Suburban < 90%)
            self.assertIn('Mumbai + Mumbai Suburban', mh['years']['2024']['left_out'])

            # Maharashtra 2024 was built so total aligns with V2-H (rho > 0.8) while indigenous is inverted
            self.assertGreater(mh['years']['2024']['V2-H']['rho'], 0.8)
            self.assertLess(mh['years']['2024']['also_reported']['V2-H'], -0.5)

            # Maharashtra 2025 uses indigenous outcome and 2024 total baseline
            self.assertEqual(mh['years']['2025']['primary_outcome'], 'indigenous')
            self.assertEqual(mh['years']['2025']['baseline_series'], 'total')
            self.assertEqual(mh['years']['2025']['also_reported']['series'], 'total')

            ka = result['states']['Karnataka']
            self.assertEqual(ka['years']['2024']['primary_outcome'], 'indigenous')
            self.assertEqual(ka['years']['2024']['baseline_series'], 'indigenous')
            self.assertEqual(ka['years']['2024']['n'], 9)   # 10 - 1 (unvalidated population)
            self.assertIn('Karnataka_D10', ka['years']['2024']['left_out'])

            # Second evaluate run must be refused
            with mock.patch.object(hm, 'ROOT', tmp_root), \
                 mock.patch.object(hm, 'check_freeze', return_value='PASS (synthetic)'):
                with self.assertRaises(FileExistsError):
                    hm.evaluate(run)


if __name__ == '__main__':
    unittest.main()
