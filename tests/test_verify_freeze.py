"""scripts/v2/verify_freeze.py and select.expected_files: Lane B's two bugs (30 November 2026)."""
import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.v2 import select, verify_freeze  # noqa: E402


def digest(data):
    return hashlib.sha256(data).hexdigest()


class LineEndingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def write(self, name, data):
        path = self.tmp / name
        path.write_bytes(data)
        return path

    def test_text_file_matches_with_lf_or_crlf(self):
        lf, crlf = b'a,b\n1,2\n', b'a,b\r\n1,2\r\n'
        for stored in (lf, crlf):                       # the record was made from LF or from CRLF
            for on_disk in (lf, crlf):                  # this machine has LF or CRLF
                path = self.write('t.csv', on_disk)
                self.assertIn(digest(stored), verify_freeze.sha256_candidates(path))

    def test_changed_text_content_does_not_match(self):
        path = self.write('t.py', b'x = 1\r\n')
        self.assertNotIn(digest(b'x = 2\n'), verify_freeze.sha256_candidates(path))

    def test_stray_carriage_return_is_not_absorbed(self):
        path = self.write('t.py', b'x = 1\r\r\n')           # one extra byte against the stored 'x = 1\r\n'
        self.assertNotIn(digest(b'x = 1\r\n'), verify_freeze.sha256_candidates(path))
        self.assertNotIn(digest(b'x = 1\n'), verify_freeze.sha256_candidates(path))

    def test_binary_file_is_not_normalised(self):
        data = b'II*\x00\r\n\x00'
        path = self.write('t.tif', data)
        self.assertEqual(verify_freeze.sha256_candidates(path), [digest(data)])
        self.assertNotIn(digest(data.replace(b'\r\n', b'\n')), verify_freeze.sha256_candidates(path))


class ExpectedFilesTests(unittest.TestCase):
    def test_missing_exports_do_not_raise_and_named_files_are_still_listed(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        fake_inputs = SimpleNamespace(BOUNDARY=tmp / 'boundary.gpkg')
        with mock.patch.object(select, 'ROOT', tmp), mock.patch.object(select, 'inputs', fake_inputs), \
                mock.patch.object(select, 'V2H_RUNS', tmp / 'runs/v2h'):
            paths = select.freeze_inputs(strict=False)
            for state in select.ALL_STATES:
                for year in range(2022, 2026):
                    self.assertIn(f'exports/gee-exports/{state}/{state}_v2_monthly_{year}.tif', paths)
                self.assertIn(f'exports/gee-exports/{state}/{state}_v2_land.tif', paths)
            with self.assertRaises(FileNotFoundError):   # writing a record still needs every file
                select.freeze_inputs()

    def test_real_record_lists_every_expected_file(self):
        import json
        record = json.loads((ROOT / 'docs/planning/checks/v2-freeze-2026-11-29/selection.json').read_text())
        expected = {name.replace('\\', '/') for name in select.expected_files()}   # as the verifier does (Windows)
        self.assertEqual(expected - set(record['sha256']), set())


if __name__ == '__main__':
    unittest.main()
