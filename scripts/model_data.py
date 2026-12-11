"""Package, verify, upload and restore the 2023 inputs for the six supported states."""
import argparse
import ast
import gzip
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data' / 'model_data.json'
CACHE = ROOT / '.cache' / 'model-data'
STATES = ('HimachalPradesh', 'Bihar', 'Haryana', 'Punjab', 'Rajasthan', 'Uttarakhand')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def gh(*arguments):
    return subprocess.run(['gh', *arguments], check=True, text=True, capture_output=True).stdout


def load():
    return json.loads(MANIFEST.read_text())


def selected(manifest, state):
    return {key: value for key, value in manifest['states'].items() if state is None or key == state}


def check_file(path, record):
    return path.is_file() and path.stat().st_size == record['size_bytes'] and digest(path) == record['sha256']


def pack():
    CACHE.mkdir(parents=True, exist_ok=True)
    if MANIFEST.exists():
        manifest = load()
        if all(check_file(CACHE / entry['asset'], entry) for entry in manifest['states'].values()):
            verify(manifest, ROOT)
            print('Existing input archives and source files verified.')
            return
    tree = ast.parse((ROOT / 'scripts/multi-state/state_config.py').read_text())
    def literal(name):
        return next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == name for target in node.targets))
    folders = literal('STATE_FOLDERS')
    templates = {**literal('YEARLY_LAYERS'), **literal('STATIC_LAYERS')}
    manifest = {'schema': 1, 'repository': 'f1ytrp/india-mosquito-mapping',
                'release_tag': 'model-inputs-v1', 'year': 2023, 'states': {}}
    old = load() if MANIFEST.exists() else None
    for state in STATES:
        folder = Path('states') / folders.get(state, state)
        files = [folder / template.format(state=state, year=2023) for template in templates.values()]
        files += [folder / ('HIMACHAL PRADESH_DISTRICTS.geojson' if state == 'HimachalPradesh'
                            else f'{state.upper()}_DISTRICTS.geojson'), folder / f'{state}_gov.xlsx']
        records = {}
        for relative in files:
            path = ROOT / relative
            if not path.is_file():
                raise FileNotFoundError(path)
            records[relative.as_posix()] = {'size_bytes': path.stat().st_size, 'sha256': digest(path)}
        if old and records != old['states'][state]['files']:
            raise ValueError('Inputs changed. Create a new version instead of replacing model-inputs-v1.')
        fingerprint = hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()[:12]
        asset = f'{state}-2023-{fingerprint}.tar.gz'
        archive = CACHE / asset
        # Stable metadata and gzip headers allow an identical archive to be rebuilt.
        with archive.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb',
                                                    compresslevel=1, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w', format=tarfile.PAX_FORMAT) as bundle:
                for relative in sorted(files):
                    path = ROOT / relative
                    info = bundle.gettarinfo(str(path), arcname=relative.as_posix())
                    info.uid = info.gid = info.mtime = 0
                    info.uname = info.gname = ''
                    info.mode = 0o644
                    with path.open('rb') as stream:
                        bundle.addfile(info, stream)
        entry = {'asset': asset, 'size_bytes': archive.stat().st_size,
                 'sha256': digest(archive), 'files': records}
        if old and entry != old['states'][state]:
            raise ValueError('Rebuilt archive differs from the recorded version. Do not replace the release.')
        manifest['states'][state] = entry
        print(f'Packed {state}: {len(files)} inputs; {entry["size_bytes"] / 1024**2:.1f} MiB', flush=True)
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')


def verify(manifest, root, state=None):
    count = 0
    for name, entry in selected(manifest, state).items():
        for relative, record in entry['files'].items():
            if not check_file(root / relative, record):
                raise ValueError(f'Missing or changed input: {relative}')
            count += 1
    print(f'Verified {count} input files by size and SHA-256.')


