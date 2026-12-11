# Existing project data audit — 7 November 2026

This is an internal data audit. It compares files in this workspace with the annual report files already supplied. It does not certify those reports against live official records. No source data, model output or QGIS viewer was changed during this audit. Only audit files and temporary logs were written.

## Decision

UP has enough files to reproduce its historical AHP calculation. It cannot yet be described as a complete, checked state dataset. The six regenerated models also need data-quality work before they can be described as validated disease-risk maps.

## Confirmed national workbook error

In `data/disease-reports/All Diseases.xlsx`, the 2024 population column in both Dengue and Chikungunya equals the Malaria 2024 case-count column for all 36 states/UTs. These are 72 incorrect population assignments. Population-based 2024 rates, their averages, weighted summaries and trends must be recalculated after population is verified. Earlier exported indicator maps may be affected. The new interactive atlas uses raw case counts and avoids these incorrect denominators.

The dengue case values agree with the supplied `dengue.xlsx` where state names match. Agreement between local files does not establish reporting completeness. Chikungunya source counts were not all independently checked against the image-only PDF.

Missing case records are preserved as missing:

- Chikungunya, Nagaland, 2022
- Chikungunya, Ladakh, 2022
- Chikungunya, Ladakh, 2023
- Chikungunya, Ladakh, 2024
- Dengue, Ladakh, 2022
- Dengue, Ladakh, 2023
- Dengue, Ladakh, 2024

## Uttar Pradesh

### Files and calculations that pass

- The processed input set contains all nine criteria for each of 2022, 2023 and 2024: six annual criteria and three static criteria. This is 21 distinct processed input files.
- Six historical suitability rasters exist: three AHP outputs and three other suitability outputs.
- There are 75 unique district rows with no missing district mean values in the principal suitability CSV. All three district GeoPackages also contain 75 features.
- The existing AHP rasters agree with the specified legacy AHP weighted formula across all common valid cells, with maximum absolute differences below 3e-8.
- District mean values in the principal CSV agree with the corresponding stored zonal GeoPackages within the CSV rounding precision.
- `UP_Malaria_Corrected.csv` agrees with the combined government workbook for all 75 district case and test records in all three years. Its API and IR values agree with recalculation within rounding precision.
- The UP final QGIS project loaded with nine valid layers in the previous inspection. Valid paths do not establish that its joined case table is correct.

### Unresolved errors and gaps

1. `tables/UP_Malaria_Consolidated.csv` swaps the 2022 and 2024 case columns relative to the source workbook and annual-report year labels. The opposite-year columns match in all 75 rows. Because three districts have equal counts in the two years, 72 district values differ numerically in each affected year. The 2023 case values match. The older QGIS final project and optimizer still refer to this older CSV.
2. The stored `UP_Validation_Merged.csv` uses different suitability values from the principal district CSV: 74 rows differ for 2022, 74 for 2023 and 75 for 2024. These are different stored result versions; their lineage must be resolved before mixing tables.
3. The optional optimized workflow has conflicting weights. The QGIS script weights sum to 1.0198 and differ from the saved final optimized weights for all nine criteria. The saved final weights sum to 1.0. No matching named `UP_Suitability_OPT_*` or `*FIXED*` raster was found. These are unresolved optional workflow settings, not proof that the checked AHP rasters use those bad weights.
4. The district GeoPackages contain embedded old disease fields named `up_malar*`; every value in those fields is NULL across all 75 features. These fields must not be used as disease observations. The separate corrected statistical script does its own table join.
5. IR labels are inconsistent between older tables and scripts. The old consolidated table uses a population-based rate. The corrected script defines IR as cases per 1,000 tests. Both denominator and scale must be stated.

### UP spatial coverage

Percentages below count cell centers inside the supplied district polygons on the existing 1 km projected LST grid. They are not a survey of exact land area.

| Year | Complete input coverage | Cases in corrected workbook | Districts |
| --- | ---: | ---: | ---: |
| 2022 | 75.8% | 7,039 | 75 |
| 2023 | 76.2% | 13,603 | 75 |
| 2024 | 75.8% | 13,477 | 75 |

