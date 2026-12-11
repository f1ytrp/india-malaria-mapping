# Atlas and demonstration status

Written by `scripts/build_qgis_atlas.py` from `docs/planning/STATE_COVERAGE.csv`, `data/observations/malaria_layer_checks.csv` and the layer notes. Do not edit by hand.

Project: `maps/interactive/india-mosquito-atlas.qgz`. Map exports: `maps/demonstration/`. Demonstration scope: malaria only (user decision, 14 November 2026); Kerala 2024 DHS dengue/chikungunya and India workbook dengue/chikungunya counts remain in the bottom `Dengue and chikungunya` group (off at start).

Status words: **verified** = each row was checked against the source and the rows add up to the printed state total. **partial** = shown, with a known limit that is named here. **needs_source** = no usable source; no map.

## 1. Reported malaria by district (NCVBDC annual reports) - shown

Cells show the source status and layer sum checks for total cases, indigenous cases and API population. When the coverage table lists counts, the cells also show total cases and the indigenous/imported split.

| State | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- |
| Maharashtra | **verified**; 15451 (15014 / 437); checks PASS | **verified**; 16159 (15206 / 953); checks PASS | **verified**; 21078 (1724 / 19354); checks PASS; indigenous WARNING: split not reliable | **verified**; 23821 (22265 / 1556); checks PASS |
| Madhya Pradesh | **verified**; 3826 (3664 / 162); checks PASS | **verified**; 3794 (3535 / 259); checks PASS | **verified**; 3247 (2900 / 347); checks PASS | **verified**; 2347 (2197 / 150); checks PASS |
| Jharkhand | **verified**; 19167 (19167 / 0); checks PASS; indigenous WARNING: no imported cases reported | **verified**; 34087 (34087 / 0); checks PASS; indigenous WARNING: no imported cases reported | **verified**; 42352 (42352 / 0); checks PASS; indigenous WARNING: no imported cases reported | **verified**; 42236 (42236 / 0); checks PASS; indigenous WARNING: no imported cases reported |
| Kerala | **verified**; 439 (1 / 438); checks PASS; indigenous WARNING: almost all imported | **verified**; 569 (6 / 563); checks PASS; indigenous WARNING: almost all imported | **verified**; 954 (21 / 933); checks PASS; indigenous WARNING: almost all imported | **verified**; 1144 (27 / 1117); checks PASS; indigenous WARNING: almost all imported |
| Karnataka | **verified**; 289 (206 / 83); checks PASS | **verified**; 275 (117 / 158); checks PASS | **verified**; 740 (245 / 495); checks PASS | **partial**; 694 (455 / 239); checks PASS/SOURCE_MISMATCH/PASS; indigenous WARNING: split not reliable: district rows 450/244, printed state total 455/239 |
| Odisha | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS |
| Chhattisgarh | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS |
| Gujarat | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS |
| Mizoram | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS |
| Tripura | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS | **verified**; checks PASS |

Warnings that stay on the layer titles:

- Maharashtra 2024, indigenous layer: "split not reliable".
- Jharkhand 2022, indigenous layer: "no imported cases reported".
- Jharkhand 2023, indigenous layer: "no imported cases reported".
- Jharkhand 2024, indigenous layer: "no imported cases reported".
- Jharkhand 2025, indigenous layer: "no imported cases reported".
- Kerala 2022, indigenous layer: "almost all imported".
- Kerala 2023, indigenous layer: "almost all imported".
- Kerala 2024, indigenous layer: "almost all imported".
- Kerala 2025, indigenous layer: "almost all imported".
- Karnataka 2025, indigenous layer: "split not reliable: district rows 450/244, printed state total 455/239".

A status describes the source values and the sum checks. A warning limits one layer only: the total-cases check of that state and year still passes. The maps are checked by script; the user's review in desktop QGIS is pending (`map_status` = `layers_built_pending_review`). Population flags, added source units and unallocated reporting units are in each layer's notes.

All four years (2022–2025) are shown for all ten observation states (release A). Kerala DHS 2024 is retained in `data/observations/kerala/` and in the bottom dengue and chikungunya group.

## 2. Models and national map - shown

