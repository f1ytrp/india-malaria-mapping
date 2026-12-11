"""Find missing Earth Engine exports of a state and write the script that makes them.

The layer and helper code is copied from scripts/gee/export_raw_layers.js between fixed marker comments. If one
marker is renamed or removed in that file, this module stops with an error and does not guess.
"""
import re
from pathlib import Path

from scripts.v2 import inputs

SOURCE = inputs.ROOT / 'scripts' / 'gee' / 'export_raw_layers.js'
# (start marker, end marker). The text from the start marker up to, not including, the end marker is copied.
SLICES = (
    ('// Grids: the stored rasters', '// ---------------- helpers ----------------'),
    ('// ---------------- version 2 candidate layers ----------------', '// Inputs of the Sarkar 2019 comparator'),
    ('// ---------------- exports ----------------', 'RAW_STATES.forEach('),
)
FOLDER_LINE = re.compile(r'^var FOLDER = .*;$', re.MULTILINE)
DRIVE_FOLDER = 'sop_gee_exports'


def found_files(stem):
    """GeoTIFF files of one export: the single file or its tiles (the pattern of inputs.checked_layout)."""
    paths = sorted(stem.parent.glob(f'{stem.name}-*.tif'))
    if stem.with_suffix('.tif').is_file():
        paths.insert(0, stem.with_suffix('.tif'))
    return paths


def needed_exports(key, years):
    """{task name: stem} of the exports V2-H reads (land, hydro, one monthly file per year)."""
    stems = {}
    for year in years:
        land, hydro, monthly = inputs.locations(key, year)
        stems.setdefault(land.name, land)
        stems.setdefault(hydro.name, hydro)
        stems[monthly.name] = monthly
    return stems


def missing_exports(key, years):
    """Task names of the needed exports that have no file."""
    return [name for name, stem in needed_exports(key, years).items() if not found_files(stem)]


def slice_between(text, start, end):
    first = text.find(start)
    if first < 0:
        raise ValueError(f'{SOURCE.name}: marker comment not found: {start!r}')
    last = text.find(end, first)
    if last < 0:
        raise ValueError(f'{SOURCE.name}: marker comment not found after {start!r}: {end!r}')
    return text[first:last].rstrip() + '\n'


def build_js(key, box, missing, source=None):
    """Earth Engine script for one state key and pixel box. missing = task names from missing_exports()."""
    text = SOURCE.read_text() if source is None else source
    folder = FOLDER_LINE.search(text)
    if not folder:
        raise ValueError(f'{SOURCE.name}: line "var FOLDER = ...;" not found')
    parts = [slice_between(text, *marks) for marks in SLICES]
    years = sorted(int(name.rsplit('_', 1)[1]) for name in missing if '_v2_monthly_' in name)
    calls = []
    if f'{key}_v2_land' in missing:
        calls.append("exportImage(land(), KEY + '_v2_land', BOX, S1K);")
    if f'{key}_v2_hydro' in missing:
        calls.append("exportImage(hydro(), KEY + '_v2_hydro', BOX, S1K / 12);")
    if years:
        calls += [f'[{", ".join(map(str, years))}].forEach(function (y) {{',
                  "  exportImage(monthly(y), KEY + '_v2_monthly_' + y, BOX, S1K);", '});']
    if not calls:
        raise ValueError(f'{key}: nothing to export')
    head = (f'/**\n * Earth Engine exports for {key}: layers of the V2-H malaria suitability method.\n'
            ' * Written by scripts/area. The layer and helper code below is copied unchanged from\n'
            ' * scripts/gee/export_raw_layers.js. Run it in https://code.earthengine.google.com\n'
            ' * and start each task in the Tasks tab.\n */\n\n'
            '// ---------------- configuration ----------------\n'
            f'{folder.group(0)}\n'
            f"var KEY = '{key}';\n"
            f'// Box = [xmin, ymin, xmax, ymax] in pixel indices of the 1 km grid below.\n'
            f'var BOX = [{", ".join(map(str, box))}];\n'
            '// Nothing is marked as done: every task below is needed.\n'
            'var COMPLETED_EXPORTS = [];\n\n')
    tail = '\n' + '\n'.join(calls) + "\nprint('Prepared exports. Open the Tasks tab and click Run next to each export.');\n"
    return head + '\n'.join(parts) + tail


def build_how_to(key, box, missing, command):
    n = len(missing)
    files = '\n'.join(f'- `{name}.tif` (a large layer can arrive as several `{name}-*.tif` tiles; keep them all)'
                      for name in missing)
    return f"""# Export the Earth Engine layers for {key}

V2-H scoring needs these layers for {key}. They are not in `exports/gee-exports/{key}/`.
The pixel box is {list(box)}. The script `{key}_v2_exports.js` starts {n} export task{'s' if n != 1 else ''}:

{files}

## Steps

1. Open https://code.earthengine.google.com and sign in with an account that has Earth Engine access.
2. Create a new script. Paste the whole content of `{key}_v2_exports.js` into it.
3. Click Run. The Tasks tab (top right) lists {n} task{'s' if n != 1 else ''}.
4. Click Run next to each task in the Tasks tab and confirm the dialog. Wait until every task shows as finished.
5. Open the Google Drive folder `{DRIVE_FOLDER}`. Download the files listed above.
6. Put the files in `exports/gee-exports/{key}/` in this repository.
7. Run the same command again:

```
{command}
```

The command accepts the output folder again because it holds only `earth_engine/`.
"""
