# MP-MODEL run notes: Madhya Pradesh malaria pilot, version 1

**Version 1 label: Jharkhand weights, not justified for Madhya Pradesh (version 1).**

Method: `docs/methods/jharkhand_malaria_method.md` (approved 14 November 2026), used without change. User decision, 15 November 2026 (`docs/planning/DECISIONS.md`).
Code: `scripts/pilot/` (settings: `scripts/pilot/madhya_pradesh.py`). Tests: `tests/test_pilot.py`.
These notes are written in time order. Each part has its UTC time. Later parts do not change earlier parts.

## Differences from the Jharkhand run

| Item | Jharkhand | Madhya Pradesh version 1 |
| --- | --- | --- |
| Method file | Written for Jharkhand | The same file. No Madhya Pradesh paper was read. No weight is justified for Madhya Pradesh. |
| Candidates | OLD, C+, C− | OLD and C+ only. C− is dropped (user decision). |
| Districts | 24 polygons, joined one to one | 50 polygons. Three polygons hold added reporting units (GEO-01 crosswalk): Agar Malwa in Shajapur and Niwari in Tikamgarh (all years), Mauganj in Rewa (2024 only). Narmadapuram is the polygon Hoshangabad. |
| Hotspot check (section 5.4, item 5) | Six Ramasamy 2025 districts | Left out. It names Jharkhand districts. The plan that the user accepted says: "Leave out the Jharkhand hotspot district check; it does not apply." |
| Export files | One file per layer | Elevation is 15 tiles and population is 2 tiles. The code joins the tiles (GDAL virtual mosaic) and stops if tiles overlap or leave a gap. |
| Imported cases | 0 printed | Madhya Pradesh prints imported cases. The outcome stays indigenous API (section 5.1). |

---

## Part 1. Before any run (written 2026-11-15T09:46Z; corrected between 09:46Z and 09:54Z after review A, before the first build started at 09:54:05Z, see 1.5)

### 1.1 What I looked at before I wrote this part

- The method file, the planning files, the Jharkhand run notes and the pilot code.
- The Madhya Pradesh input rasters: band names, grids, value ranges and NoData shares for 2022 to 2025. These are inputs only.
- The NCVBDC population sums for 2022 and 2023 (a denominator, not an outcome).
- The field names of `maps/interactive/madhya-pradesh-malaria-observations.geojson`.
- **Mistake, recorded here.** To read the field names I printed the 2025 fields of four polygons (Tikamgarh, Shajapur, Hoshangabad, Rewa): total cases, indigenous cases, API and population. 2025 is a hold-out year. These four of 50 polygons were seen before the selection. Effect on the result: none that I can find. The method, the weights, the two candidates, the years and the selection rule were all fixed by the user before this session, and I changed none of them afterwards. The choices in section 1.3 are copied from the Jharkhand run. I looked at no other 2024 or 2025 district value before the selection file was written.
- No Madhya Pradesh score existed when I wrote this part.

### 1.2 Input check (all values printed in this session, inside the 50 polygons unless stated)

| Check | Result |
| --- | --- |
| Files | 4 yearly files, 1 static file, 15 elevation tiles, 2 population tiles. None missing. |
| Grid | 989 × 658 cells of 1 km; origin on the box of `export_raw_layers.js` ([8236, 2340, 9225, 2998]). Population 9,890 × 6,580 cells (10 × 10 inside each 1 km cell). Elevation 32,967 × 21,933 cells (33.33 per 1 km cell, same offset pattern as Jharkhand). |
| Bands | Yearly 15, static 5, population 5, elevation 1. Names equal the Jharkhand files. |
| State | 50 polygons; 337,839 cells of 1 km inside; the state does not touch the box edge. Smallest polygon Datia (2,799 cells); largest Chhindwara (12,795 cells). |
| NaN, 1 km layers | 0.00% in every band that the method uses. (`ndvi_s2_jjas` and `ndmi_s2_jjas` have 0.03% in 2024 and 0.01% in 2025; they are not used.) |
| Units | Temperatures in °C (day LST 23.4 to 39.7; air 23.7 to 30.6; no value near 273). Rain in mm (June–September 536 to 3,427). Distances in metres. Elevation 92 to 1,192 m (1 km means). |
| Population | `pop2020_gp` sums to 73,827,866 persons. WorldPop R2025A sums to 75,828,407 (2022) and 78,358,330 (2025). The NCVBDC population is 88,884,000 (2022, 52 reporting units without the state total row) and 90,363,000 (2023). So WorldPop is about 15% below NCVBDC. A per-km² layer would sum to about 100 times more, so the unit is persons per 100 m cell. No denominator is changed. |

Same pattern as Jharkhand, not used by this method: `ndvi_s2_jjas` and `dist_mndwi_jjas_m` jump between 2023 and 2024 (box median of `ndvi_s2_jjas` 0.12 in 2023, 0.29 in 2024). This is the known Sentinel-2 cloud problem of 2022–2023 (`docs/methods/gee_export.md`).

