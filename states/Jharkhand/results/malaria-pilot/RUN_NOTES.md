# JH-MODEL run notes: Jharkhand malaria pilot

Method: `docs/methods/jharkhand_malaria_method.md` (approved 14 November 2026, all eight items, no changes).
Code: `scripts/pilot/`. Tests: `tests/test_pilot.py`.
These notes are written in time order. Each part has its UTC time. Later parts do not change earlier parts.

---

## Part 1. Before any run (written 2026-11-14T18:50Z to 19:10Z; 15 November, 00:20 IST)

### 1.1 What I looked at before I wrote this part

- The approved method file, the planning files and the existing code.
- The Jharkhand input rasters: band names, grids, value ranges and NoData shares for 2022 to 2025. These are inputs only.
- The layout of the observation table and of `maps/interactive/jharkhand-malaria-observations.geojson`. I printed four 2022 rows of the table and the 2022 fields of one district (Jamtara) to read the column names. I saw the state case totals in `STATE_COVERAGE.csv`.
- I did not look at any 2024 or 2025 district value. No score existed when I wrote this part.

### 1.2 Critical read of the method file: what is wrong, unclear or risky

No item needs a stop. Each item is solved inside the approved rules, or it is carried as a stated limit.

| # | Item | Evidence (inputs only) | What I do |
| --- | --- | --- | --- |
| R1 | **Risk, largest.** The year-matched population layer (WorldPop R2025A) has no value on most cells. The method file does not say what to do. | Inside Jharkhand, 63.5% of the 100 m cells are NaN in `pop_r2025a_2022` (63.3%, 63.0%, 62.8% in 2023 to 2025). `pop2020_gp` has 1.3% NaN. The R2025A sum on its valid cells is 34.56 million persons (2022), close to the 2020 layer (34.40 million). The Earth Engine catalogue says the product is "constrained to settlement areas". So NaN means "no settlement mapped, no population allocated". The release statement names NoData only for water. It does not say that unsettled land is zero. | Rule 5.1 and 5.5 apply as written: **NaN stays NaN.** A 1 km cell with no valid 100 m population cell gets no score for C+ and C−. That is 12.9% of the Jharkhand cells (0.13% for OLD). I report the coverage per district and flag each district under 90%. A zero-fill version is run as a labelled sensitivity only (section 1.3, P7). |
| R2 | **Risk.** The population layer is almost constant, so the test of population direction (C+ against C−) has little power. | Function: persons per 100 m cell / 2000. Maximum in Jharkhand: 282 persons (2020 layer), so the highest score is 0.14. Mean: 3.98 persons per cell (score 0.002); on R2025A settled cells 10.8 persons (score 0.005). Weight 0.049. The layer moves a cell score by about 0.0001 to 0.0003, and at most 0.007. | The function and the candidates are fixed. I run them as written and report that C+ and C− are expected to be almost equal. |
| R3 | **Risk.** WaterDist and WaterProx_JRC use the same input band with almost the same cap. | Both use `dist_occ50_m`; caps 4,903 m and 5,000 m. Together they hold a weight of 0.173. Mean distance in Jharkhand is 6,347 m, so both layers are 0 in most cells. | Fixed by section 3.1. Stated as a limit. |
| R4 | **Wording error, no result change.** Section 3.1 says the Jharkhand rain export "may leave out 30 September". It is the reverse. | `scripts/gee/export_raw_layers.js` line 46: `jjas(y)` ends on 1 October (exclusive), so `rain_jjas_mm` **includes** 30 September. The old Bihar layer left 30 September out (S04A round 2). | The input `rain_jjas_mm` is fixed and no other band exists. Jharkhand rain is slightly higher than the old rule gives (0 to 78 mm in Bihar, at most 0.05 of rain score, 0.005 of total score). |
| R5 | **Unclear number, no result change.** Section 3.2 gives the 2023 June–September air temperature as 25.4 to 30.6 °C (1st to 99th percentile). | Inside the Jharkhand polygon I get 25.6 to 29.8 °C (maximum 29.96 °C). The method-file numbers fit the whole export box, which includes the hotter plains. | No rule depends on this number. Note: with the trapezoid 18/24/28/32, all cells at or below 28 °C score 1. In 2025 the maximum is 28.6 °C, so the temperature layer is near 1 in almost every cell and adds little spread that year. ERA5-Land has an 11 km native grid, so this layer is smooth. |
| R6 | **Unclear rule.** Section 5.3: "If the two best candidates are within 0.05, pick the one that changes least". The case of three candidates within 0.05 is not stated. | Likely here, because C+ and C− are nearly equal (R2). | I use the literal text. Details in section 1.3, P5. I also report what the wider reading would select. |
| R7 | **Unclear rule.** Section 5.4 names "the selected corrected candidate". The rule in 5.3 can select OLD. | — | If OLD is selected, "the selected corrected candidate" is the winner of the same rule applied to C+ and C− only. All three candidates are reported on 2024 and 2025 in every case. |
| R8 | **Unclear rule.** Section 5.4 does not define the partial rank correlation, the interval method or the quarter size. | — | Fixed now in section 1.3, P6. |
| R9 | **Risk.** The 1 km grid needs one value from a 30 m layer and a 100 m layer. The method file does not say how. | Elevation: 17,634 × 12,867 cells of about 30 m. Population: 5,290 × 3,860 cells of 100 m. The 100 m grid is nested exactly in the 1 km grid (same origin, 10 × 10). The 30 m grid is not nested (33.33 cells per 1 km cell, origin offset one third of a 30 m cell). | My choice, section 1.3, P1. |
| R10 | **Limit.** The "old method" NDVI for Jharkhand is the weakest reconstruction and has the largest weight. | Section 3.1: MODIS calendar NDVI had Bihar MAE 0.247; weight 0.162. | Fixed (approval item 8). I add a Bihar end-to-end test that measures how far the reconstructed old method is from the stored old score (Part 2). |
| R11 | **Check, passed.** Units. | Temperatures are in °C (day LST 23 to 36, air 22 to 30; no value near 273). Rain in mm (552 to 1,729 June–September). Distances in metres. Population in persons per 100 m cell (state sum 34 to 36 million; a per-km² layer would sum to about 100 times more). | The run repeats these checks and stops if one fails. |
| R12 | **Check, passed.** AHP matrix. | The matrix is reciprocal. Column-normalised weights: NDVI 0.1620, NDMI 0.1620, Temperature 0.1509, Elevation 0.1509, Rain 0.1032, WaterDist 0.0865, WaterProx_JRC 0.0865, PopDensity 0.0490, SeasonalWater 0.0490. Sum of the rounded weights 1.0000. Consistency ratio 0.00664. These equal section 4. Ten entries are ties between two Saaty values (ratios 1.5 and 2.5); the matrix takes the higher value each time. | The matrix is used as printed. |
| R13 | **Limit.** The 2025 slide rate uses a slightly different test count. | MAL-2025 decision: 2025 `tests_examined` = slides tested + RDT tested; "Others tested" is in the notes. 2022 to 2024 use `TOTAL (BSE+RDT)`. | Secondary outcome only. Stated with the 2025 result. |
| R14 | **Good.** No candidate uses a Sentinel-2 band. | The Sentinel-2 2022–2023 cloud problem (`gee_export.md`) affects `ndvi_s2_jjas`, `ndmi_s2_jjas` and `dist_mndwi_jjas_m` only. None is in section 3.1 or 3.2. | Nothing to do. |
| R15 | **Limit.** The elevation rule lowers the score of high ground. Jharkhand is a plateau. | 2.6% of the box is above 800 m (score 0); 30% is at or below 100 m (score 1). | Fixed. Stated. |

