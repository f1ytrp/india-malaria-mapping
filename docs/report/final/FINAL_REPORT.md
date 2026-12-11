<div class="titlepage">
<h1>District-Level Malaria Mapping, Environmental Suitability and Forecasting for India, 2022–2025</h1>
<p class="sub">Work report: from a seven-state suitability study to a validated all-India district system</p>
<p><strong>Muskan Vikas Bhagotra</strong> (2024B1A10784P)</p>
<p><strong>Aaditya R Nair</strong> (2024B1AB0755P)</p>
<p>MSc. Biological Sciences</p>
<p>Birla Institute of Technology and Science (BITS) Pilani, Pilani, Rajasthan, India</p>
<p style="margin-top:22pt">Supervisor: <strong>Prof. Vishal Saxena</strong></p>
<p style="margin-top:22pt">Submitted 11 December 2026</p>
<p style="margin-top:30pt; font-size:9.5pt; color:#444">Builds on the earlier project of Tarun Pillai and Samarth Lonar (Mosquito Ecological Suitability Mapping, North Indian States, 2023), whose material is described in Sections 2.3 and 3.2.</p>
</div>

<div class="pb"></div>

## Contents

1. Background of the work
2. Introduction (including the details received from Tarun and Samarth, Section 2.3)
3. Methods followed, step by step (Steps 1–22)
4. Software, data sets and tools used, with URLs
5. Results (all images generated)
6. Discussion
7. Conclusion and future prospects
8. References
- Appendix A. District malaria atlas of all 36 states and union territories
- Appendix B. Result files submitted with this report
- Appendix C. Decision log

**How to read this report.** Every number is copied from a file that a command printed. The file path follows the number in square brackets. The full source table for the project report is `docs/report/REPORT_SOURCES.md`. The numbers new in this report are in `docs/planning/checks/final_report_2026-12-11/` (`headline_numbers.txt`, `fig7_output.txt`, `received_quotes.txt`, `received_inventory.txt`, `versions.txt`). "T&S" means Tarun Pillai and Samarth Lonar.

### Key results at a glance

<div class="keybox">

- **Scale.** The earlier work had district malaria maps for 7 states and 1 year (9 state-years in all). This work maps **all 36 states and union territories, 682 district map units, 2022 to 2025: 144 state-years, 16 times more** [`docs/planning/checks/final_report_2026-12-11/headline_numbers.txt`].
- **Ranking districts by reported malaria, earlier method against this project.** Across eleven state comparisons, the earlier nine-layer fuzzy-AHP method had a mean Spearman rho of **−0.012**, which is no agreement with the reported district rates. This project's forecast method reached **+0.748** and was better in **11 of 11** states. Our new environmental score, V2-H, reached +0.194 and was better than the earlier method in 7 of 11 [`headline_numbers.txt`, Part 3].
- **Same districts, same year (2023), seven T&S states.** Earlier model mean rho −0.014. Our forecast method +0.694, better in all 7, with its 95% interval above zero in all 5 states with enough cases [`headline_numbers.txt`, Part 1].
- **New environmental model on unseen states.** In Odisha and Chhattisgarh, V2-H improved on the earlier pipeline by **+1.056** (95% interval +0.66 to +1.34) and **+0.993** (+0.32 to +1.48) in rho. Over four test states, the mean rho was +0.485 against −0.008 [`headline_numbers.txt`, Part 2].
- **A forecast where there was none.** Run as if made a year in advance, the forecast method ranked 408 districts in 16 states with a pooled rho of **+0.84 (2024) and +0.83 (2025)**, and its 80% range held the actual national total in both years [`docs/planning/checks/b18_2026-12-09/proxy_output.txt`].
- **Rigour.** Data were checked against printed totals in every build. A data error in the received Uttar Pradesh table was found and repaired. Methods were frozen with SHA-256 hashes of 180 files before testing. The project has **287 automated tests** (the earlier work had 8), and a second computer reproduced the results within 1.2 × 10⁻¹³.

</div>

## 1. Background of the work

Malaria remains one of India's main vector-borne diseases. The National Centre for Vector Borne Diseases Control (NCVBDC) publishes an annual malaria report with one row per reporting unit (district, municipal corporation or project unit). Each row gives the population, the blood smears examined, and the total, indigenous and imported cases. These tables are the only public, nationally consistent district-level malaria data in India. They are published as Excel and PDF files and are not ready to map.

This project continues an earlier project in the same laboratory. In 2025–26, Tarun Pillai and Samarth Lonar built a "Mosquito Ecological Suitability Mapping" study for North Indian states under Prof. Vishal Saxena. Their study, which they handed over to us as an archive (Section 2.3), had two parts:

1. **State-level disease maps** of malaria, dengue and chikungunya for 2022–2024: the average incidence rate, a population-weighted incidence rate and the trend. They were mapped at state level "as dengue and chikungunya data were unavailable at the district level" [`received_quotes.txt`, 4-2 SOP.pdf line 26].
2. **District suitability models for 2023** in North Indian states. Nine satellite layers were normalised with fuzzy membership functions, combined with weights from the Analytic Hierarchy Process (AHP), and validated against the 2023 district malaria rates. The material describes "8 North Indian States 9 Ecological Layers 20+ Literature Sources 275 Districts Mapped" [`received_quotes.txt`, presentation slide 2]. The study year was 2023 [`received_quotes.txt`, MCE report line 5].

Our task was to take this work further: extend it to all of India, check the data, test whether environmental suitability explains where malaria is reported, and produce a usable forecast. This report describes what we received, every step we followed, the software used and all the results, including the comparison with the earlier models.

## 2. Introduction

### 2.1 Malaria in India and why district maps matter

Malaria control in India is planned and funded by district. Spraying, bed nets, testing and treatment are allocated to districts, so programme managers need to know which districts carry the burden and which may carry it next year. A state average hides most of this: within one state, the district rate can differ by a factor of a thousand. In Odisha in 2023, for example, the API classes run from above 0 to 0.04 up to above 1.1 to 8.9 cases per 1,000 people (Appendix A, Odisha map). Our national 2025 map shows Bijapur (Chhattisgarh) at 30.56 and Lawngtlai (Mizoram) at 30.01 cases per 1,000 people [`docs/planning/checks/demo_national_2026-12-06/national_2025_facts.txt`]. Many districts reported 0 cases.

The annual parasite incidence (API) is the standard measure: cases per 1,000 population per year. "Indigenous API" counts only cases infected inside the district. Imported cases are infections acquired elsewhere and say little about local transmission.

### 2.2 Two kinds of map: what was reported, and where the environment is suitable

Two different maps are often confused:

- An **observation map** shows reported cases or API by district and year.
- A **suitability map** shows where climate, water, vegetation and settlement favour the *Anopheles* mosquito and the parasite.

A suitable district may report few cases because of good control, and a less suitable district may report many because of imported infection or forest work. So a suitability map must be tested against the reported data before it is used to rank districts. The test must also use data that the model did not see while it was built. The earlier work validated its maps on the same year (2023) that was used to choose and tune the weights. This project adds tests on states and years that were not used to build the method.

### 2.3 Details received from Tarun and Samarth

The T&S material was handed over as an archive, `BIO SOP.zip`. The repository also holds their 2023 state models, which the owner committed on 6 November 2026 (`maps/multi-state/`, `docs/baseline/`). Table 1 lists what was received [`received_inventory.txt`].

Table 1. Material received from Tarun Pillai and Samarth Lonar.

| Item | Content | Location in the archive |
|---|---|---|
| Standard operating procedure (SOP) | State-level indicators for malaria, dengue, chikungunya and filariasis 2022–2024: average incidence rate (IR_AV), population-weighted rate (IR_WE), trend, SD, CV%, CAGR, share of national cases; quantile classes; a literature review of 14 papers; a project proposal for a fuzzy multi-criteria suitability framework | `bio 4-2/4-2 SOP.pdf` (27 pages) |
| Final state-level maps | Malaria IR_AV, IR_WE and trend; dengue and chikungunya IR_AV | `bio 4-2/FINAL MAPS/MAL_IR_*.pdf`, `4-2 Bio SOP/DEN_IR_AV.png`, `CHI_IR_AV.png` |
| Suitability models, 2023 | QGIS projects, fuzzy layer rasters, suitability rasters and district result tables for Bihar, Haryana, Himachal Pradesh, Punjab, Rajasthan, Uttarakhand and Uttar Pradesh (also a Delhi folder) | `4-2 Bio SOP/<State>/`: 10 suitability rasters `*_Suitability_AHP_2023.tif`, 7 `*ByDistrict*.csv`, 10 QGIS projects, 147 GeoTIFF files in all |
| Methodology reports | "Malaria Ecological Suitability Mapping — Multi-Criteria Evaluation — North India States, v2" (layers, AHP weights, pipeline, validation); Google Earth Engine methodology; UP methodology and validation reports; a 12-page report; a GIS report | `4-2 Bio SOP/Rajasthan/Malaria_MCE_Methodology_Report.docx`, `bio 4-2/GEE_Methodology (1).docx`, `bio 4-2/UP_*.docx`, `bio 4-2/misc+docs/` (14 Word documents in all) |
| Presentation | 19-slide presentation of the North India study | `bio 4-2/misc+docs/Malaria_MCE_Presentation.pptx` (3 presentations in all) |
| Code | Pipeline scripts: GEE export, AHP weights, QGIS weighted overlay, zonal statistics, Spearman validation, weight optimisation | `4-2 Bio SOP/pipeline_scripts/` and others (24 Python scripts) |
| Raw data | NCVBDC malaria annual reports 2022, 2023 and 2024 (Excel and PDF), dengue and chikungunya tables, a UP government malaria workbook | `bio 4-2/raw data/` (12 files) |
| Literature | Papers on malaria ecology, remote sensing and risk mapping | `papers/`, `PAPERS/`, `bio 4-2/papers/` (74 PDF files, some duplicated) |
| Boundaries | India district and state shapefiles | `bio 4-2/india district file/`, `bio 4-2/shp in/` |

**The T&S suitability method.** Their pipeline had six steps [`received_quotes.txt`, MCE report lines 224–229]:

1. GEE export: 9 fuzzy-normalised rasters per state.
2. AHP weight derivation: eigenvector weights and a consistency ratio (CR) below 0.10.
3. Weighted overlay in the QGIS Raster Calculator.
4. Zonal statistics: the district mean suitability.
5. Spearman validation against the NVBDCP district records.
6. Weight optimisation by differential evolution, as a robustness check.

The nine layers were rainfall (CHIRPS), distance to water (JRC), land surface temperature (MODIS), NDVI and NDMI (Sentinel-2 or Landsat), population density (WorldPop), water proximity (JRC), elevation (SRTM) and seasonal water (JRC, 1–6 months per year). The fuzzy functions included a trapezoid for land surface temperature (0 below 18 °C, 1 from 22 to 30 °C, 0 above 35 °C) and a linear ramp for NDVI from 0.1 to 0.7. Their software was "Google Earth Engine (GEE), QGIS 3.4, Python 3.x (NumPy, SciPy, pandas)" [`received_quotes.txt`, MCE report line 231].

