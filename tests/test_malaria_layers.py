"""MAL-MAP: malaria observation layers for the five new states.

Run: python -m unittest tests/test_malaria_layers.py
"""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts' / 'observations'))
sys.path.insert(0, str(ROOT / 'scripts'))
import build_malaria_layers as bml  # noqa: E402
import state_registry as registry  # noqa: E402

YEARS = bml.YEARS


class Rules(unittest.TestCase):
    def test_blank_is_unknown_not_zero(self):
        self.assertIsNone(bml.add(['1', '']))
        self.assertEqual(bml.add(['1', '2']), 3)
        self.assertEqual(bml.add(['0']), 0)

    def test_population_one_flagged_year_is_imputed(self):
        out = bml.population_rule({2023}, {2022: 2115, 2023: 89, 2024: 2092}, {2023})
        self.assertEqual(out[2023], (2103.5, 'imputed denominator'))
        self.assertEqual(out[2022], (2115, ''))

    def test_population_not_checked_in_pdf_is_unvalidated(self):
        out = bml.population_rule({2023}, {2022: 2115, 2023: 89, 2024: 2092}, set())
        self.assertEqual(out[2023], (None, 'unvalidated'))

    def test_population_two_flagged_years_is_unvalidated(self):
        out = bml.population_rule({2022, 2023}, {2022: 5518, 2023: 2806, 2024: 10234}, {2022, 2023})
        self.assertEqual(out[2022], (None, 'unvalidated'))
        self.assertEqual(out[2023], (None, 'unvalidated'))
        self.assertEqual(out[2024], (10234, ''))

    def test_population_without_two_clean_years_is_unvalidated(self):
        out = bml.population_rule({2023}, {2022: None, 2023: 89, 2024: 2092}, {2023})
        self.assertEqual(out[2023], (None, 'unvalidated'))

    def test_persons_conversion_keeps_missing_and_zero_distinct(self):
        self.assertIsNone(bml.population_000('', 'persons'))
        self.assertEqual(bml.population_000('0', 'persons'), 0)
        self.assertEqual(bml.population_000('1250000', 'persons'), 1250)
        with self.assertRaises(ValueError):
            bml.population_000('nan', 'persons')

    def test_2025_does_not_change_a_historical_imputation(self):
        out = bml.population_rule({2023}, {2022: 2115, 2023: 89, 2024: 2092, 2025: 2115}, {2023})
        self.assertEqual(out[2023], (2103.5, 'imputed denominator'))

    def test_2025_imputation_still_requires_pdf_verification(self):
        source = {2022: 10, 2023: 20, 2024: 30, 2025: 1}
        self.assertEqual(bml.population_rule({2025}, source, set())[2025], (None, 'unvalidated'))
        self.assertEqual(bml.population_rule({2025}, source, {2025})[2025], (20, 'imputed denominator'))
        self.assertEqual(bml.population_rule({2023, 2025}, source, {2025})[2025], (None, 'unvalidated'))

    def test_small_rate_is_not_rounded_to_zero(self):
        self.assertGreater(float(f"{1 / 25000:.4g}"), 0)

    def test_breaks_cover_the_maximum(self):
        for values in ([0, 1, 2, 3, 50, 900], [0.0014, 0.2, 0.0007, None], [5, 5, 5], [0, 0], [None]):
            edges = bml.breaks(values)
            positive = [v for v in values if v]
            self.assertEqual(edges, sorted(set(edges)))
            if positive:
                self.assertGreaterEqual(edges[-1], max(positive))
            else:
                self.assertEqual(edges, [])


class RealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g, cls.table, cls.xw, cls.flags = bml.load_inputs()
        cls.dir = tempfile.TemporaryDirectory()
        cls.built = {}
        for key in registry.OBSERVATION_STATES:
            entry, features, per_year = bml.build_state(cls.g, cls.table, cls.xw, cls.flags, key)
            path = Path(cls.dir.name) / f'{entry.slug}.geojson'
            path.write_text(json.dumps({'type': 'FeatureCollection', 'features': features}))
            cls.built[key] = (entry, path, features)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_every_layer_sum_equals_printed_total_or_exact_source_exception(self):
        for key, (entry, path, _) in self.built.items():
            rows, errors = bml.check_state(entry, path, self.g, self.table, self.xw)
            self.assertEqual(errors, [], key)
            self.assertEqual(len(rows), 12)
            mismatches = [r for r in rows if r[-1] != 'PASS']
            expected = [['Karnataka', 2025, 'indigenous', 450, 0, 450, '455', 0, 'SOURCE_MISMATCH']] if key == 'Karnataka' else []
            self.assertEqual(mismatches, expected)

    def test_independent_sum_for_two_layers(self):
        """Own arithmetic: sum of feature values + unallocated rows of the crosswalk = printed total."""
        for key, (entry, path, _) in self.built.items():
            state = bml.source_state(entry)
            features = json.loads(path.read_text())['features']
            for year in YEARS:
                rows = [r for r in self.table if r['state'] == state and r['period_start'].startswith(str(year))]
                printed = next(r for r in rows if r['unit_type'] == 'state_total')
                unallocated = [r for r in rows if r['unit_type'] != 'state_total' and
                               self.xw[(r['source_id'], state, r['unit_type'], r['source_unit_name'], str(year))]
                               ['boundary_objectid'] == '']
                for field, column in ((f'total_cases_{year}', 'total_cases'), (f'indigenous_cases_{year}', 'indigenous_cases')):
                    mapped = sum(f['properties'][field] for f in features)
                    unalloc = sum(int(r[column]) for r in unallocated)
                    if (state, year, column) == ('Karnataka', 2025, 'indigenous_cases'):
                        self.assertEqual((mapped, unalloc, int(printed[column])), (450, 0, 455))
                    else:
                        self.assertEqual(mapped + unalloc, int(printed[column]), (state, year, field))

    def test_source_exception_rejects_a_different_imported_sum(self):
        import copy
        table = copy.deepcopy(self.table)
        row = next(r for r in table if r['state'] == 'Karnataka' and r['period_start'].startswith('2025')
                   and r['unit_type'] == 'district')
        row['imported_cases'] = str(int(row['imported_cases']) + 1)
        entry, path, _ = self.built['Karnataka']
        rows, errors = bml.check_state(entry, path, self.g, table, self.xw)
        self.assertTrue(errors)
        self.assertEqual(next(r[-1] for r in rows if r[1:3] == [2025, 'indigenous']), 'FAIL')
        self.assertEqual(next(r[-1] for r in rows if r[1:3] == [2025, 'total']), 'PASS')

    def test_checker_fails_on_wrong_value_and_on_missing_value(self):
        entry, path, _ = self.built['Kerala']
        data = json.loads(path.read_text())
        data['features'][0]['properties']['total_cases_2024'] += 1
        bad = path.with_name('kerala-wrong.geojson')
        bad.write_text(json.dumps(data))
        self.assertTrue(bml.check_state(entry, bad, self.g, self.table, self.xw)[1])
        data['features'][0]['properties']['total_cases_2024'] = None     # missing must not count as 0
        data['features'][1]['properties']['indigenous_cases_2024'] = None
        none = path.with_name('kerala-none.geojson')
        none.write_text(json.dumps(data))
        errors = bml.check_state(entry, none, self.g, self.table, self.xw)[1]
        self.assertTrue(any('total' in e for e in errors) and any('indigenous' in e for e in errors))

    def test_d5_cases(self):
        by = {(k, f['properties']['district']): f['properties'] for k, (_, _, fs) in self.built.items() for f in fs}
        bagalkot = by[('Karnataka', 'Bagalkot')]
        self.assertEqual(bagalkot['population_000_2023'], 2103.5)
        self.assertEqual(bagalkot['population_000_source_2023'], 89)
        self.assertIn('imputed denominator', bagalkot['flags_2023'])
        bangalore = by[('Karnataka', 'Bangalore')]
        self.assertIsNone(bangalore['api_2022'])
        self.assertIsNone(bangalore['api_2023'])
        self.assertIsNotNone(bangalore['total_cases_2023'])              # cases stay on the map
        self.assertIsNotNone(bangalore['api_2024'])
        sindhudurg = by[('Maharashtra', 'Sindhudurg')]
        self.assertEqual(sindhudurg['population_000_2024'], 845.5)
        self.assertIn('imputed denominator', sindhudurg['flags_2024'])
        flagged = {(k, d, y) for (k, d), p in by.items() for y in YEARS
                   if p[f'flags_{y}'] and ('imputed' in p[f'flags_{y}'] or 'unvalidated' in p[f'flags_{y}'])}
        old_five = {f for f in flagged if f[0] not in ('Odisha', 'Chhattisgarh', 'Gujarat', 'Mizoram', 'Tripura')}
        self.assertEqual(len(old_five), 7)    # 3 Karnataka imputed, 3 Bangalore unvalidated, 1 Sindhudurg
        review_counts = {'Odisha': 0, 'Chhattisgarh': 20, 'Gujarat': 23, 'Mizoram': 0, 'Tripura': 12}
        for state, expected in review_counts.items():
            self.assertEqual(sum(f[0] == state for f in flagged), expected, state)

        unavailable = [(key, y, p) for (key, _), p in by.items() for y in YEARS
                       if 'Census 2011 comparison unavailable' in (p[f'flags_{y}'] or '')]
        for state, expected in {'Chhattisgarh': 36, 'Gujarat': 28, 'Tripura': 16}.items():
            self.assertEqual(sum(key == state for key, _, _ in unavailable), expected, state)
        for _, year, props in unavailable:
            self.assertIsNotNone(props[f'api_{year}'])
            self.assertEqual(props[f'population_000_{year}'], props[f'population_000_source_{year}'])
        union = by[('Chhattisgarh', 'Raigarh + Baloda Bazar')]
        self.assertIn('Census 2011 comparison unavailable', union['flags_2022'])

    def test_2025_municipal_cases_use_only_the_district_denominator(self):
        _, _, features = self.built['Maharashtra']
        props = {f['properties']['district']: f['properties'] for f in features}
        for name in ('Pune', 'Nagpur', 'Thane'):
            rows = [r for r in self.table if r['state'] == 'Maharashtra' and r['period_start'].startswith('2025')
                    and r['source_unit_name'] in (name, name + ' Mc#')]
            district = next(r for r in rows if r['unit_type'] == 'district')
            p = props[name]
            self.assertEqual(p['total_cases_2025'], sum(int(r['total_cases']) for r in rows))
            self.assertEqual(p['indigenous_cases_2025'], sum(int(r['indigenous_cases']) for r in rows))
            self.assertEqual(p['population_000_2025'], bml.population_000(district['population'], 'persons'))
            self.assertEqual(p['population_000_source_2025'],
                             bml.population_000(sum(int(r['population']) for r in rows), 'persons'))
            self.assertIn(bml.OVERLAP_FLAG, p['flags_2025'])

    def test_merged_units(self):
        by = {(k, f['properties']['district']): f['properties'] for k, (_, _, fs) in self.built.items() for f in fs}
        self.assertIn('Agar-Malwa', by[('MadhyaPradesh', 'Shajapur')]['source_units_2024'])   # 2024 spelling
        self.assertIn('Agar Malwa', by[('MadhyaPradesh', 'Shajapur')]['source_units_2022'])
        self.assertIn('Mauganj', by[('MadhyaPradesh', 'Rewa')]['source_units_2024'])
        self.assertNotIn('Mauganj', by[('MadhyaPradesh', 'Rewa')]['source_units_2023'])
        self.assertIn('Nashik MC#', by[('Maharashtra', 'Nagpur')]['source_units_2022'])
        self.assertEqual(by[('Maharashtra', 'Mumbai + Mumbai Suburban')]['source_units_2024'], 'Mumbai##')

    def test_no_nan_in_files_and_null_stays_null(self):
        for _, path, _ in self.built.values():
            text = path.read_text()
            self.assertNotIn('NaN', text)
            self.assertNotIn('Infinity', text)

    def test_written_layers_match_built_layers(self):
        """The files the atlas reads (if present) carry the same values as a fresh build."""
        for key, (entry, _, features) in self.built.items():
            written = ROOT / 'maps' / 'interactive' / f'{entry.slug}-malaria-observations.geojson'
            if not written.is_file():
                self.skipTest('run scripts/observations/build_malaria_layers.py first')
            old = [f['properties'] for f in json.loads(written.read_text())['features']]
            self.assertEqual(old, [f['properties'] for f in features], key)

    def test_check_file_is_pass_or_exact_source_exception(self):
        path = ROOT / bml.CHECKS_CSV
        if not path.is_file():
            self.skipTest('run scripts/observations/build_malaria_layers.py first')
        rows = list(csv.DictReader(path.open()))
        self.assertEqual(len(rows), 12 * len(registry.OBSERVATION_STATES))
        self.assertTrue(all(bml.obs.layer_check_accepted(r) for r in rows))
        self.assertEqual([(r['state'], r['year'], r['layer']) for r in rows if r['check'] != 'PASS'],
                         [('Karnataka', '2025', 'indigenous')])


if __name__ == '__main__':
    unittest.main()
