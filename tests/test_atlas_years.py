"""The atlas builder reads the new-year contract files (years.json, outlook_meta.json)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts' / 'observations'))
import build_qgis_atlas as atlas


class AtlasYears(unittest.TestCase):
    def test_missing_files_give_2022_2025(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(sorted(atlas.v2h_years(tmp)), [2022, 2023, 2024, 2025])
            years, outlook_dir = atlas.outlook_meta(tmp)
            self.assertEqual(years, (2022, 2023, 2024, 2025))
            self.assertEqual(outlook_dir, ROOT / 'data' / 'suitability_outlook')

    def test_fake_years_json_with_2026(self):
        with tempfile.TemporaryDirectory() as tmp:
            v2h = Path(tmp) / atlas.V2H_FOLDER
            v2h.mkdir(parents=True)
            (v2h / 'years.json').write_text(json.dumps({'years': [2022, 2023, 2024, 2025, 2026]}))
            outlook = Path(tmp) / atlas.OUTLOOK_VECTOR_FOLDER
            outlook.mkdir(parents=True)
            (outlook / 'outlook_meta.json').write_text(json.dumps({'years': [2023, 2026], 'outlook_dir': 'data/x'}))
            years = atlas.v2h_years(tmp)
            self.assertIn(2026, years)
            self.assertEqual(len(years), 5)
            self.assertEqual(atlas.v2h_group_name(years)[-11:], '(2022–2026)')
            oy, odir = atlas.outlook_meta(tmp)
            self.assertEqual(oy, (2023, 2026))
            self.assertEqual(odir, ROOT / 'data' / 'x')
            self.assertIn('2023-2026', atlas.outlook_title_text(oy))
            self.assertIn('2023-2026', atlas.outlook_note(oy))

    def test_atlas_build_passes_meta_outlook_dir_to_write_all(self):
        class Stop(Exception):
            pass

        _, expected_dir = atlas.outlook_meta(ROOT / 'maps' / 'interactive')
        with mock.patch.object(sys, 'argv', ['build_qgis_atlas.py']), \
                mock.patch.object(atlas.next_year_layers, 'write_all', side_effect=Stop) as write_all:
            with self.assertRaises(Stop):
                atlas.main()
        self.assertEqual(write_all.call_args.kwargs['outlook_dir'], expected_dir)


if __name__ == '__main__':
    unittest.main()
