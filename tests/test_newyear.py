"""Tests for scripts/newyear.py (input checks, frozen guard, folder refusal, 2026 scoring, 2025 equality)."""
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np
from osgeo import gdal, osr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import newyear  # noqa: E402
from scripts.v2 import habitat, inputs, outlook, select  # noqa: E402


def write_geotiff(path, box, bands, subdivisions=1):
    path.parent.mkdir(parents=True, exist_ok=True)
    step = inputs.STEP / subdivisions
    xmin, ymin, xmax, ymax = (v * subdivisions for v in box)
    width, height = xmax - xmin, ymax - ymin
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)
    ds = gdal.GetDriverByName('GTiff').Create(str(path), width, height, len(bands), gdal.GDT_Float32)
    ds.SetGeoTransform((xmin * step, step, 0.0, ymax * step, 0.0, -step))
    ds.SetProjection(srs.ExportToWkt())
    for i, name in enumerate(bands, 1):
        band = ds.GetRasterBand(i)
        band.SetDescription(name)
        band.SetNoDataValue(-9999.0)
        band.WriteArray(np.zeros((height, width), dtype='float32'))
    ds = None


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compare_geotiffs(test_case, path_a, path_b):
    ds_a = gdal.Open(str(path_a))
    ds_b = gdal.Open(str(path_b))
    test_case.assertIsNotNone(ds_a, str(path_a))
    test_case.assertIsNotNone(ds_b, str(path_b))
    test_case.assertEqual(ds_a.RasterCount, ds_b.RasterCount)
    test_case.assertEqual((ds_a.RasterXSize, ds_a.RasterYSize), (ds_b.RasterXSize, ds_b.RasterYSize))
    test_case.assertEqual(ds_a.GetGeoTransform(), ds_b.GetGeoTransform())
    test_case.assertEqual(ds_a.GetProjection(), ds_b.GetProjection())
    test_case.assertEqual(ds_a.GetMetadata(), ds_b.GetMetadata())
    for i in range(1, ds_a.RasterCount + 1):
        ba, bb = ds_a.GetRasterBand(i), ds_b.GetRasterBand(i)
        test_case.assertEqual(ba.GetDescription(), bb.GetDescription())
        test_case.assertEqual(ba.GetNoDataValue(), bb.GetNoDataValue())
        test_case.assertTrue(np.array_equal(ba.ReadAsArray(), bb.ReadAsArray(), equal_nan=True))
    ds_a = None
    ds_b = None


class NewyearCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_year_validation(self):
        self.assertEqual(newyear.year_at_least_2022('2022'), 2022)
        self.assertEqual(newyear.year_at_least_2022('2026'), 2026)
        with self.assertRaises(Exception):
            newyear.year_at_least_2022('2021')

    def test_fake_folder_reports_missing_incomplete_and_complete(self):
        box = (0, 0, 2, 2)
        fake_states = {'Kerala': ('Kerala', box, 14), 'Jharkhand': ('Jharkhand', box, 24)}
        with mock.patch.object(inputs, 'STATES', fake_states), \
                mock.patch.object(inputs, 'ROOT', self.tmp):
            for state in fake_states:
                folder = self.tmp / 'exports' / 'gee-exports' / state
                write_geotiff(folder / f'{state}_v2_land.tif', box, list(inputs.LAND))
                write_geotiff(folder / f'{state}_v2_hydro.tif', box, list(inputs.HYDRO), inputs.SUBDIVISIONS)
            # Kerala: complete 36 monthly bands; Jharkhand: incomplete (only 1 month)
            write_geotiff(self.tmp / 'exports' / 'gee-exports' / 'Kerala' / 'Kerala_v2_monthly_2026.tif',
                          box, list(inputs.MONTHLY))
            partial = [f'{n}_01' for n in ('rain_mm', 't2m_C', 'rh_pct')]
            write_geotiff(self.tmp / 'exports' / 'gee-exports' / 'Jharkhand' / 'Jharkhand_v2_monthly_2026.tif',
                          box, partial)

            report = newyear.inspect_year(2026, root=self.tmp)
            by_state = {r['state']: r for r in report['rows']}
            self.assertEqual(report['complete_count'], 1)
            self.assertEqual(by_state['Kerala']['monthly'], 'ok')
            self.assertEqual(by_state['Jharkhand']['monthly'], 'incomplete')
            self.assertTrue(any('Jharkhand monthly: ' in msg for msg in report['reasons']))
            text = newyear.format_check_table(report)
            self.assertIn('1 of 2 states complete', text)
            self.assertIn('actual-API CSV', text)

            # Empty directory: all missing -> complete_count == 0
            empty_tmp = self.tmp / 'empty'
            empty_tmp.mkdir()
            empty_report = newyear.inspect_year(2026, root=empty_tmp)
            self.assertEqual(empty_report['complete_count'], 0)
            self.assertTrue(all(r['monthly'] == 'missing' for r in empty_report['rows']))


class NewyearRunGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.frozen = []
        for name in ('selection.json', 'forecast_freeze.json', 'outlook_freeze.json'):
            p = self.tmp / name
            p.write_text(f'{{"name": "{name}"}}\n')
            self.frozen.append(p)

    def _fake_check(self, year, actual_path=None, actual_status='missing'):
        return {
            'year': year,
            'rows': [{'state': 'Kerala', 'monthly': 'ok', 'land': 'ok', 'hydro': 'ok',
                      'v2h_built': 'no', 'observations': 'missing', 'actual_api': actual_status,
                      'complete': True}],
            'reasons': [],
            'obs_file': self.tmp / f'malaria_ncvbdc_{year}.csv',
            'obs_status': 'missing',
            'actual_file': Path(actual_path or (self.tmp / 'actual_api_2026.csv')),
            'actual_status': actual_status,
            'complete_count': 1,
        }

    def test_existing_folder_stops_run_before_any_step(self):
        out_root = self.tmp / 'out'
        day = newyear.utc_now()[:10]
        (out_root / 'runs' / f'v2h-{day}').mkdir(parents=True)
        with mock.patch.object(newyear, 'inspect_year', return_value=self._fake_check(2025)), \
                mock.patch.object(newyear, 'run_v2h_state') as mock_v2h:
            rc = newyear.run_year(2025, out_root=out_root, frozen_records=self.frozen)
        self.assertEqual(rc, 1)
        mock_v2h.assert_not_called()
        self.assertFalse((out_root / 'runs' / f'newyear-2025-{day}').exists())

    def test_frozen_file_change_fails_the_run(self):
        out_root = self.tmp / 'out'

        def mutate_frozen(state, year, output):
            self.frozen[2].write_text('{"tampered": true}\n')
            Path(output).mkdir(parents=True, exist_ok=True)
            return True, None

        with mock.patch.object(newyear, 'inspect_year', return_value=self._fake_check(2025)), \
                mock.patch.object(newyear, 'run_v2h_state', side_effect=mutate_frozen):
            rc = newyear.run_year(2025, out_root=out_root, frozen_records=self.frozen)
        self.assertEqual(rc, 1)
        day = newyear.utc_now()[:10]
        rec = json.loads((out_root / 'runs' / f'newyear-2025-{day}' / 'run.json').read_text())
        self.assertEqual(rec['status'], 'fail')
        self.assertIn('frozen_error', rec)
        self.assertNotEqual(rec['frozen_sha256_before'], rec['frozen_sha256_after'])

    def test_scoring_runs_only_for_2026_when_actual_csv_exists(self):
        out_2025 = self.tmp / 'out_2025'
        actual = self.tmp / 'actual_api_2026.csv'
        actual.write_text('state,boundary_objectid,indigenous_api\nKerala,1,0.0\n')
        fake_proc = subprocess.CompletedProcess([], 0, stdout='ok', stderr='')

        def sub_side_effect(cmd, **kw):
            if 'date' in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout='2026-12-11T00:00:00Z\n', stderr='')
            if 'git' in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout='abc123\n', stderr='')
            return fake_proc

        with mock.patch.object(newyear, 'inspect_year', return_value=self._fake_check(2025, actual, 'skipped')), \
                mock.patch.object(newyear, 'run_v2h_state', return_value=(True, None)), \
                mock.patch.object(newyear, 'resolve_outlook_year_runs',
                                  return_value=((2022, 2023, 2024, 2025), {2025: out_2025 / 'runs/v2h-2026-12-11'}, None)), \
                mock.patch.object(newyear.subprocess, 'run', side_effect=sub_side_effect) as mock_sub:
            rc_2025 = newyear.run_year(2025, actual_path=actual, out_root=out_2025, frozen_records=self.frozen)
        self.assertEqual(rc_2025, 0)
        self.assertFalse(any('score_forecast' in str(c.args[0]) for c in mock_sub.call_args_list))

        out_2026 = self.tmp / 'out_2026'
        with mock.patch.object(newyear, 'inspect_year', return_value=self._fake_check(2026, actual, 'ok')), \
                mock.patch.object(newyear, 'run_v2h_state', return_value=(True, None)), \
                mock.patch.object(newyear, 'resolve_outlook_year_runs',
                                  return_value=((2022, 2023, 2024, 2025, 2026), {2026: out_2026 / 'runs/v2h-2026-12-11'}, None)), \
                mock.patch.object(newyear.subprocess, 'run', side_effect=sub_side_effect) as mock_sub:
            rc_2026 = newyear.run_year(2026, actual_path=actual, out_root=out_2026, frozen_records=self.frozen)
        self.assertEqual(rc_2026, 0)
        score_calls = [c.args[0] for c in mock_sub.call_args_list if 'scripts.predictor.score_forecast' in c.args[0]]
        self.assertEqual(len(score_calls), 1)
        self.assertNotIn('--force', score_calls[0])

    def test_non_empty_score_folder_skips_scoring_without_blocking_run(self):
        out_root = self.tmp / 'out_scored'
        score_dir = out_root / 'data' / 'predictor' / 'forecast_2026' / 'score_2026'
        score_dir.mkdir(parents=True)
        (score_dir / 'score_2026.csv').write_text('existing\n')
        actual = self.tmp / 'actual_api_2026.csv'
        actual.write_text('state,boundary_objectid,indigenous_api\nKerala,1,0.0\n')
        fake_proc = subprocess.CompletedProcess([], 0, stdout='ok', stderr='')

        def sub_side_effect(cmd, **kw):
            if 'date' in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout='2026-12-11T00:00:00Z\n', stderr='')
            if 'git' in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout='abc123\n', stderr='')
            return fake_proc

        with mock.patch.object(newyear, 'inspect_year', return_value=self._fake_check(2026, actual, 'ok')), \
                mock.patch.object(newyear, 'run_v2h_state', return_value=(True, None)), \
                mock.patch.object(newyear, 'resolve_outlook_year_runs',
                                  return_value=((2022, 2023, 2024, 2025, 2026), {2026: out_root / 'runs/v2h-2026-12-11'}, None)), \
                mock.patch.object(newyear.subprocess, 'run', side_effect=sub_side_effect) as mock_sub:
            rc = newyear.run_year(2026, actual_path=actual, out_root=out_root, frozen_records=self.frozen)
        self.assertEqual(rc, 0)
        self.assertFalse(any('score_forecast' in str(c.args[0]) for c in mock_sub.call_args_list))
        rec = json.loads((out_root / 'runs' / 'newyear-2026-2026-12-11' / 'run.json').read_text())
        self.assertEqual(rec['status'], 'pass')
        self.assertEqual(rec['steps']['score_forecast']['status'], 'skipped')
        self.assertTrue(rec['steps']['score_forecast']['reason'].startswith('already scored: '))

    def test_partial_run_when_outlook_is_skipped_exits_one(self):
        out_root = self.tmp / 'out_partial'
        six_states = [
            {'state': s, 'monthly': 'ok' if i < 6 else 'missing', 'land': 'ok', 'hydro': 'ok',
             'v2h_built': 'no', 'observations': 'missing', 'actual_api': 'skipped', 'complete': i < 6}
            for i, s in enumerate(select.ALL_STATES)
        ]
        check = {
            'year': 2025,
            'rows': six_states,
            'reasons': [],
            'obs_file': self.tmp / 'malaria_ncvbdc_2025.csv',
            'obs_status': 'missing',
            'actual_file': self.tmp / 'actual_api_2026.csv',
            'actual_status': 'skipped',
            'complete_count': 6,
        }
        buf = io.StringIO()
        with mock.patch.object(newyear, 'inspect_year', return_value=check), \
                mock.patch.object(newyear, 'run_v2h_state', return_value=(True, None)), \
                redirect_stdout(buf):
            rc = newyear.run_year(2025, out_root=out_root, frozen_records=self.frozen)
        self.assertEqual(rc, 1)
        self.assertIn('New-year run partial: outlook skipped (', buf.getvalue())
        day = newyear.utc_now()[:10]
        rec = json.loads((out_root / 'runs' / f'newyear-2025-{day}' / 'run.json').read_text())
        self.assertEqual(rec['status'], 'partial')
        self.assertEqual(rec['steps']['outlook']['status'], 'skipped')

    def test_run_v2h_state_catches_unexpected_exception_and_writes_fail_checks(self):
        out_dir = self.tmp / 'Kerala-2025'
        with mock.patch.object(habitat, 'build', side_effect=ZeroDivisionError('boom')):
            ok, err = newyear.run_v2h_state('Kerala', 2025, out_dir)
        self.assertFalse(ok)
        self.assertEqual(err, 'boom')
        checks = json.loads((out_dir / 'checks.json').read_text())
        self.assertEqual(checks['status'], 'fail')
        self.assertEqual(checks['failure'], 'boom')

    def test_resolve_outlook_year_runs_prefers_out_root_before_repo_root(self):
        base = self.tmp / 'scratch'
        fake_root = self.tmp / 'repo'
        for r, folder in ((base, 'v2h-2026-12-10'), (fake_root, 'v2h-2026-12-11')):
            for s in select.ALL_STATES:
                d = r / 'runs' / folder / f'{s}-2026'
                d.mkdir(parents=True)
                (d / 'v2h.tif').write_text('')
                (d / 'districts.csv').write_text('')
        v2h_2027 = base / 'runs' / 'v2h-2026-12-12'
        for s in select.ALL_STATES:
            d = v2h_2027 / f'{s}-2027'
            d.mkdir(parents=True)
            (d / 'v2h.tif').write_text('')
            (d / 'districts.csv').write_text('')
        with mock.patch.object(newyear, 'ROOT', fake_root):
            years, year_runs, reason = newyear.resolve_outlook_year_runs(2027, v2h_2027, base=base)
        self.assertIsNone(reason)
        self.assertEqual(years, (2022, 2023, 2024, 2025, 2026, 2027))
        self.assertEqual(year_runs[2026], base / 'runs' / 'v2h-2026-12-10')
        self.assertEqual(year_runs[2027], v2h_2027)

    def test_relative_actual_path_is_resolved_before_use(self):
        report = newyear.inspect_year(2026, actual_path=Path('data/observations/actual_api_2026.csv'))
        self.assertTrue(report['actual_file'].is_absolute())
        self.assertEqual(report['actual_file'], (ROOT / 'data' / 'observations' / 'actual_api_2026.csv').resolve())


