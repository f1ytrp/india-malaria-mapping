# Area tool: a malaria map pack for any state or district

`scripts/area` makes one folder of maps and tables for any Indian state, or one district, in the national boundary file
`data/boundaries/india-districts/output.shp` (693 polygons). The pack holds the V2-H environmental suitability for each
year, a next-year suitability outlook, and the frozen 2026 case forecast where it exists.

The score is relative environmental suitability for malaria vectors. It is not a number of cases. See "Limits".

## Use

```bash
/usr/bin/python -m scripts.area --list                        # states, keys, district counts, export status
/usr/bin/python -m scripts.area --list --state Bihar          # the districts of one state
/usr/bin/python -m scripts.area --state "Madhya Pradesh" --out runs/area/mp --dry-run
/usr/bin/python -m scripts.area --state "Madhya Pradesh" [--district Betul] [--years 2022 2023 2024 2025] --out runs/area/mp
```

- Names ignore case and punctuation. Modern names work (`Odisha` for `Orissa`, `Chhattisgarh` for `Chhatisgarh`), and so do
  the keys in `scripts/v2/inputs.py` (`MadhyaPradesh`). A name with no match prints the closest names and exits 2.
- `--years` takes at least two of 2022 to 2025 (default all four). The outlook needs two years or more.
- `--out` must be new or empty. A folder that holds only the two files in `earth_engine/` that this tool wrote in an
  earlier run is accepted (that folder is removed when the pack succeeds).
- The pack is built in a staging folder `.<out name>-staging-*` next to `--out` and renamed to `--out` only when every
  step has passed. On a failure the staging folder is kept, its path is printed (with the failed `checks.json`), and
  `--out` stays free, so the same command can run again. The tool deletes nothing it did not make.
- `--dry-run` prints the area, key, pixel box, the files found or missing and the planned outputs. It writes nothing.
- Exit codes: 0 done, 1 a build or an output step failed (the failed `checks.json` stays in the staging folder),
  2 bad name, option or output folder, 3 Earth Engine exports missing.
- The recorded command (README, `manifest.json`, `HOW_TO_EXPORT.md`) starts with the Python that ran it
  (`sys.executable`).
- It always rebuilds the scores. Measured on 7 December 2026 (four-year state packs, `docs/planning/checks/area_tool_2026-12-07/timings.txt`): Kerala 19.6 s, Madhya Pradesh 1 min 39.6 s (wall clock).

## Flow

1. **Resolve.** State name, district name, state key (the key in `inputs.STATES`, else the boundary name without
   non-alphanumerics) and district count (polygons with that `statename`).
2. **Pixel box.** For a key in `inputs.STATES` the registered box is used, because the exports on disk have that box.
   For any other state the box is the rule in the comment of `scripts/gee/export_raw_layers.js`:
   `[floor(minx/S1K) - 5, floor(miny/S1K) - 5, ceil(maxx/S1K) + 6, ceil(maxy/S1K) + 6]` with `S1K = 0.008983152841195215`
   and the bounds of the state polygons. The rule gives the registered box of 6 of the 7 states. For Jharkhand it gives
   `ymax` 2827 where the registered box has 2826: its maximum latitude 25.33303 sits 0.06 cell above a pixel edge, and the
   registered box was made with one pixel less. A registered state keeps its registered box, so no result changes.
   `tests/test_area_tool.py` records this difference.
3. **Exports.** V2-H needs three kinds of file in `exports/gee-exports/<key>/`: `<key>_v2_land`, `<key>_v2_hydro` and
   `<key>_v2_monthly_<year>` (one GeoTIFF, or tiles named `<stem>-*.tif`). If any is missing, nothing is scored. The tool
   writes `<out>/earth_engine/<key>_v2_exports.js` and `HOW_TO_EXPORT.md`, prints the steps and exits 3. The script copies
   the layer and helper code from `scripts/gee/export_raw_layers.js` between fixed marker comments (the generator stops
   with an error if one is renamed there) and adds the box and only the missing `exportImage` calls. After the download,
   run the same command again.
4. **Score.** `scripts/v2/habitat.py` `build` runs once per year in a staging folder; on a pass it is renamed to
   `scores/<year>/`, with `checks.json` as `habitat.main` writes it. For a key that is not in `inputs.STATES` the entry is
   registered only for the call. A district run still scores the whole state, because rule N1 fills climate gaps inside the
   state.
5. **Outlook.** Uses `climatology` and `write_raster` of `scripts/v2/outlook.py`, and the same district formula
   (mean, lowest and highest yearly district mean; rank among usable districts; flag below 90% valid area in any year).