### 1.3 Critical read: what is wrong, unclear or risky for Madhya Pradesh

No item needs a stop. The user approved the method as it is for version 1. Each item is a stated limit.

| # | Item | Evidence (inputs only) | What I do |
| --- | --- | --- | --- |
| M1 | **Risk, largest.** The elevation rule (1 at 100 m or below, 0 at 800 m or above, weight 0.151) was written for a state with lowland. Madhya Pradesh is a plateau. | Elevation inside the state (1 km block means): lowest 92 m, median 422 m, highest 1,192 m; 0.00% of the 1 km cells at or below 100 m (score 1); 1.79% at or above 800 m (score 0). Almost every cell is on the falling part of the function, so a higher cell gets a lower score. If malaria in Madhya Pradesh is highest in the forested hill districts, this layer works against the score. | Fixed rule. Run as written. First candidate for change in version 2. |
| M2 | **Risk.** WorldPop R2025A has no value on most cells, more than in Jharkhand. | 71% of the 100 m cells are NaN (Jharkhand 63%). 22.75% of the 1 km cells have no valid 100 m cell in 2022 (22.61% in 2025). With the strict rule, C+ has no score in about 23% of the cells. `pop2020_gp`: 0.31% of the 1 km cells. | NaN stays NaN (section 5.1; Jharkhand rule P2). Coverage is reported for each district. Zero-fill runs as a labelled sensitivity. |
| M3 | **Risk.** The population layer is almost constant. | Highest 1 km mean: 255 persons per 100 m cell (2020 layer), score 0.128; R2025A 152 to 157, score 0.076 to 0.078. Weight 0.049. | Fixed. C− is not run. Version 1 does not test the population direction. |
| M4 | **Risk.** The old temperature layer (day LST, trapezoid 18/22/30/35 °C) is almost "hotter is worse", and its level changes with the year. | Cells above 30 °C: 95.1% (2022), 91.6% (2023), 85.5% (2024), 29.7% (2025). Cells above 35 °C (score 0): 13.4%, 7.6%, 1.8%, 0.0%. The 2025 calendar-year LST is about 3 °C lower than 2022 (Jharkhand shows the same drop). | Fixed. Each year is tested on its own, so a level shift between years does not enter a correlation. Scores of different years are not comparable. |
| M5 | **Limit.** The corrected temperature layer adds little spread. | June–September air temperature 23.7 to 30.6 °C. At or below 28 °C: 77.4%, 71.1%, 70.2%, 88.7% of cells (2022 to 2025). These cells score 1, or just under 1 for the few cells below 24 °C (lowest value 23.7 °C, score 0.95). ERA5-Land has an 11 km native grid. | Fixed. |
| M6 | **Limit.** Rain saturates in a wet year. | June–September rain at or above 1,500 mm (score 1): 28.7% of cells in 2022, 1.0% in 2023, 7.3% in 2024, 4.5% in 2025. | Fixed. |
| M7 | **Limit.** WaterDist and WaterProx_JRC use one input band and are 0 in most cells. | `dist_occ50_m`: mean 7,143 m; 59.4% of cells at 5,000 m or more. Together the two layers hold a weight of 0.173. `frac_seas1to6` is 0 in 75.8% of cells (mean 0.0094). | Fixed. |
| M8 | **Unclear rule, solved.** Section 5.3 names three candidates. Version 1 has two. | — | The same rule with two candidates: highest mean of the two correlations; if OLD and C+ are within 0.05, OLD (it changes least). The "selected corrected candidate" is C+, the only corrected candidate. |
| M9 | **Join.** Three polygons hold more than one reporting unit. | Crosswalk rows: Agar Malwa → Shajapur, Niwari → Tikamgarh (all years), Mauganj → Rewa (2024 only). Population printed for Rewa, in thousands: 2,882 (2022), 2,929 (2023), 2,165 + Mauganj 764 = 2,929 (2024), 2,882 (2025). So the 2025 Rewa row has the population of the whole polygon again, and no Mauganj row exists in 2025. Rewa 2025 is used as printed. | Cases, tests and population of the units are added, then the rates are calculated. The loader checks the added indigenous cases, the added source population and the total-case API against the MAL-MAP layer and stops on a difference. The layer has no test count, so the added tests are not checked against it. A reporting unit with two rows in one year stops the run. The score of the polygon is the mean of all its cells. The observation tables, the crosswalk and the layer are not edited. |
| M10 | **Limit.** NDVI and NDMI ranges are narrow against their functions. | NDVI below 0.1: 0.44% of cells; above 0.7: 0.08% (2022). NDMI −0.18 to 0.30 against a function range of −1 to 1, so the NDMI score lies between about 0.41 and 0.65. NDMI has the largest weight (0.162) and little spread. | Fixed. |
| M11 | **Check, passed.** AHP matrix and weights. | The code stops if the weights differ from section 4. The Jharkhand rebuild with the changed code (built again at 09:53:14Z after the review A fixes, before any Madhya Pradesh score) gives the same SHA-256 for the 16 output files: 12 score rasters, `district_scores.csv`, `per_layer_district_means.csv` and the two sensitivity tables. `manifest.json` is not one of them (it holds the build time and the code hashes). The selection and hold-out records are equal except for the times and the code hashes. | Used as printed. |