def restore(manifest, root, state=None):
    root = root.resolve()
    CACHE.mkdir(parents=True, exist_ok=True)
    downloads = 0
    for name, entry in selected(manifest, state).items():
        if all(check_file(root / relative, record) for relative, record in entry['files'].items()):
            print(f'{name}: inputs already present and verified.')
            continue
        # Do not overwrite local edits to inputs.
        for relative, record in entry['files'].items():
            destination = root / relative
            if destination.exists() and not check_file(destination, record):
                raise ValueError(f'Existing input differs: {relative}. Preserve it before restoring.')
        archive = CACHE / entry['asset']
        if not archive.exists():
            with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
                gh('release', 'download', manifest['release_tag'], '--repo', manifest['repository'],
                   '--pattern', entry['asset'], '--dir', temporary)
                downloads += 1
                downloaded = Path(temporary) / entry['asset']
                if not check_file(downloaded, entry):
                    raise ValueError(f'Download checksum failed: {entry["asset"]}')
                shutil.move(str(downloaded), archive)
        if not check_file(archive, entry):
            raise ValueError(f'Archive checksum failed: {archive}')
        with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
            staging = Path(temporary)
            with tarfile.open(archive, 'r:gz') as bundle:
                members = bundle.getmembers()
                names = [member.name for member in members]
                if len(names) != len(set(names)) or set(names) != set(entry['files']):
                    raise ValueError('Archive paths do not match the manifest')
                if not all(member.isfile() for member in members):
                    raise ValueError('Archive contains a non-file member')
                bundle.extractall(staging, filter='data')
            for relative, record in entry['files'].items():
                if not check_file(staging / relative, record):
                    raise ValueError(f'Extracted input checksum failed: {relative}')
            for relative in entry['files']:
                destination = root / relative
                if not destination.resolve().is_relative_to(root):
                    raise ValueError('Destination escapes the project folder')
                destination.parent.mkdir(parents=True, exist_ok=True)
                if not destination.exists():
                    shutil.copyfile(staging / relative, destination)
        print(f'{name}: restored and verified.')
    verify(manifest, root, state)
    if downloads == 0:
        print('No GitHub download was performed. This checked local files or local archives only.')


def find_release(repo, tag):
    # Listing releases includes drafts visible to the signed-in repository owner.
    pages = json.loads(gh('api', f'repos/{repo}/releases?per_page=100', '--paginate', '--slurp'))
    matches = [release for page in pages for release in page if release['tag_name'] == tag]
    if not matches:
        return None
    return max(matches, key=lambda release: (not release['draft'], len(release['assets']), release['id']))


def check_release_assets(manifest, release):
    assets = {asset['name']: asset for asset in release['assets']}
    for entry in manifest['states'].values():
        asset = assets.get(entry['asset'])
        if not asset or asset['size'] != entry['size_bytes']:
            raise ValueError(f'Release asset is missing or incomplete: {entry["asset"]}')
        if asset.get('digest') and asset['digest'] != 'sha256:' + entry['sha256']:
            raise ValueError(f'Release checksum differs: {entry["asset"]}')


def remote_status(manifest):
    release = find_release(manifest['repository'], manifest['release_tag'])
    if not release:
        raise ValueError('The input release does not exist on GitHub. The upload is not complete.')
    if release['draft']:
        raise ValueError(f'The input release is still a draft with {len(release["assets"])} assets. The upload is not complete.')
    check_release_assets(manifest, release)
    print(f'REMOTE UPLOAD VERIFIED: published release; {len(manifest["states"])} input archives present with expected sizes.')