6. **District crop.** With `--district`, every raster is cut to the bounding box of the district's cells (cell centre
   inside the polygon, the zone rule of `habitat`). Other cells are NoData. `districts.csv` keeps only that district, and
   `preview.png` (a whole-state picture) is removed. `rank_in_state` is still the rank among all districts of the state.
   Each `scores/<year>/checks.json` gets `"scope": "whole state <name>; district pack cropped afterwards"`.
7. **Forecast.** `data/predictor/forecast_2026/forecast_2026.csv` and `forecast_2026_excluded.csv` are joined by
   `boundary_objectid`. Nothing is computed. A union unit (ids joined by `;`) gets the unit name and a note that its values
   repeat on each polygon; do not add them. An excluded unit gets its reason. A district in neither table gets
   "no 2026 forecast for this state" when its state has no row at all, and a different note when its state does.

## Outputs

| File | Content |
| --- | --- |
| `area_districts.csv` | One row per district: ids, names, yearly V2-H combined mean, valid-area coverage and 90% flag, outlook expected, lowest and highest yearly mean, rank in state, forecast columns, notes |
| `map.png`, `map.pdf` | One sheet: expected suitability with district outlines, spread, newest-year score, 2026 forecast API (grey = no forecast), sources, date and limits. The two suitability panels use the fixed scale 0 to 0.60 of the QGIS atlas (the bar ends in an arrow above 0.60), so packs compare with each other and with the atlas; spread has its own scale, named in its label |
| `outlook/expected-score.tif`, `outlook/score-spread.tif` | Mean and population standard deviation of the yearly combined score; a cell is empty unless valid in every year |
| `scores/<year>/` | `v2h.tif` (bands combined, rural, urban), `districts.csv`, `climate_filled_mask.tif`, `checks.json`, `preview.png` |
| `README.md` | What the files are, the command, the limits |
| `manifest.json` | UTC time, command, git commit and whether the tree is dirty, SHA-256 of every input and output file, hashes of the code, method references |

## Checks

`tests/test_area_tool.py` covers names, the box rule, the generated Earth Engine script (including a comparison of task
names, boxes and steps with the original script, run in `node`), the staging helpers, the district crop, the outlook
formula and the forecast join. For Kerala, a pack run equals the checked `runs/v2h-2026-11-29/Kerala-<year>/` and
`data/suitability_outlook/Kerala-*` exactly (see `docs/planning/checks/area_tool_2026-12-07/`).

## Limits

- The V2-H score is relative environmental suitability for malaria vectors, not cases or infection risk.
- The score was compared with reported cases in 6 states: Madhya Pradesh and Jharkhand (to select the method, cases of
  2022-2023), and Maharashtra, Karnataka, Odisha and Chhattisgarh (hold-out). In all four hold-out states last year's case
  rate ranked districts better than the score, and the score added no clear signal once last year's rate was known. In
  other states it is untested. Sources: `docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md` (Maharashtra, Karnataka) and
  `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md` (Odisha, Chhattisgarh). `docs/methods/malaria_method_v2.md` is older
  than these checks.
- Each pack says which case applies to its state: selection set, hold-out state, or untested.
- The method was chosen after the version 1 hold-out result was seen.
- The outlook is a climatology of the chosen years, not a weather forecast.
- The 2026 forecast is last year's rate plus an empirical 80% range, for 16 states only.

Method references: `docs/methods/malaria_method_v2.md`, `docs/predictor/FORECAST.md`, `docs/predictor/OUTLOOK.md`.

## Extend

- **New state.** Run the tool. It prints the exports it needs and writes the script. Export, download into
  `exports/gee-exports/<key>/`, run again. To make the state permanent, add its entry to `inputs.STATES` (and to
  `scripts/gee/export_raw_layers.js`) with the same box.
- **New year of climate.** Export `<key>_v2_monthly_<year>` for each state. Add the year to `YEARS` in
  `scripts/area/pack.py` and to `scripts/v2/outlook.py` (and `habitat.main` if it is used), then check the outlook
  text and the limits that say 2022-2025. The frozen forecast is not recomputed by this tool.
- **New forecast table.** Change the paths in `scripts/area/forecast.py`. The join needs `boundary_objectid` and the columns
  named in `FIELDS`.
- Renaming a marker comment in `scripts/gee/export_raw_layers.js` stops the script generator on purpose. Update
  `SLICES` in `scripts/area/gee_script.py` with it.
