"""B9 transfer check (scripts/v2/transfer.py): synthetic data and 2022 environmental rasters only."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

try:
    from scripts.v2 import select, transfer
except ImportError as error:          # GDAL is not installed in every Python
    raise unittest.SkipTest(f'scripts.v2 needs GDAL: {error}')

ROOT = transfer.ROOT


class DistrictValues(unittest.TestCase):
    def test_same_values_as_the_frozen_selection_code(self):
        v1 = ROOT / 'maps/interactive/malaria-v1-reference/Kerala-2022-V1-OLD.tif'
        v2h = transfer.V2H_RUNS / 'Kerala-2022' / 'v2h.tif'
        if not (v1.is_file() and v2h.is_file()):
            self.skipTest('Kerala 2022 rasters are not on this machine')
        mine = transfer.district_values('Kerala', 2022, v1, v2h)
        with tempfile.TemporaryDirectory(prefix='.test-', dir=ROOT / 'runs') as folder:   # select needs paths in ROOT
            scores = Path(folder) / 'scores'
            scores.mkdir()
            shutil.copy(v1, scores / 'Kerala_pilot_old_2022.tif')
            with mock.patch.dict(select.V1_RUNS, {'Kerala': Path(folder)}):
                frozen, _ = select.district_values('Kerala', 2022, {})
        self.assertEqual(len(mine), 14)
        self.assertEqual(mine, frozen)


class UnionUnits(unittest.TestCase):
    def test_union_unit_combines_its_polygons(self):
        v1 = transfer.v1_path('Chhattisgarh', 2023)
        v2h = transfer.V2H_RUNS / 'Chhattisgarh-2023' / 'v2h.tif'
        if not (v1.is_file() and v2h.is_file()):
            self.skipTest('Chhattisgarh rasters are not on this machine')
        groups = transfer.units('Chhattisgarh')
        self.assertEqual(groups['518;504'], [518, 504])
        self.assertEqual(sum(len(ids) for ids in groups.values()), 27)
        self.assertEqual(len(groups), 26)
        single = {r['objectid']: r for r in transfer.district_values('Chhattisgarh', 2023, v1, v2h)}
        joined = {r['objectid']: r for r in transfer.district_values('Chhattisgarh', 2023, v1, v2h, groups)}
        union = joined['518;504']
        self.assertEqual(union['common_cells'], single[518]['common_cells'] + single[504]['common_cells'])
        self.assertEqual(union['cells_inside'], single[518]['cells_inside'] + single[504]['cells_inside'])
        for key in ('V1', 'V2-H'):
            low, high = sorted((single[518][key], single[504][key]))
            self.assertTrue(low <= union[key] <= high)
        for key in ('V1', 'V2-H', 'common_cells', 'area_coverage'):
            self.assertEqual(joined['497'][key], single[497][key])
        blocks = transfer.blocks('Chhattisgarh', groups)
        self.assertEqual(set(blocks), set(groups))


class Guards(unittest.TestCase):
    def test_case_values_closed_before_the_protocol(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(PermissionError):
                transfer.load_outcomes('Odisha', (2024,), Path(folder))

    def test_evaluate_needs_a_protocol_and_runs_once(self):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            with self.assertRaises(FileNotFoundError):
                transfer.evaluate(run)
            (run / transfer.HOLDOUT).write_text('{}')
            with self.assertRaises(FileExistsError):
                transfer.evaluate(run)

    def test_protocol_needs_a_new_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileExistsError):
                transfer.protocol(Path(folder))


class Statistics(unittest.TestCase):
    def test_district_set_and_reasons(self):
        scores = {'V1': {1: .1, 2: .2, 3: .3, 4: .4, 5: None}, 'V2-H': {1: .5, 2: .4, 3: .3, 4: .2, 5: .1}}
        keep = {1: True, 2: False, 3: True, 4: True, 5: True}
        outcome = {1: 1.0, 2: 2.0, 3: None, 4: 0.0, 5: 3.0}
        previous = {1: 1.0, 2: 2.0, 3: 1.0, 4: None, 5: 3.0}
        ids, left = transfer.correlation_set(scores, outcome, previous, keep)
        self.assertEqual(ids, [1])
        self.assertEqual(set(left), {2, 3, 4, 5})
        self.assertIn('90%', left[2])
        self.assertIn('outcome', left[3])
        self.assertIn('baseline', left[4])
        self.assertEqual(left[5], 'no score')

    def test_zero_outcome_is_a_value_not_missing(self):
        scores = {'V1': {1: .1}, 'V2-H': {1: .2}}
        ids, _ = transfer.correlation_set(scores, {1: 0.0}, {1: 0.0}, {1: True})
        self.assertEqual(ids, [1])

    def synthetic(self, seed):
        rng = np.random.default_rng(seed)
        ids = list(range(1, 31))
        years = []
        for _ in range(2):
            truth = rng.random(30)
            outcome = dict(zip(ids, truth))
            previous = dict(zip(ids, truth + rng.normal(0, 0.3, 30)))
            scores = {'V2-H': dict(zip(ids, truth + rng.normal(0, 0.01, 30))), 'V1': dict(zip(ids, rng.random(30)))}
            years.append((scores, outcome, previous, ids))
        return ids, years

    def test_paired_bootstrap_finds_a_clear_gain(self):
        ids, years = self.synthetic(1)
        members = {f'b{i % 6}': [j for j in ids if j % 6 == i % 6] for i in range(6)}
        block = transfer.paired_bootstrap(sorted(members), members, years, np.random.default_rng(transfer.SEED))
        plain = transfer.paired_bootstrap(ids, {i: [i] for i in ids}, years, np.random.default_rng(transfer.SEED))
        for result in (block, plain):
            self.assertGreater(result['v2h_minus_v1_ci95'][0], 0)
            self.assertEqual(result['resamples_used'] + result['resamples_dropped'], transfer.RESAMPLES)
        per_year = [transfer.rhos(s, o, p, i) for s, o, p, i in years]
        difference, _ = transfer.mean_differences(per_year)
        self.assertEqual(transfer.reading(difference, block['v2h_minus_v1_ci95'], True)[:5], 'shown')
        self.assertTrue(transfer.reading(difference, block['v2h_minus_v1_ci95'], False).startswith('incomplete'))

    def test_bootstrap_is_reproducible(self):
        ids, years = self.synthetic(2)
        members = {i: [i] for i in ids}
        first = transfer.paired_bootstrap(ids, members, years, np.random.default_rng(transfer.SEED))
        second = transfer.paired_bootstrap(ids, members, years, np.random.default_rng(transfer.SEED))
        self.assertEqual(first, second)

    def test_no_gain_is_not_shown(self):
        self.assertEqual(transfer.reading(0.10, [-0.05, 0.25], True), 'not shown')
        self.assertEqual(transfer.reading(-0.10, [-0.30, 0.05], True), 'not shown')

    def test_state_year_numbers(self):
        ids, years = self.synthetic(3)
        scores, outcome, previous, _ = years[0]
        numbers = transfer.state_year(scores, outcome, previous, outcome, ids)
        self.assertEqual(numbers['n'], 30)
        self.assertGreater(numbers['V2-H']['rho'], 0.99)
        self.assertLessEqual(numbers['V2-H']['ci95'][0], numbers['V2-H']['rho'])
        self.assertIn('partial_given_baseline', numbers['V1'])
        self.assertNotIn('partial_given_baseline', numbers['baseline'])
        self.assertEqual(numbers['total_case_api']['n'], 30)

    def test_constant_outcome_has_no_rho(self):
        scores = {'V1': {1: .1, 2: .2, 3: .3}, 'V2-H': {1: .3, 2: .2, 3: .1}}
        flat = {1: 0.0, 2: 0.0, 3: 0.0}
        result = transfer.rhos(scores, flat, {1: 1.0, 2: 2.0, 3: 3.0}, [1, 2, 3])
        self.assertTrue(np.isnan(result['V1']) and np.isnan(result['V2-H']))
        self.assertTrue(np.isnan(transfer.mean_differences([result])[0]))
        self.assertIsNone(transfer.clean({'x': float('nan')})['x'])


if __name__ == '__main__':
    unittest.main()
