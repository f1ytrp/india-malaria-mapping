"""JH-MODEL unit tests: membership functions, grid rules, NoData, weights, statistics, selection rule.

Run: /usr/bin/python -m unittest tests/test_pilot.py
"""
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from osgeo import gdal, osr
from scipy import stats as scipy_stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts' / 'pilot'))
import core        # noqa: E402
import evaluate    # noqa: E402
import jharkhand   # noqa: E402
import stats       # noqa: E402

S1K = 0.008983152841195215
NAN = float('nan')


def wgs84():
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)
    return srs.ExportToWkt()


def make_tif(path, array, origin, step, names=None):
    """Float32 raster; 2-D or (bands, rows, cols)."""
    array = np.asarray(array, dtype='float32')
    if array.ndim == 2:
        array = array[None]
    ds = gdal.GetDriverByName('GTiff').Create(str(path), array.shape[2], array.shape[1], array.shape[0], gdal.GDT_Float32)
    ds.SetGeoTransform((origin[0], step, 0, origin[1], 0, -step))
    ds.SetProjection(wgs84())
    for i, layer in enumerate(array):
        ds.GetRasterBand(i + 1).WriteArray(layer)
        if names:
            ds.GetRasterBand(i + 1).SetDescription(names[i])
    ds = None
    return path


class Membership(unittest.TestCase):
    def check(self, function, pairs):
        for x, expected in pairs:
            got = float(function(np.array([x]))[0])
            if math.isnan(expected):
                self.assertTrue(math.isnan(got), (function.__name__, x))
            else:
                self.assertAlmostEqual(got, expected, places=12, msg=(function.__name__, x))

    def test_corrected_temperature_trapezoid_18_24_28_32(self):
        self.check(jharkhand.temperature_air, [(10, 0), (18, 0), (21, 0.5), (24, 1), (26, 1), (28, 1), (30, 0.5),
                                               (32, 0), (40, 0), (NAN, NAN)])

    def test_old_temperature_trapezoid_18_22_30_35(self):
        self.check(jharkhand.FUNCTIONS['day LST: trapezoid 18/22/30/35 C'],
                   [(18, 0), (20, 0.5), (22, 1), (30, 1), (32.5, 0.5), (35, 0), (36, 0), (NAN, NAN)])

    def test_population_and_reverse(self):
        plus = jharkhand.FUNCTIONS['population: persons per cell / 2000']
        self.check(plus, [(0, 0), (200, 0.1), (1000, 0.5), (2000, 1), (5000, 1), (NAN, NAN)])
        self.check(jharkhand.population_reversed, [(0, 1), (200, 0.9), (1000, 0.5), (2000, 0), (5000, 0), (NAN, NAN)])
        x = np.array([0.0, 3.5, 281.0, 2500.0])
        np.testing.assert_allclose(plus(x) + jharkhand.population_reversed(x), 1)

    def test_other_old_functions(self):
        f = jharkhand.FUNCTIONS
        self.check(f['rain: linear 0-1500 mm'], [(0, 0), (750, 0.5), (1500, 1), (1700, 1), (NAN, NAN)])
        self.check(f['NDVI: linear 0.1-0.7'], [(-0.05, 0), (0.1, 0), (0.4, 0.5), (0.7, 1), (0.8, 1), (NAN, NAN)])
        self.check(f['NDMI: linear -1 to 1'], [(-1, 0), (0, 0.5), (0.2, 0.6), (1, 1), (NAN, NAN)])
        self.check(f['distance: 1 - d / 4903 m'], [(0, 1), (2451.5, 0.5), (4903, 0), (9000, 0), (NAN, NAN)])
        self.check(f['distance: 1 - d / 5000 m'], [(0, 1), (2500, 0.5), (5000, 0), (9000, 0), (NAN, NAN)])
        self.check(f['elevation: 1 at <=100 m, 0 at >=800 m'], [(-30, 1), (100, 1), (450, 0.5), (800, 0), (1300, 0)])
        self.check(f['identity'], [(0, 0), (0.37, 0.37), (NAN, NAN)])

    def test_unit_guard_stops_kelvin_and_density(self):
        with self.assertRaises(ValueError):
            jharkhand.checked(jharkhand.temperature_air, 't2m_jjas_C')(np.array([299.5]))
        with self.assertRaises(ValueError):
            jharkhand.checked(jharkhand.FUNCTIONS['day LST: trapezoid 18/22/30/35 C'], 'lstday_cal_C')(np.array([303.0]))
        with self.assertRaises(ValueError):   # persons per km2 in a dense town
            jharkhand.checked(jharkhand.population_reversed, 'pop_r2025a_2023')(np.array([28000.0]))
        self.assertEqual(float(jharkhand.checked(jharkhand.temperature_air, 't2m_jjas_C')(np.array([26.0]))[0]), 1.0)