### 1.3 My choices, fixed before any score is compared with any case value

**P1. Grid.** The score grid is the 1 km export grid (529 × 386 cells, EPSG:4326, cell 0.008983152841195215°). The yearly and static layers are already on this grid, so they are not resampled. For the 30 m elevation and the 100 m population, the membership function is applied to each fine cell first. Then the 1 km value is the **mean of the fine-cell scores whose centre lies in the 1 km cell** ("block mean"). Reasons: (a) it uses all 1,111 elevation cells and all 100 population cells of a 1 km cell, not one; (b) "function first, mean second" keeps the district mean equal to the mean over all fine cells; (c) it has no interpolation, so it cannot move a value to another place. The existing six-state pipeline takes the one fine cell at the 1 km cell centre ("nearest"). I run that rule as a sensitivity and I use it for the Bihar regression check, because the stored Bihar raster was made with it.

**P2. NoData.** A cell score needs a valid value in all nine criteria (section 5.1). NaN stays NaN in every step. In a block mean, NaN fine cells are left out; a 1 km cell with no valid fine cell is NaN. Nothing is filled. Cells outside the 24 Jharkhand polygons (cell centre rule) get no score.

**P3. District statistics.** District = polygon of `data/boundaries/india-districts/output.shp` with `statename = 'Jharkhand'` (from `scripts/state_registry.py`). A 1 km cell belongs to the district that contains its centre. District score = mean of its valid cell scores. Coverage = valid cells / cells inside the district. A district under 90% coverage is flagged. It stays in the tests (the method file says "flag", not "remove").

**P4. Outcome.** Primary: indigenous API = `indigenous_cases` / `population_000` (the population used after the D5 rules), per 1,000 persons, from `maps/interactive/jharkhand-malaria-observations.geojson`, joined by `boundary_objectid`. Secondary: indigenous cases per 1,000 tests, with `tests_examined` from the observation tables through the GEO-01 crosswalk. The code checks the layer values against the observation tables. A null value is left out of that test and reported.

**P5. Selection rule (literal reading of section 5.3).** For each candidate: rho(score 2022, API 2022) and rho(score 2023, API 2023), Spearman. Rank the candidates by the mean of the two. If the best and the second best differ by 0.05 or less, select the one of **these two** that comes first in the order OLD, C+, C−. Otherwise select the best. The third candidate takes no part in the tie rule. The "selected corrected candidate" is the same rule applied to C+ and C− only. I also print the result of the wider reading (first in the order among all candidates within 0.05 of the best), for information.

**P6. Statistics.**
- Spearman: Pearson correlation of average ranks.
- 95% interval: percentile bootstrap, 2,000 resamples of the 24 districts with replacement, seed 20261114. The same resamples are used for every statistic of a year.
- Partial rank correlation: first-order partial correlation from the three Spearman values, r(xy.z) = (r_xy − r_xz·r_yz) / sqrt((1 − r_xz²)(1 − r_yz²)), with z = last year's API.
- Quarter: 24 / 4 = 6 districts. Top = the 6 highest district scores; bottom = the 6 lowest. Value = mean of their APIs (unweighted).
- Baseline: last year's API against this year's API and this year's slide rate.
- Extra, labelled as extra: the bootstrap interval of (rho of score − rho of baseline), and the 2023 baseline (2022 API) as context for the selection years.

**P7. Sensitivity runs (information only).** (a) "nearest" grid rule in place of the block mean. (b) R2025A NaN cells set to 0 persons where the 2020 layer has a value (land). These runs do not take part in the selection. Their district scores are compared with the primary district scores. Their 2022–2023 selection numbers are printed beside the primary numbers so that a reader can see if the choice of rule matters.

**P8. Leakage guard.** The outcome loader refuses 2024 and 2025 until `selection.json` exists. `selection.json` stores its UTC time and the SHA-256 of the district score table. The hold-out step checks that hash, so the scores cannot change between selection and hold-out.

**P9. Map extent.** Score rasters are written for cells inside Jharkhand only. Cells of other states in the export box are NoData.

---

## Part 2. Build and calculation checks (written 2026-11-14T19:08Z, before the selection step; no case value compared with a score yet)

Run folder: `runs/Jharkhand-malaria-pilot-20261114T190523456091Z/` (git-ignored, like the other runs).
`district_scores.csv` SHA-256 `370cc44d7273f5b3a55780ad854c611f3f46b1d1d2de0036c0640af4effd19f7`.
Each number below was printed by the named command.

### 2.1 Build (`/usr/bin/python scripts/pilot/jharkhand.py build`)

- 12 score rasters: 3 candidates × 4 years, 1 km, Float32, NoData −9999. 24 districts, 87,591 cells inside Jharkhand.
- Weights used: Rain 0.1032, WaterDist 0.0865, Temperature 0.1509, NDVI 0.162, NDMI 0.162, PopDensity 0.049, WaterProx_JRC 0.0865, Elevation 0.1509, SeasonalWater 0.049. Consistency ratio 0.00664.
- OLD: 87,480 of 87,591 cells valid (99.87%) in each year. District means 0.4599 to 0.6070 (2022), 0.4397 to 0.5954 (2023), 0.5069 to 0.6206 (2024), 0.5239 to 0.6508 (2025).
- C+ and C−: 76,251 / 76,272 / 76,290 / 76,335 valid cells (87.05% to 87.15%). C+ district means 0.4846 to 0.6154 (2022), 0.4590 to 0.5798 (2023), 0.5039 to 0.5980 (2024), 0.5251 to 0.6536 (2025). C− means are about 0.049 higher (0.5334 to 0.6640 in 2022), as R2 predicted: the reversed population layer is near 1 everywhere.

