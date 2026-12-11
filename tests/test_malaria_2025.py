"""MAL-2025 source checks and the exact approved source exception.

The hand-checked cells below come from the exact page lines retained in
data/observations/malaria_ncvbdc_2025_notes.md.
"""
from pathlib import Path
from copy import deepcopy
import csv
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts/observations'))
import observations as obs  # noqa: E402
import parse_ncvbdc_malaria_2025 as parse  # noqa: E402
import crosswalk as cw  # noqa: E402
sys.path.insert(0, str(ROOT / 'scripts'))
import build_qgis_atlas as atlas  # noqa: E402

FIVE_STATES = {'Jharkhand', 'Karnataka', 'Kerala', 'Madhya Pradesh', 'Maharashtra'}


@unittest.skipUnless((ROOT / parse.SOURCE).exists(), 'retained source PDF is local only')
class Source2025(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {p: parse.page_text(p) for p in parse.PAGES}
        cls.rows = [r for p in parse.PAGES for r in parse.parse_page(cls.pages[p], p)]

    def test_changed_header_stops(self):
        with self.assertRaisesRegex(ValueError, 'header changed'):
            parse.parse_page(self.pages[6].replace('Sample Tested', 'Sample Unknown'), 6)

    def test_missing_cell_stops_instead_of_becoming_zero(self):
        row = next(r for r in self.rows if r['source_unit_name'] == 'Bagalkote')
        changed = row['_line'].replace('2115000', '       ', 1)
        with self.assertRaisesRegex(ValueError, 'missing or unclear cell'):
            parse.parse_page(self.pages[6].replace(row['_line'], changed), 6)

    def test_same_source_check_keeps_the_component_discrepancy(self):
        mismatches = []
        self.assertEqual(parse.check_totals(self.rows, mismatches), [])
        self.assertEqual(mismatches, [
            'Karnataka indigenous_cases: units sum 450 != printed 455',
            'Karnataka imported_cases: units sum 244 != printed 239',
        ])
        serialized = [{k: '' if v is None else str(v) for k, v in r.items()} for r in self.rows]
        self.assertEqual(obs.check_duplicate_keys(serialized), [])
        self.assertEqual(obs.check_missing_vs_zero(serialized), [])
        self.assertEqual(obs.check_components(serialized), [])
        recorded = []
        self.assertEqual(obs.check_state_totals(serialized, recorded), ([], 10))  # 5 + Chhattisgarh, Odisha (NEW-OBS) + Gujarat, Mizoram, Tripura (NEW-STRETCH)
        self.assertEqual(len(recorded), 2)

    def test_unlisted_component_value_still_fails(self):
        for field in ('indigenous_cases', 'imported_cases', 'total_cases'):
            changed = deepcopy(self.rows)
            unit = next(r for r in changed if r['state'] == 'Karnataka' and r['unit_type'] == 'district')
            unit[field] += 1
            self.assertTrue(parse.check_totals(changed), field)
        for field in ('indigenous_cases', 'imported_cases'):
            changed = deepcopy(self.rows)
            printed = next(r for r in changed if r['state'] == 'Karnataka' and r['unit_type'] == 'state_total')
            printed[field] += 1
            self.assertTrue(parse.check_totals(changed), field)

    def test_source_mismatch_without_a_collector_fails_closed(self):
        # Five crosswalked states only: Chhattisgarh and Odisha get crosswalk rows in NEW-GEO (B2).
        serialized = [{k: '' if v is None else str(v) for k, v in r.items()} for r in self.rows
                      if r['state'] in FIVE_STATES]
        boundary = cw.load_boundary()
        crosswalk = obs.read(ROOT / 'data/observations/crosswalk/crosswalk.csv')
        checks = (
            ('parser', lambda: parse.check_totals(self.rows)),
            ('observations', lambda: obs.check_state_totals(serialized)[0]),
            ('crosswalk', lambda: cw.check_malaria(boundary, serialized, crosswalk)[0]),
        )
        for name, check in checks:
            with self.subTest(check=name):
                errors = check()
                self.assertEqual(len(errors), 2)
                self.assertTrue(any('indigenous_cases' in e for e in errors))
                self.assertTrue(any('imported_cases' in e for e in errors))

    def test_exception_is_limited_to_the_exact_source_and_joint_tuple(self):
        printed = next(r for r in self.rows if r['state'] == 'Karnataka' and r['unit_type'] == 'state_total')
        sums = {'indigenous_cases': 450, 'imported_cases': 244, 'total_cases': 694}
        self.assertTrue(obs.source_mismatch_matches(printed, sums))
        self.assertEqual(obs.state_total_status(printed, sums, 'total_cases'), 'PASS')
        for field, value in (('state', 'Kerala'), ('source_id', 'ncvbdc_malaria_2024'),
                             ('source_page', 7), ('period_end', '2024-12-31')):
            self.assertFalse(obs.source_mismatch_matches({**printed, field: value}, sums))
        for value in (None, '', 450.9, 451):
            self.assertFalse(obs.source_mismatch_matches(printed, {**sums, 'indigenous_cases': value}))

    def test_hand_checked_rows(self):
        # State, source name, page index, population, indigenous, imported, total, Slides + RDT.
        expected = [
            ('Jharkhand', 'Khunti', 6, 752864, 2577, 0, 2577, 183810),
            ('Jharkhand', 'Koderma', 6, 773194, 41, 0, 41, 148424),
            ('Jharkhand', 'West Singhbhum', 6, 1985454, 16553, 0, 16553, 493141),
            ('Karnataka', 'Bagalkote', 6, 2115000, 9, 5, 14, 615088),
            ('Karnataka', 'Bengaluru Urban', 6, 1672000, 119, 46, 165, 529176),
            ('Karnataka', 'Vijayanagara', 6, 1538000, 0, 0, 0, 285007),
            ('Kerala', 'Alappuzha', 6, 2150361, 13, 43, 56, 214268),
            ('Kerala', 'Idukki', 6, 1085156, 2, 289, 291, 174675),
            ('Kerala', 'Thiruvananthapuram', 6, 3383751, 2, 51, 53, 344199),
            ('Madhya Pradesh', 'Agar-Malwa', 6, 734000, 1, 0, 1, 111086),
            ('Madhya Pradesh', 'Sagar', 7, 2840000, 2, 0, 2, 292023),
            ('Madhya Pradesh', 'Shahdol', 7, 1269000, 8, 3, 11, 147884),
            ('Maharashtra', 'Nagpur Mc#', 7, 2550244, 15, 0, 15, 292716),
            ('Maharashtra', 'Pune', 7, 11110463, 76, 31, 107, 1249182),
            ('Maharashtra', 'Thane Mc#', 8, 2851865, 624, 0, 624, 268077),
        ]
        written = {(r['state'], r['source_unit_name']): r for r in obs.read(parse.OUT)}
        fields = ('source_page', 'population', 'indigenous_cases', 'imported_cases', 'total_cases', 'tests_examined')
        for state, name, *values in expected:
            self.assertEqual([int(written[(state, name)][f]) for f in fields], values, (state, name))

    def test_provenance_and_row_flags(self):
        written = obs.read(parse.OUT)
        self.assertEqual(list(written[0]), obs.FIELDS)
        for row in written:
            self.assertEqual(row['population_unit'], 'persons')
            self.assertIn(parse.PAGE_NOTE, row['notes'])
            self.assertEqual(row['boundary_unit_id'], '')
            self.assertEqual(row['mapping_status'], '')
            if row['state'] == 'Karnataka':
                self.assertIn('SOURCE_MISMATCH', row['notes'])
                self.assertIn(obs.SOURCE_MISMATCH_NOTE, row['notes'])
            if row['state'] == 'Maharashtra' and row['source_unit_name'] in parse.OVERLAP_UNITS:
                self.assertIn(parse.OVERLAP_FLAG, row['notes'])

    def test_others_stays_out_of_tests(self):
        row = next(r for r in self.rows if r['source_unit_name'] == 'Bagalkote')
        self.assertEqual(row['tests_examined'], 614950 + 138)
        self.assertIn('Others tested: 131; printed Total Tested: 615219', row['notes'])
        self.assertEqual(row['population'], 2115000)


class AtlasGate(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.output = self.root / 'maps/interactive'
        self.output.mkdir(parents=True)
        (self.output / 'new-states-malaria-notes.json').write_text('{}')
        self.data = self.root / 'data/observations'
        self.data.mkdir(parents=True)
        self.checks = obs.read(ROOT / 'data/observations/malaria_layer_checks.csv')
        self.table = obs.read(parse.OUT)

    def tearDown(self):
        self.directory.cleanup()

    def check(self, checks, table=None):
        path = self.data / 'malaria_layer_checks.csv'
        with path.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(self.checks[0]))
            writer.writeheader()
            writer.writerows(checks)
        obs.write(self.data / 'malaria_ncvbdc_2025.csv', self.table if table is None else table)
        with patch.object(atlas, 'ROOT', self.root):
            atlas.check_observation_layers(self.output)

    def test_gate_accepts_only_the_listed_exception(self):
        self.check(self.checks)
        mismatch = [r for r in self.checks if r['check'] == 'SOURCE_MISMATCH']
        self.assertEqual([(r['state'], r['year'], r['layer']) for r in mismatch], [('Karnataka', '2025', 'indigenous')])

    def test_gate_rejects_unlisted_values_contexts_and_pass_disguises(self):
        for field, value in (('mapped_sum', '451'), ('printed_state_total', '456'), ('unallocated', '1'),
                             ('state', 'Kerala'), ('year', '2024'), ('layer', 'total'), ('check', 'PASS')):
            checks = deepcopy(self.checks)
            row = next(r for r in checks if r['check'] == 'SOURCE_MISMATCH')
            row[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(checks)

    def test_gate_rejects_changed_current_source_components(self):
        for field in ('indigenous_cases', 'imported_cases', 'total_cases'):
            table = deepcopy(self.table)
            unit = next(r for r in table if r['state'] == 'Karnataka' and r['unit_type'] == 'district')
            unit[field] = str(int(unit[field]) + 1)
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(self.checks, table)

    def test_gate_rejects_fail_missing_and_duplicate_records(self):
        failed = deepcopy(self.checks)
        failed[0]['check'] = 'FAIL'
        for checks in (failed, self.checks[:-1], self.checks[:-1] + [self.checks[0]]):
            with self.assertRaises(ValueError):
                self.check(checks)


if __name__ == '__main__':
    unittest.main()