About 24% of UP grid cells lack at least one required input. The population layer covers about 80.6%; several satellite/water layers cover about 93%. The combined requirement reduces usable coverage to about 76%. In 2024, Sonbhadra has about 41.6% valid cells, Ballia 55.2%, Jhansi 55.2%, and Kushinagar 56.0%. A district mean exists even where many cells are missing.

The existing AHP output mask matches the common valid input mask; there is no evidence here of the specific NaN-as-zero problem found earlier in the six-state QGIS workflow. Determine whether these UP gaps are intended exclusions, lost zero-population cells, source NoData, or clipping/reprojection loss. Do not fill them automatically with zero.

### UP statistical comparison

The existing corrected comparison script matched 75 districts in each year. Its Spearman association against cases per 1,000 tested was -0.3198 (p=0.0052) for 2022, +0.2486 (p=0.0315) for 2023, and +0.0453 (p=0.6998) for 2024. This inconsistent direction and strength needs investigation. It is not independent predictive validation. The 2024 source totals include three non-indigenous cases; the six-state comparison uses indigenous cases. These definitions must be aligned before cross-state comparison.

## Six supported states

For all six states, the selected population, BSC, RDT, indigenous and total case fields match the supplied 2023 annual report. No missing numeric value, duplicate government district name, basic case/testing arithmetic error, or discrepancy between district sums and printed state totals was found in these checks. Government-table agreement with its source does not prove that the source population is correct.

| State | Boundary / government districts | Usable model cells | Indigenous / all cases | Association with cases per 1,000 collected tests |
| --- | ---: | ---: | ---: | --- |
| Himachal Pradesh | 12 / 12 | 96.5% | 2 / 23 | rho=+0.400, p=0.223, n=11 |
| Bihar | 38 / 38 | 93.5% | 1234 / 1257 | rho=+0.228, p=0.169, n=38 |
| Haryana | 22 / 22 | 97.9% | 85 / 85 | rho=-0.351, p=0.109, n=22 |
| Punjab | 22 / 23 | 97.8% | 44 / 75 | rho=-0.229, p=0.306, n=22 |
| Rajasthan | 33 / 33 | 99.1% | 2263 / 2263 | rho=-0.424, p=0.014, n=33 |
| Uttarakhand | 13 / 13 | 96.2% | 24 / 24 | rho=+0.597, p=0.031, n=13 |

### Himachal Pradesh

- The supplied report has only two indigenous cases, both in Una; it also has 21 imported cases. These are different measures.
- Lahul And Spiti has zero recorded tests. Its testing-based rate is undefined. The current comparison excludes that one rate; it does not turn it into zero.
- The supplied annual reports contain large population changes. Kinnaur falls from 84,000 in 2022 to 8,000 in 2023; Lahul And Spiti from 32,000 to 1,000; Solan from 652,000 to 123,000. The local state spreadsheet agrees with the 2023 report. These are source-level anomalies that require independent population verification, not guessed digit repairs.
- Collected samples and examined samples differ in nine district rows. State totals are 297,985 collected-plus-RDT versus 274,839 examined-plus-RDT. The six-state code uses collected-plus-RDT and labels it tested. That definition should be resolved before reporting a test-based rate or ABER.

### Punjab

- The government sheet has 23 districts and the boundary file has 22. Malerkotla has no distinct polygon or matched model row.
- Its government record has population 450,000, 43,683 collected tests and zero indigenous cases. Excluding a zero-case district changes the sample and denominators even when the indigenous case sum stays unchanged.
- Its territory may be included in an older Sangrur polygon. Confirm that geography before choosing updated polygons or aggregating health records to older units. Do not merely rename one district to another.

### Bihar

- The 38 districts match the 2023 source and boundary names after explicit aliases. No new district case transcription error was found.
- Only 93.5% of state grid cells have complete inputs. Khagaria has 76.9% and Darbhanga 78.7%. The population raster is the largest source of missing cells.
- The model association is weak and not statistically significant. Its population-based association has a different sign from its testing-based association. This is a model evaluation issue, not proof of a copying error.