@unittest.skipUnless((ROOT / 'exports' / 'gee-exports' / 'Kerala').is_dir(), 'exports/gee-exports/ absent')
class Equality2025Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_kerala_2025_v2h_matches_frozen_run(self):
        rc = newyear.main(['2025', '--run', '--states', 'Kerala', '--out-root', str(self.tmp)])
        self.assertEqual(rc, 1)
        day = newyear.utc_now()[:10]
        rec = json.loads((self.tmp / 'runs' / f'newyear-2025-{day}' / 'run.json').read_text())
        self.assertEqual(rec['status'], 'partial')
        self.assertEqual(rec['states']['Kerala']['status'], 'pass')
        built = self.tmp / 'runs' / f'v2h-{day}' / 'Kerala-2025'
        frozen = ROOT / 'runs' / 'v2h-2026-11-29' / 'Kerala-2025'

        compare_geotiffs(self, built / 'v2h.tif', frozen / 'v2h.tif')
        compare_geotiffs(self, built / 'climate_filled_mask.tif', frozen / 'climate_filled_mask.tif')
        self.assertEqual((built / 'districts.csv').read_bytes(), (frozen / 'districts.csv').read_bytes())

        built_checks = json.loads((built / 'checks.json').read_text())
        frozen_checks = json.loads((frozen / 'checks.json').read_text())
        built_checks.pop('started_utc', None)
        frozen_checks.pop('started_utc', None)
        self.assertEqual(built_checks, frozen_checks)

    def test_outlook_2022_to_2025_matches_frozen_outputs(self):
        out_dir = self.tmp / 'outlook'
        with mock.patch.object(sys, 'argv', ['outlook', '--out-dir', str(out_dir)]):
            self.assertEqual(outlook.main(), 0)
        freeze = json.loads((ROOT / 'data' / 'suitability_outlook' / 'outlook_freeze.json').read_text())
        for name, expected_sha in freeze['outputs_sha256'].items():
            self.assertEqual(sha256(out_dir / name), expected_sha, f'SHA-256 mismatch for {name}')


class PublishUnitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.frozen = []
        for name in ('selection.json', 'forecast_freeze.json', 'outlook_freeze.json'):
            p = self.tmp / name
            p.write_text(f'{{"name": "{name}"}}\n')
            self.frozen.append(p)

    def _write_v2h_run(self, run_dir, state, year, value, status='pass'):
        run_dir.mkdir(parents=True, exist_ok=True)
        ds = gdal.GetDriverByName('GTiff').Create(str(run_dir / 'v2h.tif'), 2, 2, 2, gdal.GDT_Float32)
        ds.SetGeoTransform((76.0, 0.01, 0.0, 11.0, 0.0, -0.01))
        ds.SetProjection('EPSG:4326')
        for idx, desc in ((1, 'combined'), (2, 'rural')):
            band = ds.GetRasterBand(idx)
            band.SetDescription(desc)
            band.SetNoDataValue(-9999.0)
            band.WriteArray(np.full((2, 2), value if idx == 1 else 0.1, dtype='float32'))
        ds = None
        (run_dir / 'districts.csv').write_text(
            'objectid,district,area_coverage,below_90_percent,combined_area_mean\n'
            f'1,Alpha,0.95,False,{value}\n'
            f'2,Beta,0.85,True,{value + 0.1}\n',
            encoding='utf-8',
        )
        (run_dir / 'checks.json').write_text(json.dumps({'status': status}) + '\n', encoding='utf-8')

    def _seed_maps_root(self, maps_root, states=('Kerala', 'Jharkhand')):
        v2h_dir = maps_root / 'malaria-v2h'
        v2h_dir.mkdir(parents=True, exist_ok=True)
        manifest = {'Other-2022-V2H.tif': {'sha256': 'keep-old-entry'}}
        for state in states:
            for yr in (2022, 2023, 2024, 2025):
                tif = v2h_dir / f'{state}-{yr}-V2H.tif'
                tif.write_bytes(b'old-tif')
                manifest[tif.name] = {'sha256': f'old-{state}-{yr}'}
            fc = {
                'type': 'FeatureCollection',
                'features': [
                    {
                        'type': 'Feature',
                        'properties': {
                            'district': 'Alpha',
                            'state': state,
                            'boundary_objectid': 1,
                            'v2h_2022': 0.2,
                            'coverage_pct_2022': 95.0,
                            'flag_2022': None,
                        },
                        'geometry': {'type': 'Point', 'coordinates': [76.0, 11.0]},
                    },
                    {
                        'type': 'Feature',
                        'properties': {
                            'district': 'Beta',
                            'state': state,
                            'boundary_objectid': 2,
                            'v2h_2022': 0.3,
                            'coverage_pct_2022': 85.0,
                            'flag_2022': 'Coverage below 90%',
                        },
                        'geometry': {'type': 'Point', 'coordinates': [76.1, 11.1]},
                    },
                ],
            }
            gj = v2h_dir / f'{state}-district-suitability.geojson'
            gj.write_text(json.dumps(fc) + '\n', encoding='utf-8')
            manifest[gj.name] = {'sha256': sha256(gj)}
        (v2h_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        return v2h_dir

    def test_publish_refuses_without_run_record(self):
        out_root = self.tmp / 'out'
        maps_root = self.tmp / 'maps'
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = newyear.publish_year(2026, maps_root=maps_root, out_root=out_root, frozen_records=self.frozen)
        self.assertEqual(rc, 1)
        self.assertIn('no run record found for 2026', buf.getvalue())
        self.assertFalse(maps_root.exists())

    def test_publish_refuses_when_no_state_passed(self):
        out_root = self.tmp / 'out'
        maps_root = self.tmp / 'maps'
        rec_dir = out_root / 'runs' / 'newyear-2026-2026-12-11'
        rec_dir.mkdir(parents=True)
        (rec_dir / 'run.json').write_text(json.dumps({
            'year': 2026,
            'states': {'Kerala': {'status': 'fail', 'reason': 'boom'}},
            'steps': {'outlook': {'status': 'skipped', 'reason': 'V2-H failed'}},
            'outputs': {'outlook_dir': None},
            'frozen_sha256_before': {},
            'frozen_sha256_after': {},
        }) + '\n', encoding='utf-8')
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = newyear.publish_year(2026, maps_root=maps_root, out_root=out_root, frozen_records=self.frozen)
        self.assertEqual(rc, 1)
        self.assertIn('did not pass for any state', buf.getvalue())
        self.assertFalse(maps_root.exists())

    def test_partial_publish_keeps_old_entries_and_fields_and_writes_years_json(self):
        out_root = self.tmp / 'out'
        maps_root = self.tmp / 'maps'
        v2h_dir = self._seed_maps_root(maps_root, states=('Kerala', 'Jharkhand'))

        kerala_run = out_root / 'runs' / 'v2h-2026-12-11' / 'Kerala-2026'
        self._write_v2h_run(kerala_run, 'Kerala', 2026, 0.42, status='pass')
        rec_dir = out_root / 'runs' / 'newyear-2026-2026-12-11'
        rec_dir.mkdir(parents=True)
        (rec_dir / 'run.json').write_text(json.dumps({
            'year': 2026,
            'states': {
                'Kerala': {'status': 'pass', 'output': str(kerala_run)},
                'Jharkhand': {'status': 'skipped', 'reason': 'incomplete inputs', 'output': None},
            },
            'steps': {'outlook': {'status': 'skipped', 'reason': 'missing Jharkhand'}},
            'outputs': {'outlook_dir': None},
            'frozen_sha256_before': {'a': '1'},
            'frozen_sha256_after': {'a': '1'},
        }) + '\n', encoding='utf-8')

        fake_states = {'Kerala': ('Kerala', (0, 0, 2, 2), 2), 'Jharkhand': ('Jharkhand', (0, 0, 2, 2), 2)}
        buf = io.StringIO()
        with mock.patch.object(inputs, 'STATES', fake_states), redirect_stdout(buf):
            rc = newyear.publish_year(2026, maps_root=maps_root, out_root=out_root, frozen_records=self.frozen)
        self.assertEqual(rc, 1, buf.getvalue())
        self.assertIn('Skipped states (V2-H did not pass): Jharkhand (skipped: incomplete inputs)', buf.getvalue())
        self.assertIn('outlook not published (missing Jharkhand); the atlas still shows the outlook of 2022-2025',
                      buf.getvalue())
        self.assertTrue((v2h_dir / 'Kerala-2026-V2H.tif').is_file())
        self.assertFalse((v2h_dir / 'Jharkhand-2026-V2H.tif').exists())

        manifest = json.loads((v2h_dir / 'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['Other-2022-V2H.tif'], {'sha256': 'keep-old-entry'})
        self.assertEqual(manifest['Jharkhand-2025-V2H.tif'], {'sha256': 'old-Jharkhand-2025'})
        self.assertEqual(manifest['Kerala-2026-V2H.tif']['sha256'], sha256(v2h_dir / 'Kerala-2026-V2H.tif'))
        self.assertEqual(manifest['Kerala-district-suitability.geojson']['sha256'],
                         sha256(v2h_dir / 'Kerala-district-suitability.geojson'))

        gj = json.loads((v2h_dir / 'Kerala-district-suitability.geojson').read_text(encoding='utf-8'))
        p0, p1 = gj['features'][0]['properties'], gj['features'][1]['properties']
        self.assertEqual(p0['v2h_2022'], 0.2)
        self.assertAlmostEqual(p0['v2h_2026'], 0.42, places=6)
        self.assertEqual(p0['coverage_pct_2026'], 95.0)
        self.assertIsNone(p0['flag_2026'])
        self.assertEqual(p1['flag_2026'], 'Coverage below 90%')
        self.assertEqual(gj['features'][0]['geometry'], {'type': 'Point', 'coordinates': [76.0, 11.0]})

        years = json.loads((v2h_dir / 'years.json').read_text(encoding='utf-8'))
        self.assertEqual(years, {'years': [2022, 2023, 2024, 2025]})
        self.assertFalse((maps_root / 'suitability-outlook' / 'outlook_meta.json').exists())

    def test_publish_with_outlook_and_default_maps_root_calls_atlas_and_records_publish(self):
        out_root = self.tmp / 'out'
        fake_root = self.tmp / 'repo'
        maps_root = fake_root / 'maps' / 'interactive'
        v2h_dir = self._seed_maps_root(maps_root, states=('Kerala',))

        kerala_run = out_root / 'runs' / 'v2h-2026-12-11' / 'Kerala-2026'
        self._write_v2h_run(kerala_run, 'Kerala', 2026, 0.55, status='pass')
        outlook_dir = out_root / 'data' / 'suitability_outlook_2026-12-11'
        outlook_dir.mkdir(parents=True)
        (outlook_dir / 'district_outlook.csv').write_text('state,boundary_objectid\n', encoding='utf-8')

        rec_dir = out_root / 'runs' / 'newyear-2026-2026-12-11'
        rec_dir.mkdir(parents=True)
        (rec_dir / 'run.json').write_text(json.dumps({
            'year': 2026,
            'states': {'Kerala': {'status': 'pass', 'output': str(kerala_run)}},
            'steps': {'outlook': {'status': 'pass', 'dir': str(outlook_dir), 'years': [2022, 2023, 2024, 2025, 2026]}},
            'outputs': {'outlook_dir': str(outlook_dir)},
            'frozen_sha256_before': {'a': '1'},
            'frozen_sha256_after': {'a': '1'},
        }) + '\n', encoding='utf-8')

        calls = []

        def fake_sub(cmd, **kw):
            calls.append(cmd)
            if 'date' in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout='2026-12-11T08:00:00Z\n', stderr='')
            return subprocess.CompletedProcess(cmd, 0, stdout='PASS\n', stderr='')

        fake_states = {'Kerala': ('Kerala', (0, 0, 2, 2), 2)}
        with mock.patch.object(newyear, 'ROOT', fake_root), \
                mock.patch.object(inputs, 'STATES', fake_states), \
                mock.patch.object(newyear.subprocess, 'run', side_effect=fake_sub):
            rc = newyear.publish_year(2026, maps_root=None, out_root=out_root, frozen_records=self.frozen)
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads((v2h_dir / 'years.json').read_text()), {'years': [2022, 2023, 2024, 2025, 2026]})
        meta = json.loads((maps_root / 'suitability-outlook' / 'outlook_meta.json').read_text())
        self.assertEqual(meta['years'], [2022, 2023, 2024, 2025, 2026])
        self.assertEqual(meta['outlook_dir'], str(outlook_dir))
        self.assertTrue(any('build_next_year_layers.py' in str(c) for c in calls))
        self.assertTrue(any('build_qgis_atlas.py' in str(c) for c in calls))
        self.assertTrue(any('check_qgis_atlas.py' in str(c) for c in calls))

        rec = json.loads((rec_dir / 'run.json').read_text())
        self.assertEqual(rec['publish']['status'], 'pass')
        self.assertEqual(rec['publish']['atlas_build']['status'], 'pass')
        self.assertEqual(rec['publish']['atlas_check']['status'], 'pass')


    def _fake_repo_run(self, outlook, states=('Kerala',), in_repo_maps=False):
        """Fake repo root with a run record; return (fake_root, maps_root, rec_dir, fake_states)."""
        fake_root = self.tmp / 'repo'
        maps_root = fake_root / 'maps' / 'interactive' if in_repo_maps else self.tmp / 'maps'
        self._seed_maps_root(maps_root, states=states)
        rec_dir = fake_root / 'runs' / 'newyear-2026-2026-12-11'
        rec_dir.mkdir(parents=True)
        run_states = {}
        for state in states:
            run = fake_root / 'runs' / 'v2h-2026-12-11' / f'{state}-2026'
            self._write_v2h_run(run, state, 2026, 0.42)
            run_states[state] = {'status': 'pass', 'output': str(run)}
        (rec_dir / 'run.json').write_text(json.dumps({
            'year': 2026, 'states': run_states,
            'steps': {'outlook': outlook}, 'outputs': {'outlook_dir': None},
            'frozen_sha256_before': {'a': '1'}, 'frozen_sha256_after': {'a': '1'},
        }) + '\n', encoding='utf-8')
        fake_states = {s: (s, (0, 0, 2, 2), 2) for s in states}
        return fake_root, maps_root, rec_dir, fake_states

    @staticmethod
    def _tree(root):
        return {str(p.relative_to(root)): p.read_bytes() for p in sorted(Path(root).rglob('*')) if p.is_file()}

    def test_maps_root_writes_publish_json_and_nothing_in_repo(self):
        fake_root, maps_root, rec_dir, fake_states = self._fake_repo_run({'status': 'skipped', 'reason': 'x'})
        before = self._tree(fake_root)
        with mock.patch.object(newyear, 'ROOT', fake_root), mock.patch.object(inputs, 'STATES', fake_states), \
                redirect_stdout(io.StringIO()):
            newyear.publish_year(2026, maps_root=maps_root, out_root=fake_root, frozen_records=self.frozen)
        self.assertEqual(self._tree(fake_root), before)
        record = json.loads((maps_root / 'publish.json').read_text())
        self.assertEqual(record['v2h']['published_states'], ['Kerala'])

    def test_outlook_not_passed_is_partial_and_leaves_outlook_untouched(self):
        fake_root, maps_root, rec_dir, fake_states = self._fake_repo_run({'status': 'fail', 'reason': 'boom'})
        meta_dir = maps_root / 'suitability-outlook'
        meta_dir.mkdir(parents=True)
        (meta_dir / 'outlook_meta.json').write_text(json.dumps({'years': [2022, 2025], 'outlook_dir': 'd'}))
        (meta_dir / 'Kerala-outlook.geojson').write_text('old\n')
        buf = io.StringIO()
        with mock.patch.object(newyear, 'ROOT', fake_root), mock.patch.object(inputs, 'STATES', fake_states), \
                redirect_stdout(buf):
            rc = newyear.publish_year(2026, maps_root=maps_root, out_root=fake_root, frozen_records=self.frozen)
        self.assertEqual(rc, 1)
        self.assertIn('outlook not published (boom); the atlas still shows the outlook of 2022-2025', buf.getvalue())
        self.assertEqual((meta_dir / 'Kerala-outlook.geojson').read_text(), 'old\n')
        self.assertEqual(json.loads((maps_root / 'publish.json').read_text())['status'], 'partial')

    def test_state_failure_still_writes_manifest_and_years_and_skips_atlas(self):
        states = ('Kerala', 'Jharkhand')
        fake_root, maps_root, rec_dir, fake_states = self._fake_repo_run({'status': 'pass'}, states=states, in_repo_maps=True)
        real = newyear.publish_v2h_raster

        def flaky(state, *args):
            if state == 'Jharkhand':
                raise ValueError('copy differs')
            return real(state, *args)

        calls = []

        def fake_sub(cmd, **kw):
            if 'date' in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout='2026-12-11T08:00:00Z\n', stderr='')
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout='', stderr='')

        buf = io.StringIO()
        with mock.patch.object(newyear, 'ROOT', fake_root), mock.patch.object(inputs, 'STATES', fake_states), \
                mock.patch.object(newyear, 'publish_v2h_raster', side_effect=flaky), \
                mock.patch.object(newyear.subprocess, 'run', side_effect=fake_sub), \
                redirect_stdout(buf):
            rc = newyear.publish_year(2026, maps_root=None, out_root=fake_root, frozen_records=self.frozen)
        self.assertEqual(rc, 1)
        v2h_dir = maps_root / 'malaria-v2h'
        self.assertFalse(calls)
        self.assertTrue((v2h_dir / 'years.json').is_file())
        manifest = json.loads((v2h_dir / 'manifest.json').read_text())
        self.assertEqual(manifest['Kerala-2026-V2H.tif']['sha256'], sha256(v2h_dir / 'Kerala-2026-V2H.tif'))
        publish = json.loads((rec_dir / 'run.json').read_text())['publish']
        self.assertEqual(publish['status'], 'partial')
        self.assertEqual(list(publish['v2h']['failed_states']), ['Jharkhand'])

    def test_years_left_out_are_printed_and_recorded(self):
        v2h_dir = self._seed_maps_root(self.tmp / 'maps', states=('Kerala', 'Jharkhand'))
        (v2h_dir / 'Kerala-2026-V2H.tif').write_bytes(b'x')
        left_out = {}
        buf = io.StringIO()
        with redirect_stdout(buf):
            years = newyear.write_v2h_years_json(v2h_dir, left_out)
        self.assertEqual(years, [2022, 2023, 2024, 2025])
        self.assertEqual(left_out, {2026: ['Jharkhand']})
        self.assertIn('Year 2026 left out of years.json: no raster for Jharkhand', buf.getvalue())