### 2.2 Valid-cell coverage per district (section 5.5)

OLD: every district is at 98.7% or more. No flag.
C+ and C− (the same cells): **11 of 24 districts are under 90% and are flagged.** The cause is R1: 1 km cells with no settled 100 m cell in WorldPop R2025A. The flagged districts stay in every test.

| District | Cells | OLD | C+ / C− (2022 to 2025) | Flag |
| --- | ---: | ---: | --- | --- |
| Bokaro | 3,167 | 0.996 | 0.895 to 0.896 | under 90% |
| Chatra | 4,191 | 1.000 | 0.767 to 0.769 | under 90% |
| Deoghar | 2,561 | 1.000 | 0.983 to 0.984 | |
| Dhanbad | 2,337 | 0.995 | 0.953 to 0.954 | |
| Dumka | 4,149 | 0.995 | 0.939 to 0.940 | |
| Garhwa | 4,533 | 1.000 | 0.794 to 0.795 | under 90% |
| Giridih | 5,655 | 1.000 | 0.902 to 0.904 | |
| Godda | 2,544 | 1.000 | 0.925 | |
| Gumla | 5,528 | 1.000 | 0.859 to 0.861 | under 90% |
| Hazaribagh | 4,524 | 0.998 | 0.816 to 0.817 | under 90% |
| Jamtara | 2,155 | 0.994 | 0.966 to 0.967 | |
| Khunti | 2,860 | 1.000 | 0.922 to 0.923 | |
| Kodarma | 1,979 | 0.999 | 0.715 to 0.716 | under 90% |
| Latehar | 4,507 | 1.000 | 0.685 to 0.686 | under 90% |
| Lohardaga | 2,035 | 1.000 | 0.837 to 0.838 | under 90% |
| Pakur | 2,009 | 1.000 | 0.954 to 0.955 | |
| Palamu | 4,886 | 1.000 | 0.833 to 0.835 | under 90% |
| Pashchimi Singhbhum | 7,836 | 1.000 | 0.859 | under 90% |
| Purbi Singhbhum | 3,875 | 1.000 | 0.919 | |
| Ramgarh | 1,397 | 0.999 | 0.915 to 0.916 | |
| Ranchi | 5,580 | 0.999 | 0.921 to 0.922 | |
| Sahibganj | 2,352 | 0.987 | 0.861 to 0.862 | under 90% |
| Saraikela-Kharsawan | 2,889 | 0.997 | 0.916 | |
| Simdega | 4,042 | 1.000 | 0.935 | |

### 2.3 Calculation checks (`/usr/bin/python scripts/pilot/qa.py --run <run>`; 20 PASS lines, exit 0)

- **District join.** 24 districts. No cell belongs to two districts (each district was also rasterized alone). Cell area inside Jharkhand 80,044 km²; official state area 79,716 km² (+0.4%). Smallest district Ramgarh (1,397 cells), largest Pashchimi Singhbhum (7,836 cells).
- **Spot check (5.5).** 12 rasters × 25 cells = 300 cells. Each cell was calculated again from the raw input cells with separate scalar formulas and a separate copy of the weights. Largest difference 2.97e-08 (Float32 rounding).
- **NoData stays NoData (5.5).** For each of the 12 rasters, the NoData mask equals "outside Jharkhand, or an input is missing", recomputed without the model code. OLD: 111 NoData cells inside the state, all from `pop2020_gp`. C+ and C−: 11,340 / 11,319 / 11,301 / 11,256 NoData cells (2022 to 2025), all from the R2025A layer of that year. No score is 0: the lowest valid score of any raster is 0.2869.
- **Grid rule does not shift values.** Population: the sum of the 100 m cells equals the sum after the block mean for all five bands (for example `pop_r2025a_2023`: 104,516,337 persons before and after, whole export box). Elevation: each 1 km cell holds 1,089, 1,122 or 1,156 fine cells; mean of (block mean − nearest) is +0.007 m; the correlation between the block mean and the nearest value is highest with no shift (0.9989; best one-cell shift 0.9923). Synthetic ramp tests in `tests/test_pilot.py` show that the mean position of the fine cells is within half a 30 m cell of the 1 km cell centre.
- **Effect of the grid rule on district scores (inputs only).** "Nearest" against the primary block mean: largest change of a district mean 0.0056; Spearman between the two sets of district scores 0.988 or more for every candidate and year. But with "nearest", C+ and C− keep only 28% to about 37% of the cells and all 24 districts fall under 90% coverage. This supports the block mean (P1).
- **Effect of the population NoData rule (inputs only).** Zero-fill against the primary rule: largest change of a district mean 0.0050; Spearman 0.994 or more; coverage 98.9% or more and no flagged district. OLD does not change.
- **Units.** The run stops if a raw band leaves its physical range (°C, mm, metres, persons per 100 m cell). No stop occurred.

### 2.4 Bihar regression (`/usr/bin/python scripts/pilot/bihar_check.py`; exit 0)

- **A. Pipeline check (5.5): PASS.** The stored Bihar fuzzy layers were run through the pilot overlay code with the "nearest" rule and the Bihar matrix from `state_config.py`. Result against the stored raster `runs/Bihar-2023-20261106T182643831466Z/Bihar_Suitability_AHP_2023.tif` (the same file as `maps/interactive/bihar-malaria-2023.tif`, SHA-256 `d85d2dab…8071`): 98,649 valid cells in both, 0 cells valid in one only, largest cell difference 2.98e-08. 38 district means: largest difference 4.90e-07.
- **B. Old-method layer rules as used for Jharkhand, against the stored Bihar layers.** Exact (MAE 0, largest 0): Temperature (`lstday_cal_C`), PopDensity (`pop2020_gp`), Elevation. Rain function exact with the old end date (`rain_jjas_end0930_mm`); with the Jharkhand band `rain_jjas_mm` MAE 0.0090. WaterProx_JRC MAE 0.0015. NDMI MAE 0.0297. WaterDist MAE 0.0751. NDVI MAE 0.2472. SeasonalWater MAE 0.2680. These equal the values in section 3.1 of the method file.
- **C. Extra: how far is the reconstructed old method from the real one?** The Bihar score rebuilt from raw exports with the Jharkhand OLD rules (Bihar weights) against the stored Bihar score: cell MAE 0.0354, largest 0.2171, Pearson r 0.871. District means: MAE 0.0254, largest 0.0455, Spearman 0.971 (38 districts). So in Bihar the reconstruction ranks districts almost like the real old method. This is one state; it does not prove the same for Jharkhand.

### 2.5 Rerun