### 1.4 My choices, fixed before any score is compared with any case value

They equal the Jharkhand choices P1 to P7, with the changes named here.

**P1. Grid.** The 1 km export grid (989 × 658 cells, EPSG:4326). Yearly and static layers are not resampled. Elevation (30 m) and population (100 m): membership function on each fine cell first, then the mean of the fine-cell scores whose centre lies in the 1 km cell ("block mean").

**P2. NoData.** A cell score needs a valid value in all nine criteria. NaN stays NaN. Nothing is filled. Cells outside the 50 polygons (cell-centre rule) get no score.

**P3. District statistics.** District = polygon of `data/boundaries/india-districts/output.shp` with `statename = 'Madhya Pradesh'`. District score = mean of its valid cell scores. Coverage = valid cells / cells inside. A district under 90% coverage is flagged and stays in the tests. A district with no valid cell for a candidate and year stops the build; it is not dropped. Limit: OLD and C+ are means over different cell sets (C+ has no score where R2025A has no value), so a difference between them can come from the cells and not only from the two changed layers.

**P4. Outcome.** Primary: indigenous API = indigenous cases / population (thousands, as used by the MAL-MAP layer after the D5 rules), from `maps/interactive/madhya-pradesh-malaria-observations.geojson`, joined by `boundary_objectid`. Secondary: indigenous cases per 1,000 tests examined, from the observation tables through the crosswalk, added per polygon (M9). A null value is left out of that test and named.

**P5. Selection rule.** For OLD and C+: rho(score 2022, API 2022) and rho(score 2023, API 2023), Spearman. Take the mean of the two. If the means differ by 0.05 or less, select OLD. Otherwise select the higher. The selected corrected candidate is C+.

**P6. Statistics.** Spearman = Pearson correlation of average ranks. 95% interval: percentile bootstrap, 2,000 resamples of the 50 districts, seed 20261114, the same resamples for every statistic of a year. Partial rank correlation: first-order formula with last year's API. Quarter: 50 // 4 = 12 districts; top = the 12 highest scores, bottom = the 12 lowest; value = unweighted mean API. Baseline: last year's API. Extra: interval of (rho of score − rho of baseline), and the 2022 API against the 2023 API as context for the selection years.

**P7. Sensitivity runs (information only).** (a) "nearest" grid rule. (b) R2025A NaN set to 0 persons where the 2020 layer has a value. They take no part in the selection.

**P8. Leakage guard (as in Jharkhand).** The outcome loader refuses 2024 and 2025 until `selection.json` exists in the run folder. `selection.json` stores the SHA-256 of the district scores; the hold-out stage stops if the scores changed. One selection per run.

**P9. Map extent.** Score rasters have values only inside the 50 polygons.

**P10. Checks of section 5.5.** `qa.py`: 25 cells per raster against an independent calculation; NoData mask against the input masks; coverage per district; the tile join against the 1 km grid (100 population cells and 1,089 to 1,156 elevation cells in every 1 km cell). `bihar_check.py`: the Bihar 2023 regression, as in Jharkhand.

**P11. Extra report line, fixed now because of the mistake in 1.1.** The hold-out correlations are also reported without the four polygons whose 2025 values I saw (Tikamgarh, Shajapur, Hoshangabad, Rewa), n = 46. Information only.

**P12. Not done in version 1.** The hotspot rank description (it names Jharkhand districts). No weight, function, candidate, year or rule is changed for Madhya Pradesh.

### 1.5 Review A (second reviewer, between 09:46Z and 09:53Z): Part 1 and the code change, before any score

The reviewer did not open a 2024 or 2025 case value. It found no change to a weight, function, candidate, year or rule, and no weaker hold-out guard. Findings and what I did:

