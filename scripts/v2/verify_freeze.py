"""Check a V2 freeze record: every listed file hashes to its recorded SHA-256 (text files: CRLF and LF count as the same), and the exposure statement
equals the one in DECISIONS.md (26 November 2026). Exit code 0 only if everything matches.

  python -m scripts.v2.verify_freeze docs/planning/checks/v2-freeze-2026-11-29/selection.json [--allow-missing]
"""
import argparse
import hashlib
import json
from pathlib import Path

from scripts.v2 import inputs, select

ROOT = inputs.ROOT


TEXT_SUFFIXES = {'.py', '.md', '.json', '.geojson', '.csv', '.txt'}


def sha256_candidates(path):
    """Hashes a file may carry. A text file has the same content with CRLF or LF line endings (a Windows checkout
    with autocrlf rewrites them), so it may match the record as stored, as LF or as CRLF. A file with a bare or
    doubled CR is not normalised. Binary files match as stored and are read in blocks."""
    path = Path(path)
    if path.suffix.lower() not in TEXT_SUFFIXES:
        digest = hashlib.sha256()
        with open(path, 'rb') as handle:
            for block in iter(lambda: handle.read(1 << 22), b''):
                digest.update(block)
        return [digest.hexdigest()]
    data = path.read_bytes()
    found = [hashlib.sha256(data).hexdigest()]
    if data.count(b'\r') == data.count(b'\r\n'):
        lf = data.replace(b'\r\n', b'\n')
        found += [hashlib.sha256(lf).hexdigest(), hashlib.sha256(lf.replace(b'\n', b'\r\n')).hexdigest()]
    return found


def decisions_statement():
    text = (ROOT / 'docs/planning/DECISIONS.md').read_text()
    marker = 'The V2 freeze record must contain this statement: "'
    if marker not in text:
        return None
    start = text.index(marker) + len(marker)
    return text[start:text.index('"', start)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('record', type=Path)
    parser.add_argument('--allow-missing', action='store_true',
                        help='Files that are not on this machine are listed as "not present" and do not fail. '
                             'Every present file must still match. Use it on a machine that has part of the inputs.')
    args = parser.parse_args()
    record = json.loads(args.record.read_text())
    folder = args.record.resolve().parent
    problems, absent = [], []
    expected_names = {name.replace('\\', '/') for name in select.expected_files()}   # record uses '/'; Windows str(Path) gives '\'
    for name in sorted(expected_names - set(record['sha256'])):
        problems.append(f'not in the record (a hand-edited record?): {name}')
    for name, expected in record['sha256'].items():
        path = folder / name.split(' (this folder)')[0] if '(this folder)' in name else ROOT / name
        try:
            if not path.is_file():
                if args.allow_missing:
                    absent.append(name)
                else:
                    problems.append(f'missing: {name}')
            elif expected not in sha256_candidates(path):
                problems.append(f'hash differs: {name}')
        except OSError as error:
            problems.append(f'unreadable: {name} ({error})')
    if record.get('exposure_statement') != decisions_statement():
        problems.append('exposure statement differs from DECISIONS.md')
    print(f'{len(record["sha256"]) - len(absent)} of {len(record["sha256"])} files checked '
          f'({len(absent)} not present on this machine); selected {record["selected"]}; '
          f'{"PASS" if not problems else "FAIL"}')
    for name in absent:
        print(f'not present: {name}')
    for line in problems:
        print(line)
    return 1 if problems else 0


if __name__ == '__main__':
    raise SystemExit(main())