A second `build` into another folder gave the same SHA-256 for all 16 output files (12 rasters, the district table, the per-layer table, 2 sensitivity tables).

### 2.6 Unit tests

`/usr/bin/python -m unittest tests/test_pilot.py`: 34 tests OK (membership functions at their knots, Kelvin and density guards, weights, candidate differences, NoData in the overlay, block mean, nearest, no shift, statistics against SciPy, the selection rule, the leakage guard, and a synthetic select-then-hold-out run).

**State at this point:** no score has been compared with any case value of any year.

---

## Part 3. Selection on 2022 and 2023 (written 2026-11-14T19:09:15Z, BEFORE any 2024 or 2025 value was read)

Command: `/usr/bin/python scripts/pilot/evaluate.py select --run runs/Jharkhand-malaria-pilot-20261114T190523456091Z`
Record: `selection.json`, written 2026-11-14T19:08:45Z, SHA-256 `26511b4254228adb71f51f7e412593e5d36a577c949a004033d1a72ecd66526a`. It stores the SHA-256 of `district_scores.csv`. The hold-out step stops if that table changed.
The outcome loader refused 2024 and 2025 at this time (tested in `tests/test_pilot.py`, class `LeakageGuard`).

### 3.1 Numbers

Spearman rank correlation of the district mean score with the indigenous API of the same year. 24 districts, none left out. 95% interval: 2,000 resamples of the districts.

| Candidate | 2022 | 2023 | Mean of the two |
| --- | --- | --- | ---: |
| OLD | −0.0374 (−0.43 to +0.37) | +0.1835 (−0.28 to +0.52) | **+0.0730** |
| C+ | −0.1052 (−0.51 to +0.31) | +0.1330 (−0.33 to +0.48) | +0.0139 |
| C− | −0.1052 (−0.51 to +0.31) | +0.1330 (−0.33 to +0.48) | +0.0139 |

### 3.2 Result of the rule (section 5.3, reading P5)

- **Selected: OLD.** OLD has the highest mean (+0.0730). The next candidate (C+, +0.0139) is 0.0591 lower. That is more than 0.05, so the tie rule does not apply.
- **Selected corrected candidate: C+.** C+ and C− have the same mean (difference 0.0000), so the one that changes least is taken. C+ is the corrected score shown beside OLD in the atlas.
- The wider reading of the tie rule (R6) also selects OLD. The two readings agree.
- No weight, function, candidate or rule was changed. None will be changed after this point.

### 3.3 What these numbers say, in plain words

- **No candidate ranks the districts like the reported malaria rates do.** All six correlations are close to zero and every interval includes zero. In 2022 the three values are slightly negative.
- OLD wins by a small margin (0.059 against a threshold of 0.05). With intervals about ±0.4 wide, this margin is not evidence that OLD is better. The rule selects it; the data do not separate the methods.
- **C+ and C− are the same test.** Their district ranks are identical in all four years. C− is C+ plus a constant of 0.0482 to 0.0488 in every district. This is risk R2: the population layer (persons per 100 m cell / 2000, weight 0.049) is almost constant, so reversing it cannot change a rank. **The pilot cannot answer the population-direction question (option b).** That is a limit of the approved population function, not a finding about population.
- Context, not part of the rule: the 2022 API against the 2023 API has rho +0.9435 (+0.83 to +0.98). Last year's rates predict this year's rates very well, as section 1 of the method file expected.
- Sensitivity, information only: with the "nearest" grid rule the means are OLD +0.0761, C+ +0.0135, C− +0.0135; with zero-fill they are OLD +0.0730, C+ +0.0117, C− +0.0117. The rule selects OLD in both. My grid and NoData choices did not decide the selection.

**State at this point:** 2024 and 2025 outcome values have not been read by any code or by me.

---

## Part 4. Hold-out results, 2024 and 2025 (written 2026-11-14T19:12:05Z; after Part 3)

Command: `/usr/bin/python scripts/pilot/evaluate.py holdout --run runs/Jharkhand-malaria-pilot-20261114T190523456091Z`
Record: `holdout.json`, written 2026-11-14T19:09:16Z. It stores the SHA-256 of `selection.json` (written 19:08:45Z). Tables: `holdout_summary.csv`, `holdout_districts.csv`.
Nothing was selected or changed in this step. 24 districts in every test; no district was left out (no null API, no null slide rate).

### 4.1 Results (section 5.4, items 1 to 4)

Values are Spearman rank correlations with a 95% interval (2,000 resamples of the 24 districts).
"Partial" = rank correlation of the score with the API after last year's API is removed.
"Quarter" = mean API (cases per 1,000 persons) of the 6 districts with the highest score and of the 6 with the lowest.

**2024** (scores from 2024 inputs; baseline = 2023 API)

| Score | With API | With slide rate | Partial, last year's API removed | Quarter mean API: top 6 / bottom 6 | Extra: rho minus baseline rho |
| --- | --- | --- | --- | --- | --- |
| Baseline: 2023 API | **+0.944** (+0.82 to +0.98) | +0.925 (+0.77 to +0.98) | — | 3.612 / 0.026 | — |
| OLD (selected) | +0.013 (−0.45 to +0.41) | +0.027 (−0.44 to +0.43) | +0.339 (−0.11 to +0.65) | 0.538 / 0.476 | −0.931 (−1.37 to −0.49) |
| C+ (selected corrected) | +0.231 (−0.22 to +0.61) | +0.254 (−0.20 to +0.64) | +0.468 (−0.02 to +0.70) | 2.180 / 0.118 | −0.713 (−1.16 to −0.29) |
| C− | +0.231 (−0.22 to +0.61) | +0.254 (−0.20 to +0.64) | +0.468 (−0.02 to +0.70) | 2.180 / 0.118 | −0.713 (−1.16 to −0.29) |

**2025** (scores from 2025 inputs; baseline = 2024 API)

| Score | With API | With slide rate | Partial, last year's API removed | Quarter mean API: top 6 / bottom 6 | Extra: rho minus baseline rho |
| --- | --- | --- | --- | --- | --- |
| Baseline: 2024 API | **+0.950** (+0.83 to +0.99) | +0.953 (+0.82 to +0.99) | — | 3.383 / 0.020 | — |
| OLD (selected) | +0.078 (−0.39 to +0.52) | +0.094 (−0.40 to +0.49) | +0.244 (−0.27 to +0.57) | 1.003 / 0.675 | −0.872 (−1.34 to −0.40) |
| C+ (selected corrected) | +0.072 (−0.39 to +0.52) | +0.089 (−0.39 to +0.50) | +0.240 (−0.26 to +0.56) | 1.003 / 0.675 | −0.878 (−1.34 to −0.40) |
| C− | +0.072 (−0.39 to +0.52) | +0.089 (−0.39 to +0.50) | +0.240 (−0.26 to +0.56) | 1.003 / 0.675 | −0.878 (−1.34 to −0.40) |