class Method(unittest.TestCase):
    def test_weights_equal_the_method_file(self):
        rounded, ratio = jharkhand.weights()
        self.assertEqual(dict(zip(jharkhand.CRITERIA, rounded.tolist())),
                         {'Rain': 0.1032, 'WaterDist': 0.0865, 'Temperature': 0.1509, 'NDVI': 0.162, 'NDMI': 0.162,
                          'PopDensity': 0.049, 'WaterProx_JRC': 0.0865, 'Elevation': 0.1509, 'SeasonalWater': 0.049})
        self.assertAlmostEqual(float(rounded.sum()), 1.0, places=12)
        self.assertEqual(round(ratio, 4), 0.0066)

    def test_candidates_differ_only_in_the_approved_layers(self):
        old, plus, minus = (jharkhand.CANDIDATES[k] for k in ('OLD', 'C+', 'C-'))
        self.assertEqual({c for c in jharkhand.CRITERIA if old[c] != plus[c]}, {'Temperature', 'PopDensity'})
        self.assertEqual({c for c in jharkhand.CRITERIA if plus[c] != minus[c]}, {'PopDensity'})
        self.assertEqual(plus['Temperature'][:2], ('yearly', 't2m_jjas_C'))
        self.assertEqual(old['Temperature'][:2], ('yearly', 'lstday_cal_C'))
        self.assertEqual(old['PopDensity'][1], 'pop2020_gp')
        self.assertEqual(plus['PopDensity'][1], minus['PopDensity'][1])
        self.assertEqual(plus['PopDensity'][1], 'pop_r2025a_{year}')
        for candidate in (old, plus, minus):
            self.assertEqual(tuple(candidate), jharkhand.CRITERIA)
            for kind, _, function in candidate.values():
                self.assertIn(kind, jharkhand.FILES)
                self.assertIn(function, jharkhand.FUNCTIONS)

    def test_bad_matrix_is_rejected(self):
        matrix = jharkhand.AHP_MATRIX.copy()
        matrix[0, 1] = 3          # not the reciprocal of [1, 0]
        with self.assertRaises(ValueError):
            core.ahp_weights(matrix)


class Overlay(unittest.TestCase):
    def test_missing_input_is_nodata_not_zero(self):
        a = np.array([[0.2, 0.4], [NAN, 1.0]])
        b = np.array([[1.0, NAN], [0.5, 0.0]])
        score, valid = core.overlay([a, b], [0.25, 0.75])
        np.testing.assert_array_equal(valid, [[True, False], [False, True]])
        self.assertAlmostEqual(score[0, 0], 0.2 * 0.25 + 1.0 * 0.75)
        self.assertAlmostEqual(score[1, 1], 0.25)
        self.assertTrue(np.isnan(score[0, 1]) and np.isnan(score[1, 0]))

    def test_cells_outside_the_state_are_nodata(self):
        a = np.full((2, 2), 0.5)
        score, valid = core.overlay([a], [1.0], inside=np.array([[True, False], [True, True]]))
        self.assertTrue(np.isnan(score[0, 1]) and valid.sum() == 3)

    def test_out_of_range_layer_is_rejected(self):
        with self.assertRaises(ValueError):
            core.overlay([np.array([[1.2]])], [1.0])