class PublishEquality2025Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_publish_2025_from_frozen_runs_matches_committed_v2h(self):
        committed_v2h = ROOT / 'maps' / 'interactive' / 'malaria-v2h'
        scratch = self.tmp / 'work'
        scratch_maps = self.tmp / 'maps'
        scratch_v2h = scratch_maps / 'malaria-v2h'
        shutil.copytree(committed_v2h, scratch_v2h)

        manifest = json.loads((scratch_v2h / 'manifest.json').read_text(encoding='utf-8'))
        for state in select.ALL_STATES:
            (scratch_v2h / f'{state}-2025-V2H.tif').unlink()
            manifest.pop(f'{state}-2025-V2H.tif', None)
            gj_path = scratch_v2h / f'{state}-district-suitability.geojson'
            fc = json.loads(gj_path.read_text(encoding='utf-8'))
            for feat in fc['features']:
                for key in ('v2h_2025', 'coverage_pct_2025', 'flag_2025'):
                    feat['properties'].pop(key, None)
            gj_path.write_text(json.dumps(fc, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
            manifest[gj_path.name] = {'sha256': sha256(gj_path)}
        (scratch_v2h / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')

        rec_dir = scratch / 'runs' / 'newyear-2025-2026-11-29'
        rec_dir.mkdir(parents=True)
        (rec_dir / 'run.json').write_text(json.dumps({
            'year': 2025,
            'states': {
                s: {'status': 'pass', 'output': f'runs/v2h-2026-11-29/{s}-2025'}
                for s in select.ALL_STATES
            },
            'steps': {'outlook': {'status': 'skipped', 'reason': 'test V2-H publish equality only'}},
            'outputs': {'outlook_dir': None},
            'frozen_sha256_before': {'ok': '1'},
            'frozen_sha256_after': {'ok': '1'},
        }) + '\n', encoding='utf-8')

        rc = newyear.main(['2025', '--publish', '--out-root', str(scratch), '--maps-root', str(scratch_maps)])
        self.assertEqual(rc, 1)  # outlook step is skipped in this record, so publish is partial
        self.assertEqual(json.loads((scratch_maps / 'publish.json').read_text())['status'], 'partial')
        self.assertEqual(json.loads((scratch_v2h / 'years.json').read_text()), {'years': [2022, 2023, 2024, 2025]})

        for state in select.ALL_STATES:
            compare_geotiffs(self, scratch_v2h / f'{state}-2025-V2H.tif', committed_v2h / f'{state}-2025-V2H.tif')
            got_fc = json.loads((scratch_v2h / f'{state}-district-suitability.geojson').read_text(encoding='utf-8'))
            exp_fc = json.loads((committed_v2h / f'{state}-district-suitability.geojson').read_text(encoding='utf-8'))
            self.assertEqual(len(got_fc['features']), len(exp_fc['features']))
            for gf, ef in zip(got_fc['features'], exp_fc['features']):
                for key in ('v2h_2025', 'coverage_pct_2025', 'flag_2025'):
                    self.assertEqual(gf['properties'][key], ef['properties'][key], (state, key))


if __name__ == '__main__':
    unittest.main()