### 4.2 Hotspot description (section 5.4, item 5; not a test)

Rank of the six Ramasamy 2025 districts on each score (1 = highest score of 24 districts).

| Year | Score | Latehar | Hazaribagh | Palamu | Giridih | Garhwa | Chatra |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024 | OLD | 21 | 15 | 17 | 14 | 18 | 20 |
| 2024 | C+ and C− | 17 | 12 | 24 | 16 | 20 | 22 |
| 2025 | OLD | 20 | 18 | 17 | 15 | 13 | 21 |
| 2025 | C+ and C− | 20 | 17 | 18 | 16 | 14 | 21 |

All six districts are in the lower half of every score (ranks 12 to 24). The scores do not point at these districts. The caution of section 5.4 applies: the paper is a Comment, it covers *P. vivax* only, and it does not state its ranking pool or years.

### 4.3 The results in plain words (section 5.4, item 6: reported as they are)

1. **The environmental score does not rank Jharkhand's districts by malaria.** For the old method, the 2024 correlation with the reported rate is +0.01 and the 2025 correlation is +0.08. A value near 0 means: a district with a high score is no more likely to have a high malaria rate than a district with a low score. The corrected method gives +0.23 in 2024 and +0.07 in 2025. With 24 districts, +0.23 can come from chance: its interval runs from −0.22 to +0.61. No interval in the table excludes zero. No result here is evidence that either score works.
2. **Last year's rate is a far better guide.** Last year's API alone gives +0.94 (2024) and +0.95 (2025). The scores are 0.71 to 0.93 below it, and those gaps are clear: their intervals do not include zero. This is the result that section 1 of the method file expected.
3. **Old against corrected.** The corrected score is higher in 2024 (+0.23 against +0.01) and the same in 2025 (+0.07 against +0.08). The selection on 2022–2023 preferred OLD by 0.059. None of these differences is larger than the uncertainty. The pilot gives no reason to prefer one method.
4. **Why 2025 shows no difference between the methods.** The two methods differ in the temperature layer only (the population change has no effect, see Part 3). In 2025 both temperature layers are near 1 in every district (district means: old 0.998 to 1.000; corrected 0.961 to 1.000), so the two scores rank the districts almost the same (Spearman between them 0.994; in 2024 it is 0.857). They have the same top six and bottom six districts, so the quarter means are equal.
5. **Does the score add anything beyond last year's rate?** The partial correlations are positive: +0.34 (OLD) and +0.47 (C+) in 2024, +0.24 for both in 2025. Every interval includes zero; the C+ 2024 interval (−0.02 to +0.70) only just does. This is a weak hint that the score holds some information that persistence does not. It is not a result. It was not seen in a way that allows a claim, and it must be tested on another state or year before anyone relies on it.
6. **The quarter check is fragile, because malaria in Jharkhand is concentrated in very few districts.** In 2024 the two districts with the highest API hold 69.6% of the state's cases, and the five highest hold 89.1% (2025: 45.3% and 88.5%). The median district API is 0.09 (2024) and 0.08 (2025); the highest is 9.89 and 8.34. So a quarter mean changes strongly when one district enters or leaves the top six. In 2024 the corrected score puts Pashchimi Singhbhum (the highest API) at rank 4; the old score puts it at rank 12. That one district makes most of the difference between 2.180 and 0.538. Source lines for the highest value of each year are in section 4.5.
7. **C+ and C− are identical in every test**, as Part 3 explained. The pilot gives no answer on population direction.
8. **What this does not mean.** It does not show that environment has no effect on malaria. Possible reasons for the weak result, none tested here: 24 districts are few; reported cases depend on testing and control work; a district mean hides forest-edge conditions inside a district; four of the nine old layers are reconstructions; and the weights are judgement. It also does not show that the model is useful where no case data exist: that claim needs a test that this pilot could not pass.

### 4.4 Checks on these numbers

- **Independent recalculation.** Every correlation, partial correlation and quarter mean in 4.1, and the six selection correlations in Part 3, were calculated again with pandas and SciPy from the observation tables and the crosswalk, without `evaluate.py` and without the map layer. The partial correlation used the rank-residual method. All values agree to 1e-9.
- **Outcome units.** For each of the 96 district-years (24 districts × 4 years), my API and my slide rate were compared with the printed A.P.I. and S.P.R. columns of the NCVBDC PDF line of that district (one page at a time; PDF page indices: 2022 page 12, 2023 page 10, 2024 page 4, 2025 pages 5 and 6). Each district matched exactly one line by name, population and total cases. Largest difference: API 0.005 (2022, 2024, 2025; two printed decimals) and 0.047 (2023; one printed decimal); S.P.R. 0.005 and 0.050. So API is cases per 1,000 persons and the 2025 conversion from persons is correct.
- **Join.** The loader checks, for each district and year, that the map layer's indigenous cases and source population equal the observation table, and that 24 polygons join one to one by `boundary_objectid`. State sums of my joined table: cases 19,167 / 34,087 / 42,352 / 42,236 and population 42,287 / 43,257 / 44,253 / 45,271.221 thousand (2022 to 2025). These equal `STATE_COVERAGE.csv`. Imported cases are 0 in all 96 rows, so indigenous API equals total API (section 5.1).
- **2025 slide rate (R13).** The 2025 test count is slides + RDT. The printed Jharkhand state row shows 0 in the "Others tested" column, so the definition is the same as in 2022 to 2024 for this state.

### 4.5 Source lines quoted (project rule)

Highest district API, 2024. Command: `pdftotext -layout -f 4 -l 4 data/disease-reports/Malaria-Annual-Report-2024.pdf -` (PDF page index 4).

```text
256 Jharkhand         West Singhbhum       1941    310021     120782    310021     120782      430803       430803   2431   16129    639   0   0   0   19199     0     0     0   0   0    0     0   2431   16129    639    0   0      0   19199    87.34    22.19   9.89   4.46   8.64   3.89   19199    0   0
    Jharkhand Total                       44253   5050852    1076793   5050852    1076793     6127645      6127645   7336   32978   2038   0   0   0   42352     0     0     0   0   0    0     0   7336   32978   2038    0   0      0   42352    82.68    13.85   0.96   0.69   0.79   0.57   42352    0   0
```

Highest district API, 2025. Command: `pdftotext -layout -f 6 -l 6 data/disease-reports/ncvbdc-malaria-2025.pdf -` (PDF page index 6; the report prints no page numbers).

