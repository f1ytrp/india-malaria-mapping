"""scripts/build_next_year_layers.py: the forecast layer keeps the CSV values and counts a union unit once."""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
import build_next_year_layers as layers  # noqa: E402


class ForecastLayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        polygons = layers._load_boundary_polygons()
        cls.forecast, cls.excluded, _ = layers.build_forecast_collections(polygons)
        with open(ROOT / 'data/predictor/forecast_2026/forecast_2026.csv', newline='', encoding='utf-8') as handle:
            cls.rows = list(csv.DictReader(handle))

    def test_cases_summed_over_counted_once_equal_the_csv_total(self):
        csv_total = sum(float(r['expected_cases_point']) for r in self.rows)
        layer_total = sum(f['properties']['expected_cases_point'] for f in self.forecast['features']
                          if f['properties']['counted_once'] == 1)
        self.assertAlmostEqual(layer_total, csv_total, places=3)

    def test_naive_sum_over_all_polygons_would_count_union_units_twice(self):
        union_rows = [r for r in self.rows if ';' in r['boundary_objectid']]
        self.assertTrue(union_rows)
        naive = sum(f['properties']['expected_cases_point'] for f in self.forecast['features'])
        csv_total = sum(float(r['expected_cases_point']) for r in self.rows)
        self.assertGreater(naive, csv_total)

    def test_one_counted_polygon_per_unit_and_values_unchanged(self):
        by_unit = {}
        for f in self.forecast['features']:
            p = f['properties']
            by_unit.setdefault((p['state'], p['boundary_objectid']), []).append(p)
        self.assertEqual(len(by_unit), len(self.rows))
        for row in self.rows:
            props = by_unit[(row['state'], row['boundary_objectid'])]
            self.assertEqual(sum(p['counted_once'] for p in props), 1)
            for p in props:
                self.assertEqual(p['forecast_api'], float(row['forecast_api']))
                self.assertEqual(p['expected_cases_point'], float(row['expected_cases_point']))

    def test_rank_in_state_is_between_0_and_1_and_follows_the_api(self):
        by_state = {}
        for f in self.forecast['features']:
            p = f['properties']
            if p['counted_once'] == 1:
                by_state.setdefault(p['state'], []).append(p)
        self.assertEqual(len(by_state), 16)
        for state, props in by_state.items():
            ranked = [p for p in props if p['api_rank_in_state'] is not None]
            self.assertTrue(ranked, state)
            for p in ranked:
                self.assertTrue(0 <= p['api_rank_in_state'] < 1)
            for a in ranked:
                for b in ranked:
                    if a['forecast_api'] < b['forecast_api']:
                        self.assertLess(a['api_rank_in_state'], b['api_rank_in_state'])
                    if a['forecast_api'] == b['forecast_api']:
                        self.assertEqual(a['api_rank_in_state'], b['api_rank_in_state'])

    def test_rank_formula_on_a_small_state(self):
        def feature(unit, api):
            return {'properties': {'state': 'X', 'boundary_objectid': unit, 'forecast_api': api}}
        # two tied lowest units share rank (0 + 0.5 * 2) / 5 = 0.2, the edge between two map classes
        features = [feature(str(i), a) for i, a in enumerate((1.0, 1.0, 2.0, 3.0, 4.0))]
        layers._add_rank_in_state(features)
        self.assertEqual([f['properties']['api_rank_in_state'] for f in features], [0.2, 0.2, 0.5, 0.7, 0.9])
        flat = [feature('a', 1.0), feature('b', 1.0)]
        layers._add_rank_in_state(flat)
        self.assertEqual([f['properties']['api_rank_in_state'] for f in flat], [None, None])

    def test_union_polygons_share_one_rank(self):
        ranks = {}
        for f in self.forecast['features']:
            p = f['properties']
            ranks.setdefault((p['state'], p['boundary_objectid']), set()).add(p['api_rank_in_state'])
        self.assertTrue(all(len(v) == 1 for v in ranks.values()))


class OutlookLayerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_default_and_explicit_outlook_dir_produce_byte_equal_geojson(self):
        out_default = self.tmp / 'default'
        out_explicit = self.tmp / 'explicit'
        layers.write_all(out_default)
        proc = subprocess.run(
            [sys.executable, str(ROOT / 'scripts' / 'build_next_year_layers.py'),
             '--out', str(out_explicit), '--outlook-dir', str(ROOT / 'data' / 'suitability_outlook')],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        committed_dir = ROOT / 'maps' / 'interactive' / 'suitability-outlook'
        for state in layers.OUTLOOK_STATES:
            name = f'{state}-outlook.geojson'
            default_bytes = (out_default / 'suitability-outlook' / name).read_bytes()
            explicit_bytes = (out_explicit / 'suitability-outlook' / name).read_bytes()
            self.assertEqual(default_bytes, explicit_bytes, name)
            self.assertEqual(default_bytes, (committed_dir / name).read_bytes(), name)

    def test_custom_outlook_dir_updates_geojson_values(self):
        custom_outlook = self.tmp / 'outlook_custom'
        custom_outlook.mkdir()
        with (ROOT / 'data' / 'suitability_outlook' / 'district_outlook.csv').open(newline='', encoding='utf-8') as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames
            rows = list(reader)
        for row in rows:
            if row['state'] == 'Kerala':
                row['expected_score'] = '0.123456'
                row['note'] = 'custom test note'
        with (custom_outlook / 'district_outlook.csv').open('w', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)

        out_dir = self.tmp / 'out'
        layers.write_all(out_dir, outlook_dir=custom_outlook)
        kerala_fc = json.loads((out_dir / 'suitability-outlook' / 'Kerala-outlook.geojson').read_text(encoding='utf-8'))
        self.assertEqual(kerala_fc['features'][0]['properties']['expected_score'], 0.123456)
        self.assertEqual(kerala_fc['features'][0]['properties']['note'], 'custom test note')


if __name__ == '__main__':
    unittest.main()
