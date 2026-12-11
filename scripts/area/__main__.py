"""Malaria map pack for any state or district in the national boundary file.

  /usr/bin/python -m scripts.area --list
  /usr/bin/python -m scripts.area --list --state Bihar
  /usr/bin/python -m scripts.area --state "Madhya Pradesh" --district Betul --out runs/area/betul
  /usr/bin/python -m scripts.area --state Kerala --out runs/area/kerala --dry-run

Exit codes: 0 done, 1 a build or an output step failed, 2 bad name, bad option or output folder, 3 exports missing.
"""
import argparse
import shlex
import sys
from pathlib import Path

from scripts.area import forecast, pack, resolve


def list_states():
    tables = forecast.load()
    print(f"{'state':28s} {'key':24s} {'districts':>9s}  {'V2 exports':10s} districts with a 2026 forecast")
    for name in resolve.state_names():
        key = resolve.state_key(name)
        status = pack.export_status(key, pack.YEARS)
        have = sum(bool(paths) for paths in status.values())
        label = 'all' if have == len(status) else ('none' if not have else f'{have}/{len(status)}')
        rows = resolve.state_rows(name)
        print(f'{name:28s} {key:24s} {len(rows):>9d}  {label:10s} {sum(r["objectid"] in tables[0] for r in rows)}')


def list_districts(statename):
    print(f'{statename}: {len(resolve.state_rows(statename))} districts')
    for row in sorted(resolve.state_rows(statename), key=lambda r: r['district']):
        print(f"  {row['objectid']:>4d}  {row['district']}")


def parse(argv):
    parser = argparse.ArgumentParser(prog='python -m scripts.area', description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--list', action='store_true', help='List states, or the districts of --state')
    parser.add_argument('--state', help='State name (modern names, case and punctuation are ignored)')
    parser.add_argument('--district', help='One district of the state')
    parser.add_argument('--years', nargs='+', type=int, choices=pack.YEARS, default=list(pack.YEARS))
    parser.add_argument('--out', type=Path, help='New or empty output folder')
    parser.add_argument('--dry-run', action='store_true', help='Print the plan and write nothing')
    args = parser.parse_args(argv)
    if not args.list and not (args.state and (args.out or args.dry_run)):
        parser.error('--state and --out are required (or use --list)')
    if args.district and not args.state:
        parser.error('--district needs --state')
    args.years = sorted(set(args.years))
    if len(args.years) < 2 and not args.list:
        parser.error('the outlook needs at least 2 years')
    return args


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    args = parse(argv)
    try:
        if args.list:
            if args.state:
                list_districts(resolve.resolve_state(args.state))
            else:
                list_states()
            return pack.OK
        area = pack.resolve_area(args.state, args.district)
    except (resolve.ResolveError, ValueError) as exc:        # ResolveError is a ValueError; the second is a count mismatch
        print(exc)
        return pack.BAD_NAME
    years = args.years
    command = shlex.join([sys.executable, '-m', 'scripts.area', *(a for a in argv if a != '--dry-run')])
    out = args.out.resolve() if args.out else None
    status = pack.export_status(area['key'], years)
    if args.dry_run:
        print('\n'.join(pack.describe(area, years, status)))
        problem = pack.output_problem(out) if out else None
        print(f'Output folder: {out}' + (f'  PROBLEM: {problem}' if problem else ''))
        missing = [name for name, paths in status.items() if not paths]
        if missing:
            print(f'A real run would write earth_engine/{area["key"]}_v2_exports.js and HOW_TO_EXPORT.md '
                  f'({len(missing)} export tasks) and exit 3.')
        else:
            print('A real run would write:\n' + '\n'.join('  ' + n for n in pack.planned_outputs(area, years)))
        return pack.EXPORTS_MISSING if missing else (pack.BAD_NAME if problem else pack.OK)
    try:
        return pack.run(area, years, out, command)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f'Stopped. {exc}')
        return pack.BUILD_FAILED


if __name__ == '__main__':
    raise SystemExit(main())