Table 2. State AHP weights received from T&S (percent; "Sarkar 2019" is the national reference they compared with).

| Criterion | UP | Uttarakhand | Punjab | Haryana | Bihar | Rajasthan | Sarkar 2019 |
|---|---|---|---|---|---|---|---|
| Rain | 6.5 | 4.9 | 7.4 | 7.8 | 4.9 | 7.3 | 15.0 |
| WaterDist | 11.2 | 9.1 | 21.5 | 14.4 | 4.9 | 12.8 | 10.0 |
| LST | 6.5 | 4.9 | 7.4 | 7.8 | 4.3 | 7.3 | 15.0 |
| NDVI | 18.8 | 15.2 | 7.4 | 7.8 | 16.5 | 4.0 | 10.0 |
| NDMI | 18.8 | 15.2 | 7.4 | 7.8 | 16.5 | 4.0 | 5.0 |
| PopDensity | 18.8 | 9.1 | 12.7 | 14.4 | 18.6 | 12.8 | 10.0 |
| WaterProx_JRC | 6.5 | 5.5 | 12.7 | 14.4 | 16.5 | 22.3 | 5.0 |
| Elevation | 1.9 | 27.1 | 2.1 | 2.0 | 9.0 | 7.3 | 5.0 |
| SeasonalWater | 11.2 | 9.1 | 21.5 | 23.8 | 8.8 | 22.3 | — |
| CR | 0.011 | 0.006 | 0.011 | 0.007 | 0.005 | 0.003 | 0.09 |

Source: [`received_quotes.txt`, presentation slide 10].

**The T&S results.** Table 3 gives their own validation of the 2023 suitability against the 2023 district rates. Their outcome was the "Indigenous Rate (IR, cases per 1000 tested)" [`received_quotes.txt`, MCE report line 231].

Table 3. Validation reported by T&S (2023, same year as the model).

| State | Districts | Cases (2023) | rho (AHP) | p-value | rho after weight optimisation |
|---|---|---|---|---|---|
| Uttarakhand | 13 | 24 | +0.597 | 0.031 | +0.819 |
| Uttar Pradesh (v2) | 75 | 9,918 | +0.289 | 0.012 | +0.385 |
| Bihar | 38 | 1,234 | +0.228 | 0.169 | +0.346 |
| Punjab | 22 | 44 | −0.243 | 0.274 | +0.252 |
| Haryana | 22 | 85 | −0.358 | 0.097 | +0.114 |
| Rajasthan | 33 | 2,263 | −0.427 | 0.017 | −0.050 |
| Himachal Pradesh | 12 | 2 | +0.393 | 0.206 | +0.400 |

Source: [`received_quotes.txt`, presentation slide 14].

T&S judged two states significant (Uttarakhand and Uttar Pradesh), and three negative or not significant, which they explained by near-elimination (Punjab, Haryana), *An. stephensi* invasion (Rajasthan) and bimodal ecology (Bihar). They wrote that the Uttarakhand optimisation gain "is not meaningful" because "the optimizer can always find spurious weight combinations" [`received_quotes.txt`, MCE report line 373]. For Uttar Pradesh, their separate validation note gave rho against API of −0.3759 (2022), +0.3056 (2023) and −0.0132 (2024) [`received_quotes.txt`, UP_Validation_Methodology.docx].

Figures 1 to 3 show their state-level maps and one of their 2023 comparison maps.

![Figure 1](figures/received/MAL_IR_AV.png)

<p class="cap">Figure 1 (received, T&S). Malaria average incidence rate by state, 2022–2024, quantile classes. One value per state: the district pattern inside each state is not visible. Source: <code>bio 4-2/FINAL MAPS/MAL_IR_AV.pdf</code>, converted to an image with Poppler <code>pdftoppm</code>.</p>

<img class="half" src="figures/received/MAL_IR_WE.png"><img class="half" src="figures/received/MAL_IR_TREND.png">

<p class="cap">Figure 2 (received, T&S). Left: malaria population-weighted incidence rate by state. Right: malaria trend 2022–2024 by state. Source: <code>bio 4-2/FINAL MAPS/</code>.</p>

<img class="half" src="figures/received/DEN_IR_AV.png"><img class="half" src="figures/received/CHI_IR_AV.png">

<p class="cap">Figure 3 (received, T&S). Dengue (left) and chikungunya (right) average incidence rate by state, 2022–2024. These diseases were later left out of this project's scope by the owner's decision of 14 November 2026 (malaria only). Source: <code>4-2 Bio SOP/DEN_IR_AV.png</code>, <code>CHI_IR_AV.png</code>.</p>

![Figure 4](../../../maps/multi-state/Rajasthan_comparison_map.png)

<p class="cap">Figure 4 (received, T&S). Rajasthan 2023: their suitability score (left) against the reported API (right), rho −0.427. The model rates the south-east highest, while the cases are in the west. Source: <code>maps/multi-state/Rajasthan_comparison_map.png</code> (committed 6 November 2026).</p>

![Figure 5](../../baseline/suitability.png)

<p class="cap">Figure 5 (received model, regenerated). Himachal Pradesh 2023 suitability from the T&S AHP model, regenerated by the project from their source rasters. Source: <code>docs/baseline/suitability.png</code>.</p>

### 2.4 What our review of the received work found

The received work was a good start: it covered 7 states, used a documented layer set, and its AHP matrices were consistent (all CR below 0.02). Before building on it, we reviewed it. The repository audit of 7 November 2026 and our later checks found these gaps:

1. **District coverage.** District malaria maps existed for 7 states and one year (2023; 2022–2024 for Uttar Pradesh), 9 state-years in all. The national maps were at state level only [`docs/report/BEFORE_AFTER.md`, Table 1].
2. **Data error in the Uttar Pradesh table.** In `UP_Malaria_Consolidated.csv`, the 2022 column held the 2024 source values and the 2024 column held the 2022 values, in all 75 districts. We confirmed this against the NCVBDC workbooks and wrote a corrected copy (Step 4) [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T00:51Z]. The 2022 and 2024 rows of the received UP validation (Section 2.3) were computed from the swapped columns.
3. **No independent test.** The weights were chosen and the model was validated on the same year (2023). An optimiser then tuned weights on the same case data. The audit warned that this "can exaggerate performance" [`docs/report/BEFORE_AFTER.md`, Table 1, row "Test design"].
4. **Weak or reversed agreement.** In their own table, 3 of 7 states have a negative rho, and Rajasthan is reversed with p = 0.017 (Table 3).
5. **No forecast.** The work made no statement about next year.
6. **Reproducibility.** One test file with 8 tests; tools "were not available for an end-to-end run"; no freeze of the method before testing [`docs/report/BEFORE_AFTER.md`, Table 1].
7. **Unverified citations.** Four references behind the elevation thresholds of the old state models could not be confirmed to say what the code comment says [`docs/planning/S01_REVIEW.md`].

### 2.5 Aims of this work

1. Build checked district maps of malaria cases and API for **all of India, 2022 to 2025**, from the NCVBDC tables.
2. Rebuild the T&S method, then build a better environmental suitability score, and **test both on states and years they did not see**.
3. Find out what predicts next year's district malaria best, and publish a **2026 forecast** with an honest range.
4. Compare the new work with the T&S models **on the same districts and the same data**.
5. Make every step repeatable: saved outputs, frozen methods, automated tests and a tool that builds the same products for any state.

### 2.6 Summary of what improved

Table 4. The earlier work as handed over, and this work.

| Aspect | Earlier work (T&S, as handed over) | This work |
|---|---|---|
| District malaria maps | 7 states, 9 state-years | 36 states and UTs, 682 map units, 144 state-years (×16) |
| Years | 2023 (UP 2022–2024) | 2022, 2023, 2024 and 2025 |
| National map | State level | District level, one national colour scale |
| Data checks | One audit, 2023 only; UP year columns swapped | Every state-year checked against printed totals in every build; UP swap repaired |
| Boundary handling | Join by district name | Crosswalk with written rules (exact, rename, add into parent, union, unallocated) and a two-way check |
| Environmental model | Nine-layer fuzzy AHP, weights by judgement, tuned on the same cases | V2-H: monthly climate × habitat (forest-stream or built-up), no weight tuned on cases |
| Test design | Same-year validation | Selection on development states, freeze with SHA-256 hashes, then tests on other states and years |
| Mean rho, eleven state comparisons | −0.012 (earlier method) | +0.748 (forecast method); +0.194 (V2-H) |
| Forecast | None | 2026 forecast for 408 units in 16 states with an 80% range; backtest rho +0.84 and +0.83 |
| Hotspot statistics | None | Moran's I and LISA with false discovery rate control |
| Any-state tool | None | One command builds a state or district pack |
| Automated tests | 1 file, 8 tests | 24 files, 287 tests |
| Second computer | Not tried | Results agree within 1.2 × 10⁻¹³ |

Sources: [`docs/report/BEFORE_AFTER.md`; `docs/planning/checks/final_report_2026-12-11/headline_numbers.txt`; `docs/planning/checks/b12_2026-12-07/RESULT.md`].

<div class="pb"></div>

## 3. Methods followed, step by step

The work ran in 22 steps between 7 November and 11 December 2026. Two people worked in two Git lanes: Lane A (Aaditya R Nair, owner) held the Earth Engine exports, models and QGIS projects; Lane B (Muskan Vikas Bhagotra) held the observation tables, crosswalks, literature and independent checks [`docs/planning/TEAM_PLAN.md`]. Every step saved its command output in a dated folder under `docs/planning/checks/`, and every decision was written to `docs/planning/DECISIONS.md` with its date.

Table 5. The steps at a glance.

| Phase | Steps |
|---|---|
| A. Review and data | 1 Review the received work · 2 Collect sources · 3 Parse the NCVBDC tables · 4 Check totals and repair the UP table · 5 Crosswalk to boundaries · 6 Population denominators |
| B. Maps | 7 State and national observation maps in QGIS |
| C. Environmental models | 8 Earth Engine exports · 9 Version 1 (rebuild of the T&S method) · 10 Version 2 (V2-H) · 11 Selection and freeze · 12 Tests on other states |
| D. Prediction | 13 Predictor test · 14 2026 forecast · 15 Suitability outlook · 16 Hotspot statistics |
| E. Comparison and tools | 17 Literature review · 18 Earlier models against V2-H · 19 Forecast check on 2024 and 2025 · 20 Area map tool · 21 Tests, second computer and QGIS review · 22 Report figures |

### Step 1. Review of the received work

We read the T&S reports, presentation and scripts and listed their layers, functions, weights and results (Section 2.3). The repository audit of 7 November 2026 (`docs/audits/2026-11-07-*`) checked their data and code. The gaps found (Section 2.4) became the work plan, with one slice per task in `docs/planning/SLICES.csv`. The professor's questions were collected in `docs/planning/PROFESSOR_ISSUES.md`, and the owner answered them on 12 November 2026.

### Step 2. Collection of sources

