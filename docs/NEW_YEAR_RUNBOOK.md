# New-year pipeline runbook

> **Warning:** Suitability is an environment map, not a case forecast. Last year's rate beat V2-H in all four held-out states (the only test on states not used for selection), and the other three analyses point the same way:
>
> - "The main finding is negative. **Environmental suitability did not beat last year's rate.** The project looked at this in one test on held-out states, two analyses on development data and one descriptive comparison, and all four point the same way:" (`docs/report/PROJECT_REPORT.md`, Section 6.1, line 480)
> - "2. In four held-out states, V2-H beat version 1 only where version 1 had a negative rank correlation (Odisha and Chhattisgarh). Last year's rate beat V2-H in all four (Table 9). This is the only test on states not used for selection." (`docs/report/PROJECT_REPORT.md`, Section 6.1, line 483)

## 1. When to start

Start after **mid-January** of the next year (for example, mid-January 2027 for `2026` climate). ERA5-Land and CHIRPS December data have a publication lag (`docs/predictor/OUTLOOK.md`). Check the dataset end dates in Google Earth Engine before you start an export.

## 2. Export climate layers in Earth Engine (by hand)

1. Open `scripts/gee/export_raw_layers.js` in the Earth Engine Code Editor (`https://code.earthengine.google.com`).
2. Add `<year>` to `years` for each of the seven V2 states in `STATES`: `Jharkhand`, `MadhyaPradesh`, `Maharashtra`, `Karnataka`, `Kerala`, `Odisha`, `Chhattisgarh`.
3. Run one small test export first: `Kerala` (`Kerala_v2_monthly_<year>.tif`). Download it to `exports/gee-exports/Kerala/`.
4. Check the download locally:
   ```bash
   /usr/bin/python -m scripts.newyear <year> --check
   ```
   Confirm `Kerala` shows `monthly: ok` (36 bands `rain_mm_01` to `rh_pct_12` on the exact pixel box).
5. Export the other six states and download each file to `exports/gee-exports/<State>/`.

## 3. Check inputs and run steps 3–5

Use `/usr/bin/python` for every command (GDAL is installed in the system Python):

```bash
/usr/bin/python -m scripts.newyear --help
/usr/bin/python -m scripts.newyear <year> --check
/usr/bin/python -m scripts.newyear <year> --run
```

- `--check` writes no files. It exits `0` if at least one state has complete inputs, else `1`.
- `--run` stops before writing if any dated target folder already exists, or if no state has complete inputs. If `score_2026/` is already non-empty, scoring is skipped.

| Step | Output folder | Contents |
|---|---|---|
| 3 V2-H | `runs/v2h-<YYYY-MM-DD>/<State>-<year>/` | `v2h.tif`, `climate_filled_mask.tif`, `districts.csv`, `checks.json`, `preview.png` |
| 4 Outlook | `data/suitability_outlook_<YYYY-MM-DD>/` | `<State>-expected-score.tif`, `<State>-score-spread.tif`, `district_outlook.csv`, `backtest_scores.csv`, `backtest_summary.txt`, `outlook_freeze.json` (built only when all 7 states pass step 3) |
| 5 Score (`2026` only) | `data/predictor/forecast_2026/score_2026/` | `score_2026.csv`, `score_2026_summary.txt` (built only when `data/observations/actual_api_2026.csv` exists; skipped if already non-empty) |
| Run log | `runs/newyear-<year>-<YYYY-MM-DD>/run.json` | Command, git commit, UTC start/end time, per-state and step status, output paths, frozen SHA-256 hashes before and after |

## 4. Parse the NCVBDC case table and score 2026

PDF layouts can change each year, so `scripts/newyear.py` does not parse the NCVBDC report (`G4`):

1. Save the new PDF and copy `scripts/observations/parse_ncvbdc_malaria_2025.py` to `scripts/observations/parse_ncvbdc_malaria_<year>.py`.
2. Update `SOURCE`, `SHA256`, `PAGES`, `STATES`, `OUT` (`data/observations/malaria_ncvbdc_<year>.csv`), and `NOTES` (`data/observations/malaria_ncvbdc_<year>_notes.md`), then run your `<year>` parser script and verify that all state total checks pass.
3. For `2026` only, build `data/observations/actual_api_2026.csv` with columns `state`, `boundary_objectid`, `indigenous_api` (optional: `cases`, `year`), keeping union IDs from `data/predictor/forecast_2026/forecast_2026.csv` (for example `504;518`).
4. Check and score:
   ```bash
   /usr/bin/python -m scripts.newyear 2026 --check
   /usr/bin/python -m scripts.predictor.score_forecast --help
   /usr/bin/python -m scripts.predictor.score_forecast --actual data/observations/actual_api_2026.csv --year 2026
   ```
   (If `score_2026/` is still empty, `/usr/bin/python -m scripts.newyear 2026 --run` on a new UTC date will also score it; if `score_2026/` is already non-empty, `--run` skips scoring.) State in your report that the 2026 table appeared after the freeze time in `data/predictor/forecast_2026/forecast_freeze.json`.