### Haryana

- All 22 districts match the supplied 2023 report. No new district case transcription or state-total arithmetic discrepancy was found.
- Usable grid coverage is about 97.9%. The association with recorded disease rates is negative and not statistically significant. These results do not support presenting the score as an established infection-risk predictor.

### Rajasthan

- The 33 districts agree with the reporting geography in the supplied annual report. That does not establish compatibility with a different year or district scheme.
- The score has a negative association with observed rates (rho about -0.424 against the collected-test rate). This is opposite to the expected positive direction for a claimed risk-ranking score. Investigate model assumptions and inputs; do not reverse the scale merely to improve agreement.
- The supplied annual report population for Baran changes from 195,000 in 2022 to 1,512,000 in 2023. That discontinuity needs source review if making a time comparison. It does not, by itself, establish which year value is wrong.

### Uttarakhand

- All 13 districts match; the Udham/Udam spelling difference was already mapped explicitly. Selected hardcoded government values exactly agree with its workbook.
- There are only 24 indigenous cases, in four districts. The positive association is based on a small, sparse dataset and is not independent validation.
- Complete input coverage is about 96.2%; Uttar Kashi has about 85.1%.

## Issues already corrected versus unresolved

The six-state QGIS calculation now uses explicit finite-value masks and aligned rasters. It no longer creates scores from missing inputs treated as zero. This does not restore the missing source cells. Older runs, historical exports and original workbook values remain in the project and may still contain earlier issues.

The six-state calculation checks passed 25 independently sampled native pixels per state and complete output mask checks. Those are calculation checks. They do not check every epidemiological denominator, administrative unit or source-data revision.

## Model interpretation and provenance

- These are mainly malaria environmental suitability models. They are not detailed dengue or chikungunya models. Raw state case maps for those diseases are a separate product.
- AHP matrix consistency only measures consistency of the chosen judgments. It does not validate those judgments against disease.
- State-specific weights and UP criteria differ. Scores are not calibrated for numerical risk comparisons between states.
- The optional optimization scripts select weights using observed disease data. Reusing those same records for evaluation does not provide an independent performance estimate.
- The original raw remote-sensing acquisitions, exact compositing dates, masks and fuzzy membership functions have not been independently checked in this audit. A filename ending in 2023 is not sufficient proof of acquisition year or ecological suitability.
- Geometry checks found no empty, missing or invalid district polygons in the seven datasets. Valid geometry alone does not establish the correct boundary date.

## Correction order

1. Choose disease definitions, analysis years, denominators and geographic units.
2. Stop using the old UP year-swapped table and resolve the inconsistent result versions. Preserve originals; write reviewed corrections separately.
3. Verify population data, then repair the national dengue/chikungunya denominators and recompute their derived indicators.
4. Reconcile Punjab Malerkotla/Sangrur geography and records.
5. Investigate source NoData and quantify coverage for every district. Document deliberate masks; recover genuinely missing data where possible.
6. Resolve collected versus examined test denominators and imported versus indigenous case definitions.
7. Regenerate dependent tables and maps. Then evaluate models on an independent year or area.

## Evidence and reproducibility limits

The accompanying JSON stores source-sheet comparisons, totals, per-input coverage, per-district coverage, model statistics, population discontinuities, UP formula errors and table differences. Temporary audit scripts/logs are in `/tmp/sop_internal_audit.py`, `/tmp/sop_audit_up.py` and `.cache/data-audit/`. The scripts read local sources; do not treat them as external source validation.

- `2026-11-07-existing-data.json` — detailed measured results.
- `data/disease-reports/Malaria-AnnualReport-2022.xlsx` and `Malaria-AnnualReport-2023.xlsx` — supplied annual-report tables.
- `data/disease-reports/Malaria-AnnualReport-2023.pdf` — supplied report corroborates the HP values.
- `data/disease-reports/Malaria-Annual-Report-2024.pdf` — supplied report corroborates UP 2024 case records.
- `.cache/up-audit/validation-readonly.log` — output of the existing UP corrected statistical comparison.