- NCVBDC annual malaria reports 2022, 2023 and 2024 (Excel and PDF) and 2025 (PDF only) (`data/disease-reports/`).
- The district boundary file `data/boundaries/india-districts/output.shp` (693 polygons, WGS 84, mixed vintage, no provenance file) with its Census 2011 population field.
- Second sources for cross-checks: a Maharashtra Public Health Department note for 2021–2024, and the Kerala DHS report for 2024.
- Satellite and climate layers from Google Earth Engine (Step 8).

### Step 3. Parsing the NCVBDC tables

Python parsers read each state's district rows from the Excel sheets (openpyxl) and, for 2025, from the PDF with Poppler `pdftotext -layout`. Each parsed table keeps one row per reporting unit, disease, period and source. A blank cell means "not reported", never 0 [`data/observations/README.md`]. The parsers record the sheet and row of every value, and the 2025 PDF is identified by its SHA-256 hash. The Xpdf `pdftotext` of Git for Windows lays out the 2025 PDF differently and failed 154 of 155 rows in a check, so the parsers require Poppler [`docs/planning/HANDOFF_B.md`, B10 entry].

### Step 4. Checks against printed totals, and the UP repair

For every state and year, the sum of the unit rows is compared with the printed state total for total cases, indigenous cases, imported cases, tests and population. Across the batches, the 2022–2024 checks failed only where the source itself does not add up. Andaman and Nicobar 2023 is one example: the unit populations add to 397 against a printed 398. Tamil Nadu 2025 and Karnataka 2025 have splits that do not add up in the source; they were kept as printed and flagged [`docs/report/PROJECT_REPORT.md`, Section 3.2].

The Uttar Pradesh table from the earlier work was checked against the NCVBDC workbooks for all 75 districts. Its 2022 column equalled the 2024 source in 75 of 75 districts, and its 2024 column equalled the 2022 source in 75 of 75. A corrected copy was written; the original files were left unchanged and their hashes recorded [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T00:51Z].

### Step 5. The crosswalk from reporting units to polygons

Reporting units change over time (new districts, renamed districts, municipal corporations), while the boundary file is older. A crosswalk maps each reporting unit to polygons with one of five rules: `exact`, `rename`, `aggregate_up` (a new district is added into its old parent polygon), `union_polygons` and `unallocated`. A count is never split (decision D3). A two-way check runs for each state-year: every unit is mapped or unallocated with a reason, every polygon gets data or a reason, and totals are unchanged after units are added together [`data/observations/crosswalk/README.md`]. For example, the twelve-state batch has 451 rows: 294 exact, 99 renames, 54 aggregate-up rules and 4 union rules [`docs/planning/checks/rest_2026-12-01/crosswalk_output.txt`].

### Step 6. Population denominators (rule D5)

API needs a population. Rule D5 uses the NCVBDC population of the same row and year. It compares that population with the Census 2011 population of the same polygons. A ratio outside 0.9 to 1.6 in two or more years marks the rate as unvalidated. Where the Census value is missing, the NCVBDC population is used and noted. A group check of 14 old districts together with their split-off districts restored 55 district-years in Chhattisgarh, Gujarat and Tripura. In 2025, 625 units use the NCVBDC population as printed, 13 the NCVBDC population after the group check, and 42 the Census 2011 population [`docs/planning/checks/demo_national_2026-12-06/national_2025_facts.txt`].

### Step 7. Observation maps in QGIS

For each state-year, the builder writes a total-case layer and an indigenous-case layer with an API field and a warning text. A missing value is grey and a reported 0 is white. The national district map, now the top group of the single QGIS project `maps/interactive/india-mosquito-atlas.qgz` (the separate national project `india-district-malaria.qgz` was merged into it on 11 December), holds 8 measure layers (total cases and API, 2022 to 2025) with one colour scale for the whole country. A separate hatched layer shows the Jammu and Kashmir polygon that has no NCVBDC reporting unit. Maps were exported as PNG and PDF for every state (`maps/demonstration/`), and each layer was rendered and looked at before it was reported.

### Step 8. Earth Engine exports

Scripts in `scripts/gee/` export, for each state and year 2022–2025, 1 km rasters on a fixed grid. Monthly 2 m air temperature and humidity come from ERA5-Land; tree and built-up share from ESA WorldCover 2021; streams from MERIT Hydro (upstream area of 10 km² or more); population from WorldPop. The version 1 inputs are MODIS land surface temperature, NDVI and NDMI, JRC surface water, CHIRPS rainfall and SRTM elevation [`docs/methods/gee_export.md`]. The exports are run once per state in the Earth Engine Code Editor and downloaded from Google Drive.

### Step 9. Version 1: rebuilding the T&S method

To compare fairly, we rebuilt the T&S pipeline as "version 1". It uses the same nine criteria and the same fuzzy functions, scores each 1 km cell, and takes the district mean of the valid cells (Table 6). We first reproduced their Bihar 2023 layers: four of the nine layers were reproduced exactly or nearly, and four could not be reproduced from the available exports. The method file records this as uncertainty: "a reconstruction, not a replay" [`docs/methods/jharkhand_malaria_method.md`, sections 3.1 and 6]. The AHP weights were derived for the Jharkhand pilot: NDVI 0.162, NDMI 0.162, temperature 0.151, elevation 0.151, rain 0.103, WaterDist 0.087, WaterProx_JRC 0.087, PopDensity 0.049 and SeasonalWater 0.049 (CR 0.0066). This frozen version 1 was used in all later states [`docs/methods/jharkhand_malaria_method.md`, section 4; `docs/planning/DECISIONS.md`, 21 November 2026].

Table 6. Version 1 layers (the T&S criteria).

| Criterion | Input | Fuzzy function |
|---|---|---|
| Rain | June–September rain | linear, 0 to 1500 mm |
| Temperature | day land surface temperature | trapezoid 18, 22, 30, 35 °C |
| NDVI | MODIS NDVI | linear, 0.1 to 0.7 |
| NDMI | MODIS NDMI | linear, −1 to 1 |
| PopDensity | WorldPop 2020 | persons per cell / 2000 |
| Elevation | SRTM | 1 at 100 m or below, 0 at 800 m or above |
| WaterDist | distance to water | 1 − distance / 4903 m |
| WaterProx_JRC | distance to water | 1 − distance / 5000 m |
| SeasonalWater | seasonal water share | identity |

Source: [`docs/methods/jharkhand_malaria_method.md`, section 3.1].

### Step 10. Version 2: the V2-H habitat score

Version 1 had weaknesses: weights by judgement, day land surface temperature instead of air temperature, and an elevation function that scores forested plateaus lowest. Version 2 was written from the literature review and approved by the owner on 19 November 2026 [`docs/methods/malaria_method_v2.md`]. For each 1 km cell and year:

```
H_r   = (tree_share + stream_proximity) / 2        rural forest-stream habitat
H_u   = builtup_share                              urban habitat
C     = mean over 12 months of f_T(T_month) x f_RH(RH_month)    climate suitability
score = C x max(H_r, H_u)
```

- `f_T` is a trapezoid at 18, 24, 28 and 32 °C on monthly air temperature; `f_RH` is a trapezoid at 40, 55, 80 and 95% relative humidity, both from Sarkar et al. (2019) for *P. falciparum*.
- Stream proximity falls from 1 at the stream to 0 at 1000 m (from *An. minimus* breeding distances).
- No weight is tuned on case data.
- Rule N1 fills an empty climate cell inside a state from the nearest valid cell of the same state, up to 20 cells away.
- A district needs 90% valid area.

### Step 11. Selection and freeze

The choice between version 1 and V2-H was made on development data only: Madhya Pradesh and Jharkhand, 2022 and 2023. The rule takes the mean Spearman rho of the district score with the indigenous API over the four state-years. V2-H scored 0.420 against 0.191 for version 1 and was selected [`docs/planning/HANDOFF.md`, update of 23 November 2026]. The freeze record `docs/planning/checks/v2-freeze-2026-11-29/selection.json` stores the SHA-256 hashes of 180 files, and a verifier recomputes them. A plain re-run into a frozen folder is refused.

### Step 12. Tests on other states

The frozen methods were then scored on states not used for selection:

- Maharashtra and Karnataka (primary hold-out, 2024 and 2025);
- Odisha and Chhattisgarh (transfer checks, 2024 and 2025);
- Kerala (description only, because almost all its cases are imported).

The outcome is the indigenous API. The baseline is last year's API. The statistics are the Spearman rho with a 95% interval, the partial rho after last year's API, and a paired block bootstrap: 1° × 1° blocks, 2,000 resamples, seed 20261116. V2-H counts as better only if the 95% interval of the difference lies fully above 0 [`docs/methods/malaria_method_v2.md`, section 9]. Each evaluation was written once, with its time recorded. These states' 2024–2025 values had been opened in the predictor run of 25 November (Step 13), so these tests are described as "fixed before they were run, with the exposure disclosed", not as blind.

### Step 13. The predictor test

Five candidates were compared for forecasting `log(API next year + 0.1)`:

- B0: last year's rate;
- B1: the mean of the last two years;
- M1: ridge regression on last year's API, tests examined and a state effect;
- M2: M1 plus the version 1 score;
- M3: M2 plus last year's change.

The protocol was written at 2026-11-25T22:16:02Z, before any model was fitted. The rule picks the highest mean rho on development state-steps, and the simpler candidate if the two best are within 0.05 [`docs/planning/predictor/P4_PROTOCOL.md`; `docs/predictor/REPORT.md`].

### Step 14. The 2026 forecast

The selected method (B0) forecasts each unit's 2026 API as its 2025 API. The 80% range comes from the 10th and 90th percentiles of the observed one-year log changes. Expected cases are the forecast API times the 2025 population. The forecast was frozen at 2026-11-29T17:36:01Z [`docs/predictor/FORECAST.md`]. A scoring script (`scripts/predictor/score_forecast.py`) is ready for the 2026 NCVBDC table.

### Step 15. The suitability outlook

The outlook layer is the mean V2-H score of 2022–2025 in each cell, with the standard deviation of the four years as a second layer. A backtest predicts each year's score from the earlier years [`docs/predictor/OUTLOOK.md`]. The outlook now exists for 14 states (Step 20). When 2026 is added, the outlook will be the mean of all years (decision of 11 December 2026, `docs/planning/DECISIONS.md`).

### Step 16. Hotspot statistics

For Madhya Pradesh, Maharashtra and Karnataka, 2022–2025, global Moran's I and local indicators of spatial association (LISA) were computed on `log(API + 0.1)`. The settings were queen contiguity, 9,999 permutations, seed 20261130, and Benjamini–Hochberg control at q ≤ 0.05 within each state-year (`scripts/hotspots/hot01.py`).

### Step 17. Literature review

Fourteen papers were reviewed for the version 2 method (`docs/planning/S01_REVIEW.md`, `S01_MATRIX.csv`). Eight published Indian district-level studies were compared with this project's design (`docs/report/LITERATURE_COMPARISON.md`).

### Step 18. The earlier models against V2-H (seven T&S states)