| # | Finding | Action |
| --- | --- | --- |
| 1 | I wrote "Mauganj from 2024". The crosswalk has Mauganj for 2024 only. | Corrected in the header, M9 and `madhya_pradesh.py`. Printed the Rewa population of each year (M9): the 2025 row covers the whole polygon. No rule change. |
| 2 | The leakage guard and the map extent were not stated. | Added P8 and P9. |
| 3 | No rule for a district with no valid cell; OLD and C+ use different cell sets. | P3 now states both. The build already stops on a district without a valid cell. |
| 4 | The four 2025 polygons that I saw are the join-sensitive ones. | Added P11 (results without them, information only). |
| 5 | With added units, a repeated source row would be added twice. | `evaluate.py` now stops on a reporting unit with two rows in a year. |
| 6 | The API check against the layer was skipped where imported cases exist; tests are not checked against the layer. | The loader now checks total cases / population against the layer API for every district. M9 wording corrected. |
| 7 | The tile join did not compare the tiles. | `core.open_raster` now stops if tiles differ in bands, data type, NoData tag, cell size or CRS, and `source()` stops if a single file and tiles both exist. A missing edge tile is caught by `qa.py` (P10) before any evaluation. |
| 8 | The hotspot omission and the section 5.5 checks were not stated. | Header row and P10. |
| 11 | Wording of M1, M5, M11 and "52 reporting units". | Corrected. |

Not done: OLD on the C+ cell mask as an extra table (the reviewer marked it optional). After these changes the 35 pilot tests pass and the Jharkhand regression is identical (M11).

---

## Part 2. Build and calculation checks (written 2026-11-15T10:00Z; no case data read)

Run: `runs/MadhyaPradesh-malaria-pilot-20261115T095405089855Z/` (built 09:55:36Z). 8 score rasters (OLD and C+ × 2022 to 2025), district tables, two sensitivity tables, manifest.

| Check | Result |
| --- | --- |
| Weights | Rain 0.1032, WaterDist 0.0865, Temperature 0.1509, NDVI 0.162, NDMI 0.162, PopDensity 0.049, WaterProx_JRC 0.0865, Elevation 0.1509, SeasonalWater 0.049. Consistency ratio 0.00664. Equal to the method file. |
| District join | 50 districts; 337,839 cells; 0 cells in two districts; area 308,959.4 km² (official 308,252). |
| Coverage, OLD | 336,794 of 337,839 cells have a score (99.69%). No district under 90%. Lowest: Khandwa (East Nimar) 96.0%. The 1,045 cells without a score have no `pop2020_gp` value. |
| Coverage, C+ | 260,971 of 337,839 cells in 2022 (77.25%); 77.29%, 77.33%, 77.39% in 2023 to 2025. **42 of 50 districts are under 90%** and are flagged. Lowest: Sheopur 40.2%, Damoh 59.9%, Panna 60.3%. Only Alirajpur, Barwani, Bhind, Dhar, Jhabua, Ratlam, Tikamgarh and Ujjain are at 90% or more. Cause: WorldPop R2025A has no value where it maps no settlement. |
| District mean scores | OLD: 0.3615 to 0.5462 (2022), 0.3456 to 0.5493 (2023), 0.3723 to 0.5648 (2024), 0.4464 to 0.5753 (2025). C+: 0.4432 to 0.5804, 0.4627 to 0.5706, 0.4720 to 0.5777, 0.4842 to 0.5773. |
| NoData mask | For each of the 8 rasters, the NoData cells inside the state equal the cells with a missing population input. No score is 0. |
| Spot check | 8 rasters × 25 cells against an independent calculation: largest difference 2.91e-08. |
| Tile join | Population: the sum of the 100 m cells is kept by the block mean for all 5 bands; every 1 km cell has 100 cells. Elevation: 1,089, 1,122 or 1,156 cells in every 1 km cell; no shift (highest correlation at dx=0, dy=0: 0.9986; best shifted 0.9921). |
| Bihar 2023 regression | Through the pilot code: 98,649 valid cells, largest cell difference 2.98e-08; 38 district means, largest difference 4.90e-07. Layer errors as in the Jharkhand run (NDVI MAE 0.2472, SeasonalWater 0.2680, WaterDist 0.0751). |
| Second build | A second build gives the same SHA-256 for all 12 output files. |
| Sensitivity, nearest rule | District scores almost equal to the primary rule (Spearman 0.989 to 0.999). For C+ the nearest rule leaves all 50 districts under 90% coverage (lowest 10.5%), because one 100 m population cell stands for the 1 km cell. |
| Sensitivity, zero fill | C+ with R2025A NaN set to 0 persons: lowest coverage 96.0%; district scores differ from the primary by at most 0.0132; Spearman 0.985 to 0.991. |

Reading: the calculation is correct. The corrected candidate has a score in 77% of the cells only, and less than half of Sheopur. This is the Jharkhand problem, larger.

---

## Part 3. Selection on 2022 and 2023 (written 2026-11-15T10:00:15Z, before the hold-out stage was run)

`selection.json` was written at 2026-11-15T10:00:03Z. The loader refused 2024 and 2025 until then. The only 2024 or 2025 values seen before this time are the four 2025 polygons named in section 1.1.

Spearman rho of the district score with the indigenous API, 95% interval, n = 50, no district left out:

| Candidate | 2022 | 2023 | Mean |
| --- | --- | --- | --- |
| OLD | +0.3292 (+0.06 to +0.57) | +0.2917 (+0.02 to +0.54) | **+0.3104** |
| C+ | −0.0295 (−0.32 to +0.25) | +0.0005 (−0.29 to +0.28) | −0.0145 |

- **Rule result: OLD.** OLD has the highest mean; C+ is more than 0.05 lower (difference 0.325). The selected corrected candidate is C+ (the only one).
- Context: the 2022 API against the 2023 API has rho +0.7723 (+0.56 to +0.91). This is the level that last year's API reaches.
- Sensitivity (information only): nearest rule OLD +0.3135, C+ −0.0062; zero fill OLD +0.3104, C+ −0.0423. The rule selects OLD in both.

Plain words (the second bullet is superseded by 3.1, item 3: the cause of the lost link is open):
- The old method has a weak positive link with reported malaria in both selection years. Both intervals lie just above zero. In Jharkhand the same method had no link (+0.07).
- The corrected method has no link at all. The two changes (air temperature in place of day LST, R2025A population in place of the 2020 layer) removed the link that the old method had. I do not know yet which of the two changes does it, or whether the lost cells do it (C+ has no score in 23% of the cells). That is a question for after the hold-out, with the per-layer table. It is not a reason to change anything now.
- Both hold-out years are reported for both candidates, whatever they show.

### 3.1 Review B (second reviewer) and corrections, written 2026-11-15T10:04:49Z, before the hold-out stage was run

The reviewer looked for leakage and rule changes. It opened no 2024 or 2025 case value. Result: no leakage path; the rule was applied as written (it recalculated the means and the decision from `selection.json`); no weight, function, candidate, year or rule changed between Part 1 and Part 3; no hold-out file exists in the run folder. Findings and what I did:

| # | Finding | Action |
| --- | --- | --- |
| 1 | P11 (results without the four polygons) had no code. | The script `second_route_check.py` (beside these notes) calculates it. I wrote it before the hold-out; its SHA-256 is in the freeze record below. It also recalculates every hold-out number by a second route. |
| 2 | Section 1.1 does not list every 2024 or 2025 field that I printed. | Full list, now: (a) the 2025 fields of Tikamgarh, Shajapur, Hoshangabad and Rewa: source units, total cases, indigenous cases, API, population (section 1.1); (b) for review A, the **population** and the source-unit names of Tikamgarh, Shajapur and Rewa for 2022 to 2025, and the population of the table rows Rewa (2022 to 2025) and Mauganj (2024). No other 2024 or 2025 value. "Rewa 2025 is used as printed" was written after I saw that row; it is the default treatment. |
| 3 | The plain words of Part 3 are stronger than the numbers. | Corrected reading, which replaces the three bullets: **(i)** OLD has a weak positive rank correlation in 2022 and in 2023. The two years are not independent tests (the 2022 and 2023 APIs correlate at +0.77), and both lower limits are near zero (+0.06, +0.02). **(ii)** C+ shows no detectable link (intervals about ±0.3 around zero). OLD shows a weak one where C+ shows none. The cause is open: the two changed layers, or the 23% of cells that C+ does not score. No interval was calculated for the difference. **(iii)** The 2022-to-2023 correlation (+0.77) is only a guide to the baseline of the hold-out years. |
| 4 | The records are not frozen (nothing is committed). | Freeze record written before the hold-out: `prehold_freeze.sha256` in the run folder (hashes of these notes, `madhya_pradesh.py`, `evaluate.py`, `stats.py`, `selection.json`, `manifest.json`, `district_scores.csv`, `second_route_check.py`). A commit needs the user. |
| 5 | The first hold-out load runs the Mauganj sum and the 2024 and 2025 checks for the first time; no synthetic test with 50 districts and two candidates. | Not changed. The second route recalculates every hold-out number from the tables without the pilot code, on the real data. If a loader check fails, the run stops and I report it. |
| 6 | P6 says "the same resamples for every statistic of a year". That holds only when no district is left out of a statistic. | Noted. In the selection years no district was left out. |

---

## Part 4. Hold-out, 2024 and 2025 (written 2026-11-15T10:06Z)

`holdout.json` was written at 2026-11-15T10:04:50Z, after the freeze record (10:04:49Z) and the selection (10:00:03Z). It selects nothing. n = 50 districts in every test; no district is left out.

Spearman rho with the indigenous API (95% interval):