class GridRules(unittest.TestCase):
    """The block mean and the nearest rule must not move a value to another cell."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)
        self.origin = (83.28280999072084, 25.38638992921768)
        coarse = make_tif(self.path / 'coarse.tif', np.zeros((6, 8)), self.origin, S1K)
        self.grid = core.Grid(gdal.Open(str(coarse)))

    def centres(self):
        x = self.origin[0] + (np.arange(8) + 0.5) * S1K
        y = self.origin[1] - (np.arange(6) + 0.5) * S1K
        return x, y

    def test_nested_100m_block_mean_equals_reshape_mean(self):
        rng = np.random.default_rng(1)
        fine = rng.random((60, 80))
        make_tif(self.path / 'fine.tif', fine, self.origin, S1K / 10, ['v'])
        mean, valid, cells = core.block_mean(self.path / 'fine.tif', 'v', self.grid, lambda v: v)
        np.testing.assert_allclose(mean, fine.astype('float32').reshape(6, 10, 8, 10).mean(axis=(1, 3)), rtol=1e-6)
        self.assertTrue((valid == 100).all() and (cells == 100).all())

    def test_block_mean_leaves_nan_out_and_keeps_empty_cells_nan(self):
        fine = np.ones((60, 80))
        fine[0:10, 0:10] = NAN                 # cell (0, 0): no valid fine cell
        fine[0:10, 10:20] = NAN
        fine[0, 10] = 5.0                      # cell (0, 1): one valid fine cell
        make_tif(self.path / 'fine.tif', fine, self.origin, S1K / 10, ['v'])
        mean, valid, cells = core.block_mean(self.path / 'fine.tif', 'v', self.grid, lambda v: v)
        self.assertTrue(np.isnan(mean[0, 0]) and valid[0, 0] == 0 and cells[0, 0] == 100)
        self.assertEqual((mean[0, 1], valid[0, 1]), (5.0, 1))        # not 5 / 100: NaN is not zero
        self.assertEqual(mean[3, 3], 1.0)

    def test_zero_fill_is_only_on_request_and_only_on_land(self):
        value = np.full((60, 80), NAN)
        value[0, 0] = 50.0
        land = np.ones((60, 80))
        land[0:10, 10:20] = NAN                # cell (0, 1): no land at all
        make_tif(self.path / 'pop.tif', np.stack([value, land]), self.origin, S1K / 10, ['new', 'old'])
        strict, _, _ = core.block_mean(self.path / 'pop.tif', 'new', self.grid, lambda v: v)
        filled, _, _ = core.block_mean(self.path / 'pop.tif', 'new', self.grid, lambda v: v, zero_where_valid='old')
        self.assertEqual(strict[0, 0], 50.0)
        self.assertTrue(np.isnan(strict[2, 2]))
        self.assertEqual(filled[0, 0], 0.5)
        self.assertEqual(filled[2, 2], 0.0)
        self.assertTrue(np.isnan(filled[0, 1]))

    def test_function_is_applied_before_the_mean(self):
        fine = np.zeros((60, 80))
        fine[:, ::2] = 4000.0                  # half the cells are above the 2000 cap
        make_tif(self.path / 'fine.tif', fine, self.origin, S1K / 10, ['v'])
        mean, _, _ = core.block_mean(self.path / 'fine.tif', 'v', self.grid,
                                     jharkhand.FUNCTIONS['population: persons per cell / 2000'])
        np.testing.assert_allclose(mean, 0.5)   # mean of scores; the score of the mean would be 1

    def fine_ramp(self, step, shift):
        """A fine raster whose value is the x (band 1) or y (band 2) of its cell centre, like the 30 m export."""
        origin = (self.origin[0] - shift, self.origin[1])
        nx, ny = int(round(8 * S1K / step)) + 1, int(round(6 * S1K / step)) + 1
        x = origin[0] + (np.arange(nx) + 0.5) * step
        y = origin[1] - (np.arange(ny) + 0.5) * step
        ds = gdal.GetDriverByName('GTiff').Create(str(self.path / 'ramp.tif'), nx, ny, 2, gdal.GDT_Float64)
        ds.SetGeoTransform((origin[0], step, 0, origin[1], 0, -step))
        ds.SetProjection(wgs84())
        ds.GetRasterBand(1).WriteArray(np.tile(x, (ny, 1)))
        ds.GetRasterBand(1).SetDescription('x')
        ds.GetRasterBand(2).WriteArray(np.tile(y[:, None], (1, nx)))
        ds.GetRasterBand(2).SetDescription('y')
        ds = None
        return self.path / 'ramp.tif'

    def test_30m_grid_values_do_not_shift(self):
        step = 0.00026949458523585647
        ramp = self.fine_ramp(step, 8.983152841195215e-05)      # the real offset: one third of a 30 m cell
        x, y = self.centres()
        for band, expected in (('x', np.tile(x, (6, 1))), ('y', np.tile(y[:, None], (1, 8)))):
            mean, valid, cells = core.block_mean(ramp, band, self.grid, lambda v: v)
            # The mean position of the fine cells of a 1 km cell is its centre, within half a fine cell.
            self.assertLess(np.abs(mean - expected).max(), step / 2, band)
            near = core.nearest(ramp, band, self.grid, lambda v: v)
            self.assertLess(np.abs(near - expected).max(), step / 2 + 1e-12, band)
        self.assertTrue(set(np.unique(cells)) <= {33 * 33, 33 * 34, 34 * 34})
        self.assertEqual(int(cells.sum()), int(valid.sum()))

    def test_nearest_takes_the_cell_at_the_centre(self):
        fine = np.arange(60 * 80, dtype='float64').reshape(60, 80)
        make_tif(self.path / 'fine.tif', fine, self.origin, S1K / 10, ['v'])
        near = core.nearest(self.path / 'fine.tif', 'v', self.grid, lambda v: v)
        # The centre of a 1 km cell is the corner of four 100 m cells; GDAL 'near' takes row 5, col 5 of the block.
        np.testing.assert_array_equal(near, fine.reshape(6, 10, 8, 10)[:, 5, :, 5])

    def test_coarse_layer_on_another_grid_is_rejected(self):
        other = make_tif(self.path / 'other.tif', np.zeros((6, 8)), (self.origin[0] + S1K / 2, self.origin[1]), S1K, ['v'])
        with self.assertRaises(ValueError):
            core.read_coarse(other, 'v', self.grid)

    def test_zonal_counts_and_mean(self):
        zone = np.array([[1, 1, 2], [1, 2, 0]])
        values = np.array([[0.2, NAN, 0.6], [0.4, 0.8, 0.9]])
        self.assertEqual(core.zonal(values, zone), {1: (3, 2, (0.2 + 0.4) / 2), 2: (2, 2, 0.7)})

    def test_written_raster_keeps_nodata(self):
        array = np.array([[0.25, NAN], [0.0, 1.0]])
        coarse = make_tif(self.path / 'small.tif', np.zeros((2, 2)), self.origin, S1K)
        core.write_tif(self.path / 'out.tif', array, core.Grid(gdal.Open(str(coarse))), 'test')
        back, _ = core.read_tif(self.path / 'out.tif')
        self.assertTrue(np.isnan(back[0, 1]))
        self.assertEqual(back[1, 0], 0.0)       # a real zero stays zero
        written = gdal.Open(str(self.path / 'out.tif'))
        self.assertEqual(written.GetRasterBand(1).GetNoDataValue(), -9999)


class Statistics(unittest.TestCase):
    def test_spearman_equals_scipy_with_ties(self):
        rng = np.random.default_rng(3)
        for _ in range(20):
            x, y = rng.integers(0, 8, 24), rng.random(24)
            self.assertAlmostEqual(stats.spearman(x, y), scipy_stats.spearmanr(x, y)[0], places=12)
        self.assertEqual(stats.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(stats.spearman([1, 2, 3, 4], [9, 7, 5, 1]), -1.0)
        self.assertTrue(math.isnan(stats.spearman([1, 1, 1], [1, 2, 3])))

    def test_partial_equals_correlation_of_rank_residuals(self):
        rng = np.random.default_rng(4)
        x, y, z = rng.random(24), rng.random(24), rng.random(24)
        rx, ry, rz = (scipy_stats.rankdata(v) for v in (x, y, z))

        def residual(a, b):
            slope, intercept = np.polyfit(b, a, 1)
            return a - (slope * b + intercept)
        expected = np.corrcoef(residual(rx, rz), residual(ry, rz))[0, 1]
        self.assertAlmostEqual(stats.partial_spearman(x, y, z), expected, places=10)
        self.assertTrue(math.isnan(stats.partial_spearman(z, y, z)))      # x = z: nothing is left, undefined

    def test_interval_is_repeatable_and_brackets_a_strong_correlation(self):
        x = np.arange(24.0)
        y = x + np.random.default_rng(5).normal(0, 2, 24)
        indices = stats.resample_indices(24)
        self.assertEqual(indices.shape, (2000, 24))
        first = stats.interval(stats.spearman, [x, y], indices)
        second = stats.interval(stats.spearman, [x, y], stats.resample_indices(24))
        self.assertEqual(first, second)
        self.assertTrue(first[0] <= stats.spearman(x, y) <= first[1] and first[0] > 0.5 and first[2] == 2000)

    def test_quarter_means_and_ranks(self):
        score = np.arange(24.0)
        outcome = np.arange(24.0) * 10
        self.assertEqual(stats.quarter_means(score, outcome), (np.mean([180, 190, 200, 210, 220, 230]), 25.0, 6))
        self.assertEqual(list(stats.descending_ranks([0.3, 0.9, 0.5, 0.9])), [4, 1, 3, 1])


class SelectionRule(unittest.TestCase):
    def test_clear_winner(self):
        self.assertEqual(evaluate.pick({'OLD': 0.10, 'C+': 0.30, 'C-': 0.20})[0], 'C+')
        self.assertEqual(evaluate.pick({'OLD': 0.40, 'C+': 0.30, 'C-': 0.20})[0], 'OLD')

    def test_two_best_within_margin_take_the_least_change(self):
        self.assertEqual(evaluate.pick({'OLD': 0.10, 'C+': 0.30, 'C-': 0.33})[0], 'C+')
        self.assertEqual(evaluate.pick({'OLD': 0.28, 'C+': 0.10, 'C-': 0.33})[0], 'OLD')
        self.assertEqual(evaluate.pick({'OLD': 0.30, 'C+': 0.30, 'C-': 0.30})[0], 'OLD')
        self.assertEqual(evaluate.pick({'OLD': 0.25, 'C+': 0.10, 'C-': 0.30})[0], 'OLD')    # exactly 0.05 counts as within

    def test_literal_reading_uses_only_the_two_best(self):
        means = {'OLD': 0.27, 'C+': 0.29, 'C-': 0.30}
        self.assertEqual(evaluate.pick(means)[0], 'C+')                     # the rule as written
        self.assertEqual(evaluate.pick_wider(means), 'OLD')                 # printed for information only

    def test_corrected_only_rule(self):
        self.assertEqual(evaluate.pick({'OLD': 0.9, 'C+': 0.30, 'C-': 0.33}, ('C+', 'C-'))[0], 'C+')
        self.assertEqual(evaluate.pick({'OLD': 0.9, 'C+': 0.20, 'C-': 0.33}, ('C+', 'C-'))[0], 'C-')

    def test_undefined_correlation_stops_the_selection(self):
        with self.assertRaises(ValueError):
            evaluate.pick({'OLD': NAN, 'C+': 0.3, 'C-': 0.2})


class LeakageGuard(unittest.TestCase):
    def test_holdout_years_are_refused_before_the_selection_exists(self):
        with tempfile.TemporaryDirectory() as folder:
            for years in ((2024,), (2025,), (2023, 2024)):
                with self.assertRaises(PermissionError):
                    evaluate.load_outcomes(years, Path(folder))

    def test_selection_years_load_without_holdout_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            outcomes = evaluate.load_outcomes((2022, 2023), Path(folder))
        self.assertEqual(sorted(outcomes), [2022, 2023])
        self.assertEqual(len(outcomes[2022]), 24)
        jamtara = outcomes[2022][187]
        self.assertEqual(jamtara['district'], 'Jamtara')
        self.assertAlmostEqual(jamtara['api'], 13 / 948, places=12)       # cases per 1,000: population is in thousands


class Stages(unittest.TestCase):
    """select then holdout on a synthetic run folder. No real outcome value is used."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.run_dir = Path(self.folder.name)
        (self.run_dir / 'sensitivity').mkdir()
        rng = np.random.default_rng(7)
        ids = list(range(1, 25))
        hot = list(jharkhand.HOTSPOTS)
        self.names = {i: hot[i - 1] if i <= len(hot) else f'District {i:02d}' for i in ids}
        self.api = {y: {i: float(i + 3 * rng.random()) for i in ids} for y in jharkhand.YEARS}
        rows = []
        for year in jharkhand.YEARS:
            noise = rng.random(24)
            for i in ids:
                values = {'OLD': noise[i - 1], 'C+': self.api[year][i], 'C-': self.api[year][i] + 0.01 * noise[i - 1]}
                for candidate, value in values.items():
                    rows.append({'year': year, 'candidate': candidate, 'objectid': i, 'district': self.names[i],
                                 'cells_inside': 10, 'valid_cells': 10, 'coverage': 1.0,
                                 'score_mean': round(value / 100, 6), 'flag': ''})
        for path in ('district_scores.csv', 'sensitivity/district_scores_nearest.csv',
                     'sensitivity/district_scores_zero_fill.csv'):
            jharkhand.write_csv(self.run_dir / path, rows)
        (self.run_dir / 'manifest.json').write_text('{}')
        real = evaluate.load_outcomes

        def fake(years, run):
            if set(years) & set(jharkhand.HOLDOUT_YEARS) and not (Path(run) / evaluate.SELECTION_FILE).is_file():
                raise PermissionError('closed')
            return {y: {i: {'district': self.names[i], 'indigenous_cases': 1, 'population_000': 1.0,
                            'tests_examined': 1, 'api': self.api[y][i],
                            'slide_rate': None if (y == 2025 and i == 24) else 2 * self.api[y][i], 'flags': None}
                        for i in ids} for y in years}
        evaluate.load_outcomes = fake
        self.addCleanup(setattr, evaluate, 'load_outcomes', real)

    def quiet(self, function):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return function(self.run_dir)

    def test_holdout_needs_the_selection(self):
        with self.assertRaises(FileNotFoundError):
            self.quiet(evaluate.holdout)

    def test_select_then_holdout(self):
        selection = self.quiet(evaluate.select)
        self.assertAlmostEqual(selection['rho']['C+']['2022']['rho'], 1.0)
        self.assertEqual(selection['rho']['C+']['2022']['n'], 24)
        self.assertEqual(selection['selected'], 'C+')              # C+ and C- within 0.05: least change
        self.assertEqual(selection['selected_corrected'], 'C+')
        self.assertEqual(sorted(selection['rho']['OLD']), ['2022', '2023'])       # no hold-out year in the selection
        with self.assertRaises(FileExistsError):                   # the selection is made once
            self.quiet(evaluate.select)
        result = self.quiet(evaluate.holdout)
        self.assertLessEqual(selection['written_utc'], result['written_utc'])
        self.assertEqual(result['selection_sha256'], jharkhand.sha256(self.run_dir / 'selection.json'))
        year = result['years']['2024']
        plus = year['candidates']['C+']
        self.assertAlmostEqual(plus['api']['rho'], 1.0)
        self.assertAlmostEqual(plus['slide_rate']['rho'], 1.0)     # slide rate = 2 x API in the synthetic data
        self.assertEqual((plus['top_quarter_mean_api'], plus['quarter_size']),
                         (float(np.mean(sorted(self.api[2024].values())[-6:])), 6))
        self.assertEqual(plus['bottom_quarter_mean_api'], float(np.mean(sorted(self.api[2024].values())[:6])))
        ranks = plus['hotspot_ranks_of_24']
        order = sorted(self.api[2024], key=self.api[2024].get, reverse=True)
        order2025 = sorted(self.api[2025], key=self.api[2025].get, reverse=True)
        self.assertEqual(ranks, {self.names[i]: order.index(i) + 1 for i in range(1, 7)})
        base = year['baseline_previous_year_api']['api']
        self.assertAlmostEqual(base['rho'], stats.spearman(list(self.api[2023].values()), list(self.api[2024].values())))
        self.assertAlmostEqual(plus['extra_rho_minus_baseline']['difference'], 1.0 - base['rho'])
        self.assertTrue(-1 <= year['candidates']['OLD']['partial_api_given_previous_api']['rho'] <= 1)
        self.assertEqual(sorted(result['years']['2025']['candidates']['C+']['hotspot_ranks_of_24'].values()),
                         sorted(order2025.index(i) + 1 for i in range(1, 7)))
        late = result['years']['2025']['candidates']['C+']['slide_rate']
        self.assertEqual((late['n'], late['left_out']), (23, ['District 24']))    # a null value is left out and named
        self.assertEqual(len(jharkhand.read_csv(self.run_dir / 'holdout_summary.csv')), 2 * 4)
        self.assertEqual(len(jharkhand.read_csv(self.run_dir / 'holdout_districts.csv')), 2 * 24)
        (self.run_dir / 'selection.json').unlink()                 # a deleted selection does not reopen it
        with self.assertRaises(FileExistsError):
            self.quiet(evaluate.select)

    def test_scores_changed_after_selection_stop_the_holdout(self):
        self.quiet(evaluate.select)
        rows = jharkhand.read_csv(self.run_dir / 'district_scores.csv')
        rows[0]['score_mean'] = '0.999'
        jharkhand.write_csv(self.run_dir / 'district_scores.csv', rows)
        with self.assertRaises(ValueError):
            self.quiet(evaluate.holdout)