For Bihar, Uttar Pradesh, Rajasthan, Haryana, Punjab, Himachal Pradesh and Uttarakhand, the 2023 T&S suitability rasters lie on the same 1 km grid as V2-H. The district means were computed on the same cells and districts, without resampling. For Uttar Pradesh, the stored district means were joined by name, with 10 aliases for renamed districts (75 of 75 joined). Each score, and last year's (2022) API, was compared with the 2023 indigenous API using Spearman rho and a 10,000-resample district bootstrap (seed 16). Himachal Pradesh uses total API, because only 1 district had an indigenous case [`docs/planning/checks/b16_six_2026-12-09/RESULT.md`].

### Step 19. The forecast method checked on 2024 and 2025

The 2026 NCVBDC table is not yet published. So the frozen forecast procedure (code unchanged) was run as if made one year earlier, for 2024 and for 2025, each using only earlier years for its range [`docs/planning/checks/b18_2026-12-09/RESULT.md`].

### Step 20. The area map tool

`scripts/area/` builds, in one command, a pack for any Indian state or district. The pack holds the V2-H scores for each year, the outlook, the 2026 forecast, a district table, a map sheet, a README with the limits, and a manifest with the SHA-256 of every input and output. For a state without exports, it writes the Earth Engine script for that state and stops [`docs/area_tool.md`].

On 11 December the next-year pipeline was finished: `python -m scripts.newyear <year> --check | --run | --publish` (steps in `docs/NEW_YEAR_RUNBOOK.md`). `--check` lists the inputs per state and writes no file. For 2025 it exits 0 (last line "exit=0"); for 2026 it exits 1, because inputs are missing ("observations CSV (data/observations/malaria_ncvbdc_2026.csv): missing"). A dry run on 2025 reproduced the frozen outputs: 7 states x 4 files and 17 outlook files EQUAL, "OVERALL: PASS". `--publish` puts a new year into the QGIS project and never changes the frozen records (`selection.json`, `forecast_freeze.json`, `outlook_freeze.json`). The runbook states that suitability is not a case forecast [`docs/planning/checks/newyear_2026-12-11/check_2025.txt`, `check_2026.txt`, `equality_2025_r.txt`].

### Step 21. Tests, second computer and QGIS review

- **Unit and end-to-end tests** cover parsers, crosswalks, layers, models, freeze records and the area tool (24 test files; 287 tests in the last full run of 11 December).
- **Second computer.** Odisha, Chhattisgarh and a Puri district pack were rebuilt on a Windows computer.
- **Scripted QGIS review.** On 8 December, a script opened the national project (then a separate file) read-only, rendered all 104 state-year layers of the 26 states added on 7 December, and compared three districts per state-year with the source tables [`docs/planning/checks/b14_2026-12-08/qgis_review_output.txt`].

### Step 22. Report figures

Each figure has its own script in `docs/report/figures/` and reads only saved outputs. Figures 6 and 7 of this report (the earlier-against-new comparison) were added on 11 December 2026. Their numbers were printed to `docs/planning/checks/final_report_2026-12-11/`.

<div class="pb"></div>

## 4. Software, data sets and tools used, with URLs

Table 7. Software used in this work. Versions as printed on the collaborator's computer on 11 December 2026 [`docs/planning/checks/final_report_2026-12-11/versions.txt`].

| Software | Version | Used for | URL |
|---|---|---|---|
| Python | 3.15.2 | All parsing, checks, models, statistics and figures | https://www.python.org |
| NumPy | 2.5.5 | Arrays, raster arithmetic, bootstrap | https://numpy.org |
| pandas | 3.1.1 | Tables, joins, panels | https://pandas.pydata.org |
| SciPy | 1.18.1 | Spearman correlation, statistics | https://scipy.org |
| GeoPandas | 1.2.0 | District polygons, spatial joins, maps | https://geopandas.org |
| Shapely | 2.2.0 | Geometry operations | https://shapely.readthedocs.io |
| Matplotlib | 3.11.2 | Figures and map sheets | https://matplotlib.org |
| openpyxl | 3.1.5 | Reading the NCVBDC Excel reports | https://openpyxl.readthedocs.io |
| Pillow | 13.0.0 | Image montages for the atlas | https://python-pillow.org |
| GDAL/OGR (Python `osgeo`) | 3.13.3 | Reading and writing GeoTIFF rasters, zonal means | https://gdal.org |
| QGIS (with PyQGIS) | 3.44.15 LTR (scripted reviews); 4.2.3 (saved the final project) | Interactive map project, layer styling, scripted rendering and review | https://qgis.org |
| Google Earth Engine (JavaScript Code Editor) | web service | Export of satellite and climate rasters | https://earthengine.google.com, https://code.earthengine.google.com |
| Poppler `pdftotext`, `pdftoppm` | 25.07.0 | Reading the 2025 NCVBDC PDF; converting the received PDF maps to images | https://poppler.freedesktop.org |
| Git, GitHub | 2.54.0 | Version control, two-lane collaboration, pull requests | https://git-scm.com, https://github.com |
| Google Chrome (headless) | 158.0 | Printing this report from HTML to PDF | https://www.google.com/chrome |

The earlier work used Google Earth Engine, QGIS 3.4 and Python 3.x (NumPy, SciPy, pandas), with openpyxl for the government data [`received_quotes.txt`, MCE report line 231 and presentation slide 6].

Table 8. Data sets used.

| Data set | Publisher | Used for | URL |
|---|---|---|---|
| NCVBDC annual malaria reports 2022–2025 | National Centre for Vector Borne Diseases Control, MoHFW | District cases, tests, population | https://ncvbdc.mohfw.gov.in |
| ERA5-Land monthly | ECMWF / Copernicus Climate Change Service | 2 m air temperature and humidity (V2-H) | https://cds.climate.copernicus.eu |
| ESA WorldCover 2021 | European Space Agency | Tree and built-up share (V2-H) | https://esa-worldcover.org |
| MERIT Hydro | University of Tokyo | Stream network (V2-H) | https://hydro.iis.u-tokyo.ac.jp/~yamadai/MERIT_Hydro/ |
| WorldPop | University of Southampton | Population density | https://www.worldpop.org |
| MODIS land surface temperature, NDVI, NDMI | NASA LP DAAC | Version 1 layers | https://lpdaac.usgs.gov |
| CHIRPS rainfall | Climate Hazards Center, UC Santa Barbara | Version 1 rain | https://www.chc.ucsb.edu/data/chirps |
| JRC Global Surface Water | European Commission Joint Research Centre | Version 1 water layers | https://global-surface-water.appspot.com |
| SRTM elevation | NASA / USGS | Version 1 elevation | https://www.earthdata.nasa.gov |
| Sentinel-2 (used by T&S) | European Space Agency | NDVI, NDMI, NDWI in the earlier work | https://sentinel.esa.int |
| India district boundaries (`output.shp`) with Census 2011 population | Stored in the repository (no provenance file) | District polygons | — |

<div class="pb"></div>

## 5. Results

### 5.1 The headline comparison: earlier method against this project

Figure 6 brings together every comparison of the earlier T&S method with this project:

- **Part A:** the seven states where T&S built a 2023 model, scored on the same districts and the same 2023 data.
- **Part B:** the four test states, where the earlier pipeline (rebuilt as version 1) and V2-H were scored on 2024 and 2025.

![Figure 6](../figures/fig6_earlier_vs_project.png)