def upload_asset(repo, release_id, path):
    # Address the exact release ID. Tag-based upload can select another draft
    # when old attempts left multiple drafts with the same tag.
    token = subprocess.check_output(['gh', 'auth', 'token', '--hostname', 'github.com'], text=True).strip()
    if not token:
        raise ValueError('GitHub authentication is required for the private data upload')
    connection = http.client.HTTPSConnection('uploads.github.com', timeout=120)
    endpoint = f'/repos/{repo}/releases/{release_id}/assets?name={quote(path.name)}'
    try:
        connection.putrequest('POST', endpoint)
        connection.putheader('Authorization', 'Bearer ' + token)
        connection.putheader('Accept', 'application/vnd.github+json')
        connection.putheader('Content-Type', 'application/gzip')
        connection.putheader('Content-Length', str(path.stat().st_size))
        connection.putheader('User-Agent', 'india-mosquito-mapping')
        connection.endheaders()
        with path.open('rb') as stream:
            while chunk := stream.read(1024 * 1024):
                connection.send(chunk)
        response = connection.getresponse()
        content = response.read()
        if response.status != 201:
            raise RuntimeError(f'GitHub asset upload failed for release {release_id}: HTTP {response.status}')
        return json.loads(content)
    finally:
        connection.close()


def publish(manifest):
    repo, tag = manifest['repository'], manifest['release_tag']
    private = gh('repo', 'view', repo, '--json', 'isPrivate', '--jq', '.isPrivate').strip()
    if private != 'true':
        raise ValueError('Expected the existing private repository. No data uploaded.')
    for entry in manifest['states'].values():
        if not check_file(CACHE / entry['asset'], entry):
            raise ValueError(f'Archive missing or changed: {entry["asset"]}')
    release = find_release(repo, tag)
    if release is None:
        notes = CACHE / 'release-notes.md'
        notes.write_text('2023 input rasters, boundaries and government workbooks for the six supported state runs.\n'
                         'Restore with: python scripts/model_data.py restore\n'
                         'File and archive checksums are recorded in data/model_data.json.\n')
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        release = json.loads(gh('api', f'repos/{repo}/releases', '--method', 'POST',
                                '-f', f'tag_name={tag}', '-f', f'target_commitish={commit}',
                                '-f', 'name=Model inputs v1: six states, 2023', '-F', 'draft=true',
                                '-f', 'make_latest=false', '-f', f'body={notes.read_text()}'))
        print(f'Created draft release {release["id"]}.', flush=True)
    else:
        print(f'Resuming release {release["id"]}: {len(release["assets"])} existing assets.', flush=True)
    endpoint = f'repos/{repo}/releases/{release["id"]}'
    existing = {asset['name']: asset for asset in release['assets']}
    for name, entry in manifest['states'].items():
        if entry['asset'] in existing:
            asset = existing[entry['asset']]
            if asset['size'] != entry['size_bytes']:
                raise ValueError('Existing release asset has a different size; refusing to replace it')
            if asset.get('digest') and asset['digest'] != 'sha256:' + entry['sha256']:
                raise ValueError('Existing release asset checksum differs')
            print(f'{name}: release asset already present.')
            continue
        print(f'Uploading {name}...', flush=True)
        uploaded = upload_asset(repo, release['id'], CACHE / entry['asset'])
        if uploaded['name'] != entry['asset'] or uploaded['size'] != entry['size_bytes']:
            raise ValueError('GitHub returned unexpected asset details after upload')
    remote = json.loads(gh('api', endpoint))
    check_release_assets(manifest, remote)
    if remote['draft']:
        gh('api', endpoint, '--method', 'PATCH', '-F', 'draft=false', '-f', 'make_latest=false')
    confirmed = json.loads(gh('api', endpoint))
    if confirmed['draft']:
        raise ValueError('GitHub still reports a draft. The upload is not complete.')
    check_release_assets(manifest, confirmed)
    print(f'REMOTE UPLOAD VERIFIED: {len(manifest["states"])} archives published at https://github.com/{repo}/releases/tag/{tag}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('pack', 'verify', 'restore', 'publish', 'remote-status'))
    parser.add_argument('--state', choices=STATES)
    parser.add_argument('--root', type=Path, default=ROOT, help='Input destination for restore or verify')
    args = parser.parse_args()
    if args.action == 'pack':
        pack()
    elif args.action == 'verify':
        verify(load(), args.root, args.state)
    elif args.action == 'restore':
        restore(load(), args.root, args.state)
    elif args.action == 'remote-status':
        remote_status(load())
    else:
        publish(load())


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.stderr or str(exc))
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(f'ERROR: {exc}')