class SecondState(unittest.TestCase):
    """What a state other than Jharkhand needs (MP-MODEL): joined export tiles, two candidates, added units."""

    def test_tiles_are_joined_and_a_gap_or_another_layout_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            rng = np.random.default_rng(3)
            whole = rng.random((2, 4, 9)).astype('float32')
            origin = (80.0, 25.0)
            a = make_tif(folder / 'x-0.tif', whole[:, :, :5], origin, S1K, ['one', 'two'])
            b = make_tif(folder / 'x-1.tif', whole[:, :, 5:], (origin[0] + 5 * S1K, origin[1]), S1K, ['one', 'two'])
            joined = core.open_raster([a, b])
            self.assertEqual((joined.RasterXSize, joined.RasterYSize), (9, 4))
            self.assertTrue(np.array_equal(joined.GetRasterBand(core.band_index(joined, 'two')).ReadAsArray(), whole[1]))
            gap = make_tif(folder / 'gap.tif', whole[:, :, 5:], (origin[0] + 6 * S1K, origin[1]), S1K, ['one', 'two'])
            with self.assertRaises(ValueError):
                core.open_raster([a, gap])
            swapped = make_tif(folder / 'swapped.tif', whole[:, :, 5:], (origin[0] + 5 * S1K, origin[1]), S1K, ['two', 'one'])
            with self.assertRaises(ValueError):
                core.open_raster([a, swapped])

    def test_one_corrected_candidate_is_selected_without_a_rule(self):
        self.assertEqual(evaluate.pick({'OLD': 0.9, 'C+': -0.2}, ('C+',))[0], 'C+')
        self.assertEqual(evaluate.pick({'OLD': 0.30, 'C+': 0.33}, ('OLD', 'C+'))[0], 'OLD')      # within 0.05: least change
        self.assertEqual(evaluate.pick({'OLD': 0.10, 'C+': 0.33}, ('OLD', 'C+'))[0], 'C+')

    def test_madhya_pradesh_settings_and_added_units(self):
        """In its own process: use() changes the state of the whole process."""
        import subprocess
        code = (
            "import sys, tempfile; sys.path.insert(0, 'scripts/pilot'); import jharkhand as jh, evaluate\n"
            "weights = jh.weights()[0].tolist(); old, plus = jh.OLD, jh.C_PLUS\n"
            "jh.use('MadhyaPradesh')\n"
            "assert jh.weights()[0].tolist() == weights and jh.CANDIDATES == {'OLD': old, 'C+': plus}\n"
            "assert (jh.NAME, jh.DISTRICTS, jh.YEARS, evaluate.order()) == ('Madhya Pradesh', 50, (2022, 2023, 2024, 2025), ('OLD', 'C+'))\n"
            "assert jh.VERSION_NOTE == 'Jharkhand weights, not justified for Madhya Pradesh (version 1)'\n"
            "folder = tempfile.mkdtemp()\n"
            "try:\n"
            "    evaluate.load_outcomes((2024,), folder); raise SystemExit('the hold-out guard is open')\n"
            "except PermissionError:\n"
            "    pass\n"
            "out = evaluate.load_outcomes((2022,), folder)[2022]\n"
            "assert len(out) == 50 and out[129]['district'] == 'Shajapur' and out[129]['population_000'] == 1799\n"
            "print('ok')\n")
        result = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.stdout.strip().splitlines()[-1:], ['ok'], result.stderr[-800:])


class Registry(unittest.TestCase):
    def test_pilot_product_does_not_change_the_six_model_states(self):
        import state_registry as registry
        self.assertEqual(registry.PILOT_STATES, ('MadhyaPradesh', 'Jharkhand'))
        self.assertEqual(registry.get('Jharkhand').years('pilot_model'), [2022, 2023, 2024, 2025])
        self.assertEqual(registry.get('Jharkhand').years('model'), [])
        self.assertEqual(registry.MODEL_STATES,
                         ('HimachalPradesh', 'Bihar', 'Haryana', 'Punjab', 'Rajasthan', 'Uttarakhand'))
        self.assertNotIn('Jharkhand', registry.MODEL_STATES)
        self.assertEqual(jharkhand.YEARS, (2022, 2023, 2024, 2025))
        self.assertEqual(jharkhand.SELECTION_YEARS + jharkhand.HOLDOUT_YEARS, jharkhand.YEARS)


if __name__ == '__main__':
    unittest.main()
