"""scripts/v2/outlook.py: suitability outlook from the V2-H scores (climate only)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from osgeo import gdal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.v2 import outlook  # noqa: E402

NAN = np.nan


class ClimatologyTests(unittest.TestCase):
    def test_mean_and_population_sd(self):
        arrays = [np.array([[1.0, 2.0]]), np.array([[3.0, 2.0]]), np.array([[5.0, 2.0]])]
        mean, spread, partial = outlook.climatology(arrays)
        self.assertEqual(mean.tolist(), [[3.0, 2.0]])
        self.assertAlmostEqual(spread[0, 0], np.std([1, 3, 5]))
        self.assertEqual(spread[0, 1], 0.0)
        self.assertEqual(partial, 0)

    def test_cell_missing_in_one_year_is_left_empty_and_counted(self):
        arrays = [np.array([[1.0, 1.0]]), np.array([[NAN, 1.0]]), np.array([[1.0, 1.0]])]
        mean, spread, partial = outlook.climatology(arrays)
        self.assertTrue(np.isnan(mean[0, 0]) and np.isnan(spread[0, 0]))
        self.assertEqual(mean[0, 1], 1.0)
        self.assertEqual(partial, 1)


class MetricTests(unittest.TestCase):
    def test_spearman_and_mae_skip_missing_cells(self):
        a = np.array([1.0, 2.0, 3.0, 4.0, NAN])
        b = np.array([10.0, 20.0, 30.0, 40.0, 50.0])
        self.assertAlmostEqual(outlook.spearman(a, b), 1.0)
        self.assertAlmostEqual(outlook.mae(a, b), np.mean([9, 18, 27, 36]))
        self.assertTrue(np.isnan(outlook.spearman(a[:2], b[:2])))

    def test_predictors_use_only_earlier_years(self):
        years = {2022: np.array([1.0, 2.0]), 2023: np.array([3.0, 4.0]), 2024: np.array([5.0, 6.0]), 2025: np.array([7.0, 8.0])}
        before = outlook.predictors(years, 2025)
        years[2025] = np.array([99.0, -99.0])           # change the target year
        after = outlook.predictors(years, 2025)
        for name in before:
            self.assertEqual(before[name].tolist(), after[name].tolist())
        self.assertEqual(before['last_year'].tolist(), [5.0, 6.0])
        self.assertEqual(before['mean_of_earlier_years'].tolist(), [3.0, 4.0])


class DistrictTests(unittest.TestCase):
    def table(self):
        def item(name, means, flag=False):
            return {'district': name, 'years': {y: (m, flag and y == 2024) for y, m in zip(outlook.YEARS, means)}}
        return {'1': item('A', [0.1, 0.2, 0.3, 0.4]), '2': item('B', [0.5, 0.5, 0.5, 0.5]),
                '3': item('C', [0.9, 0.9, 0.9, 0.9], flag=True)}

    def test_expected_rank_and_flag(self):
        rows = {r['district']: r for r in outlook.district_outlook('X', self.table())}
        self.assertAlmostEqual(rows['A']['expected_score'], 0.25)
        self.assertEqual((rows['A']['lowest_year'], rows['A']['highest_year']), (0.1, 0.4))
        self.assertEqual(rows['B']['rank_in_state'], 1)              # C is flagged, so B ranks first
        self.assertEqual(rows['A']['rank_in_state'], 2)
        self.assertEqual(rows['C']['rank_in_state'], '')
        self.assertTrue(rows['C']['below_90_percent_any_year'])


class BacktestMaskTests(unittest.TestCase):
    def test_district_flag_of_a_later_year_does_not_drop_an_earlier_target(self):
        def item(flag_2025):
            return {'district': 'D', 'years': {y: (0.1 * (k + 1), flag_2025 and y == 2025) for k, y in enumerate(outlook.YEARS)}}
        table = {'1': item(False), '2': item(True), '3': item(False), '4': item(False)}
        scores = {y: np.array([[0.1, 0.2, 0.3]]) for y in outlook.YEARS}
        rows = {(r['target_year'], r['predictor']): r for r in outlook.backtest_state('X', scores, table)}
        self.assertEqual(rows[(2023, 'last_year')]['districts_used'], 4)       # flag of 2025 is not used for 2023
        self.assertEqual(rows[(2024, 'last_year')]['districts_used'], 4)
        self.assertEqual(rows[(2025, 'last_year')]['districts_used'], 3)       # flagged in the target year: left out


class RasterAndGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_raster_round_trip_keeps_grid_and_nodata(self):
        grid = (3, 2, (10.0, 0.01, 0.0, 20.0, 0.0, -0.01), gdal.Open(str(self.make_source())).GetProjection())
        values = np.array([[0.1, NAN, 0.3], [0.4, 0.5, NAN]])
        path = self.tmp / 'out.tif'
        outlook.write_raster(path, values, grid)
        ds = gdal.Open(str(path))
        back = ds.GetRasterBand(1).ReadAsArray().astype('float64')
        self.assertEqual(ds.GetGeoTransform(), grid[2])
        self.assertEqual(ds.GetRasterBand(1).GetNoDataValue(), outlook.NODATA)
        self.assertTrue(np.allclose(np.where(back == outlook.NODATA, NAN, back), values, equal_nan=True, atol=1e-6))

    def make_source(self):
        path = self.tmp / 'src.tif'
        ds = gdal.GetDriverByName('GTiff').Create(str(path), 3, 2, 1, gdal.GDT_Float32)
        ds.SetProjection('EPSG:4326')
        ds = None
        return path

    def test_existing_freeze_record_is_not_replaced_without_force(self):
        (self.tmp / 'outlook_freeze.json').write_text('{}')
        with mock.patch.object(sys, 'argv', ['outlook', '--out-dir', str(self.tmp)]):
            with self.assertRaises(SystemExit) as caught:
                outlook.main()
        self.assertIn('already exists', str(caught.exception))
        self.assertEqual((self.tmp / 'outlook_freeze.json').read_text(), '{}')


class YearParameterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _write_run(self, base, state, year, score_value):
        folder = base / f'{state}-{year}'
        folder.mkdir(parents=True)
        ds = gdal.GetDriverByName('GTiff').Create(str(folder / 'v2h.tif'), 2, 2, 1, gdal.GDT_Float32)
        ds.SetGeoTransform((10.0, 0.01, 0.0, 20.0, 0.0, -0.01))
        ds.SetProjection('EPSG:4326')
        band = ds.GetRasterBand(1)
        band.SetDescription('combined')
        band.SetNoDataValue(-9999.0)
        band.WriteArray(np.array([[score_value, score_value + 0.05], [score_value + 0.1, score_value + 0.15]], dtype='float32'))
        ds = None
        (folder / 'districts.csv').write_text(
            'objectid,district,combined_area_mean,below_90_percent\n'
            f'1,Alpha,{score_value},False\n'
            f'2,Beta,{score_value + 0.1:.4f},False\n'
            f'3,Gamma,{score_value + 0.2:.4f},False\n'
        )

    def test_five_years_with_per_year_run_override(self):
        base_a = self.tmp / 'runs_a'
        base_b = self.tmp / 'runs_b'
        years = (2022, 2023, 2024, 2025, 2026)
        with mock.patch.object(outlook, 'STATES', ('Kerala',)):
            for year in years[:-1]:
                self._write_run(base_a, 'Kerala', year, 0.1 * (year - 2021))
            self._write_run(base_b, 'Kerala', 2026, 0.5)
            out_dir = self.tmp / 'out'
            argv = ['outlook', '--out-dir', str(out_dir), '--years', *(str(y) for y in years),
                    '--run-dir', str(base_a), '--year-run', f'2026={base_b}']
            with mock.patch.object(sys, 'argv', argv):
                self.assertEqual(outlook.main(), 0)
        summary = (out_dir / 'backtest_summary.txt').read_text()
        self.assertIn('mean of all 5 years (DECISIONS.md, 11 December 2026)', summary)
        self.assertNotIn('proposed', summary)
        self.assertIn('Per state, target 2026 (the longest history), predictor mean of 2022-2025', summary)
        self.assertIn('2026    mean_of_earlier_years       4', summary)
        district_csv = (out_dir / 'district_outlook.csv').read_text()
        self.assertIn('mean of 2022-2026 V2-H district means', district_csv)
        mean = gdal.Open(str(out_dir / 'Kerala-expected-score.tif')).ReadAsArray()
        self.assertAlmostEqual(float(mean[0, 0]), 0.3, places=5)

    def test_defaults_keep_2022_to_2025_note_unchanged(self):
        self.assertEqual(outlook.outlook_note(outlook.YEARS), outlook.NOTE)

    def test_non_consecutive_years_are_rejected(self):
        with self.assertRaises(SystemExit):
            outlook.parse_years([2022, 2024])

    def test_district_flagged_below_90_only_in_new_year_is_flagged_and_unranked(self):
        years = (2022, 2023, 2024, 2025, 2026)
        table = {
            '1': {'district': 'Stable', 'years': {y: (0.2, False) for y in years}},
            '2': {'district': 'DroppedIn2026', 'years': {y: (0.8, y == 2026) for y in years}},
        }
        rows = {r['district']: r for r in outlook.district_outlook('X', table, years=years)}
        self.assertTrue(rows['DroppedIn2026']['below_90_percent_any_year'])
        self.assertEqual(rows['DroppedIn2026']['rank_in_state'], '')
        self.assertEqual(rows['Stable']['rank_in_state'], 1)

    def test_parse_year_runs_rejects_non_integer_and_year_outside_years(self):
        with self.assertRaises(SystemExit):
            outlook.parse_year_runs(['abc=/tmp/x'], years=(2022, 2023))
        with self.assertRaises(SystemExit):
            outlook.parse_year_runs(['2026=/tmp/x'], years=(2022, 2023, 2024, 2025))


if __name__ == '__main__':
    unittest.main()
