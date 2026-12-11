# GEE export (slice S04A)

Date: 12 November 2026. Script: `scripts/gee/export_raw_layers.js`. Comparison: `scripts/gee/compare_bihar.py`. Formulas: `scripts/gee/fuzzy.py`.

## Production exports

The project owner runs the full remaining queue directly, as approved on 21 November 2026.

1. Copy the entire [export script](../../scripts/gee/export_raw_layers.js) into the [Earth Engine Code Editor](https://code.earthengine.google.com) under your registered Cloud project. The defaults select the production jobs.
2. Click **Run** above the editor. In the **Tasks** tab, click **Run** beside each new task and submit it with the supplied settings. You can submit smaller groups from this same queue.
3. Download completed GeoTIFFs from Google Drive's `sop_gee_exports` folder. Put all files for a state in `exports/gee-exports/<State>/`. Use each task's state prefix as the folder name, including `MadhyaPradesh` and `Chhattisgarh`. Keep every tile and preserve the filenames.
4. Check each downloaded set before modelling. Verify the expected files, CRS, grid extent and alignment, tile coverage, bands, units, value ranges and missing share inside the state. The [V2 method](malaria_method_v2.md#8-checks-before-any-outcome-is-opened) lists the candidate-specific checks.

| States | Production files | Tasks |
| --- | --- | ---: |
| Odisha and Chhattisgarh | V1 raw 2022–2025, static water, elevation and population | 14 |
| Jharkhand, Maharashtra, Karnataka, Kerala, Odisha and Chhattisgarh | V2 extra and V2 monthly 2022–2025 | 30 |
| Madhya Pradesh | V2 monthly 2023–2025 | 3 |
| Odisha and Chhattisgarh | V2 land and hydro | 4 |
| **Total** | Large tasks can each produce several tiles. | **51** |

The five original states already have V1 rasters and V2 land and hydro. Madhya Pradesh also has V2 extra and monthly 2022. The script lists the completed V2 tasks in `COMPLETED_EXPORTS`. Remove an entry from that list to regenerate its files.

## What we know about the old exports

The repository had no GEE script. The method is only in three reports, and they do not agree:

| Item | Malaria_UP_Full_Guide_v2 (has code) | GEE_Methodology / Validation draft | MCE report (9 criteria) |
| --- | --- | --- | --- |
| Period | 2022–2024 together (one 3-year window) | June–September of each year | "Yearly" |
| NDVI | MODIS MOD13A2 | Sentinel-2 SR, QA60 mask, median | "Sentinel-2/Landsat" |
| NDMI | MODIS MOD09A1 | Sentinel-2 SR | "Sentinel-2/Landsat" |
| WaterDist | JRC occurrence > 50 % | Sentinel-2 MNDWI water mask | "JRC Surface Water" |
| WaterProx_JRC | — | — | "months/yr ≥ 7" (no formula) |
| SeasonalWater | — | — | "1–6 months/yr" (no formula) |
| CRS | EPSG:32644 | EPSG:4326 | — |

The stored Bihar rasters (`states/Bihar/*_final.tif`) are the real evidence:

- Seven layers: EPSG:4326, pixel 0.008983152841195° (GEE "1000 m"), 555 × 361 pixels, origin (83.30976, 27.52438). The grid is GEE's default grid (whole-pixel offsets from 0°, 0°).
- Elevation: 30 m grid (0.000269494585236°). PopDensity: 100 m grid (0.000898315284120°).
- Pixels outside Bihar are NaN. The files have no NoData tag.
- PopDensity maximum is 0.208. So the value is **persons per 100 m cell / 2000**, not persons per km² / 2000. A cell needs 2,000 persons per hectare to score 1. This explains why PopDensity is almost constant (mean 0.0056).

## Design: export raw values, apply the fuzzy formulas locally

The script exports each documented candidate in physical units (mm, °C, index, metres, persons). `compare_bihar.py` applies the old formulas (`fuzzy.py`) to each candidate and compares the result with the stored Bihar layer. The candidate with the smallest difference is the old method.

Reasons:
1. One GEE run covers all candidates. We do not need one run per guess.
2. S04B can change membership functions for the corrected method without a new GEE run.
3. Multi-band exports: 11 tasks in total (4 Bihar, 7 Jharkhand), not 40 or more.

The fuzzy formulas are the same as in the reports. Only the place of the calculation changes (Python instead of GEE). The Bihar comparison tests this.

## Assumptions (not documented in the reports)

Each one is marked `ASSUMPTION` in the script.

1. Masked JRC/MNDWI pixels are "no water" (`unmask(0)`) before the distance transform.
2. MNDWI water threshold = 0.
3. Distances are computed on the unclipped box, so water just outside the state counts. The UP guide clipped the water mask to the state first. The difference is limited to pixels within 5 km of the state border.
4. The WaterProx_JRC and SeasonalWater formulas are unknown. Candidates: distance to water (cap fitted from the stored layer) or the share of 30 m water cells in each 1 km cell.
5. MODIS fill values: no QA mask is added. Earth Engine masks the fill values of these MODIS collections, and the old guide code used no QA mask either. If a raw candidate shows impossible values (for example LST below −50 °C), report it.
6. Period candidates: calendar year, June–September, and 2022–2024 (Bihar only).

## Method changes (corrected method only, DECISIONS D6)

- **Population:** WorldPop Global2 R2025A, year-matched (`WorldPop/GP/100m/R2025A/v1/pop`, filter `country = IND`, `year = Y`). The old method keeps `WorldPop/GP/100m/pop` 2020. Both are exported.
- **Temperature candidates:** ERA5-Land 2 m air temperature (`ECMWF/ERA5_LAND/MONTHLY_AGGR`, `temperature_2m`), and MODIS night LST. The native ERA5-Land grid is about 11 km; the 1 km export does not add detail. S04B chooses.
- The exports do not change any membership function. That is S04B.

## Known source issue

Sentinel-2 QA60 composites for 2022–2023 look different from 2024–2025. Evidence from our Jharkhand exports (not in `comparison.csv`) (same QA60 mask, June–September median): mean NDVI is 0.15 (2022) and 0.18 (2023), but 0.42 (2024) and 0.47 (2025). Mean distance to MNDWI water is 795 m and 1,556 m in 2022–2023, but 13,038 m in 2024. Probable cause (inference, not tested): the QA60 mask removes few clouds in 2022–2023, so clouds stay in the median. Do not compare Sentinel-2 QA60 composites across these years. (The catalogue page was not checked. The numbers above are the evidence.)

## Round 1 results (Bihar 2023, 12 November 2026)

Files: `exports/gee-exports/Bihar-2023/` (git-ignored). Full table: `exports/gee-exports/Bihar-2023/comparison.csv`. All grids are aligned. No export pixel is NaN inside the stored mask.

| Layer | Result | Old method (found) |
| --- | --- | --- |
| LST | **exact** (MAE 0, max 0) | MODIS MOD11A2 day LST, **calendar-year** 2023 mean, trapezoid 18/22/30/35. The report says June–September. The stored file says calendar year. |
| Elevation | **exact** | SRTM, 30 m, documented formula. |
| PopDensity | **exact** | WorldPop GP 2020, persons per 100 m cell / 2000. |
| WaterProx_JRC | **same water mask**; MAE 0.0015, 0.6 % of pixels differ by more than 0.01 (max 0.81) | JRC occurrence > 50 %, distance, cap 5000 m. The recovered old water mask equals ours (1,541 pixels, precision 1.0, recall 1.0). Probable cause of the 0.6 %: water outside Bihar (assumption 3: the old script clipped first). Not checked pixel by pixel. |
| Rain | **rule found, not yet exact**: `rain_jjas_mm [rain_linear]` MAE 0.009, r 0.9995 (documented trapezoid: MAE 0.17) | Stored value is constant in each CHIRPS cell and is close to **CHIRPS June–September sum / 1500** (linear 0–1500 mm, not the documented trapezoid). Our June–September sum is 0 to 78 mm higher than stored × 1500 (median 14 mm, never lower). Formula: `fuzzy.rain_linear`. Likely cause: `filterDate('2023-06-01', '2023-09-30')`, which leaves out 30 September. Round 2 tests this. |
| NDMI | not reproduced | Best by MAE: MODIS calendar 2023, MAE 0.030, r 0.74. |
| NDVI | not reproduced | Best by MAE: Sentinel-2 June–September, MAE 0.21 (r 0.37). Highest r: MODIS calendar 2023, 0.69. |
| WaterDist (2023) | not reproduced | Best in CSV: JRC occurrence > 50 % with fitted cap 4,903 m, MAE 0.075 (77 % within 0.01). Mask check (separate, not in CSV): old water pixels (661) are a subset of our June–September MNDWI > 0 water (recall 0.998, precision 0.019). So the old mask is MNDWI with fewer water pixels: other period or other threshold. |
| SeasonalWater | not reproduced | Best in CSV: share of seasonal cells, MAE 0.27 (the distance fit gives cap 0, which is meaningless). Mask check (separate): old water pixels 8,930. None of our 1 km JRC masks matches. Best: share of seasonal 30 m cells ≥ 0.1 (recall 0.85, precision 0.44). |

Method of the mask check: the stored distance values come in steps of one pixel. GEE multiplies the pixel distance by `sqrt(pixelArea)`, which is about 945 m at Bihar latitudes (0.811 = 1 − 945/5000; 0.732 = 1 − 945·√2/5000). So the pixels with value 1 are the old water mask. The script compares these masks with each candidate.

Next: round 2 test (`scripts/gee/export_round2_bihar.js`, Bihar only, 2 tasks). It exports the end-date rain, Sentinel-2 calendar-year NDVI and NDMI (harmonized and not harmonized), raw MNDWI (harmonized; calendar year and June–September), and the 30 m JRC bands for a local mask test. After round 2, layers that still do not match are reported as "reconstruction, MAE x" in S04B. Jharkhand old-method layers that need the round 2 rules get one more Jharkhand export.

Jharkhand round 1 check: 7 files, all bands present, no NaN in the 1 km files. Two open items for S04B:
- R2025A population is NaN on about 62 % of the Jharkhand box (WorldPop 2020: 2 %). The R2025A mean on its valid cells × valid share ≈ the 2020 mean, so NaN is probably "no settlement". This is not verified. Missing is not zero: check the R2025A documentation before you fill NaN with 0.
- SRTM has a few values below 0 m (minimum −11 m). The fuzzy formula clamps them to 1.

## Re-run the historical Bihar and Jharkhand comparison

1. Open https://code.earthengine.google.com and sign in with the account you registered (Community tier).
2. Click **NEW → File**. Name it `sop_export_raw_layers`.
3. Copy all of `scripts/gee/export_raw_layers.js` into the editor. In the editor copy, set `RAW_STATES = ['Bihar', 'Jharkhand']` and `V2_STATES = []`.
4. Click **Run**. A rain layer shows on the map.
5. Open the **Tasks** tab (right panel). You see 11 tasks:
   - `Bihar_raw_2023`, `Bihar_raw_static`, `Bihar_raw_elevation`, `Bihar_raw_population`
   - `Jharkhand_raw_2022` … `Jharkhand_raw_2025`, `Jharkhand_raw_static`, `Jharkhand_raw_elevation`, `Jharkhand_raw_population`
6. Click **RUN** on each task. In the dialog, do not change the settings. Click **RUN** again.
7. Wait. Small tasks take minutes. The 30 m elevation and the Sentinel-2 tasks can take 30–90 minutes. A task with an error turns red: copy the error text and send it to me.
8. In Google Drive, open the folder `sop_gee_exports`. Download all files. Large exports can be split into several files (names end in `-0000000000-0000000000.tif`). Keep all parts.
9. Put the files in the repository (the folder is git-ignored; the files are too large for Git):
   - Bihar files → `exports/gee-exports/Bihar-2023/`
   - Jharkhand files → `exports/gee-exports/Jharkhand/`
   - If a task ran twice (one file and split tiles), keep one copy only. The comparison joins all files that start with the task name.
10. Run the comparison, or tell me "exports are in" and I run it:

    ```bash
    python -I scripts/gee/compare_bihar.py --csv exports/gee-exports/Bihar-2023/comparison.csv
    ```

Quota note: the Community tier allows 150 EECU-hours per month (from the GEE tier page in the user's screenshot, 8 November 2026). These 11 tasks should use only a small part of it. The Tasks tab shows the cost of each task after it finishes.

## Completion check (round 1 done; open until round 2)

- Bihar: each of the nine layers has one candidate with an aligned grid, matching NaN mask and small differences. Any remaining difference is explained.
- Jharkhand 2022–2025 exports are complete and saved.
- Then write the chosen candidates into this file and into S04B.

## Round 2, run 1 (12 November 2026)

- `Bihar_r2_gsw30` succeeded (6 tiles, in `exports/gee-exports/Bihar-2023/`).
- `Bihar_r2_2023` failed: `Image.select: Band pattern 'QA60' did not match any bands` (image 20230204T050009_20230204T050137_T44RQN). Some calendar-2023 Sentinel-2 images have no QA60 band. Fix: such images get QA60 = 0 (no cloud bits), the same as an empty QA60 band.
- Evidence for the old method: the documented QA60 code fails on calendar 2023. So the old Bihar NDVI/NDMI was not the documented QA60 code on a calendar-2023 window of this collection, or the code had a similar guard.

## Round 2, run 2 results (13 November 2026)

`Bihar_r2_2023.tif` (saved 12 November 21:58) and the six `Bihar_r2_gsw30` tiles are present. Command: `python -I scripts/gee/compare_bihar.py exports/gee-exports/Bihar-2023 states/Bihar` (grid aligned and 106,636 valid cells for every fuzzy layer; no NaN inside the stored mask).

| Layer | Best candidate | MAE | Share within 0.01 | Status |
| --- | --- | --- | --- | --- |
| Rain | `rain_jjas_end0930_mm` with `fuzzy.rain_linear` (linear 0–1500 mm, 1 June to 30 September inclusive) | 0.0 | 1.00 | **Reproduced exactly.** The cause of the round 1 gap was the missing 30 September. |
| LST | `lstday_cal_C` | 0.0 | 1.00 | Reproduced exactly (calendar-year daytime LST). |
| Elevation | `elevation` | 0.0 | 1.00 | Reproduced exactly. |
| PopDensity | `pop2020_gp` | 0.0 | 1.00 | Reproduced exactly (static 2020 population). |
| WaterProx_JRC | `dist_occ50_m`, cap 5000 m | 0.0015 | 0.994 | Close (Pearson r 0.994). Not exact. |
| NDMI | `ndmi_s2sr_cal` | 0.0129 | 0.483 | **Reconstruction**, not reproduced (r 0.875). |
| NDVI | `ndvi_s2_cal` | 0.044 | 0.185 | **Reconstruction**, not reproduced (r 0.931). |
| WaterDist | `dist_occ50_m`, fitted cap 4903 m | 0.075 | 0.769 | **Reconstruction**, not reproduced (r 0.569). |
| SeasonalWater | `frac_seas1to6` | 0.268 | 0.370 | **Reconstruction**, not reproduced (r 0.580). |

Reading of the result:

- 5 of 9 stored layers are reproduced exactly or nearly exactly. All of the old method's inputs for Rain, LST, Elevation and PopDensity are now known.
- NDVI, NDMI, WaterDist and SeasonalWater are not reproduced. The methods reports do not give enough detail (Sentinel-2 collection version, cloud mask, composite statistic, water mask threshold). The remaining difference is a measured error, not an explained cause. Do not present these four layers as "the old method re-run".
- WaterProx_JRC: the formula is a guess that fits the stored layer with r 0.994. Treat it as a close reconstruction.
- Consequence for S04B and JH-MODEL: the "old method" run for Jharkhand uses the documented rules. The four non-reproduced layers carry the Bihar MAE above as a stated uncertainty. S04B must say so. No more GEE rounds are needed for the demonstration.
- Not done: the WorldPop R2025A state-total check from decision D5 (needs Earth Engine).