```text
285 Jharkhand            West Singhbhum               1985454     338011      155130         0     338011       155130           0      493141        493141     2434      13379         740          0        0   16553             0         0          0        0        0       0   2434      13379      740           0        0   16553       85.30   24.84   8.34     3.36   7.11   2.71    16553    0     0
     Jharkhand           Total Jharkhand             45271221    5508928     1469564         0    5508928      1469564           0     6978492       6978492     9475      30545       2216           0        0   42236             0         0          0        0        0       0   9475      30545     2216           0        0   42236       77.57   15.41   0.93     0.61   0.72   0.44    42236    0     2
```

West Singhbhum is the polygon "Pashchimi Singhbhum" (GEO-01 crosswalk). 19,199 / 1,941 thousand = 9.89 per 1,000 (printed A.P.I. 9.89). 16,553 / 1,985.454 thousand = 8.34 (printed 8.34).

### 4.6 Extra: the D5 WorldPop check for Jharkhand (done locally; changes no denominator)

The method file (section 6) said this check needed Earth Engine. The export has the layer, so it was done from the local file after the hold-out step. Table: `population_check_worldpop.csv`.

| Year | WorldPop R2025A, sum inside Jharkhand | NCVBDC population (sum of 24 districts) | Ratio |
| --- | ---: | ---: | ---: |
| 2022 | 34,564,808 | 42,287,000 | 0.817 |
| 2023 | 34,969,563 | 43,257,000 | 0.808 |
| 2024 | 35,382,377 | 44,253,000 | 0.800 |
| 2025 | 35,806,131 | 45,271,221 | 0.791 |

District ratios (WorldPop / NCVBDC): lowest Pakur 0.57 to 0.59, median 0.80 to 0.82, highest Kodarma 1.20 to 1.23. The NCVBDC denominators are about 20% above WorldPop, and the gap differs by district. A rank correlation is not sensitive to a common factor, but the district differences add uncertainty to the API of single districts. The static 2020 layer sums to 34,400,053 persons.

---

## Part 5. My own review: I assumed there is a mistake and looked for it (written 2026-11-14T19:21:44Z)

Each line names the check and the number that it printed.

### 5.1 Leakage of 2024 or 2025 into the selection: none found

- The score of year Y uses inputs of year Y and static layers only. The build step imports no case file.
- The selection read 2022 and 2023 outcome fields only. `selection.json` (19:08:45Z) is older than `holdout.json` (19:09:16Z), and `holdout.json` stores the SHA-256 of `selection.json`. `tests/check_qgis_atlas.py` now checks both facts on every run.
- The real loader still refuses 2024 without `selection.json` (tested on an empty folder: "2024 and 2025 outcomes are closed until selection.json is written").
- `evaluate.py` and `stats.py` have the same SHA-256 now as when the selection and the hold-out were written. No evaluation code changed after a result was seen.
- No weight, function, candidate, year or rule changed after a result. After the results I changed only: the registry entry, the source of the year list in `jharkhand.py` (same years), the atlas code, the publish step and the colours of the district classes.

### 5.2 Unit and sign errors: none found

- API: equal to the printed A.P.I. column for 96 of 96 district-years (Part 4.4). Slide rate: equal to the printed S.P.R. column.
- Temperature in °C, rain in mm, distance in m, population in persons per 100 m cell: range guards in the code, and unit tests show that a Kelvin value or a per-km² density stops the run.
- Weight order: the spot check uses its own copy of the weights by criterion name. With one weight wrong by 0.001 the spot check fails (difference 0.0007). So it can detect a swapped or wrong weight.
- Direction: rank 1 = highest score; "top quarter" = the six highest scores; "rho minus baseline" = score rho − baseline rho. The unit test with a synthetic perfect score gives rho +1, the right top-quarter mean and the right hotspot ranks.

### 5.3 NoData treated as zero: none found

- For all 12 rasters the NoData mask equals the mask rebuilt from the raw inputs (Part 2.3). The lowest valid score is 0.2869; no cell is 0.
- A 1 km population cell with one valid 100 m cell keeps that value (unit test: 5.0, not 5/100).
- A null API or slide rate is left out and named (unit test). Jharkhand has no null in 2022 to 2025.
- One zero-fill exists upstream and is not mine: the S04A export sets masked JRC water cells to "no water" (assumption 1 in `docs/methods/gee_export.md`).

### 5.4 District join: no error found

- 24 of 24 districts: a point inside each polygon falls in a cell with that district's id. Cell area against polygon area: largest difference 0.64%.
- No cell belongs to two districts. No tied district scores.
- District means recalculated from the eight published rasters, with each district rasterized alone: largest difference from `district_scores.csv` 4.99e-07 (192 values; the table has 6 decimals).
- Scores and outcomes join by `boundary_objectid`. `tests/check_qgis_atlas.py` also checks that the district name of the score table equals the name in the map layer for every district.

### 5.5 Did the Bihar regression really run? Yes, and it can fail

- With the correct inputs: largest cell difference 2.98e-08. With one weight changed by 0.001: 1.00e-03. With NDVI and Elevation swapped: 0.076. The pass limit is 1e-06, so both wrong versions fail.
- **Limit of this check:** Bihar uses the "nearest" rule, because the stored raster was made with it. It proves the overlay, the weights, the NoData rule and the district means. It does not prove the block mean. The block mean is covered by the 300-cell spot check and the unit tests.

### 5.6 Intervals and baselines against section 5.4: as written

- Every interval used 2,000 of 2,000 resamples (28 intervals checked; none was degenerate).
- Baseline: 2023 API for 2024 and 2024 API for 2025, each with the same correlation and interval, against API and against the slide rate.
- OLD, C+ and C− are all reported for both years. Partial correlation, quarter means and hotspot ranks are present for each.
- Everything was recalculated by a second route (Part 4.4).

### 5.7 Is each claim in these notes backed by a printed number? Three corrections

I read Parts 1 to 4 against the printed outputs. Three sentences were not exact. Earlier parts are not edited; the corrections are here.

1. **R3 (Part 1.2)** says both water-distance layers are 0 "in most cells". Printed: 51.5% of the Jharkhand cells are 4,903 m or more from water (median distance 5,151 m). Correct wording: "in about half of the cells".
2. **R11 (Part 1.2)** gives "day LST 23 to 36, air 22 to 30". Printed over the four years: day LST 21.8 to 35.7 °C; June–September air temperature (the band that is used) 23.9 to 30.0 °C. The unit conclusion is the same.
3. **Part 2.3** says that with "nearest" the corrected candidates keep "28% to about 37%" of the cells. Printed: 36.3% to 37.0% of the cells in the state; 28% to 57% in single districts.