| Product | Status | Honest reading |
| --- | --- | --- |
| National district malaria map 2022–2025 (36 states/UTs, 682 map units) | **partial** | Pooled national colour scale over all mapped states and 2022–2025 (`maps/interactive/national/india-district-malaria.geojson`). Census 2011 fallback or split-district group check used where NCVBDC population failed (`api_basis_<year>`). Open at start on 2025 API. |
| Six state models, malaria suitability 2023 (Himachal Pradesh, Bihar, Haryana, Punjab, Rajasthan, Uttarakhand) | **partial** | The calculation is checked (native-pixel and district-join checks in `tests/check_qgis_atlas.py`). The method is the old one and was not corrected (decision, 12 November 2026). The score is relative environmental suitability. It is not a tested predictor of cases. Scores are not comparable between states. |
| Jharkhand malaria pilot 2022-2025, old and corrected method (run `Jharkhand-malaria-pilot-20261114T190523456091Z`) | **partial** | The calculation is checked. Selection (2022 and 2023 only, written 2026-11-14T19:08:45Z before 2024 and 2025 were opened): mean rank correlation with the reported API: OLD +0.073, C+ +0.014, C- +0.014. The rule selected OLD. The corrected score shown here is C+. C+ and C- rank the districts identically, so the pilot cannot say which population direction is right. Hold-out result 2024, rank correlation with the reported API (95% interval, 24 districts): old method +0.01 (-0.45 to +0.41); corrected method +0.23 (-0.22 to +0.61); last year's API alone +0.94 (+0.82 to +0.98). After last year's API is removed: old +0.34 (-0.11 to +0.65); corrected +0.47 (-0.02 to +0.70). Hold-out result 2025, rank correlation with the reported API (95% interval, 24 districts): old method +0.08 (-0.39 to +0.52); corrected method +0.07 (-0.39 to +0.52); last year's API alone +0.95 (+0.83 to +0.99). After last year's API is removed: old +0.24 (-0.27 to +0.57); corrected +0.24 (-0.26 to +0.56). Reading: neither score ranks the districts like the reported malaria rates. Every score interval includes zero. Last year's API is a far better guide. Weak results are shown as they are. |
| Madhya Pradesh malaria pilot, version 1, 2022-2025, old and corrected method (run `MadhyaPradesh-malaria-pilot-20261115T095405089855Z`) | **partial** | Label: Jharkhand weights, not justified for Madhya Pradesh (version 1). The calculation is checked. Selection (2022 and 2023 only, written 2026-11-15T10:00:03Z before 2024 and 2025 were opened): mean rank correlation with the reported API: OLD +0.310, C+ -0.015. The rule selected OLD. The corrected score shown here is C+. C- (reversed population) was not run, so this run does not test the population direction. Hold-out result 2024, rank correlation with the reported API (95% interval, 50 districts): old method +0.31 (+0.03 to +0.54); corrected method +0.11 (-0.20 to +0.39); last year's API alone +0.82 (+0.67 to +0.92). After last year's API is removed: old +0.09 (-0.27 to +0.40); corrected +0.04 (-0.25 to +0.30). Hold-out result 2025, rank correlation with the reported API (95% interval, 50 districts): old method +0.03 (-0.27 to +0.31); corrected method +0.10 (-0.22 to +0.38); last year's API alone +0.70 (+0.52 to +0.83). After last year's API is removed: old -0.18 (-0.41 to +0.08); corrected -0.07 (-0.34 to +0.21). Reading: an interval that includes zero shows no clear link; an interval below zero means that districts with a higher score reported less malaria. Old method: in 2024 the interval is above zero, but the link is weak (+0.31), in 2025 the interval includes zero. Corrected method: in 2024 the interval includes zero, in 2025 the interval includes zero. After last year's API is removed, no interval excludes zero: no score adds detectable information to last year's API. Last year's API is a better guide than either score in both years (the interval of the difference is below zero). The score is not a tested predictor of cases. Results are shown as they are. Label: Jharkhand weights, not justified for Madhya Pradesh (version 1). |
| India, malaria counts by state 2022–2023 (local workbook) | **partial** | Raw counts from `All Diseases.xlsx`. The source records are not validated. No rates. Off by default. |
| Maharashtra, Karnataka and Kerala suitability models (version 1) | **partial** | Checked V1 OLD rasters and district means cover 2022–2025. V2-H layers are in the V2-H group below. |
| V2-H malaria habitat suitability, 2022–2025 (Madhya Pradesh, Jharkhand, Maharashtra, Karnataka, Kerala, Odisha, Chhattisgarh) | **partial** | Rebuilt under rule N1 (`runs/v2h-2026-11-29/`). Selected on Madhya Pradesh and Jharkhand 2022–2023 development data after the version 1 hold-out result was seen (`docs/planning/checks/v2-freeze-2026-11-29/selection.json`). Transfer and hold-out results are in `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md` and `docs/planning/checks/mhka_2026-11-29/evaluate_output.txt`: V2-H beat version 1 in Odisha and Chhattisgarh, showed no gain in Maharashtra and Karnataka, and last year's rate beat V2-H everywhere. Relative environmental suitability, not a forecast of cases. |
| V2-H, 7 more states, 2022–2025 (Uttar Pradesh, Bihar, Rajasthan, Haryana, Punjab, Himachal Pradesh, Uttarakhand) | **partial** | The frozen V2-H method applied by the area tool (`runs/area-shared/`, `maps/interactive/malaria-v2h-more/`). Not part of the hold-out test. A descriptive 2023 comparison (`docs/planning/checks/b16_six_2026-12-09/RESULT.md`) found last year's rate better than V2-H in all five of these states with enough cases. Relative environmental suitability, not a forecast of cases. Their outlook (2022–2025 mean and spread, no backtest) is in its own group below the outlook. |
| Next year: suitability outlook (7 V2-H states, 2022–2025) | **partial** | Mean V2-H score of 2022–2025 plus standard deviation (`0` to `0.08` scale). Climatology of 2022–2025, not a weather forecast and not a forecast of cases; climate of the next year is not used (`docs/predictor/OUTLOOK.md`). |
| Next year: 2026 malaria forecast (16 states, persistence) | **partial** | Persistence of 2025 API (`B0`) plus an empirical 80% uncertainty range from pooled one-year log changes; 64 excluded map units appear separately (8 unallocated Rajasthan units have no polygon). Not a model of mosquitoes; population is 2025 NCVBDC, not projected. In the backtest (`docs/predictor/FORECAST.md`), calibration is poor in Chhattisgarh, Odisha, Jharkhand, Mizoram and Tripura. |