| Year | Score | rho with API | rho with slide rate | Partial after last year's API | Top / bottom quarter mean API (12 districts each) | rho − baseline |
| --- | --- | --- | --- | --- | --- | --- |
| 2024 | Baseline: 2023 API | +0.824 (+0.67 to +0.92) | +0.830 (+0.67 to +0.92) | | 0.112 / 0.004 | |
| 2024 | OLD (selected) | **+0.306 (+0.03 to +0.54)** | +0.314 (+0.04 to +0.55) | +0.094 (−0.27 to +0.40) | 0.084 / 0.019 | −0.518 (−0.80 to −0.22) |
| 2024 | C+ | +0.105 (−0.20 to +0.39) | +0.084 (−0.21 to +0.37) | +0.042 (−0.25 to +0.30) | 0.082 / 0.033 | −0.719 (−1.05 to −0.40) |
| 2025 | Baseline: 2024 API | +0.702 (+0.52 to +0.83) | +0.708 (+0.52 to +0.84) | | 0.071 / 0.004 | |
| 2025 | OLD (selected) | **+0.031 (−0.27 to +0.31)** | +0.100 (−0.19 to +0.37) | −0.182 (−0.41 to +0.08) | 0.045 / 0.024 | −0.671 (−0.95 to −0.39) |
| 2025 | C+ | +0.095 (−0.22 to +0.38) | +0.093 (−0.23 to +0.38) | −0.072 (−0.34 to +0.21) | 0.052 / 0.017 | −0.606 (−0.91 to −0.30) |

### 4.1 Plain words

- **2024:** the old method keeps the weak positive link of the selection years (+0.31; the interval is just above zero). After last year's API is removed, nothing is left (+0.09, interval across zero). The corrected method shows no detectable link.
- **2025:** neither method shows a link (+0.03 and +0.10; both intervals across zero).
- **Baseline:** last year's API is far better in both years (+0.82 and +0.70). Every interval of "score minus baseline" is below zero.
- **Old against corrected:** the selection preferred OLD by 0.32 (mean rho, section 3). The hold-out does not confirm a difference: OLD is ahead in 2024 (+0.31 against +0.11) and behind in 2025 (+0.03 against +0.10).
- **Conclusion for version 1:** the Jharkhand method is not a tested guide to district malaria in Madhya Pradesh. One of the two hold-out years (2024) shows a weak link for the old method. That link is not detectable after last year's API is removed (+0.09, −0.27 to +0.40).

Context (second route): indigenous cases 2,900 in 2024 and 2,197 in 2025. The API is very low and skewed: median 0.0075 per 1,000 in 2024 and 0.0104 in 2025; the highest is Balaghat (0.660 in 2024, 0.351 in 2025). The five districts with most cases hold 67.1% of the 2024 cases and 53.3% of the 2025 cases. (Corrected after review C: the first text gave 48.8% for 2025; that is the share of the five districts with the highest API. In 2024 the two sets are the same.) Four districts have API 0 in 2024, none in 2025. Quarter means move with one or two districts.

### 4.2 Second route and P11

`second_route_check.py` (pandas and SciPy from the two observation tables and the crosswalk; it does not import the pilot code) gives every number of the table above. Largest difference from `holdout.json`: 1.11e-16. It finds 52, 52, 53 and 52 reporting units for 2022 to 2025 and 50 polygons in each year; two units in Tikamgarh and Shajapur in every year and in Rewa in 2024 only.

Disclosure: the frozen script stopped at its own check, after it had printed the baseline line, because the crosswalk stores `boundary_objectid` as text. I added one line that converts the column to a number. SHA-256 before `cebbb977…30c9` (freeze record), after `5287c78f…6e85`. No statistic changed.

P11, without the four polygons whose 2025 values I saw early (n = 46, information only):

| Year | Score | rho with API, n = 50 | n = 46 | Partial, n = 50 | n = 46 |
| --- | --- | --- | --- | --- | --- |
| 2024 | Baseline | +0.8239 | +0.8189 | | |
| 2024 | OLD | +0.3062 | +0.3461 | +0.0945 | +0.0895 |
| 2024 | C+ | +0.1053 | +0.1292 | +0.0419 | +0.0189 |
| 2025 | Baseline | +0.7018 | +0.6857 | | |
| 2025 | OLD | +0.0313 | +0.0535 | −0.1821 | −0.1858 |
| 2025 | C+ | +0.0954 | +0.1113 | −0.0722 | −0.0678 |

The reading does not change without the four polygons.

Not done: a comparison of my API with the printed A.P.I. column of the PDF lines (done for Jharkhand). The loader instead checks the added cases, the source population and the total-case API of every polygon and year against the checked MAL-MAP layer; all 200 polygon-years passed.

### 4.3 Exploratory: which layer carries the link (after the hold-out; information for version 2; not a test)

Spearman rho of each criterion's district mean (on the scored cells) with the indigenous API:

| Criterion (weight) | OLD 2022 | 2023 | 2024 | 2025 | C+ 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Temperature (0.151) | +0.437 | +0.347 | +0.384 | +0.068 | −0.047 | −0.043 | +0.011 | −0.090 |
| NDVI (0.162) | +0.330 | +0.187 | +0.296 | +0.217 | +0.279 | +0.145 | +0.199 | +0.074 |
| NDMI (0.162) | −0.335 | −0.211 | −0.199 | −0.140 | −0.388 | −0.214 | −0.256 | −0.140 |
| Elevation (0.151) | −0.055 | −0.072 | −0.121 | −0.163 | −0.007 | −0.029 | −0.078 | −0.125 |
| Rain (0.103) | −0.240 | −0.016 | +0.163 | +0.205 | −0.244 | −0.020 | +0.155 | +0.207 |
| WaterDist (0.087) | +0.285 | +0.249 | +0.263 | +0.160 | +0.348 | +0.278 | +0.296 | +0.211 |
| WaterProx_JRC (0.087) | +0.287 | +0.249 | +0.265 | +0.162 | +0.346 | +0.270 | +0.292 | +0.200 |
| PopDensity (0.049) | −0.210 | −0.182 | −0.332 | −0.161 | −0.190 | −0.053 | −0.237 | −0.111 |
| SeasonalWater (0.049) | −0.230 | −0.111 | −0.086 | −0.087 | −0.136 | −0.033 | −0.009 | −0.030 |

What this suggests (hypotheses only; 50 districts; many comparisons; no interval was calculated; with n = 50 a rho between about −0.28 and +0.28 cannot be told from zero). These hypotheses were formed after the hold-out was seen. A version 2 built on them must carry the label "weights chosen after the version 1 hold-out result was seen" (`DECISIONS.md`, 15 November 2026). Items 1 to 4 were reworded after review C (Part 5).
1. **One possible source of the old method's link is its temperature layer** (day land-surface temperature, trapezoid 18/22/30/35 °C): it is the only layer that differs between OLD and C+ and has a clear positive rho in 2022 to 2024. Districts with a cooler land surface score higher and report more malaria. In 2025 the day LST is lower everywhere (only 29.7% of cells above 30 °C, section 1.3 M4), the layer loses its spread and its link (+0.07), and the old score falls to +0.03. A cool land surface in central India usually means forest cover, so this layer may act as a forest layer and not as a temperature layer. This needs a forest layer to test.
2. The corrected air-temperature layer has no link in any year. This is one possible reason why C+ shows no link. The cell mask also differs (C+ scores 77% of the cells, and the other layers change with it: NDVI 2022 is +0.330 in OLD and +0.279 in C+). This table cannot separate the two. In 2025 C+ (+0.10) is not below OLD (+0.03), so the temperature layer is not the whole story.
3. **NDMI is negative in all four years** (−0.14 to −0.39), the opposite of the direction of its function, with the largest weight (0.162). The 2023 to 2025 values lie within noise.
4. **Elevation shows no detectable link** (−0.01 to −0.16, all within noise), as feared in M1, with a weight of 0.151.
5. Closeness to permanent water has a small positive sign in all years (+0.16 to +0.35). NDVI is positive in all years.
6. The population layer has a negative sign in all years (−0.05 to −0.33; most values within noise), but its district means differ by 0.004 only.

## Part 5. Review C and corrections (written 2026-11-15T10:28Z, after the hold-out)

Review C (second reviewer, read only, finished about 10:13Z) read the whole change and recalculated the tables. It recalculated every number of Parts 3 and 4, the P11 table, the 72 values of 4.3 and the layer notes from the files. All matched except findings 1 to 3.

| # | Finding | Action |
| --- | --- | --- |
| 1 | 4.1 said the five districts with most cases hold 48.8% of the 2025 cases. The script sorted by API, not by cases. | Corrected: 53.3% (printed by the corrected script). The script now prints both shares. Its SHA-256 changed from `5287c78f…6e85` to `3419e494…7e9b`. No statistic changed; largest difference from `holdout.json` is still 1.11e-16. |
| 2 | 4.1 said "one year of three" and "adds nothing". There are two hold-out years; "not detectable" is the correct strength. | Reworded in 4.1. |
| 3 | 4.1 said OLD was preferred "by 0.33". The value is 0.325. | Corrected to 0.32. |
| 4 | 4.3 stated causes as facts (items 1 and 2) and signs as findings (items 3, 4, 6). The table cannot separate the changed layers from the changed cell mask. | Items 1 to 4 and 6 reworded; noise limit and the version 2 label rule added to the 4.3 lead sentence. |
| 5 | The "Reading:" sentence in the layer notes said "the interval is above zero" for OLD 2024 with no size and no partial result. | `publish.reading()` now writes "above zero, but the link is weak (+0.31)", the sentence about the partial result, and the label. The run was published again at 10:15:36Z; the atlas and the demonstration were rebuilt. The rasters and tables are the same files. |
| 6 | Files made or changed around the hold-out were not disclosed. | See "Disclosures" below. |
| 7 | The freeze record was only in `runs/` (not in Git). | Copied to `prehold_freeze.sha256` in this folder. The frozen copy of this notes file (hash `6a53c292…`) is **not preserved**: the file was edited afterwards (3.1 is the last text written before the hold-out). The other frozen hashes (`evaluate.py`, `stats.py`, `madhya_pradesh.py`, `selection.json`) still match the files. |
| 8 | The skill file is outside the goal; its Jharkhand date reads 15 November. | Not changed. The skill existed before this run; the date is the local date of the Jharkhand run. I added one section ("For a new state: what to add"). |
| 9 | `use()` copies the settings before it checks the state; the tile check compares cell counts only. | Not changed: the process stops on the error, and `qa.py` checks the joined layer. Listed as open. |
| 10 | No unit test for `add()` with a missing part, the two-row guard, `reading()` and the outline branch. | Not added (the second route checks the real data; the atlas check covers the outline). Listed as open. |
| 11 | Upper-case local name in `publish()`; old docstring in `qa.py`. | Fixed. Neither file is in the manifest's code hashes. |
| 12 | `RUNNING.md` had no paragraph for the Madhya Pradesh group. The 15 demonstration PNGs changed in metadata only (pixels equal). | Paragraph added. |
| 13 | The first "Plain words" bullets of Part 3 still read as current. | Marked as superseded by 3.1, item 3. |