Also for the record (Part 1.1): before the build I printed the number of null API values and the flag texts of the map layer for all four years (0 nulls, no flags). These are not case values.

### 5.8 Other findings and what I did

| Finding | Action |
| --- | --- |
| Display bug: in the first atlas build two neighbouring district classes had the same colour, so the district maps looked flat. | Fixed. District classes are now 0.025 wide, each with its own colour. Found by looking at a render. No number changed. |
| `jharkhand.py` and `state_registry.py` changed after the build (the year list now comes from the registry). The manifest holds their earlier hashes. | A new build with the final code gives the same SHA-256 for all 16 output files. The run stands. |
| A first build (18:59Z) was replaced by the final build (19:05Z) after three code edits (band lookup, CRS comparison, list of code files in the manifest). | Its `district_scores.csv` is byte-identical to the final one. No case data had been read. The folder is outside `runs/` now. |
| The 1 km maps show rings of about 5 km around each water cell. | This is R3: two water-distance layers on one input, weight 0.173. It is the approved rule. Stated in the limits for the user. |
| `tests/check_qgis_atlas.py` had to change (layer count 86 to 102; pilot checks). It is not one of the four files named in the task. | Changed, as the earlier slices did for their layers. Listed in the final report. |
| `.gitignore` ignores the new `.tif` and `.geojson` files in `maps/interactive/`, but the tracked atlas points at them. | Not edited (the user commits). The nine lines are in the final report. |

---

## Part 6. Summary, decisions I made, open issues (written 2026-11-14T19:23:48Z)

### 6.1 Result in five lines

1. The approved method ran as written for OLD, C+ and C−, for 2022 to 2025. All section 5.5 checks pass.
2. Selection on 2022–2023 (before 2024–2025 were opened): OLD, by 0.059. Selected corrected candidate: C+.
3. Hold-out: neither score ranks the 24 districts like reported malaria (rho +0.01 and +0.08 for OLD; +0.23 and +0.07 for C+; every interval includes zero). Last year's API gives +0.94 and +0.95.
4. C+ and C− are identical in rank. The population-direction question stays open.
5. The partial correlations after last year's API are positive (+0.24 to +0.47) but not clear. This is the one thing worth a test elsewhere.

### 6.2 Decisions I made myself, with the reason

| # | Decision | Reason |
| --- | --- | --- |
| D1 | Code in a new folder `scripts/pilot/` (`core.py`, `stats.py`, `jharkhand.py`, `evaluate.py`, `qa.py`, `bihar_check.py`, `publish.py`). `run_baseline.py`, `gdal_baseline.py` and `state_config.py` are not edited. | The six-state runner is bound to stored fuzzy layers, 2023 and Excel records. A separate small pipeline, proved equal on Bihar, keeps the six models identical. The pilot reads raw exports and applies the functions itself. |
| D2 | A candidate is a table: criterion → (file, band, function). C+ is OLD with two entries replaced; C− is C+ with one entry replaced. | Only the approved differences can exist. A unit test fails if any other layer differs. |
| D3 | The old-method functions are imported from `scripts/gee/fuzzy.py` (read only). | One definition of the old method; the same functions reproduced the Bihar layers. |
| D4 | Grid: block mean of the fine-cell scores (P1). "Nearest" is a sensitivity and the Bihar rule. | Part 1.3 and Part 2.3. The choice moves a district mean by at most 0.006 and does not change the selection. |
| D5 | Population NaN stays NaN; zero-fill is a sensitivity only (R1, P2, P7). | "Missing is not zero" and sections 5.1 and 5.5. The documentation does not say that unsettled land is zero. The choice does not change the selection. |
| D6 | Flagged districts (under 90% coverage) stay in the tests. | The method file says to flag, not to remove. Removing 11 of 24 districts would be a new rule. |
| D7 | Score rasters are NoData outside the 24 Jharkhand polygons. | The export box contains parts of other states. |
| D8 | Selection rule: literal "two best" reading; "selected corrected candidate" = the rule on C+ and C− (P5, R6, R7). | Written before the numbers. Both readings gave OLD. |
| D9 | Statistics: percentile bootstrap, seed 20261114; first-order partial Spearman; quarter = 6 districts (P6). | Section 5.4 names the quantities but not the formulas. |
| D10 | Extras beyond section 5.4, each labelled: interval of (rho − baseline rho); the 2023 baseline as context; the Bihar end-to-end reconstruction; the WorldPop population check; the comparison with the printed A.P.I. column. | They help a reader judge the result. None takes part in the selection. |
| D11 | Run folder `runs/Jharkhand-malaria-pilot-<UTC stamp>/` (git-ignored, like all runs). Small tables and these notes in `states/Jharkhand/results/malaria-pilot/` (can be committed). | Same pattern as the six states (`states/<State>/results/`). |
| D12 | Leakage guard in code: loader refuses hold-out years until `selection.json` exists; hash chain scores → selection → hold-out; each record is written once. | The order can be proved later from the files, not only from my word. |
| D13 | Registry: new product kind `pilot_model` for Jharkhand. `MODEL_STATES` stays the six states. | Adding Jharkhand as a `model` would put it into `run_baseline.py`, the six-state atlas loop and its checks. |
| D14 | Atlas: one group, 16 layers, newest year first; per year: old score, corrected score, old district means, corrected district means. One colour scale for all (cells 0.35 to 0.75; district means 0.425 to 0.675 in classes of 0.025). Group off; mutually exclusive. District map tips show both scores, coverage, the flag and the reported API. Each layer has notes with the results and the section 6 limits. | Old and corrected sit side by side and can be compared honestly. The district mean is the unit that was tested, so it is shown too. |
| D15 | `tests/check_qgis_atlas.py` changed (count 102; pilot checks). `RUNNING.md` and `maps/interactive/README.md` updated. | The atlas check must describe the atlas. Earlier slices did the same. |
| D16 | `.gitignore` not edited. | The user commits. Lines are in section 6.3. |
| D17 | No per-layer correlation with cases was calculated. | Section 5.4 fixes the report contents. A post-hoc search over nine layers on 24 districts would be tuning by another name. The per-layer district means (inputs only) are saved in `per_layer_district_means.csv` for a later, declared test. |

### 6.3 Open issues

