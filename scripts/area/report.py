"""Text outputs of an area pack: limits, area_districts.csv, README.md, manifest.json."""
import csv
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from scripts.area import resolve
from scripts.v2 import inputs, outlook

METHODS = ('docs/methods/malaria_method_v2.md', 'docs/predictor/FORECAST.md', 'docs/predictor/OUTLOOK.md')
SOURCES = ('Boundaries: data/boundaries/india-districts/output.shp. Land cover: ESA WorldCover 2021. '
           'Monthly temperature and humidity: ERA5-Land. Rain: CHIRPS. Streams: MERIT Hydro (all through Earth Engine exports). '
           '2026 forecast: data/predictor/forecast_2026 (2025 NCVBDC panel).')


def year_label(years):
    years = list(years)
    return f'{years[0]}-{years[-1]}' if years == list(range(years[0], years[-1] + 1)) else ', '.join(map(str, years))


NOTES = ('docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md', 'docs/planning/checks/b9_2026-11-30/RUN_NOTES.md')
SELECTION_STATES = ('Madhya Pradesh', 'Jharkhand')                      # boundary names
HOLDOUT_STATES = ('Maharashtra', 'Karnataka', 'Orissa', 'Chhatisgarh')


def state_status(statename):
    """How the V2-H score was compared with reported cases in this state."""
    if statename in SELECTION_STATES:
        return ('This state was in the selection set (cases of 2022-2023): the score was compared with reported cases '
                'here while the method was chosen.')
    if statename in HOLDOUT_STATES:
        return ("This state was a hold-out state: last year's case rate ranked its districts better than the score, "
                "and the score added no clear signal once last year's rate was known.")
    return 'This state has not been tested against reported cases.'


def limits(years, statename):
    """The limits of the pack, as sentences. statename = boundary state name."""
    return [
        'The V2-H score is relative environmental suitability for malaria vectors. It is not a number of cases and not '
        'a risk of infection.',
        'The score was compared with reported cases in 6 states: Madhya Pradesh and Jharkhand (to select the method) '
        'and Maharashtra, Karnataka, Odisha and Chhattisgarh (hold-out). In all 4 hold-out states last year\'s case '
        'rate ranked districts better than the score, and the score added no clear signal once last year\'s rate was '
        'known. In other states it is untested (' + '; '.join(NOTES) + ').',
        state_status(statename),
        'The method was chosen after the version 1 hold-out result was seen.',
        f'The outlook is a {year_label(years)} climatology (the mean of the yearly scores). It is not a weather forecast.',
        "The 2026 forecast is last year's (2025) rate plus an empirical 80% range, not a mechanistic model. It exists "
        'for 16 states only.',
    ]


def write_districts(path, rows):
    with open(path, 'w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def readme(ctx):
    area = ctx['area']
    title = resolve.area_title(area['state'], area['district'] and area['district']['district'], note_boundary=True)
    files = ['area_districts.csv', 'map.png', 'map.pdf', 'README.md', 'manifest.json']
    return f"""# Malaria map pack: {title}

Made {ctx['date']} by `scripts/area`. Method details: `docs/area_tool.md`.

## Command

```
{ctx['command']}
```

State key `{area['key']}`, pixel box {list(area['box'])}, years {year_label(ctx['years'])}.
{'Scope: the scores come from a whole-state build and are cut to the district afterwards, because rule N1 fills climate gaps inside the state. Each scores/<year>/checks.json says so ("scope").' if area['district'] else ''}

## Files

- `area_districts.csv`: one row per district. Yearly V2-H combined means, valid-area coverage and the 90% flag,
  the outlook (expected, lowest and highest yearly mean, rank in the state), the frozen 2026 forecast and notes.
- `map.png`, `map.pdf`: one sheet. Expected suitability, spread between years, the {ctx['years'][-1]} score and the
  2026 forecast.
- `outlook/expected-score.tif`, `outlook/score-spread.tif`: the outlook rasters (mean and population standard
  deviation of the yearly combined score; a cell is empty unless it is valid in every year).
- `scores/<year>/`: the V2-H build of each year (`v2h.tif` with bands combined, rural, urban; `districts.csv`;
  `climate_filled_mask.tif`; `checks.json`{'; `preview.png` is not kept in a district run' if area['district'] else '; `preview.png`'}).
- `manifest.json`: time, command, git commit, SHA-256 of every input and output file.

## Limits

{chr(10).join('- ' + line for line in limits(ctx['years'], area['state']))}

Forecast columns that are empty mean that no value exists. A value is never invented.
"""


def sha256_all(paths, root):
    return {str(Path(p).resolve().relative_to(root)) if Path(p).resolve().is_relative_to(root) else str(p):
            outlook.sha256(p) for p in sorted(set(map(str, paths)))}


def git_state(out):
    """Commit and the list of changed files in the working tree, leaving out the output folder itself."""
    def run(*args):
        return subprocess.run(['git', *args], cwd=inputs.ROOT, capture_output=True, text=True, check=True).stdout
    try:
        commit = run('rev-parse', 'HEAD').strip()
        lines = run('status', '--porcelain', '--untracked-files=all').splitlines()
    except (subprocess.CalledProcessError, OSError) as exc:       # for example git refuses a shared repository
        return {'git_commit': None, 'git_tree_dirty': None, 'git_error': str(exc)}
    changed = []
    for line in lines:
        path = (inputs.ROOT / line[3:].split(' -> ')[-1].strip('"')).resolve()
        if not path.is_relative_to(out.resolve()):
            changed.append(line)
    return {'git_commit': commit, 'git_tree_dirty': bool(changed), 'git_changed_files': changed[:50],
            'git_changed_file_count': len(changed)}


def write_manifest(out, ctx):
    """manifest.json: what was run and the SHA-256 of every file read and written (except manifest.json itself)."""
    root = inputs.ROOT
    outputs = [p for p in out.rglob('*') if p.is_file() and p.name != 'manifest.json']
    code = sorted((root / 'scripts' / 'area').glob('*.py')) + [
        root / name for name in ('scripts/v2/habitat.py', 'scripts/v2/outlook.py', 'scripts/v2/inputs.py',
                                 'scripts/v2/streams.py', 'scripts/pilot/core.py', 'scripts/gee/fuzzy.py',
                                 'scripts/gee/export_raw_layers.js')]
    manifest = {'written_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'command': ctx['command'], **git_state(out),
                'area': {'state': ctx['area']['state'], 'key': ctx['area']['key'], 'box': list(ctx['area']['box']),
                         'district': ctx['area']['district']['district'] if ctx['area']['district'] else None,
                         'years': ctx['years']},
                'method_references': list(METHODS),
                'code_sha256': sha256_all(code, root),
                'inputs_sha256': sha256_all(ctx['inputs'], root),
                'outputs_sha256': {str(p.relative_to(out)): outlook.sha256(p) for p in sorted(outputs)}}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False) + '\n')