After the corrections: `tests/check_qgis_atlas.py` PASS (119 layers), `tests/check_demo_project.py` PASS (112 layers), 98 unit tests OK, `tests/check_project_paths.py` OK. The Jharkhand notes file was not published again and is unchanged.

Disclosures:
- `docs/research/malaria-v2-2026-11-15/` (three files) appeared between 09:57Z and 10:06Z. This run did not make it (a separate research task of the user made it). This run opened it first at 10:09:16Z, after `holdout.json` (10:04:50Z) and after Part 4 was written. It had no part in Parts 1 to 4.
- After the hold-out this run edited `docs/planning/SLICES.csv` (the MP-MODEL row), `docs/planning/STATE_COVERAGE.csv` (one new model row), `docs/planning/HANDOFF.md`, `RUNNING.md`, `maps/interactive/README.md`, `.gitignore` and the skill file.
- Map check: four Madhya Pradesh layers were rendered and looked at after the atlas build (old and corrected, 1 km and district mean, 2024). The outline is on top; the corrected layer shows its NoData holes; the district classes have distinct colours. The images were kept in a temporary folder only; there is no Madhya Pradesh PNG in `maps/demonstration/`.

## Part 6. Check of the research review against this run (written 2026-11-15T10:28Z; information for version 2)

The review `docs/research/malaria-v2-2026-11-15/REVIEW.md` did not read the code or the data. I compared its main points with the method and the inputs. Inputs only; all values printed in this session.

| Review point | What the inputs and this run show |
| --- | --- |
| The 800 m zero is not supported (Chand 2015: transmission at about 980 m in Baiga Chak, Dindori). | Confirmed in the paper record (web check). In Madhya Pradesh only 1.79% of the cells are at 800 m or above, but 33.7% of Dindori and 26.4% of Anuppur. The larger effect is the slope: the function falls from 1 at 100 m to 0 at 800 m, the median cell is at 422 m (function 0.54), and no cell is at or below 100 m. At its mean elevation Dindori (763 m) gets about 0.05 and Bhind (152 m) about 0.93. The layer ranks the forest plateau lowest. |
| No basis for a rainfall response that rises to 1500 mm. | In Madhya Pradesh 28.7% of the cells were at or above 1500 mm in 2022, 1.0% in 2023, 7.3% in 2024 and 4.5% in 2025. The layer is not saturated here. In Kerala the median June–September rain was 2251, 1488, 1887 and 1350 mm (input check): there the layer is at its maximum in most cells. |
| Forest and forest-edge habitat matters for Madhya Pradesh. | Agrees in direction with 4.3 (NDVI positive; day LST positive, possibly as a forest proxy). The model has no forest layer. |
| Reported malaria also depends on control and testing (Mandla programme). | Agrees with the hold-out: last year's API is far ahead of any score. |
| Temperature 18/24/28/32 °C has published precedent (its "Sarkar 2019"). | The review cites Sarkar 2019 in *Geospatial Health* (an AHP and fuzzy risk map for India with a printed weight table). The method file cites a different Sarkar 2019 paper (IJERPH, `papers/recent/sarkar2019.md`). The *Geospatial Health* paper is not in `papers/` and its weight table is not verified here. |
| Citation C4b (Rao 2026, *Parasites & Vectors*). | A web check found the preprint only; the journal record is not confirmed. It does not affect a model decision. |

Web check (titles only, three papers): Chand 2015 (980 m in the paper record), Thomas 2016 (Chennai overhead tanks) and Sarkar 2019 (*Geospatial Health*) exist as cited. I did not read the full texts; quote the exact lines before any of them enters a method file.