1. **The pilot shows no clear skill.** MP-MODEL, MH-MODEL and KA-MODEL are planned to "use the method that won". The rule selected OLD, but neither method is supported by the hold-out years. The user must decide if these models go ahead, and how they are described.
2. **Population direction is not answered** (R2). A real test needs a population function that varies, for example persons per km² on a log scale. That is a method change and needs approval before any run.
3. **Population NoData (R1).** The strict rule leaves 12.9% of the Jharkhand cells without a corrected score and flags 11 districts. If the user accepts "no settlement mapped = 0 persons" for WorldPop R2025A, the zero-fill run is ready (`sensitivity/district_scores_zero_fill.csv`); it changes no selection.
4. **Water layers (R3).** WaterDist and WaterProx_JRC are almost one layer (weight 0.173) and draw 5 km rings around water cells on the map.
5. **Git.** The tracked atlas points at ignored files. Lines needed in `.gitignore`: `!/maps/interactive/jharkhand-pilot-districts.geojson` and `!/maps/interactive/jharkhand-pilot-malaria-*.tif` (8 files). `runs/` stays ignored; the records are copied to `states/Jharkhand/results/malaria-pilot/`.
6. **Denominators.** NCVBDC district populations are about 20% above WorldPop R2025A, from 0.57 (Pakur) to 1.23 (Kodarma) as a ratio. No denominator was changed.
7. **Not done:** a live desktop check of the new group in QGIS (I rendered four layers headless and looked at them). A forest layer and a Sentinel-2 NDVI export remain possible improvements (method file, items 3 and 8).

### 6.4 Next slice

REL-01 (demonstration assembly) can start: MAL-MAP, KER-MAP and JH-MODEL are done pending review. Before MP-MODEL, MH-MODEL or KA-MODEL, the user should decide open issue 1.

---

## Part 7. Fresh-eyes review by a second reviewer (written 2026-11-14T19:28:41Z)

Input to the reviewer: the full diff of the code and tests (2,393 lines) and the goal with the six rules. It read all of it and reported 16 findings. No finding changes a number of this run. I checked each one.

### 7.1 Fixed (5)

| # | Finding (its severity) | What I did | Proof that the numbers are the same |
| --- | --- | --- | --- |
| 1 | HIGH. `select` could run again if `selection.json` was deleted after `holdout.json` existed. A second selection after the hold-out years were seen would break section 5.2. | `select` now also refuses when `holdout.json` exists. New test step. | On the real run folder `select` now stops with "has a selection or a hold-out record". |
| 2 | HIGH. Hotspot ranks were taken among districts with complete outcome data, but labelled "of 24". With one null outcome the ranks would shift. Not the case here (n = 24). | Ranks now use all 24 district scores. New test step with a null outcome. | See below. |
| 6 | MEDIUM. Three result sentences in the layer notes and one in the atlas abstract were fixed text ("every score interval includes zero", "C+ and C− rank identically", "99.9%" and "about 87%"). A later run with other results would publish false text. | `publish.py` now checks each condition against `holdout.json` and the score table and stops if a sentence is not true. The coverage values come from the table (99.9% and 87.1%). The atlas abstract takes its sentence from the published notes. | Publish and atlas build pass; atlas check PASS. |
| 7 | MEDIUM. `publish.py` copied `population_check_worldpop.csv` and `bihar_regression.json`, but no repeatable step wrote them (I had made the first by a one-off command). | `publish.py` now writes the population table itself and stops with the exact command if the Bihar record is missing. `RUNNING.md` has the `--out` command. | The table from `publish.py` is byte-identical to the earlier one. |
| 9 | MEDIUM. A test compared time strings with an extra "Z"; no test covered a second `select`. | Both fixed in `tests/test_pilot.py`. | 35 pilot tests OK. |

After these edits `evaluate.py` has a new SHA-256, so it no longer equals the hash stored in `selection.json` and `holdout.json`. I therefore ran `select` and `holdout` again with the fixed code on a **scratch copy** of the score tables (not in the run folder). Every number of `selection.json` and `holdout.json` is identical, and `holdout_summary.csv` and `holdout_districts.csv` are byte-identical. The records in the run folder are the original ones and were not rewritten. This repeat was a code check after the results were known; it selected nothing.

### 7.2 Checked and not changed, with the reason (11)

| # | Finding | Reason |
| --- | --- | --- |
| 3 | HIGH if true: is "/ 2000" meant per 1 km cell and not per 100 m cell? | It is per 100 m cell. Method file section 3.1: "persons per cell / 2000"; `gee_export.md`: "persons per 100 m cell / 2000"; and this function reproduces the stored Bihar PopDensity layer exactly (Part 2.4 B, MAE 0 on 9,873,429 cells). This is risk R2, reported, not an error. |
| 4 | The API cross-check against the map layer runs only where indigenous = total cases. | Correct by design: the layer API is total cases per 1,000, so it can be compared with the indigenous API only where the two counts are equal. In Jharkhand that is all 96 rows. The printed A.P.I. column check (Part 4.4) is independent of it. |
| 5 | The atlas shows a corrected candidate although the rule selected OLD. | Method file section 7: "the old and the selected corrected score shown side by side". Stated in R7 and in the layer notes. |
| 8 | `nearest` takes the right/lower cell when a centre lies on a fine-cell edge. | This is the convention of the existing pipeline; the Bihar check (Part 2.4 A) shows it gives the stored GDAL result exactly. Sensitivity rule only. |
| 10 | The sensitivity tables have no hash in `selection.json`. | Information only; they take no part in the selection. |
| 11 | The baseline and the candidates could have a different n in one table. | Each test prints its own n and its left-out districts. Here all are 24. |
| 12 | `qa.py` reads raw bands without the NoData tag. | The exports have no NoData tag (NaN is used). A tagged file would fail loudly, not silently. |
| 13 | The zero-fill variant scores missing population as 0. | That is its stated purpose (P7). It is a labelled sensitivity table, is not a raster, and is not in the atlas. |
| 14 | Edge rule of the fine window in `qa.py`. | No fine-cell centre lies on a 1 km edge (shown by the arithmetic of the two grids; the 300-cell check agrees). |
| 15 | Ties at the quarter limit are broken by input order. | No tied district score exists in any candidate-year (Part 5.4). |
| 16 | Undefined bootstrap resamples are dropped without a minimum. | The count is stored; all 28 intervals used 2,000 of 2,000. |

Areas it checked with no finding: Spearman, partial formula, bootstrap seed and shared resamples; AHP weights and consistency ratio; membership functions and the Kelvin guard; API and slide-rate units; baseline years; block-mean indexing and row order; the selection rule including the tie case; the six-state registry and atlas paths.

### 7.3 State after the fixes

`/usr/bin/python -m unittest discover tests`: 95 tests OK. `tests/check_qgis_atlas.py`: PASS, 102 layers, six models and the pilot. `tests/check_project_paths.py`: OK. Six-state `--check` output identical to the start of the session. Atlas reopened headless: 102 valid layers, default view unchanged.
