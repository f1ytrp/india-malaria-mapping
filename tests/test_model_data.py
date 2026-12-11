"""Exercise archive restoration with small real files and no network access."""
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch, Mock
import subprocess

SPEC = importlib.util.spec_from_file_location('model_data', Path(__file__).resolve().parents[1] / 'scripts/model_data.py')
DATA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DATA)


class InputFixture(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.old_cache = DATA.CACHE
        DATA.CACHE = self.base / 'cache'
        DATA.CACHE.mkdir()
        self.relative = 'states/Test/input.tif'
        content = b'test raster bytes'
        fixture = self.base / 'fixture'
        fixture.write_bytes(content)
        archive = DATA.CACHE / 'test.tar.gz'
        with tarfile.open(archive, 'w:gz') as bundle:
            info = tarfile.TarInfo(self.relative)
            info.size = len(content)
            bundle.addfile(info, io.BytesIO(content))
        self.manifest = {'states': {'Test': {
            'asset': archive.name, 'size_bytes': archive.stat().st_size,
            'sha256': DATA.digest(archive), 'files': {self.relative: {
                'size_bytes': len(content), 'sha256': DATA.digest(fixture)}}}}}
        self.destination = self.base / 'checkout'
        self.destination.mkdir()

    def tearDown(self):
        DATA.CACHE = self.old_cache
        self.temporary.cleanup()

class RestoreTests(InputFixture):
    def test_restore_and_repeat_preserve_file(self):
        DATA.restore(self.manifest, self.destination)
        path = self.destination / self.relative
        before = path.stat().st_mtime_ns
        DATA.restore(self.manifest, self.destination)
        self.assertEqual(path.read_bytes(), b'test raster bytes')
        self.assertEqual(path.stat().st_mtime_ns, before)

    def test_existing_changed_input_is_not_overwritten(self):
        path = self.destination / self.relative
        path.parent.mkdir(parents=True)
        path.write_bytes(b'local research changes')
        with self.assertRaisesRegex(ValueError, 'Existing input differs'):
            DATA.restore(self.manifest, self.destination)
        self.assertEqual(path.read_bytes(), b'local research changes')

    def test_corrupt_archive_is_rejected_before_extract(self):
        (DATA.CACHE / 'test.tar.gz').write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'Archive checksum failed'):
            DATA.restore(self.manifest, self.destination)
        self.assertFalse((self.destination / self.relative).exists())


class PublishDraftTests(InputFixture):
    def test_binary_upload_addresses_exact_release_id(self):
        path = DATA.CACHE / 'test.tar.gz'
        response = Mock(status=201)
        response.read.return_value = json.dumps({'name': path.name, 'size': path.stat().st_size}).encode()
        connection = Mock()
        connection.getresponse.return_value = response
        with patch.object(DATA.subprocess, 'check_output', return_value='test-credential'), \
             patch.object(DATA.http.client, 'HTTPSConnection', return_value=connection):
            result = DATA.upload_asset('owner/repo', 42, path)
        connection.putrequest.assert_called_once_with('POST', '/repos/owner/repo/releases/42/assets?name=test.tar.gz')
        self.assertEqual(b''.join(call.args[0] for call in connection.send.call_args_list), path.read_bytes())
        self.assertEqual(result['size'], path.stat().st_size)
        connection.close.assert_called_once()

    def test_remote_status_rejects_draft(self):
        self.manifest.update(repository='owner/repo', release_tag='inputs-v1')
        with patch.object(DATA, 'find_release', return_value={'draft': True, 'assets': []}):
            with self.assertRaisesRegex(ValueError, 'still a draft'):
                DATA.remote_status(self.manifest)

    def test_remote_status_rejects_missing_assets(self):
        self.manifest.update(repository='owner/repo', release_tag='inputs-v1')
        with patch.object(DATA, 'find_release', return_value={'draft': False, 'assets': []}):
            with self.assertRaisesRegex(ValueError, 'missing or incomplete'):
                DATA.remote_status(self.manifest)

    def test_existing_draft_resumes_without_published_tag_lookup(self):
        self.manifest.update(repository='owner/repo', release_tag='inputs-v1')
        entry = self.manifest['states']['Test']
        release = {'id': 42, 'tag_name': 'inputs-v1', 'draft': True, 'assets': []}
        calls = []

        def fake_gh(*arguments):
            calls.append(arguments)
            if arguments[:2] == ('repo', 'view'):
                return 'true\n'
            if arguments[0] == 'api':
                endpoint = arguments[1]
                if endpoint.startswith('repos/owner/repo/releases?'):
                    return json.dumps([[release]])
                if endpoint == 'repos/owner/repo/releases/42':
                    if '--method' in arguments and arguments[arguments.index('--method') + 1] == 'PATCH':
                        release['draft'] = False
                    return json.dumps(release)
            self.fail(f'Unexpected call: {arguments}')

        def upload_by_id(repo, release_id, path):
            self.assertEqual(repo, 'owner/repo')
            self.assertEqual(release_id, 42)
            asset = {'name': entry['asset'], 'size': entry['size_bytes'],
                     'digest': 'sha256:' + entry['sha256']}
            release['assets'].append(asset)
            return asset

        def tag_lookup(*arguments, **kwargs):
            # GitHub's tag endpoint does not expose this unpublished draft.
            error = 'gh: Not Found (HTTP 404)'
            if kwargs.get('check'):
                raise subprocess.CalledProcessError(1, arguments[0], stderr=error)
            return subprocess.CompletedProcess(arguments[0], 1, '', error)

        with patch.object(DATA, 'gh', side_effect=fake_gh), \
             patch.object(DATA, 'upload_asset', side_effect=upload_by_id), \
             patch.object(DATA.subprocess, 'run', side_effect=tag_lookup), \
             patch.object(DATA.subprocess, 'check_output', return_value='a' * 40):
            DATA.publish(self.manifest)
        self.assertFalse(release['draft'])
        self.assertEqual(len(release['assets']), 1)
        self.assertFalse(any(call[:2] == ('release', 'create') for call in calls))

    def test_duplicate_drafts_select_the_one_with_existing_assets(self):
        releases = [[{'id': 100, 'tag_name': 'inputs-v1', 'draft': True, 'assets': []},
                     {'id': 90, 'tag_name': 'inputs-v1', 'draft': True, 'assets': [{'name': 'existing'}]}]]
        with patch.object(DATA, 'gh', return_value=json.dumps(releases)):
            self.assertEqual(DATA.find_release('owner/repo', 'inputs-v1')['id'], 90)


if __name__ == '__main__':
    unittest.main()