## 5. Step 6: publish layers and rebuild the QGIS atlas

After `--run` finishes, publish the new layers and rebuild `maps/interactive/india-mosquito-atlas.qgz`:

```bash
/usr/bin/python -m scripts.newyear <year> --publish
```

- **V2-H layers (`maps/interactive/malaria-v2h/`):** copies band 1 (`combined`) of each passed state's `v2h.tif` to `<State>-<year>-V2H.tif` (skips any state whose V2-H step did not pass and prints its name), adds `v2h_<year>`, `coverage_pct_<year>`, and `flag_<year>` to `<State>-district-suitability.geojson`, updates `manifest.json`, and writes `years.json`.
- **Outlook layers (`maps/interactive/suitability-outlook/`):** if the run's outlook step passed, runs `scripts/build_next_year_layers.py --outlook-dir data/suitability_outlook_<YYYY-MM-DD>` to update `*-outlook.geojson` and writes `outlook_meta.json`.
- **QGIS atlas:** runs `scripts/build_qgis_atlas.py` and `tests/check_qgis_atlas.py`, and records both results in `runs/newyear-<year>-<YYYY-MM-DD>/run.json` under `publish`. Pass `--maps-root <dir>` to write into a scratch folder and skip the atlas rebuild. With `--maps-root`, publish writes the publish record to `<dir>/publish.json` and nothing in the repository (`run.json` stays unchanged).
- **Open in QGIS:** open `maps/interactive/india-mosquito-atlas.qgz` in QGIS (4.2 or later).

## 6. Rules and decided rule (`G5`)

- **Never do this:** never pass `--force` on a frozen record (`outlook_freeze.json`, `forecast_freeze.json`, `score_2026/`), and never edit frozen records or frozen folders (`docs/planning/checks/v2-freeze-2026-11-29/selection.json`, `data/predictor/forecast_2026/forecast_freeze.json`, `data/suitability_outlook/outlook_freeze.json`, `runs/v2h-2026-11-29/`, `data/suitability_outlook/`).
- **Decided (`G5`, `docs/planning/DECISIONS.md`, 11 December 2026):** when a new year is added, `scripts/v2/outlook.py` computes the mean of **all** available V2-H years (`2022..<year>`, e.g., a 5-year mean for `2026`) and adds `<year>` as a backtest target.

## 7. How to check the results

Run each command from the repository folder with `/usr/bin/python` and compare the printed lines:

1. **Input check** (for a complete year such as `2025`; a year before mid-January exports prints `0 of 7 states complete`):
   ```bash
   /usr/bin/python -m scripts.newyear 2025 --check
   ```
   Expected line:
   ```text
   7 of 7 states complete (monthly, land, hydro ok)
   ```
2. **Full test suite:**
   ```bash
   /usr/bin/python -m unittest discover -s tests
   ```
   Expected lines:
   ```text
   Ran 287 tests in about 2 minutes (the time varies)

   OK (skipped=1)
   ```
3. **2025 equality checks (V2-H run, outlook, and `--publish`):**
   ```bash
   /usr/bin/python -m unittest tests/test_newyear.py
   ```
   Expected lines:
   ```text
   Ran 21 tests in about 10 seconds (the time varies)

   OK
   ```
4. **Frozen record check** (the `malaria_method_v2.md` line is pre-existing; no other file may differ or go missing):
   ```bash
   /usr/bin/python -m scripts.v2.verify_freeze docs/planning/checks/v2-freeze-2026-11-29/selection.json
   ```
   Expected lines:
   ```text
   180 of 180 files checked (0 not present on this machine); selected V2-H; FAIL
   hash differs: docs/methods/malaria_method_v2.md
   ```
5. **QGIS atlas check:**
   ```bash
   /usr/bin/python tests/check_qgis_atlas.py
   ```
   Expected line:
   ```text
   PASS atlas: 314 relative data paths; clean reopen; whole-India 2025 API start view; all six state models; 29 map exports; status table current
   ```
6. **Visual check in QGIS (`maps/interactive/india-mosquito-atlas.qgz`):**
   - In the V2-H group for one state, compare the new year's 1 km layer against the year before: they use the same colour scale and show a similar spatial pattern.
   - In the suitability outlook group, check that the layer title shows the new year range (`2022–<year>`).
   - Enable Map Tips (or use Identify Features) on the new year's district mean layer and hover over a district: the tip shows a numeric value.