<p class="cap">Figure 6. Spearman rho of each method with the reported district API. Orange: the earlier method (T&S nine-layer fuzzy AHP; in part B, rebuilt as version 1). Blue: this project's V2-H habitat score. Green: this project's forecast method (last year's rate). Open markers: fewer than 5 districts with cases. Descriptive comparison on published data, not a blind test. Script: <code>docs/report/figures/fig6_earlier_vs_project.py</code>.</p>

Table 9. Mean rank agreement with the reported district API [`docs/planning/checks/final_report_2026-12-11/headline_numbers.txt`].

| Comparison | Earlier method | V2-H (this project) | Forecast method (this project) | Forecast better than earlier | V2-H better than earlier |
|---|---|---|---|---|---|
| Seven T&S states, 2023 | −0.014 | +0.027 | +0.694 | 7 of 7 | 4 of 7 |
| Four test states, 2024–2025 | −0.008 | +0.485 | +0.842 | 4 of 4 | 2 of 4 |
| All eleven | −0.012 | +0.194 | +0.748 | 11 of 11 | 7 of 11 |

**Reading.** On the same districts, the earlier models ranked districts no better than chance on average (mean rho about 0). This project's forecast method, chosen by a protocol written before any model was fitted (Step 13), ranked them far better in every state. In the seven T&S states, it gained between +0.040 (Himachal Pradesh, too few cases) and +1.183 (Rajasthan) in rho. Its 95% interval lies above zero in all five states with enough cases. The earlier model's rho was below zero in 4 of 7 states; the forecast method's was below zero in none [`headline_numbers.txt`, Part 1].

Figure 7 shows the same comparison as maps. Each panel colours the districts by their rank within the state.

![Figure 7a](../figures/fig7a_district_maps.png)

![Figure 7b](../figures/fig7b_district_maps.png)

<p class="cap">Figure 7a and 7b. District maps, 2023, of the seven states with a T&S model. Columns, left to right: the T&S suitability score, V2-H, the 2022 API (this project's forecast for 2023) and the reported 2023 API (the outcome). Colour = rank within the state in five equal-count classes; white = reported 0. The rho in each title is the rank agreement with the right-hand column, recomputed from the same tables; the values agree with Table 14 [<code>docs/planning/checks/final_report_2026-12-11/fig7_output.txt</code>]. In Bihar, Rajasthan and Haryana the earlier model rates highest the districts that reported least. Script: <code>docs/report/figures/fig7_district_maps_seven_states.py</code>.</p>

### 5.2 Coverage: from 7 states to all of India

The observation maps cover **all 36 states and union territories in 682 district map units, for each year 2022 to 2025** [`docs/planning/checks/national_fallback_2026-12-06/build_output.txt`]. Figure 8 compares the coverage before and after.

![Figure 8](../../planning/checks/b11_2026-12-07/coverage_before_after.png)

<p class="cap">Figure 8. District malaria maps by state and year. Before (as handed over): 7 states, 9 state-years. Now: 36 states, 144 state-years. Script: <code>docs/planning/checks/b11_2026-12-07/coverage_figure.py</code>.</p>

Table 10. Map units by state in the national district layer.

| State or UT | Map units | State or UT | Map units | State or UT | Map units |
|---|---|---|---|---|---|
| Andaman and Nicobar Islands | 3 | Haryana | 21 | Mizoram | 8 |
| Andhra Pradesh | 13 | Himachal Pradesh | 12 | Nagaland | 11 |
| Arunachal Pradesh | 15 | Jammu and Kashmir | 21 | Odisha | 30 |
| Assam | 27 | Jharkhand | 24 | Puducherry | 4 |
| Bihar | 38 | Karnataka | 30 | Punjab | 22 |
| Chandigarh | 1 | Kerala | 14 | Rajasthan | 33 |
| Chhattisgarh | 26 | Ladakh | 2 | Sikkim | 4 |
| Dadra and Nagar Haveli and Daman and Diu | 3 | Lakshadweep | 1 | Tamil Nadu | 32 |
| Delhi | 1 | Madhya Pradesh | 50 | Telangana | 31 |
| Goa | 2 | Maharashtra | 35 | Tripura | 8 |
| Gujarat | 33 | Manipur | 9 | Uttar Pradesh | 75 |
| | | Meghalaya | 11 | Uttarakhand | 13 |
| | | | | West Bengal | 19 |

Source: [`docs/planning/checks/national_fallback_2026-12-06/build_output.txt`].

In 2025, 680 of the 682 map units have an API, and 74 map units reported 0 cases. The two without an API are Bangalore (population unvalidated) and the Jammu and Kashmir polygon "DATA NOT AVAILABLE", which has no reporting unit. The highest 2025 API values are Bijapur (Chhattisgarh) 30.56, Lawngtlai (Mizoram) 30.01 and Narayanpur (Chhattisgarh) 21.67. The most 2025 cases were in Pashchimi Singhbhum (Jharkhand), 16553, and Kalahandi (Odisha), 13034 [`docs/planning/checks/demo_national_2026-12-06/national_2025_facts.txt`]. Counts and rates pick different districts, which is why both layers are mapped.

![Figure 9](../figures/fig1_national_api_2025.png)

<p class="cap">Figure 9. Reported malaria by district, India, 2025: API (total cases per 1,000 people), 682 map units, national classes pooled over 2022–2025. White = reported 0; grey = no validated rate; hatched = J&K polygon with no reporting unit. Compare with the state-level map received (Figure 1). Script: <code>docs/report/figures/fig1_national_api_2025.py</code>.</p>

<img class="half" src="../../../maps/demonstration/india-district-malaria-2023-api.png"><img class="half" src="../../../maps/demonstration/india-district-malaria-2025-total-cases.png">

<p class="cap">Figure 10. National QGIS map exports: API 2023 (left) and total cases 2025 (right), with the full legend and source note. Source: <code>maps/demonstration/india-district-malaria-*.png</code>.</p>

The state-by-state maps of all 36 states and union territories, 2022–2025, are in Appendix A.

### 5.3 Data quality results

Table 11. Source-total checks and layer checks.

| Group of states | Parsed rows, 2022–2024 | State-years checked | Failed source checks | Layer checks |
|---|---|---|---|---|
| Five original states | 503 | 15 | 0 | 84, 0 failed, 1 source mismatch |
| Seven older states | 678 | 21 | 0 | 84, 0 failed |
| Five north-east states | 307 | 15 | 0 | 60, 0 failed |
| West Bengal | 90 | 3 | 0 | 12, 0 failed |
| Twelve states and UTs | 373 | 36 | 1 (in the source) | 144, 2 failed |
| Andhra Pradesh | 81 | 3 | 0 | 12, 0 failed |

Source: [`docs/report/PROJECT_REPORT.md`, Table 1, with the check folders named there].

Independent "second route" checks agreed with the layers:

- 408 of 408 forecast units match the stored 2025 API and population.
- 155 of 155 PDF lines pass.
- Indigenous cases equal the layer values in 168 of 168 unit-years (Odisha and Chhattisgarh).
- 195 of 195 unit-years agree (Maharashtra and Karnataka).

Source: [`docs/report/PROJECT_REPORT.md`, Table 2]. The scripted QGIS review of the 104 layers added on 7 December reported "rows: 104; rows with a problem: 0" [`docs/planning/checks/b14_2026-12-08/qgis_review_output.txt`].

Source problems that the checks found, and that were kept as printed and flagged:

- the Karnataka 2025 and Tamil Nadu 2025 indigenous/imported splits;
- the Maharashtra 2024 split (Gadchiroli 0 indigenous and 6,698 imported, against 5,866 and 0 in 2023);
- zero imported cases in every Jharkhand row;
- implausible population swings in Karnataka.

![Figure 11](../../planning/checks/b7_2026-11-22/b7_odisha_2022_2023.png)

![Figure 12](../../planning/checks/b7_2026-11-22/b7_chhattisgarh_2022_2023.png)

<p class="cap">Figures 11 and 12. Rendered checks of the Odisha and Chhattisgarh observation layers, made while the layers were built (task B7). Source: <code>docs/planning/checks/b7_2026-11-22/</code>.</p>

<img class="half" src="../../planning/checks/b8_2026-11-22/b8_gujarat_2022_2023.png"><img class="half" src="../../planning/checks/b8_2026-11-22/b8_tripura_2022_2023.png">

![Figure 13b](../../planning/checks/b8_2026-11-22/b8_mizoram_2022_2023.png)

<p class="cap">Figure 13. Rendered checks of the Gujarat, Tripura and Mizoram observation layers (task B8). Source: <code>docs/planning/checks/b8_2026-11-22/</code>.</p>

![Figure 14](../../planning/checks/ne_2026-11-30/ne_layers_sheet.png)

<p class="cap">Figure 14. North-east observation layers: total cases 2023 and 2025 and API 2025 for the five north-east states, five quantile classes per panel; white = reported 0. Source: <code>docs/planning/checks/ne_2026-11-30/ne_layers_sheet.png</code>.</p>

### 5.4 Selecting the environmental model

Table 12. Spearman rho with the indigenous API on the development data.

| Candidate | Jharkhand 2022 | Jharkhand 2023 | Madhya Pradesh 2022 | Madhya Pradesh 2023 | Mean |
|---|---|---|---|---|---|
| Version 1 (T&S method) | −0.037 | 0.183 | 0.329 | 0.29 | 0.191 |
| V2-H | 0.472 | 0.61 | 0.327 | 0.27 | **0.42** |

Source: [`docs/planning/HANDOFF.md`, update of 23 November 2026]. V2-H more than doubled the mean rho and was selected. The gain came from Jharkhand; Madhya Pradesh was level.

<img class="half" src="../../../maps/demonstration/jharkhand-pilot-2024-old-district-score.png"><img class="half" src="../../../maps/demonstration/jharkhand-pilot-2024-corrected-district-score.png">

<img class="half" src="../../../maps/demonstration/jharkhand-pilot-2024-old-score-1km.png"><img class="half" src="../../../maps/demonstration/jharkhand-pilot-2024-outcome-api-2024.png">

<p class="cap">Figure 15. Jharkhand pilot, 2024. Top: version 1 (old) district score and the corrected method (C+). Bottom: version 1 score at 1 km, and the reported API 2024. Source: <code>maps/demonstration/jharkhand-pilot-2024-*.png</code>.</p>

### 5.5 Tests on other states

Table 13. Mean Spearman rho over 2024 and 2025 in the four test states.

| State | Version 1 (T&S method) | V2-H | Last year's rate | V2-H minus version 1 (95% block interval) |
|---|---|---|---|---|
| Odisha | −0.678 | +0.378 | +0.954 | **+1.056 (+0.66 to +1.34)** |
| Chhattisgarh | −0.161 | +0.832 | +0.968 | **+0.993 (+0.32 to +1.48)** |
| Maharashtra | +0.603 | +0.620 | +0.849 | +0.017 (−0.10 to +0.14) |
| Karnataka | +0.205 | +0.109 | +0.598 | −0.096 (−0.34 to +0.17) |

Sources: [`docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`, lines 61–62; `docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md`, lines 46–47].

- **V2-H is clearly better than the earlier method in Odisha and Chhattisgarh.** Both intervals lie fully above zero, which meets the pre-written success rule. Version 1 ranked the Odisha districts almost in reverse (about −0.68 in every year). V2-H turned this into a positive ranking.
- In Maharashtra and Karnataka, the two cannot be told apart.
- Last year's rate ranked districts better than both scores in all four states. After last year's rate is known, V2-H adds no clear information: every partial-rho interval crosses 0.

![Figure 16](../figures/fig2_holdout_rho.png)

<p class="cap">Figure 16. Spearman rho (95% interval) of version 1, V2-H and last year's API with the district API in the four test states, 2024 and 2025. Descriptive, not blind. Script: <code>docs/report/figures/fig2_holdout_rho.py</code>.</p>

<img class="half" src="../../planning/checks/b9_2026-11-30/v1/Odisha/Odisha-malaria-suitability.png"><img class="half" src="../../planning/checks/b9_2026-11-30/v1/Chhattisgarh/Chhattisgarh-malaria-suitability.png">

<p class="cap">Figure 17. Version 1 (the T&S method with Jharkhand weights) at 1 km, 2022–2025, in Odisha (left) and Chhattisgarh (right). Source: <code>docs/planning/checks/b9_2026-11-30/v1/</code>.</p>

![Figure 18](../../planning/checks/qgis_review_2026-11-30/renders/sheet_v2h.png)

<p class="cap">Figure 18. V2-H suitability at 1 km and as district mean score, Odisha and Chhattisgarh, 2022–2025, rendered from the QGIS atlas in the scripted review of 30 November 2026. Source: <code>docs/planning/checks/qgis_review_2026-11-30/renders/sheet_v2h.png</code>.</p>

![Figure 19](../../planning/checks/atlas_next_year_2026-11-30/render_odisha_2022_v2h_raster.png)

<p class="cap">Figure 19. V2-H habitat score at 1 km, Odisha 2022: forest-stream habitat in the south-west and the hills stands out. Source: <code>docs/planning/checks/atlas_next_year_2026-11-30/render_odisha_2022_v2h_raster.png</code>.</p>

### 5.6 The earlier models against V2-H in the seven T&S states

Table 14. Rho with the district API 2023 (95% bootstrap interval), same districts and cells.

| State | Districts (with cases) | Earlier T&S model | V2-H | Last year's API | V2-H minus earlier |
|---|---|---|---|---|---|
| Bihar | 38 (34) | −0.281 (−0.594 to +0.097) | −0.308 (−0.588 to +0.021) | +0.718 (+0.520 to +0.850) | −0.027 (−0.331 to +0.237) |
| Uttar Pradesh | 75 (71) | +0.202 (−0.045 to +0.421) | −0.019 (−0.228 to +0.195) | +0.823 (+0.702 to +0.893) | −0.220 (−0.427 to +0.014) |
| Rajasthan | 33 (30) | −0.433 (−0.672 to −0.101) | −0.144 (−0.509 to +0.246) | +0.750 (+0.517 to +0.886) | **+0.289 (+0.036 to +0.564)** |
| Haryana | 21 (15) | −0.407 (−0.763 to +0.069) | −0.460 (−0.796 to +0.016) | +0.522 (+0.100 to +0.830) | −0.053 (−0.361 to +0.190) |
| Punjab | 22 (10) | −0.208 (−0.600 to +0.239) | −0.174 (−0.652 to +0.314) | +0.596 (+0.214 to +0.877) | +0.034 (−0.283 to +0.314) |
| Himachal Pradesh, total API (too few) | 12 (3) | +0.431 (−0.045 to +0.833) | +0.552 (+0.070 to +0.860) | +0.471 (−0.006 to +1.000) | +0.120 (+0.000 to +0.373) |
| Uttarakhand (too few) | 13 (4) | +0.597 (+0.167 to +0.919) | +0.745 (+0.389 to +0.951) | +0.975 (+0.842 to +1.000) | +0.148 (+0.000 to +0.432) |

Source: [`docs/planning/checks/b16_six_2026-12-09/summary.txt`].

- **Rajasthan:** the earlier model was reversed (−0.433, interval below zero, as T&S also found). V2-H removed most of the reversal, with an improvement whose interval lies above zero.
- **Uttarakhand and Himachal Pradesh:** V2-H was higher than the earlier model (+0.745 against +0.597; +0.552 against +0.431), but these states have too few districts with cases to be read with confidence.
- **Bihar, Haryana and Punjab:** the two scores cannot be told apart. In Uttar Pradesh the earlier model is ahead, but the interval of the difference reaches +0.014.
- **Last year's rate** beat both scores in every state with enough cases.
- **Agreement between the scores.** The earlier model and V2-H agree with each other more than with the cases: their rank correlation runs from +0.499 (Uttar Pradesh) to +0.963 (Himachal Pradesh).

![Figure 20](../figures/fig5_old_vs_new_rho.png)

<p class="cap">Figure 20. The earlier T&S model, V2-H and last year's API: rho (95% bootstrap interval) with the district API 2023. Open markers: fewer than 5 districts with cases. Descriptive, not blind. Script: <code>docs/report/figures/fig5_old_vs_new_rho.py</code>.</p>

Figure 21 shows the V2-H 1 km maps that the area tool made for the seven T&S states.

![Figure 21a](../../planning/checks/b16_bihar_2026-12-09/pack/scores_2023_preview.png)

![Figure 21b](../../planning/checks/b16_six_2026-12-09/Uttar_Pradesh/pack/scores_2023_preview.png)

![Figure 21c](../../planning/checks/b16_six_2026-12-09/Rajasthan/pack/scores_2023_preview.png)

![Figure 21d](../../planning/checks/b16_six_2026-12-09/Haryana/pack/scores_2023_preview.png)

![Figure 21e](../../planning/checks/b16_six_2026-12-09/Punjab/pack/scores_2023_preview.png)

![Figure 21f](../../planning/checks/b16_six_2026-12-09/Himachal_Pradesh/pack/scores_2023_preview.png)

![Figure 21g](../../planning/checks/b16_six_2026-12-09/Uttarakhand/pack/scores_2023_preview.png)

<p class="cap">Figure 21 (a–g). V2-H 2023 at 1 km (combined, rural and urban parts) for Bihar, Uttar Pradesh, Rajasthan, Haryana, Punjab, Himachal Pradesh and Uttarakhand, made by the area map tool from new Earth Engine exports. Source: <code>docs/planning/checks/b16_*/pack/scores_2023_preview.png</code>.</p>

**V2-H for seven more states.** On 9–11 December the area tool also built V2-H for Uttar Pradesh, Bihar, Rajasthan, Haryana, Punjab, Himachal Pradesh and Uttarakhand from the collaborator's Earth Engine exports. V2-H now covers 14 states: the 7 of the selection and hold-out tests (Madhya Pradesh, Jharkhand, Maharashtra, Karnataka, Kerala, Odisha, Chhattisgarh) and these 7, which lie **outside the hold-out test and are not tested or validated**. They were compared with cases only descriptively, for 2023 (Section 5.6), where last year's rate beat V2-H in all five of them with enough cases. The owner rebuilt all 7 states on a Linux computer from the same raw exports: 105 files compared, largest raster difference 1.49e-08, largest table difference 3.64e-12 [`docs/planning/HANDOFF.md`, entry 2026-12-11T11:12Z]. The outlook 2022–2025 for the 7 equals the outlook in each pack (difference 0) [`docs/planning/checks/outlook_more_2026-12-11/compare_with_packs.txt`]. There is no backtest for these 7 states, and the 2026 forecast layer (persistence forecast, 16 states, unchanged) does not cover them as a V2-H product. The district layers are in `maps/interactive/malaria-v2h-more/` (Uttar Pradesh 75, Bihar 38, Rajasthan 33, Haryana 21, Punjab 22, Himachal Pradesh 12, Uttarakhand 13 districts).

![Figure 22](../figures/fig_v2h_14_states_2025.png)

<p class="cap">Figure 22. V2-H habitat suitability in 2025 for 14 states on the fixed 0 to 0.60 scale; the 7 northern states lie outside the hold-out test. The highest scores lie along the Terai and Himalayan foothills and in north-eastern Bihar, and the lowest in the Thar desert and the high Himalaya (a visual reading, not a statistic). Script: <code>docs/planning/checks/report_update_2026-12-11/make_fig_v2h_14.py</code>.</p>

The repository also holds the T&S comparison maps for six of these states (`maps/multi-state/<State>_comparison_map.png`, `_suitability_map.png`, `_govt_cases_map.png`), which were the "before" state of this comparison.

### 5.7 What predicts next year's malaria

In development (8 common state-steps), the mean rho was: B0 +0.608, B1 +0.637, M1 +0.581, M2 +0.577 and M3 +0.542. B1 and B0 were within 0.05, so the simpler B0 was selected. Adding the environment score did not help (M2 +0.577 against M1 +0.581) [`docs/predictor/REPORT.md`, section 3].

On the hold-out (8 primary state-steps), the mean rho was B0 +0.845, B1 +0.830 and M1 +0.779. M1 minus B0 was −0.067 (95% interval −0.111 to −0.024) [`docs/predictor/REPORT.md`, section 4]. Last year's rate ranked districts well almost everywhere (rho +0.534 to +0.983).

### 5.8 The 2026 forecast and how well the method works

The forecast covers 408 units in 16 states. It expects **184679.0 indigenous cases in 2026, with a pooled 80% range of 145985.3 to 255845.2** [`docs/predictor/FORECAST.md`, section 5].

Table 15. The forecast method run as if made one year in advance.

| Target year | Units (states) | Pooled rho | Mean state rho | MAE (log API) | Inside 80% range | Expected cases (80% range) | Actual cases |
|---|---:|---:|---:|---:|---:|---|---:|
| 2024 from 2023 | 408 (16) | **+0.8377** | +0.7415 | 0.1339 | 0.7623 | 169086.0 (148632.2 to 260660.4) | 200587 |
| 2025 from 2024 | 408 (16) | **+0.8259** | +0.7164 | 0.1215 | 0.7917 | 200587.0 (170423.9 to 303352.3) | 184679 |

Source: [`docs/planning/checks/b18_2026-12-09/proxy_output.txt`].

- **District ranking.** The forecast ranks districts with rho above +0.82 in both years. By comparison, the best T&S result was +0.597, in Uttarakhand, with 4 districts with cases (Table 3).
- **National total.** The actual total fell inside the 80% range in both years.
- **Calibration by state.** About 0.76–0.79 of units fell inside the 80% range, close to the 0.80 target. Within states, calibration is uneven: in Odisha and Chhattisgarh only about a third of units fell inside, while low-burden states had all units inside.
- **Bihar.** Bihar has no rank skill (rho −0.213 and −0.023). Its source prints only 2 indigenous cases of 906 in 2024.
- **Map file check.** On the national map file, the 2024 and 2025 indigenous API agree with a pooled rho of +0.7478 over 619 map units in 34 states.

![Figure 23](../figures/fig3_forecast_backtest.png)

<p class="cap">Figure 23. Forecast backtest, 2025 predicted from 2024: rank skill and the share of units inside the 80% range, by state. Script: <code>docs/report/figures/fig3_forecast_backtest.py</code>.</p>

Table 16. 2025 backtest by state.

| State | Units | rho | MAE (log API) | Inside 80% range |
|---|---:|---:|---:|---:|
| Bihar | 37 | −0.023 | 0.0744 | 0.9730 |
| Chhattisgarh | 21 | +0.983 | 0.2850 | 0.3333 |
| Gujarat | 27 | +0.948 | 0.0733 | 0.7778 |
| Haryana | 21 | +0.689 | 0.0399 | 1.0000 |
| Himachal Pradesh | 4 | +0.775 | 0.0202 | 1.0000 |
| Jharkhand | 24 | +0.950 | 0.2448 | 0.4583 |
| Karnataka | 29 | +0.534 | 0.0504 | 0.9655 |
| Kerala | 14 | +0.366 | 0.0076 | 1.0000 |
| Madhya Pradesh | 50 | +0.702 | 0.1151 | 0.7800 |
| Maharashtra | 35 | +0.812 | 0.1137 | 0.8571 |
| Mizoram | 8 | +0.857 | 0.4240 | 0.3750 |
| Odisha | 30 | +0.949 | 0.2935 | 0.3333 |
| Punjab | 19 | +0.453 | 0.0234 | 1.0000 |
| Tripura | 5 | +1.000 | 0.5065 | 0.4000 |
| Uttar Pradesh | 71 | +0.896 | 0.0725 | 0.9155 |
| Uttarakhand | 13 | +0.572 | 0.0332 | 1.0000 |

Source: [`docs/predictor/FORECAST.md`, section 4].

![Figure 24](../../planning/checks/qgis_review_2026-11-30/renders/sheet_forecast.png)

<p class="cap">Figure 24. The 2026 forecast layers in the QGIS atlas: units left out (no valid 2025 rate), forecast API 2026 and expected indigenous cases 2026 (16 states). Source: <code>docs/planning/checks/qgis_review_2026-11-30/renders/sheet_forecast.png</code>.</p>

![Figure 25](../../planning/checks/atlas_rank_2026-11-30/render_forecast_rank_bihar.png)

<p class="cap">Figure 25. Forecast rank layer for Bihar, 2026 (districts ranked within the state). Source: <code>docs/planning/checks/atlas_rank_2026-11-30/render_forecast_rank_bihar.png</code>.</p>

### 5.9 The suitability outlook

Table 17. Outlook backtest: predicting the V2-H score of a year (mean of seven states).

| Target | Predictor | District rho | District MAE |
|---|---|---|---|
| 2024 | last year | 0.9438 | 0.0153 |
| 2024 | mean of earlier years | 0.9446 | 0.0145 |
| 2025 | last year | 0.9361 | 0.0167 |
| 2025 | mean of earlier years | 0.9690 | 0.0107 |

Source: [`docs/predictor/OUTLOOK.md`]. The suitability pattern barely changes from year to year (district rho 0.9690), so the 2022–2025 mean is a stable expected-suitability map. It is an environmental layer, not a case forecast.

![Figure 26](../../planning/checks/outlook_2026-11-30/outlook_render_maharashtra_kerala.png)

<p class="cap">Figure 26. Outlook for Maharashtra (top) and Kerala (bottom): expected score (mean 2022–2025), spread between years (SD of the four yearly scores) and the 2025 score minus the expected score. Source: <code>docs/planning/checks/outlook_2026-11-30/outlook_render_maharashtra_kerala.png</code>.</p>

![Figure 27](../../planning/checks/atlas_next_year_2026-11-30/render_outlook_raster_mp.png)

<p class="cap">Figure 27. Expected V2-H suitability at 1 km, Madhya Pradesh (outlook raster in the QGIS atlas). Source: <code>docs/planning/checks/atlas_next_year_2026-11-30/render_outlook_raster_mp.png</code>.</p>

![Figure 28](../../planning/checks/qgis_review_2026-11-30/renders/sheet_outlook.png)

<p class="cap">Figure 28. Expected suitability (mean V2-H score 2022–2025) of the V2-H states in the QGIS atlas, as 1 km rasters and district means (Madhya Pradesh, Jharkhand and the other model states), rendered in the scripted review. Source: <code>docs/planning/checks/qgis_review_2026-11-30/renders/sheet_outlook.png</code>.</p>

### 5.10 Hotspots

Table 18. Global Moran's I of log(API + 0.1) (pseudo p-value).

| State | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|
| Madhya Pradesh | −0.0131 (0.388) | 0.0777 (0.1264) | 0.2266 (0.0096) | 0.0665 (0.1517) |
| Maharashtra | 0.228 (0.0067) | 0.254 (0.0077) | 0.2998 (0.0053) | 0.1951 (0.0277) |
| Karnataka | 0.0577 (0.0427) | 0.0955 (0.0538) | −0.0157 (0.2118) | 0.0656 (0.1735) |

Source: [`docs/planning/checks/hot01_2026-11-30/out/summary.csv`]. Maharashtra clustered significantly in every year, with low-low clusters in Marathwada. Madhya Pradesh clustered only in 2024, and Karnataka is weak.

![Figure 29](../../planning/checks/hot01_2026-11-30/out/hotspots-map-sheet.png)

<p class="cap">Figure 29. LISA clusters (Benjamini–Hochberg q ≤ 0.05) for Madhya Pradesh, Maharashtra and Karnataka, 2022–2025. Source: <code>docs/planning/checks/hot01_2026-11-30/out/hotspots-map-sheet.png</code>.</p>

### 5.11 The area map tool

The tool built packs for Kerala, Madhya Pradesh, Odisha, Chhattisgarh, a Betul district pack and a Puri district pack, on 9 December for the seven T&S states, and for the 7 northern states listed in Section 5.6 (all checked in the owner's rebuild). Its checks:

- A Kerala pack reproduced the checked runs exactly ("LARGEST RASTER DIFFERENCE: 0.0").
- The Betul district pack equalled the state run in every value.
- The tool has 38 tests.
- A Kerala pack took 19.612 s and a Madhya Pradesh pack 1 min 39.620 s.

Sources: [`docs/planning/checks/area_tool_2026-12-07/`].

![Figure 30](../figures/fig4_area_pack_odisha.png)

<p class="cap">Figure 30. One area-tool map sheet (Odisha): expected V2-H suitability 2022–2025, spread between years, 2025 score and the 2026 forecast. Script: <code>docs/report/figures/fig4_area_pack_odisha.py</code>.</p>

### 5.12 Reproducibility results

- **QGIS project.** `maps/interactive/india-mosquito-atlas.qgz` is now the only QGIS project. The demonstration and national projects were merged into it, and no layer was lost ("old atlas 270 missing in new: 0", "old demo 263 missing in new: 0", "old national 11 missing in new: 0") [`docs/planning/checks/one_qgis_2026-12-11/coverage.txt`]. It has 405 relative data paths and opens on the 2025 API for all of India [`docs/planning/checks/outlook_more_2026-12-11/check_atlas.txt`]. QGIS 4.2.3 saved it, so it needs QGIS 4.2 or later; opening in QGIS 3.44 is not tested.
- **Tests.** The full suite passed on the owner's computer: "Ran 287 tests" on 11 December (the earlier full run, on 7 December, printed "Ran 256 tests", "OK (skipped=1)") [`docs/planning/checks/outlook_more_2026-12-11/unittest.txt`; `docs/planning/checks/area_tool_2026-12-07/full_suite.txt`].
- **Second computer.** District values agreed within 1.2 × 10⁻¹³, and 23 of 30 rasters were identical byte for byte [`docs/planning/checks/b12_2026-12-07/RESULT.md`].
- **Freeze verifier.** On the collaborator's computer, the V2 freeze verifier prints "150 of 180 files checked (30 not present on this machine); selected V2-H; PASS".

Table 19. Outputs of the project, counted on 11 December 2026 (13:02 report: old; this update: new) [`docs/planning/checks/report_update_2026-12-11/work_stats.txt`].

| Output | Old | New |
|---|---:|---:|
| Commits after the first commit | 146 | 159 |
| Merged pull requests | 52 | 55 |
| Python and Earth Engine scripts added (lines) | 70 (15,125) | 71 (16,134) |
| Unit tests | 256 | 287 |
| Dated check folders | 43 | 50 |
| Parsed observation tables (CSV) | 38 | 38 |
| Map images (PNG) made in this project | 143 | 143 |
| Raster layers (GeoTIFF) tracked | 132 | 252 |
| QGIS projects | 3 | 1 |
| Recorded decisions | 30 | 31 |

<div class="pb"></div>

## 6. Discussion

### 6.1 What the results show

**1. The project turned a seven-state study into an all-India district system.** The NCVBDC district tables for 2022–2025 were parsed, checked against printed totals, joined to polygons with written rules, and mapped for every state and union territory. This needed the crosswalk, the denominator rule and the national district map in the QGIS project. No district map of all-India malaria for these four years existed in the material we received.

**2. It found the best predictor of district malaria and showed that the earlier models did not rank districts.** On the same districts, the earlier T&S method had a mean rho of about zero. Our forecast method, selected by a protocol written before fitting, reached +0.748 across eleven state comparisons and +0.83 to +0.84 across 408 districts in its year-ahead checks. For a programme manager who must decide which districts to prioritise next year, this is the result that matters.

**3. It improved the environmental model where the earlier one failed most.** V2-H replaced the inverted rankings of the earlier method in Odisha (+1.056) and Chhattisgarh (+0.993). Both improvements meet the pre-written success rule. V2-H also reduced the reversal in Rajasthan (+0.289, interval above zero).

**4. It also shows the limit of environmental suitability.** No environmental score, old or new, beat last year's rate. V2-H added no clear information once last year's rate was known, and the predictor test found that the environment term did not help. This agrees with an expectation written before any model ran: API is persistent, so last year's API will predict this year's API better than any environmental score [`docs/methods/jharkhand_malaria_method.md`, section 1]. The suitability maps remain useful for describing where mosquitoes can live, and in areas without case data. They should not replace case data for ranking districts. This is a clear, tested answer to the question the earlier work raised.

### 6.2 Why the earlier models struggled

- **Same-year validation.** The weights were set and checked on 2023, and then tuned on the same cases. A later, different year was never tested.
- **Data problems.** The Uttar Pradesh table had its 2022 and 2024 columns swapped. After the repair, the weak result of the old UP method did not change: for example, the mean rho with API was −0.0431 before and −0.0390 after [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T00:51Z].
- **Ecology versus control.** Suitability describes where vectors can live. Reported cases also depend on spraying, nets, testing, imported infection and reporting. In near-elimination states (Punjab, Haryana), stochastic cases dominate. T&S noted the same limits themselves.
- **Weights from other settings.** The AHP weights were judgements from papers on other regions. The elevation function scored forested plateaus lowest, which reversed the Odisha ranking.

### 6.3 Comparison with published studies

Eight Indian district-level studies were compared with this project (`docs/report/LITERATURE_COMPARISON.md`). None records its model before evaluation; this project froze its method with SHA-256 hashes of 180 files. Five have no test at all. None compares its environmental model with last year's rate, which is this project's main comparison. The project does less on seasonality (annual tables only), socio-economic and intervention layers, and spatial resolution (district rather than sub-centre).

### 6.4 Limitations

1. **The tests are not blind.** The predictor run of 25 November opened the 2024–2025 values of the test states before the V2 freeze. All results on those states are described as "fixed before they were run, with the exposure disclosed".
2. **V2-H was written after version 1 results were seen** in Madhya Pradesh and Jharkhand.
3. **Small samples.** There are about 20–50 districts per state, so intervals are wide. No correction for multiple comparisons was applied to the model tests.
4. **The comparison with T&S is on published data.** The forecast method and the suitability models answer different questions: one predicts reported cases, the others describe environment. Version 1 is a reconstruction of the T&S pipeline (four of nine layers not reproduced exactly) with Jharkhand weights.
5. **Boundary vintage.** New districts are added into old parents. Andhra Pradesh is drawn on its 13 pre-2022 districts.
6. **Denominators.** 42 of 682 units in 2025 use the Census 2011 population, so their rates are probably a little too high.
7. **Source problems** (Karnataka and Tamil Nadu 2025 splits, Maharashtra 2024 split, Jharkhand imported cases) stay as printed.
8. **Forecast.** It is annual and covers 16 states. Its range is poorly calibrated within high-burden states.
9. **Reproducibility on the collaborator's computer.** That computer lacks GDAL in the project environment and some input files, so the full test suite runs only on the owner's computer.

10. **V2-H covers 14 states, not all of India.** The 7 northern states added on 9–11 December are outside the hold-out test and have no backtest; they are not tested or validated. Opening the QGIS project in QGIS 3.44 is not tested, and the manual desktop inspection in QGIS is still pending.

Full lists of limitations and open decisions are in `docs/report/PROJECT_REPORT.md`, Sections 6.3 and 7.

## 7. Conclusion and future prospects

### 7.1 Conclusion

Starting from the seven-state, single-year suitability study of Tarun Pillai and Samarth Lonar, this work built a checked district malaria system for **all 36 states and union territories of India, 2022–2025 (682 map units, 144 state-years)**. It found and repaired a data error in the received Uttar Pradesh table. It rebuilt the earlier nine-layer fuzzy-AHP method and a new habitat model (V2-H), froze both, and tested them on states and years not used to build them.

The results answer the project's main question clearly:

- **To rank districts by where malaria will be reported, last year's district rate is by far the best guide.** It ranked districts with a mean rho of +0.748 against −0.012 for the earlier models across eleven state comparisons, better in every state. Its year-ahead checks reached +0.84 and +0.83 across 408 districts.
- **The new environmental model is better than the earlier one where the earlier one failed most.** The gains were +1.056 in Odisha and +0.993 in Chhattisgarh, and the reversal in Rajasthan was reduced. However, no environmental score beat last year's rate.
- **The work is reproducible.** It has 287 automated tests, SHA-256 freeze records, a second-computer check, and a tool that builds the same products for any state.

### 7.2 Future prospects

1. **Run the next year.** Export the 2026 Earth Engine layers (after mid-January 2027) and run the finished next-year wrapper (`scripts.newyear`), which also compares the 2026 predictions with the reported 2026 cases.
2. **Monthly data and an early-warning tool.** Monthly district data would allow seasonal forecasts, for example of the rise 4–8 weeks after heavy rainfall reported in the climate study reviewed by T&S. Annual tables cannot support this.
3. **Combine case history and environment** in one model. Use the suitability score where case data are missing or unreliable (new districts, near-elimination states, border areas), and test it with a new protocol on the full Earth Engine exports.
4. **Intervention and surveillance layers.** Add spraying, bed-net coverage, testing effort (ABER) and imported infection, which the suitability score lacks.
5. **Finer units.** Add a newer district boundary file and sub-district (block or sub-centre) data, to remove the mixed-vintage boundary problem and the Andhra Pradesh approximation.
6. **Extend V2-H to the remaining states** (it now covers 14) with the area tool (one Earth Engine export per state), test the 7 northern states on a later year, and extend to dengue with *Aedes* parameters.
7. **Hotspot analysis across state borders,** so that border districts such as Gadchiroli get all their neighbours.
8. **A public dashboard** for programme managers, built on the QGIS project and the frozen forecast.

## 8. References

- Chabot-Couture G, Nigmatulina K, Eckhoff P. 2014. An environmental data set for vector-borne disease modeling and epidemiology. *PLoS ONE* 9(4): e94741.
- Dev V, Manguin S. 2016. Biology, distribution and control of *Anopheles* (*Cellia*) *minimus* in the context of malaria transmission in northeastern India. *Parasites & Vectors* 9: 585.
- Garske T, Ferguson NM, Ghani AC. 2013. Estimating air temperature and its influence on malaria transmission across Africa. *PLoS ONE* 8(2): e56487.
- Kar NP, Kumar A, Singh OP, Carlton JM, Nanda N. 2014. A review of malaria transmission dynamics in forest ecosystems. *Parasites & Vectors* 7: 265.
- Lalmalsawma P, et al. 2023. Malaria hotspots and climate change trends in the hyper-endemic malaria settings of Mizoram along the India–Bangladesh borders. *Scientific Reports* 13: 4538.
- Mayilsamy M, et al. 2025. Impact of climatic factors on the occurrence of malaria in hyper, high, moderate and low endemic States in India from 1995 to 2023. *Malaria Journal* 24: 113.
- Mohanty AK, et al. 2025. Spatiotemporal epidemiology of indigenous and imported malaria cases in Goa, western India. *Malaria Journal* 24: 46.
- Parihar RS, Bal PK, Saini A, Mishra SK, Thapliyal A. 2022. Potential future malaria transmission in Odisha due to climate change. *Scientific Reports* 12: 9048.
- Ramasamy A, et al. 2025. Hotspot districts of persistent *Plasmodium vivax* malaria pose a formidable challenge to malaria elimination in India. *The Lancet Regional Health – Southeast Asia* 41: 100662.
- Saaty TL. 1980. *The Analytic Hierarchy Process.* McGraw-Hill, New York (as cited by T&S).
- Sam AK, Keshri N, Pal Bhowmick I, Anvikar A, Phuleria HC. 2025. Mapping malaria risk in India between 2019 and 2023: a tool for the public to track malaria. *Scientific Reports* 15: 42956.
- Sarkar S, Singh P, Lingala MAL, Verma P, Dhiman RC. 2019. Malaria risk map for India based on climate, ecology and geographical modelling. *Geospatial Health* 14: 767.
- Sarkar S, Gangare V, Singh P, Dhiman RC. 2019. Shift in potential malaria transmission areas in India, using the Fuzzy-Based Climate Suitability Malaria Transmission (FCSMT) model under changing climatic conditions. *Int. J. Environ. Res. Public Health* 16(18): 3474.
- Villena OC, Ryan SJ, Murdock CC, Johnson LR. 2022. Temperature impacts the environmental suitability for malaria transmission by *Anopheles gambiae* and *Anopheles stephensi*. *Ecology* 103(8): e3685.
- Pillai T, Lonar S. 2026. Mosquito Ecological Suitability Mapping, North Indian States: State-Adapted AHP–MCE Framework, 2023. Unpublished project material (methodology report, presentation, SOP), BITS Pilani, supervised by Prof. Vishal Saxena.
- National Centre for Vector Borne Diseases Control. Annual malaria reports 2022, 2023, 2024 and 2025. Ministry of Health and Family Welfare, Government of India.

The full reference list with DOIs and the notes behind each paper is in `docs/report/PROJECT_REPORT.md`, Section 10, and `docs/planning/S01_MATRIX.csv`.

<div class="pb"></div>

## Appendix A. District malaria atlas of all 36 states and union territories

**A.1 The 26 states and union territories added on 7 December 2026.** Each sheet shows API per 1,000 (top row) and total cases (bottom row) for 2022, 2023, 2024 and 2025. The sheets were rendered read-only from the national QGIS project of that date (now merged into the single atlas project), with its pooled national classes, in the scripted review of 8 December 2026 (`docs/planning/checks/b14_2026-12-08/render/`). The national legend is shown first.

<img class="half" src="../../planning/checks/b14_2026-12-08/render/legend_2025_api.png"><img class="half" src="../../planning/checks/b14_2026-12-08/render/legend_2025_total.png">

![](../../planning/checks/b14_2026-12-08/render/sheet_Andaman_And_Nicobar_Islands.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Andhra_Pradesh.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Arunachal_Pradesh.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Assam.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Bihar.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Chandigarh.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Delhi.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Goa.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Haryana.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Himachal_Pradesh.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Jammu_And_Kashmir.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Ladakh.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Lakshadweep.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Manipur.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Meghalaya.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Nagaland.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Puducherry.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Punjab.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Rajasthan.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Sikkim.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Tamil_Nadu.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Telangana.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_The_Dadra_And_Nagar_Haveli_And_Daman_And_Diu.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Uttar_Pradesh.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_Uttarakhand.png)

![](../../planning/checks/b14_2026-12-08/render/sheet_West_Bengal.png)

**A.2 Close-ups of the small union territories.**

<img class="half" src="../../planning/checks/b14_2026-12-08/render/closeup_Lakshadweep.png"><img class="half" src="../../planning/checks/b14_2026-12-08/render/closeup_Puducherry.png">

![](../../planning/checks/b14_2026-12-08/render/closeup_The_Dadra_And_Nagar_Haveli_And_Daman_And_Diu.png)

**A.3 The 10 states of the model work.** These are the QGIS exports from `maps/demonstration/`, each with its own state legend. Top row: API; bottom row: total cases. Left: 2023; right: 2025. Chhattisgarh, Gujarat, Mizoram, Odisha and Tripura show 2023 only, because their 2025 map export was held back while those states were test states. Their 2025 values are in the national layer (Figure 9). Montages made by `docs/report/final/make_atlas.py`.

![](figures/atlas/chhattisgarh.png)

![](figures/atlas/gujarat.png)

![](figures/atlas/jharkhand.png)

![](figures/atlas/karnataka.png)

![](figures/atlas/kerala.png)

![](figures/atlas/madhya-pradesh.png)

![](figures/atlas/maharashtra.png)

![](figures/atlas/mizoram.png)

![](figures/atlas/odisha.png)

![](figures/atlas/tripura.png)

<div class="pb"></div>

## Appendix B. Result files submitted with this report

The soft copy is one archive, `Malaria_Mapping_Report_Bhagotra_Nair_2026-12-11.zip`, with this structure. The `project/` folder is an exact copy of the tracked files of the project repository at the commit of this report, for the paths listed.

| Path in the archive | Content |
|---|---|
| `FINAL_REPORT.pdf` | This report |
| `README_SUBMISSION.md` | What each folder holds, and how to rerun the code |
| `project/docs/report/` | This report's source (`final/FINAL_REPORT.md`), the full project report `PROJECT_REPORT.pdf` with its source table `REPORT_SOURCES.md`, `BEFORE_AFTER.md`, `LITERATURE_COMPARISON.md`, the independent review `REVIEW_B13.md`, and all figures with their scripts (`figures/`, `final/figures/`) |
| `project/docs/planning/checks/` | The dated check folders: every saved command output behind the numbers in this report |
| `project/docs/planning/` | The decision log, hand-over notes, slice list, coverage table and literature review |
| `project/docs/methods/`, `project/docs/predictor/` | Method files; predictor report, forecast and outlook reports |
| `project/maps/demonstration/` | 143 exported map images: every state 2023 and 2025, the national map, the Jharkhand pilot |
| `project/maps/multi-state/`, `project/maps/disease-maps/` | The earlier T&S comparison and state-level maps (received material) |
| `project/maps/interactive/` | the QGIS project (`india-mosquito-atlas.qgz`, the only one) and vector layers, including the national district layer; the large rasters are left out for size (the V2-H scores are in `runs/`) |
| `project/data/observations/`, `project/data/predictor/`, `project/data/suitability_outlook/` | Parsed NCVBDC tables and crosswalks; predictor panels and the 2026 forecast; outlook district tables and rasters |
| `project/data/boundaries/` | The district boundary file |
| `project/runs/` | V2-H scores under rule N1, 1 km rasters and district tables |
| `project/scripts/`, `project/tests/`, `project/requirements.txt` | All code and the automated tests |

A second, smaller archive, `Malaria_Mapping_Report_Bhagotra_Nair_2026-12-11_compact.zip`, holds the report, the code, the tests, the documents with all check folders and figures, and the observation and predictor tables, without the map image folders, `runs/`, the QGIS layers and the boundary file.

The Earth Engine rasters and the papers are not included: the rasters because of their size (the scripts in `scripts/gee/` and `scripts/area/` recreate them from the public data sets in Table 8), and the papers because of copyright (they are listed in Section 8).

## Appendix C. Decision log (summary)

| Date (2026) | Decision |
|---|---|
| Early Nov | D1–D7: years 2022 to 2025, never mixed in one layer; boundaries `output.shp`, new units added into old parents, a count never split; indigenous cases as the model outcome; the NCVBDC population rule D5. |
| 12 Nov | Owner's answers to the professor's issues (Maharashtra note, case definition, methods, population errors). |
| 13–14 Nov | 2025 source rules; Karnataka 2025 split recorded as a source mismatch; **malaria only**. |
| 15 Nov | Malaria models for Madhya Pradesh, Maharashtra, Karnataka and Kerala; Jharkhand pilot method as version 1. |
| 19 Nov | Version 2 method approved. |
| 21 Nov | Seven core states for the model; Gujarat, Mizoram and Tripura as observation maps. |
| 23 Nov | Population rule with missing Census value; V2-S comparator dropped; V2-H selected on development data. |
| 25–26 Nov | Predictor protocol, selection, freeze and hold-out; the exposure of the test states recorded. |
| 29 Nov | V2 freeze record (180 files); 2026 forecast built and frozen. |
| 30 Nov | Transfer and hold-out checks accepted; outlook built; UP year swap repaired. |
| 1–7 Dec | National district map of all 36 states; area map tool; second-computer check. |
| 9 Dec | Earlier T&S models compared with V2-H in seven states; forecast method checked on 2024 and 2025. |
| 11 Dec | One QGIS project; V2-H for 7 more states; next-year pipeline finished; outlook rule for 2026 (mean of all years). |
| 11 Dec | This report. |

Source: `docs/planning/DECISIONS.md`.