## 3. Dengue and chikungunya 2024 - off at start (bottom group)

| State | Dengue | Chikungunya |
| --- | --- | --- |
| Maharashtra | partial | partial |
| Madhya Pradesh | needs_source | needs_source |
| Jharkhand | needs_source | needs_source |
| Kerala | verified | verified |
| Karnataka | needs_source | needs_source |
| Odisha | out_of_scope | out_of_scope |
| Chhattisgarh | out_of_scope | out_of_scope |
| Gujarat | out_of_scope | out_of_scope |
| Mizoram | out_of_scope | out_of_scope |
| Tripura | out_of_scope | out_of_scope |

The Kerala 2024 layers (verified) and the India dengue and chikungunya count layers sit in the bottom `Dengue and chikungunya` group of `maps/interactive/india-mosquito-atlas.qgz` (off at start). Maharashtra is partial: a source is local but not parsed. No acquisition work continues.

## 4. Method notes

- Reported cases: NCVBDC annual malaria reports 2022-2025. API = total cases per 1,000 of the NCVBDC population of the same row and year. New districts and corporations are added to their old parent district; a count is never split. A missing value is not zero. Evidence: `data/observations/crosswalk/README.md`, `data/observations/malaria_ncvbdc_2025_notes.md`, `docs/planning/DECISIONS.md`.
- Six state models: nine fuzzy layers with AHP weights, 2023. `MODEL_OVERVIEW.md`, `RUNNING.md`, `docs/diagnostics/DIAG-01.md`.
- Jharkhand pilot: `docs/methods/jharkhand_malaria_method.md` (approved 14 November 2026) and `states/Jharkhand/results/malaria-pilot/RUN_NOTES.md`.
- Madhya Pradesh version 1: the Jharkhand method without change (`docs/planning/DECISIONS.md`, 15 November 2026). Its weights are not justified for Madhya Pradesh. `states/Madhya Pradesh/results/malaria-pilot/RUN_NOTES.md`.
- Rebuild and check: `/usr/bin/python scripts/build_qgis_atlas.py`, then `/usr/bin/python tests/check_qgis_atlas.py`.
