# Supplementary material: District-level malaria mapping in India, 2022 to 2025

**Supplementary material, 11 December 2026.** This document is the full technical supplement to the main project report. It holds the full map atlas (Section 5.11), detailed verification tables, the full list of limitations (Section 6.2), open decisions (Section 6.3), the decisions register (Appendix A), the repository file map (Appendix B), and document gap notes (Appendix C).

**Authors:** Muskan Vikas Bhagotra (2024B1A10784P) and Aaditya R Nair (2024B1AB0755P), MSc. Biological Sciences, Birla Institute of Technology and Science (BITS) Pilani, Pilani, Rajasthan, India.

**Supervisor:** Prof. Vishal Saxena, BITS Pilani.

**Acknowledgement:** The 2023 state suitability models described in Section 2.3 and compared in Section 5.10 were built in an earlier project by Tarun Pillai and Samarth Lonar under the supervision of Prof. Vishal Saxena [`docs/reports/Malaria_MCE_Presentation.pptx`].

Rule for this report: every number is copied from a file in the repository. The source path follows each number in square brackets. The table of numbers, files and quoted lines is in `docs/report/REPORT_SOURCES.md` (for the sections written up to 7 December). The results added on 9 December were computed in their own check folders, which are cited where they are used.

## 1. Background of the work

### Abstract

Malaria is a vector-borne disease, and district maps help programme managers to see where it is reported. This project builds district-level malaria maps for India from the government district tables of the National Centre for Vector Borne Diseases Control (NCVBDC) for 2022 to 2025. We parsed the tables, checked them against the printed totals, and joined them to a national district boundary file through a crosswalk. The observation maps now cover 36 states and union territories and 682 map units [`docs/planning/checks/national_fallback_2026-12-06/build_output.txt`]. We then asked whether the environment explains where malaria is reported. We built an environmental suitability score in two versions: a fuzzy AHP score (version 1) and a habitat score (version 2, V2-H). We chose V2-H on two states (Madhya Pradesh and Jharkhand, 2022–2023), recorded the choice with file hashes, and then compared it on four other states for 2024–2025. V2-H ranked districts better than version 1 in Odisha and Chhattisgarh (two transfer checks; Chhattisgarh used 21 of 26 units). It gave no clear gain over version 1 in Maharashtra and Karnataka. In all four states, last year's rate ranked districts better than both suitability scores. In seven further states that had an older suitability model, neither the old model nor V2-H ranked the 2023 districts as well as the 2022 rate (Section 5.10). A separate predictor test showed that nothing beat last year's rate; its environment term was tested on development data only. So the 2026 forecast repeats the 2025 rate and adds an empirical 80% range [`docs/predictor/FORECAST.md`]. Run as if made one year earlier, the same forecast method ranked the 2024 and 2025 districts with a pooled Spearman rho of +0.84 and +0.83 [`docs/planning/checks/b18_2026-12-09/proxy_output.txt`]. The 2026 table is not yet published, so the 2026 forecast itself is not yet scored. The tests were fixed before they were run, but they were not blind: the held-out values had been opened earlier in the predictor run. We list the limits and the decisions that stay open.

### Why district malaria mapping is needed

India accounted for about 79% of malaria cases in South-East Asia in 2023 [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 3]. Reported malaria varies by district and by year across India. National NCVBDC tables report cases, blood tests, and population for each reporting unit. State averages hide local hotspots, so vector control teams need district-level maps to set priorities [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 3].

A district observation map and an environmental suitability map answer different questions. An observation map turns government case tables into a district picture of reported burden. A suitability map asks where climate, land cover, water, and terrain suit the mosquito vector. Programme managers must not mix up the two maps. Each suitability map carries this warning: it is not a forecast of cases [`docs/planning/DECISIONS.md`, section "User decision, 15 November 2026: build the three state models"; `MODEL_OVERVIEW.md`].

### The 2023 project and the problem that drove this work

The project began from six state models of 2023 malaria suitability (Bihar, Haryana, Himachal Pradesh, Punjab, Rajasthan, and Uttarakhand) and related Uttar Pradesh work built by Tarun Pillai and Samarth Lonar [`docs/planning/STATE_COVERAGE.csv`, `docs/demonstration/STATUS.md`, `docs/reports/Malaria_MCE_Presentation.pptx`]. An early review found that the old model ranked districts in the wrong direction in some states: suitability correlated negatively with reported malaria rates in Rajasthan (−0.42) and Haryana (−0.35) [`docs/planning/PROFESSOR_ISSUES.md`, A4]. That finding, together with missing Earth Engine export scripts and source-table errors, drove the 2026 rebuild of the national observation maps, the physical habitat model (V2-H), and the persistence forecast.

## 2. Introduction

### 2.1 Aims

We set five aims for this project:

1. Build checked district observation maps of malaria cases and annual parasite incidence (API) for all of India, for 2022 to 2025.
2. Build an environmental suitability score for selected states, and test it on data that it did not see.
3. Test whether any environmental or clinical variable predicts next year's district rate better than last year's rate.
4. Publish an honest forecast for 2026 and a suitability outlook.
5. Record every decision, check, and limit, so that a reader can repeat the work.

The scope is malaria only. The authors decided this on 14 November 2026 [`docs/planning/DECISIONS.md`, section "User decision, 14 November 2026: malaria only"].

### 2.2 Definitions

Table 1 defines the main terms used in this report.

Table 1. Definitions of terms used in this report.

| Term | Meaning in this report |
|---|---|
| API | Annual parasite incidence: cases per 1,000 people in a year. "Indigenous API" uses indigenous cases only |
| Indigenous, imported | Cases infected inside the reporting district or state, and cases infected elsewhere, as printed by NCVBDC |
| Reporting unit | One row of the NCVBDC district table (a district, a municipal corporation marked `Mc#`, or a project unit) |
| Map unit | One polygon or group of polygons of the boundary file that carries a value. 682 map units is not 682 districts: some are unions (Mumbai), some are old parent districts that hold newer districts, and one is the Jammu and Kashmir polygon "DATA NOT AVAILABLE" with no reporting unit |
| State-step | One state and one pair of consecutive years, for example Bihar 2023→2024 |
| Development, hold-out, transfer check | States and years used to choose a method; states and years used to test it afterwards; an extra test on two states added after the plan |
| Freeze | A record of SHA-256 hashes of the method's files, written before a test; a verifier recomputes the hashes |
| Spearman rho | Rank correlation between two lists of districts, from −1 (reverse order) to +1 (same order) |
| Partial rho | The rank correlation of a score with the API after last year's API is accounted for: does the score add anything? |
| Block bootstrap | Resampling 1° × 1° squares of districts, so that neighbouring districts are resampled together, to get a 95% interval |
| 80% range | The forecast range that should hold the actual value in 8 of 10 units if it is well calibrated |
| Descriptive, not blind | A comparison on data that the team had already seen; it shows what happened but is not a blind test |

### 2.3 Work received from Tarun Pillai and Samarth Lonar

We inherited the baseline repository from Tarun Pillai (20222B1A40898P) and Samarth Lonar (2022B1A41587P), who worked under Prof. Vishal Saxena at BITS Pilani [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 1]. Their files entered the repository in the first commit on 6 November 2026 (`2026-11-06 Establish reproducible mosquito mapping baseline`; `dashboards/uttar-pradesh/`, `maps/multi-state/`, `maps/disease-maps/`, `PROJECT_GUIDE.md`, and `docs/reports/`).

**Method and nine layers.** Their framework used fuzzy-normalized environmental layers combined by Analytic Hierarchy Process (AHP) weights (`Suitability = Σ(Wi × Xi)`) in QGIS, followed by district mean zonal statistics and Spearman rank correlation against 2023 NVBDCP data [`docs/reports/Malaria_MCE_Presentation.pptx`, slides 5–8; `docs/reports/Malaria_MCE_Methodology_Report.docx`, section 2]. They also ran a Mann–Whitney U test between top and bottom suitability quartiles (Q4 vs Q1), an ABER-adjusted partial correlation, and a Differential Evolution sensitivity check (`scipy.optimize.differential_evolution`, `seed=42`, `maxiter=1000`, `popsize=30`) [`docs/reports/Malaria_MCE_Presentation.pptx`, slides 7, 12]. They used nine criteria:

1. Rainfall (`Rain`, yearly, CHIRPS).
2. Water Distance (`WaterDist`, yearly, JRC Surface Water or Sentinel-2 MNDWI).
3. Land Surface Temperature (`LST`, yearly, MODIS MOD11A2).
4. Vegetation Index (`NDVI`, yearly, Sentinel-2 / Landsat / MODIS).
5. Moisture Index (`NDMI`, yearly, Sentinel-2 / Landsat / MODIS).
6. Population Density (`PopDensity`, static, WorldPop 2020).
7. Water Proximity (`WaterProx_JRC`, static, JRC Global Surface Water ≥ 7 months/yr).
8. Elevation (`Elevation`, static, SRTM 30 m DEM).
9. Seasonal Water (`SeasonalWater`, static, JRC 1–6 months/yr; replaced `NDWI` in their multi-state v2 framework, while Uttar Pradesh kept `NDWI`) [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 5; `docs/reports/Malaria_MCE_Methodology_Report.docx`, section 2.1; `docs/reports/GEE_Methodology (1).docx`, section 3.2].

**State-adapted AHP weights and consistency ratios (CR).** Rather than using one national weight vector (such as Sarkar et al. 2019, CR = 0.09), Tarun and Samarth built separate 9×9 Saaty pairwise matrices per state [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 10; `scripts/multi-state/state_config.py`]. Table 2 lists the weights and CR values from their slides, methodology reports, and `scripts/multi-state/state_config.py`. Note that `Tarunv2.pdf` records a separate Uttar Pradesh v2 matrix (CR = 0.0116) from `state_config.py` (CR = 0.0113) and their earlier UP v1 matrix (`UP_Validation_Methodology.docx`, CR = 0.0242).

Table 2. State-adapted AHP weights (%) and consistency ratios received from the 2023 project.

| Criterion | UP v1 | UP (`state_config.py`) | UP v2 (`Tarunv2.pdf`) | Uttarakhand | Punjab | Haryana | Bihar | Rajasthan | Himachal Pradesh | Delhi (`state_config.py`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rain | 28.26 | 6.5 | 7.10 | 4.9 | 7.4 | 7.8 | 4.9 | 7.3 | 5.3 | 8.1 |
| WaterDist | 19.15 | 11.2 | 12.11 | 9.1 | 21.5 | 14.4 | 4.9 | 12.8 | 9.2 | 13.6 |
| LST | 14.47 | 6.5 | 6.81 | 4.9 | 7.4 | 7.8 | 4.3 | 7.3 | 5.3 | 8.1 |
| NDVI | 8.66 | 18.8 | 19.60 | 15.2 | 7.4 | 7.8 | 16.5 | 4.0 | 14.3 | 3.4 |
| NDMI | 5.51 | 18.8 | 18.80 | 15.2 | 7.4 | 7.8 | 16.5 | 4.0 | 14.3 | 3.4 |
| PopDensity | 6.04 | 18.8 | 19.60 | 9.1 | 12.7 | 14.4 | 18.6 | 12.8 | 5.3 | 34.8 |
| WaterProx_JRC | 3.88 | 6.5 | 9.70 | 5.5 | 12.7 | 14.4 | 16.5 | 22.3 | 5.8 | 13.2 |
| Elevation | 2.49 | 1.9 | 1.90 | 27.1 | 2.1 | 2.0 | 9.0 | 7.3 | 37.3 | 2.0 |
| SeasonalWater | - (NDWI 11.55) | 11.2 | - (NDWI 4.30) | 9.1 | 21.5 | 23.8 | 8.8 | 22.3 | 3.3 | 13.2 |
| CR | 0.0242 | 0.0113 | 0.0116 | 0.0060 | 0.0113 | 0.0069 | 0.0050 | 0.0028 | 0.0088 | 0.0169 |

Source: [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 10; `docs/reports/Malaria_MCE_Methodology_Report.docx`, section 2.4; `docs/reports/Tarunv2.pdf`, page 2; `docs/reports/UP_Validation_Methodology.docx`, section 2.4; `scripts/multi-state/state_config.py`].

**Validation numbers per state.** Table 3 summarizes the 2023 validation metrics reported in their presentation and reports. In Uttar Pradesh, their earlier v1 report also tested 2022 to 2024 against corrected IR (`UP_Malaria_Methodology_Report.docx`, section 4.2: 2022 IR rho = −0.320, p = 0.005; 2023 IR rho = +0.249, p = 0.031, ABER-adjusted partial rho = +0.285; 2024 IR rho = +0.045, p = 0.700) and API (`Malaria_GIS_Final_Report.docx`, section 1.7: 2022 API rho = −0.4165, p = 0.0002; 2023 API rho = +0.3036, p = 0.0081; 2024 API rho = −0.0045, p = 0.9697).

Table 3. 2023 validation results reported by Tarun Pillai and Samarth Lonar.

| State | Districts (n) | 2023 Cases | AHP rho | p-value | Optimised (DE) rho | Notes in their reports |
|---|---:|---:|---:|---:|---:|---|
| Uttarakhand | 13 | 24 | +0.597 | 0.031 (*) | +0.819 | 91.7% of cases in Q4; MW Q4/Q1 p = 0.035; mountain / elevation-driven |
| Uttar Pradesh (v2) | 75 | 9,918 | +0.2885 (vs IR); +0.2851 (vs API) | 0.0121 (IR); 0.0132 (API) | +0.3848 (IR); +0.3760 (API) | ABER partial rho = +0.2914 (p = 0.0112); MW Q4/Q1 ratio 2.6x (p = 0.0158) |
| Bihar | 38 | 1,234 | +0.228 | 0.169 (ns) | +0.346 | Bimodal north flood-plain vs south forest-fringe ecology; Q4 cases 36.0% |
| Punjab | 22 | 44 | −0.243 | 0.274 (ns) | +0.252 | Near-elimination state; Q4 cases 20.5% |
| Haryana | 22 | 85 | −0.358 | 0.097 (ns) | +0.114 | Near-elimination state; Ghaggar flooding missed by optical JRC; Q4 cases 10.6% |
| Rajasthan | 33 | 2,263 | −0.427 | 0.017 (sig − inv) | −0.050 | Western burden (Barmer 967, Jaisalmer 191) driven by *An. stephensi* |
| Himachal Pradesh | 12 | 2 | +0.393 | 0.206 (ns) | +0.400 | Near-elimination state (2 cases); statistically unvalidatable |

Source: [`docs/reports/Malaria_MCE_Presentation.pptx`, slides 14–15; `docs/reports/Malaria_MCE_Methodology_Report.docx`, sections 3.1, 3.3; `docs/reports/Tarunv2.pdf`, page 3].

**Tools, maps, and rasters received.** Tarun and Samarth used Google Earth Engine (JavaScript API), QGIS 3.4 (Raster Calculator, `native:zonalstatisticsfb`, PyQGIS console), and Python 3.x (NumPy, SciPy, pandas, openpyxl) [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 6]. We received six state suitability rasters and QGIS projects (`states/Bihar/`, `states/Haryana/`, `states/Himachal Pradesh/`, `states/Punjab/`, `states/Rajasthan/`, `states/Uttarakhand/`), pre-exported fuzzy GeoTIFFs for those six states plus Uttar Pradesh, 18 state maps and 6 national disease maps in `maps/multi-state/`, 9 disease maps in `maps/disease-maps/`, and 4 HTML dashboards in `dashboards/uttar-pradesh/`. The inherited repository held no GEE JavaScript export script [`docs/methods/gee_export.md`, "What we know about the old exports"], and their three methodology documents disagreed on compositing periods and water masks [`docs/methods/gee_export.md`].

**Stated limits in their reports.** Their slides and reports noted five limits: (1) monsoon cloud cover masks optical Landsat imagery in JRC Seasonal Water, underestimating Ghaggar and Kosi flooding; (2) single-year 2023 validation mixes vector-control effects with ecology; (3) urban container-breeding *An. stephensi* in western Rajasthan is missed by rural/forest layers; (4) Bihar's bimodal north/south ecology exceeds one AHP matrix; and (5) small district counts (n = 11 to 13 in Delhi, HP, Uttarakhand) give low statistical power, while UP 2024 rasters suffered variance collapse (σ = 0.039 against 0.109 in 2022 and 0.115 in 2023) [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 18; `docs/reports/UP_Malaria_Methodology_Report.docx`, section 4.3].

**What we kept, what we changed, and why.** We kept the six inherited 2023 state models unmodified in `states/` and in the atlas [`docs/demonstration/STATUS.md`, section 2], kept the 9-layer fuzzy AHP method as our Version 1 (OLD) baseline with frozen Jharkhand weights [`docs/methods/jharkhand_malaria_method.md`], and kept the inherited maps and dashboards as baseline material. We made four major changes:

1. *Rebuilt data tables and crosswalk:* Because `PROFESSOR_ISSUES.md` (A4) flagged negative correlations in Rajasthan (−0.42) and Haryana (−0.35), UP's `UP_Malaria_Consolidated.csv` contained a 2022/2024 column swap [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T00:51Z], and old state Excel files lacked national total checks, we parsed NCVBDC 2022–2025 tables for all 36 states and union territories and mapped them to `output.shp` through a checked crosswalk.
2. *Rebuilt Earth Engine exports:* Because no GEE script existed in the repository and day LST scored against air-temperature thresholds left 41% zero cells in Rajasthan [`docs/planning/PROFESSOR_ISSUES.md`, A4], we wrote `scripts/gee/export_raw_layers.js` to export raw physical units and reconstruct the stored Bihar rasters [`docs/methods/gee_export.md`].
3. *Replaced subjective AHP with V2-H:* Because AHP weights had no fitted justification and elevation citations in `state_config.py` were unverified [`docs/planning/S01_REVIEW.md`], we built V2-H (`docs/methods/malaria_method_v2.md`) from ERA5-Land 2 m air temperature, relative humidity, ESA WorldCover tree/built-up shares, and MERIT Hydro stream proximity.
4. *Added formal evaluation and forecasting:* We replaced single-year descriptive correlations with a SHA-256 frozen selection (`selection.json`), paired 1°×1° block-bootstrap hold-out tests against last year's API, a persistence forecast (`B0`) with empirical 80% bounds, and spatial hotspot tests (`HOT-01`).

## 3. Methods, step by step

### 3.1 Step 1: Get the source tables

*Inherited vs. 2026 work:* Tarun and Samarth used per-state `*_gov.xlsx` files for 2023 only [`scripts/multi-state/state_config.py`]. We collected national NCVBDC district tables for 2022 to 2025, plus state cross-check reports and the national boundary shapefile (Table 4).

Table 4. Sources of epidemiological tables, boundaries, and satellite layers.

| Source | Publisher | Years | Repository path |
|---|---|---|---|
| District malaria tables (Excel and PDF) | NCVBDC annual malaria reports | 2022, 2023, 2024 | `data/disease-reports/Malaria-AnnualReport-2022.xlsx`, `data/disease-reports/Malaria-AnnualReport-2023.xlsx`, `data/disease-reports/Malaria-Annual-Report-2024.xlsx` and the matching PDF files |
| District malaria table (PDF only) | NCVBDC annual malaria report | 2025 | `data/disease-reports/ncvbdc-malaria-2025.pdf` |
| District boundary file | No provenance file exists | mixed vintage | `data/boundaries/india-districts/output.shp` |
| Census 2011 population (attribute of the boundary file) | Census of India, stored in the boundary file | 2011 | same file, fields `distcode` and `totalpopul` |
| Maharashtra Public Health Department note (used to cross-check Maharashtra units; marked "For Internal Circulation Only", and the authors decided to use it for educational work) | Government of Maharashtra, Maharashtra Health Note (March 2025) | 2021 to 2024 | `data/disease-reports/maharasthra.pdf` |
| Kerala second source (2024) | Kerala DHS 2024 report, kept beside the NCVBDC table | 2024 | `data/observations/kerala/` |
| Satellite and climate layers | Exported from Google Earth Engine | 2022 to 2025 | `exports/gee-exports/<State>/`; script `scripts/gee/export_raw_layers.js` |

The NCVBDC 2025 file has no Excel version. The parsers read it with `pdftotext -layout`, and the 2025 source hash is printed in `docs/planning/checks/andhra_2026-12-05/parse_output.txt` (SHA-256 `8e322071213338eaad7033c772a807fda757d934dfb381d2ad6a2459c4ca3b10`).

### 3.2 Step 2: Parse and check totals

*Inherited vs. 2026 work:* Tarun and Samarth loaded state Excel sheets with `openpyxl` and hit an undetected 2022/2024 column swap in `UP_Malaria_Consolidated.csv` and an RDT omission in early UP IR calculations [`docs/reports/UP_Malaria_Methodology_Report.docx`, section 2.2; `docs/planning/HANDOFF_B.md`, entry of 2026-11-30T00:51Z]. We wrote dedicated parsers in `scripts/observations/` that enforce blank-vs-zero rules and check unit sums against printed state totals.

Each parsed table keeps one row for each reporting unit, disease, period, and source. A blank cell means "not reported" and never 0 [`data/observations/README.md`]. The checks compare the sum of the unit rows with the printed state total for total cases, indigenous cases, imported cases, tests, and population (Table 5).

Table 5. Source total checks and layer checks by group of states (December 2026 batches included).

| Group of states | Parsed rows, 2022 to 2024 | State-years checked, 2022 to 2024 | Failed source checks | Layer checks | Source |
|---|---|---|---|---|---|
| Five original states | 503 rows (488 reporting units and 15 printed totals) | 15 | 0 (all 15 match the printed totals) | 84 layer checks for the seven states built by 22 November, 0 failed, 1 SOURCE_MISMATCH | `data/observations/README.md`, `docs/planning/checks/b7_2026-11-22/builder_run.txt`, `data/observations/crosswalk/README.md` |
| Seven older states | 678 rows | 21 | 0 | 84 layer checks, 0 failed | `docs/planning/checks/older_2026-11-30/parse_output.txt`, `docs/planning/checks/older_2026-11-30/sums_2022_2024.txt`, `docs/planning/checks/older_2026-11-30/layers_output.txt` |
| Five north-east states | 307 rows | 15 | 0 | 60 layer checks, 0 failed | `docs/planning/checks/ne_2026-11-30/parse_output.txt`, `docs/planning/checks/ne_2026-11-30/sums_2022_2024.txt`, `docs/planning/checks/ne_2026-11-30/layers_output.txt` |
| West Bengal | 90 rows | 3 | 0 | 12 layer checks, 0 failed | `docs/planning/checks/wb_2026-11-30/parse_output.txt`, `docs/planning/checks/wb_2026-11-30/layers_output.txt` |
| Twelve states and union territories | 373 rows | 36 | 1 | 144 layer checks, 2 failed | `docs/planning/checks/rest_2026-12-01/parse_output.txt`, `docs/planning/checks/rest_2026-12-01/sums_2022_2024.txt`, `docs/planning/checks/rest_2026-12-01/layers_output.txt` |
| Andhra Pradesh | 81 rows | 3 | 0 | 12 layer checks, 0 failed | `docs/planning/checks/andhra_2026-12-05/parse_output.txt`, `docs/planning/checks/andhra_2026-12-05/layers_output.txt` |

The 2022 to 2024 sums for the older states and the north-east states print "failed checks: 0" [`docs/planning/checks/older_2026-11-30/sums_2022_2024.txt`, `docs/planning/checks/ne_2026-11-30/sums_2022_2024.txt`]. The Gujarat, Mizoram, and Tripura unit sums for 2022 print PASS [`docs/planning/checks/b8_2026-11-22/sums.txt`]. The failed checks that remain are source problems and not code errors:

- **Andaman and Nicobar Islands 2023:** unit populations add to 397 against a printed 398 [`docs/planning/checks/rest_2026-12-01/sums_2022_2024.txt`].
- **Tamil Nadu 2025:** units sum to 192 indigenous cases against 189 printed, and to 132 imported cases against 135 printed. Total cases agree [`docs/planning/checks/rest_2026-12-01/parse_output.txt`].
- **Karnataka 2025:** district rows give 450 indigenous and 244 imported cases. The printed state row gives 455 and 239. Both totals are 694. The authors approved this exact tuple as `SOURCE_MISMATCH`, and no case was moved [`docs/planning/DECISIONS.md`, section "User decision, 14 November 2026: Karnataka 2025 source exception"].

For the states that carry model work, independent second-route checks agree with the layers (Table 6).

Table 6. Second-route verification checks.

| Check | Result | Source |
|---|---|---|
| Rebuild of the 2026 forecast inputs | 408 of 408 units match the stored 2025 API and population | `docs/planning/HANDOFF_B.md`, B10 entry |
| Original PDF lines for the forecast units | 155 rows checked; 155 pass; 0 fail | `docs/planning/HANDOFF_B.md`, B10 entry |
| Odisha and Chhattisgarh transfer check | indigenous cases equal the layer values in 168 of 168 unit-years | `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md` |
| Maharashtra and Karnataka hold-out check | 195 unit-years checked; 0 differ | `docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md` |

The code has unit tests. A full run on 30 November printed `Ran 218 tests` and `OK (skipped=1)` [`docs/planning/checks/atlas_rank_2026-11-30/unittest.txt`]. The latest full run, on 7 December after the area map tool was added, printed `Ran 256 tests` and `OK (skipped=1)` [`docs/planning/checks/area_tool_2026-12-07/full_suite.txt`]. The December observation work ran on the collaborator's Windows machine, where a subset of 27 tests printed `FAILED (failures=1, errors=2)` because `pdftotext` and one Excel input file were missing on that machine [`docs/planning/checks/rest_2026-12-01/tests_output.txt`]. The December tables are therefore checked by the source-total sums and layer checks above and not by the full test suite.

We recorded these known source problems as printed:

- **Maharashtra 2024, indigenous split:** Gadchiroli shows 0 indigenous and 6,698 imported cases, against 5,866 and 0 in 2023. The state indigenous count falls from 15,206 to 1,724. The split is not reliable, so the 2024 Maharashtra tests use total cases [`docs/planning/DECISIONS.md`, D4].
- **Jharkhand:** reports 0 imported cases in all 72 district rows and the 3 state total rows of 2022 to 2024. The tables keep 0 as printed and add the note "reporting note, not a verified zero" [`data/observations/README.md`].
- **Kerala:** almost all cases are imported: 21 of 954 are indigenous in 2024 [`docs/planning/DECISIONS.md`, D4] and 27 of 1,144 in 2025 [`docs/planning/DECISIONS.md`, entry of 15 November 2026 on Kerala].
- **Population denominators:** Karnataka shows implausible swings (Bagalkote: 2,115, 89, and 2,092 thousand in 2022 to 2024) [`docs/planning/DECISIONS.md`, D5]. Maharashtra Pune and Nagpur jump in 2024. In 2025 the `Mc#` populations of Pune, Nagpur, and Thane overlap their district populations, so the authors chose to add the cases and leave out the `Mc#` population (38 rows sum to 140,655,639 persons, and 131,292,535 without the three `Mc#` rows) [`docs/planning/DECISIONS.md`, 13 November 2026, option 2]. Sindhudurg 2024 prints 634 thousand; the rule replaces it with the 2022–2023 mean, 845.5 thousand, flagged "imputed denominator" [`docs/planning/DECISIONS.md`, 12 November 2026]. Rajasthan populations fall in several old districts from 2023 to 2024 (Alwar 4679 to 2476 thousand), probably because new districts took their land (inferred) [`docs/planning/checks/fill_2026-11-30/rajasthan_population_drops.txt`]. The 2025 PDF prints the same population for Srikakulam and Tirupati (2350262) [`docs/planning/checks/andhra_2026-12-05/tirupati_population_2025.txt`].
- **Decision D5 reconciliation:** The 29 November reconciliation keeps the 23 November rule: when a Census 2011 value is missing, use the NCVBDC population and keep the rate [`docs/planning/DECISIONS.md`, entries of 29 November 2026].
- **Uttar Pradesh year swap:** In `UP_Malaria_Consolidated.csv`, column 2022 equals the 2024 source and column 2024 equals the 2022 source in all 75 districts. A corrected copy exists, and the original files stay unchanged [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T00:51Z]. The superseded table `UP_Validation_Merged.csv` holds the same swap [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T01:19Z].
- **Footnote marks:** The marks `#` and `##` have no legend in the NCVBDC PDFs. The project reads `#` as "non-civil reporting unit" and labels it "inferred" [`data/observations/README.md`].
- **Unverified citations:** The elevation thresholds in `scripts/multi-state/state_config.py` cite four references that are not confirmed to say what the code comment claims [`docs/planning/S01_REVIEW.md`].

### 3.3 Step 3: Build the crosswalk to the boundary file

*Inherited vs. 2026 work:* Tarun and Samarth joined each state's table to separate per-state GeoJSON or shapefile layers (`states/<State>/*.geojson`). We unified all 36 states and union territories onto one national boundary file (`data/boundaries/india-districts/output.shp`) via explicit crosswalk tables.

The boundary file has 693 polygons in WGS 84 and no provenance file [`data/observations/crosswalk/README.md`]. Its vintage is mixed: Madhya Pradesh has 50 polygons (predating 2013 Agar Malwa), Maharashtra has 36 polygons with Palghar, Telangana has 31, Ladakh is separate, Dadra and Nagar Haveli and Daman and Diu are still separate, and Karnataka has 30 polygons [`data/observations/crosswalk/README.md`, table "Boundary file: vintage evidence"]. Thirty-three polygons have `distcode = #N/A` and no Census fields.

The crosswalk maps each reporting unit to polygons using five rules: `exact`, `rename`, `aggregate_up`, `union_polygons`, and `unallocated` [`data/observations/crosswalk/README.md`]. The `aggregate_up` rule adds a new district into its old parent polygon and never splits a count (decision D3 and 12 November decision B4 in `docs/planning/DECISIONS.md`). The first crosswalk has 748 rows (476 of 488 malaria rows mapped, 12 unallocated) [`data/observations/crosswalk/README.md`]. The twelve-state batch has 451 rows (294 exact, 99 renames, 54 aggregate-up, 4 union rules) [`docs/planning/checks/rest_2026-12-01/crosswalk_output.txt`].

Main boundary adjustments:

- **Karnataka:** Project units A.M.U. and U.K.P.N. have no evidenced host district and stay unallocated (2 cases in 2022, 11 in 2023, 6 in 2024) [`data/observations/crosswalk/README.md`].
- **Maharashtra:** Mumbai is one union of two polygons. "Nashik MC#" maps to Nagpur because its counts match the Nagpur corporation counts in the Maharashtra note [`data/observations/crosswalk/README.md`].
- **Chhattisgarh:** The boundary file has 27 polygons and the layer has 26 map units. Six new districts join their parents, and Raigarh, Baloda Bazar, and Sarangarh-Bilaigarh form one union unit [`data/observations/crosswalk/README.md`].
- **Andhra Pradesh:** The file has 13 old districts, while NCVBDC reports 26 districts in 2022–2024 and 28 in 2025. Each new district joins the old district holding its headquarters; eight new districts also took land from a second old district [`docs/planning/HANDOFF_B.md`, entry of 2026-12-05T12:25Z; `docs/planning/checks/andhra_2026-12-05/crosswalk_output.txt`].
- **Jammu and Kashmir:** One polygon named "DATA NOT AVAILABLE" has no NCVBDC reporting unit in any year. Nine Kashmir-division districts have no reporting unit in 2022 and 2023 [`docs/planning/HANDOFF_B.md`, entries of 2026-11-30T20:14Z and 2026-12-06T06:34Z].
- **Union territories:** Daman and Diu and Dadra and Nagar Haveli are merged under one name in memory [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T20:14Z].

Population denominator rule D5 uses the NCVBDC population of the same row and year and compares it with the Census 2011 population of the same polygons. A ratio outside 0.9 to 1.6 in two or more years leaves the rate unvalidated [`docs/planning/DECISIONS.md`, D5; `docs/planning/HANDOFF_B.md`, entry of 2026-12-06T05:53Z]. The median ratio in the first five states is 1.19 [`data/observations/crosswalk/README.md`]. When a rate is blank only because Census 2011 is missing, the layer uses NCVBDC population (`census_unavailable`). For other blanks, December batches fill the rate with Census 2011 population (58 map-unit years in the twelve-state batch, 10 in Andhra Pradesh, 8 in West Bengal) [`docs/planning/checks/rest_2026-12-01/layers_output.txt`, `docs/planning/checks/andhra_2026-12-05/layers_output.txt`, `docs/planning/checks/wb_2026-11-30/layers_output.txt`]. On the national map, a group check of 14 old districts with their split-off districts restored 55 district-years in Chhattisgarh, Gujarat, and Tripura [`docs/planning/HANDOFF_B.md`, entry of 2026-12-06T05:53Z; `docs/planning/checks/jk_style_2026-12-06/build_output.txt`]. Bangalore (Karnataka) stays unvalidated in 2022, 2023, and 2025 [`docs/planning/checks/national_fallback_2026-12-06/bangalore_ratio.txt`].

### 3.4 Step 4: Make the observation maps

*Inherited vs. 2026 work:* Tarun and Samarth exported static government case maps for six states (`maps/multi-state/*_govt_cases_map.png`). We built checked QGIS layers and interactive projects for all 36 states and union territories across 2022 to 2025.

The maps join NCVBDC unit rows to polygons via the crosswalk. API equals total cases per 1,000 people using the NCVBDC population of the same row and year (D5). Each state-year has a total-case layer and an indigenous-case layer with its warning text (D4). Missing values are grey and reported 0 is white [`docs/demonstration/DEMO_SCRIPT.md`, section 2]. The national QGIS project `maps/interactive/india-district-malaria.qgz` holds one "choose one" group of 8 measure layers (total cases and API, 2022 to 2025) on one pooled colour scale [`docs/planning/checks/national_2026-12-01/reopen_check.txt`, `docs/planning/checks/national_fallback_2026-12-06/build_output.txt`]. A separate layer styles the Jammu and Kashmir "DATA NOT AVAILABLE" polygon with hatching [`docs/planning/checks/jk_style_2026-12-06/reopen_check.txt`].

### 3.5 Step 5: Version 1 suitability (the inherited AHP method, with our corrections)

*Inherited vs. 2026 work:* Version 1 directly uses Tarun and Samarth's 9-layer fuzzy AHP architecture (`docs/methods/jharkhand_malaria_method.md`), keeping their exact fuzzy formulas and Jharkhand AHP weights as the frozen Version 1 (OLD) baseline across later states while also testing corrected variants (`C+` and `C−`) in Jharkhand and Madhya Pradesh.

Version 1 scores each 1 km cell on nine fuzzy layers combined with AHP weights [`docs/methods/jharkhand_malaria_method.md`, sections 3.1 and 4]. The district score is the mean of the valid cell scores. Table 7 lists the nine layers and fuzzy functions.

Table 7. Version 1 layers, inputs, and fuzzy functions.

| Criterion | Input | Function |
|---|---|---|
| Rain | June to September rain | linear, 0 to 1500 mm |
| Temperature | day land-surface temperature | trapezoid 18, 22, 30, 35 °C |
| NDVI | MODIS calendar NDVI | linear, 0.1 to 0.7 |
| NDMI | MODIS calendar NDMI | linear, −1 to 1 |
| PopDensity | WorldPop 2020 | persons per cell / 2000 |
| Elevation | SRTM | 1 at 100 m or below, 0 at 800 m or above |
| WaterDist | distance to water | 1 − distance / 4903 m |
| WaterProx_JRC | distance to water | 1 − distance / 5000 m |
| SeasonalWater | seasonal water share | identity |

Source: [`docs/methods/jharkhand_malaria_method.md`, section 3.1].

The AHP weights are NDVI 0.162, NDMI 0.162, Temperature 0.151, Elevation 0.151, Rain 0.103, WaterDist 0.087, WaterProx_JRC 0.087, PopDensity 0.049, and SeasonalWater 0.049, with consistency ratio 0.0066 [`docs/methods/jharkhand_malaria_method.md`, section 4]. The method file warns that this ratio is low partly because the matrix comes from one set of scores.

In Jharkhand, version 1 also tested a corrected form (`C+`) using ERA5-Land 2 m air temperature (trapezoid 18, 24, 28, 32 °C) and year-matched WorldPop population (`R2025A`), plus `C−` (reversed population direction). The Madhya Pradesh run used the Jharkhand weights as version 1, labelled "Jharkhand weights, not justified for Madhya Pradesh" [`docs/planning/DECISIONS.md`, entry of 15 November 2026 on Madhya Pradesh]. All later states used the frozen Jharkhand OLD method as version 1 [`docs/planning/DECISIONS.md`, entry of 21 November 2026].

### 3.6 Step 6: Earth Engine exports

*Inherited vs. 2026 work:* Because Tarun and Samarth left no GEE script in the repository [`docs/methods/gee_export.md`], we wrote `scripts/gee/export_raw_layers.js` to export raw physical units (mm, °C, index, metres, persons) for both Version 1 reconstruction and Version 2 inputs.

The script exports candidate raw bands in Earth Engine's default EPSG:4326 grid (1 km at 0.008983152841195°, 100 m for PopDensity, 30 m for Elevation) [`docs/methods/gee_export.md`]. We applied the old fuzzy formulas locally in Python (`scripts/gee/fuzzy.py`) and compared outputs against the stored Bihar 2023 layers (`scripts/gee/compare_bihar.py`). Round 1 reproduced Bihar LST (MAE 0, max 0), Elevation (exact), PopDensity (exact, confirming persons per 100 m cell / 2000), and WaterProx_JRC (MAE 0.0015), and identified the CHIRPS June–September linear rule for Rain (MAE 0.009, r = 0.9995) [`docs/methods/gee_export.md`, "Round 1 results"]. We also documented a Sentinel-2 QA60 cloud-masking jump between 2022–2023 (Jharkhand mean NDVI 0.15 and 0.18) and 2024–2025 (0.42 and 0.47), so V2-H avoided Sentinel-2 composites [`docs/methods/gee_export.md`, "Known source issue"]. For V2-H production, `export_raw_layers.js` exports monthly CHIRPS rain and ERA5-Land temperature and relative humidity (36 bands per year), static ESA WorldCover v200 tree/built-up shares, and MERIT Hydro upstream drainage area [`docs/methods/gee_export.md`].

### 3.7 Step 7: Version 2 suitability (V2-H)

*Inherited vs. 2026 work:* V2-H is wholly new 2026 work, replacing Tarun and Samarth's 9-layer subjective AHP with an unweighted three-part physical habitat score [`docs/methods/malaria_method_v2.md`].

V2-H follows `docs/methods/malaria_method_v2.md`, approved by the authors on 19 November 2026. For each 1 km cell and year:

```
H_r   = (tree_share + stream_proximity) / 2
H_u   = builtup_share
C     = mean over the 12 months of  f_T(T_month) x f_RH(RH_month)
score = C x max(H_r, H_u)
```

Source: [`docs/methods/malaria_method_v2.md`, section 5.2].

- `f_T` is a trapezoid at 18, 24, 28, and 32 °C on monthly 2 m air temperature. `f_RH` is a trapezoid at 40, 55, 80, and 95% relative humidity. Both come from Sarkar et al. (2019, *Geospatial Health*) for *P. falciparum* [`docs/methods/malaria_method_v2.md`, section 5.2].
- Streams are MERIT Hydro cells with an upstream area of 10 km² or more. Proximity falls linearly from 1 at the stream to 0 at 1000 m. The 1000 m value comes from a paper on *An. minimus* (a different species), and the 10 km² threshold has no quoted source [`docs/methods/malaria_method_v2.md`, section 5.2].
- The score has no weight tuned on case data. The equal weights, the product, and the maximum are marked "not justified" in the method file.
- **Rule N1:** fills an empty monthly climate cell inside a state with the nearest valid cell in the same state, up to 20 cells away. The largest distance seen was 16.28 cells, so no cell stays empty [`docs/planning/DECISIONS.md`, 26 November 2026].
- **Coverage rule:** a district needs 90% of its area valid in the common mask, or it is left out [`docs/methods/malaria_method_v2.md`, section 6].
- **Dropped comparator:** V2-S (an adapted Sarkar 2019 index) was dropped before any outcome was opened because OpenLandMap soil codes without a legend name cover 44.407% of Kerala, above the 10% limit [`docs/planning/DECISIONS.md`, 23 November 2026].

### 3.8 Step 8: Selection and freeze

*Inherited vs. 2026 work:* Wholly new 2026 procedure; Tarun and Samarth had no frozen selection step.

Development selection used only Madhya Pradesh and Jharkhand for 2022 and 2023. For each candidate, `scripts/v2/select.py` computes the Spearman rank correlation between the district score and indigenous API, then takes the mean over the four state-years. If the two best candidates are within 0.05, the first in the fixed order V1, V2-H, V2-S wins [`docs/methods/malaria_method_v2.md`, section 9.1]. The freeze record `docs/planning/checks/v2-freeze-2026-11-29/selection.json` hashes 180 files and states the exposure of later test states. `scripts.v2.verify_freeze` recomputes every hash [`docs/planning/DECISIONS.md`, entry of 29 November 2026 (2026-11-29T15:43Z)]. The record was regenerated at 2026-11-29T22:19:12Z after a verifier fix without changing the selection [`docs/planning/DECISIONS.md`, entry of 29 November 2026 (2026-11-29T22:30Z)].

### 3.9 Step 9: Evaluation design

*Inherited vs. 2026 work:* Tarun and Samarth tested single-year Spearman correlations, ABER-adjusted partial rho, and Mann–Whitney Q4 vs Q1 tests without a baseline or spatial bootstrap [`docs/reports/Malaria_MCE_Presentation.pptx`, slide 12]. We added separate development/hold-out/transfer roles (Table 8), last year's API as a baseline, and a 1°×1° spatial block bootstrap.

**State roles.** Development data are Madhya Pradesh and Jharkhand (Table 8). Nobody could keep the later states blind because the predictor run of 25 November 2026 opened their 2024 and 2025 values before the V2 freeze record was written [`docs/planning/DECISIONS.md`, 26 November 2026].

Table 8. Roles of the states in the suitability tests.

| Role | States | Years | Source |
|---|---|---|---|
| Development selection | Madhya Pradesh, Jharkhand | 2022 and 2023 | `docs/methods/malaria_method_v2.md`, section 9.1 |
| Primary hold-out | Maharashtra, Karnataka | 2024 and 2025 | `docs/methods/malaria_method_v2.md`, section 9.3 |
| Description only | Kerala | 2024 and 2025 | `docs/methods/malaria_method_v2.md`, section 9.3 |
| Separate transfer checks | Odisha, Chhattisgarh | 2024 and 2025 | `docs/planning/DECISIONS.md`, entry of 21 November 2026 |

**Outcome and baseline.** The outcome is indigenous API, except Maharashtra 2024 (total-case API) and Maharashtra 2025 (baseline = 2024 total-case API) because the 2024 indigenous split is unreliable. The baseline is last year's API of the same type [`docs/methods/malaria_method_v2.md`, section 9.3].

**Statistics and success rule.** Metrics are Spearman rho with a 95% interval, partial rho after last year's API, and top-vs-bottom quarter mean API. Difference intervals come from a paired 1°×1° block bootstrap (2,000 resamples, seed 20261116) [`docs/methods/malaria_method_v2.md`, section 9.4]. V2-H beats version 1 only if the mean difference and its full 95% block interval lie above 0; the same rule applies against last year's API [`docs/methods/malaria_method_v2.md`, sections 9.5 and 9.3].

**Run-once guards.** Odisha and Chhattisgarh wrote `holdout.json` once at 2026-11-29T22:50:25Z after an earlier run stopped on a union unit [`docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`]. Maharashtra and Karnataka wrote their protocol at 2026-11-29T23:36:23Z and ran once at 2026-11-29T23:44:17Z [`docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md`].

### 3.10 Step 10: Predictor test

*Inherited vs. 2026 work:* Wholly new 2026 analysis (`scripts/predictor/`, `docs/planning/predictor/P4_PROTOCOL.md`).

The predictor test evaluates five candidates (Table 9) for forecasting `log(API of next year + 0.1)`.

Table 9. Predictor candidates tested in `P4_PROTOCOL.md`.

| Name | Forecast |
|---|---|
| B0 | log(API of Y−1 + 0.1), that is, last year's rate |
| B1 | mean of log(API + 0.1) of Y−1 and Y−2 |
| M1 | ridge on last year's API, tests examined and a state effect |
| M2 | M1 plus the version 1 OLD score |
| M3 | M2 plus last year's change |

Source: [`docs/planning/predictor/P4_PROTOCOL.md`, section 2].

The ridge penalty grid is 0.01, 0.1, 1, 10, and 100. Selection takes the highest mean rho over the 8 common development state-steps, with a 0.05 parsimony margin favouring simpler models in order B0, B1, M1, M2, M3 [`docs/planning/predictor/P4_PROTOCOL.md`, sections 3 and 4]. The protocol was written at 2026-11-25T22:16:02Z, selection at 22:17:13Z, freeze at 22:25:28Z, and hold-out at 22:38:09Z [`docs/predictor/REPORT.md`, section 2].

### 3.11 Step 11: 2026 forecast

*Inherited vs. 2026 work:* Wholly new 2026 work (`scripts/predictor/forecast.py`, `docs/predictor/FORECAST.md`).

Following Step 10, the 2026 point forecast repeats each unit's 2025 indigenous API. The 80% uncertainty range uses the 10th and 90th percentiles of observed one-year log changes `log(API_{t+1} + 0.1) − log(API_t + 0.1)`, clamped to hold the point forecast. Expected cases equal forecast API times 2025 NCVBDC population. The freeze record was written at 2026-11-29T17:36:01Z [`docs/predictor/FORECAST.md`].

### 3.12 Step 12: Suitability outlook

*Inherited vs. 2026 work:* Wholly new 2026 work (`scripts/v2/outlook.py`, `docs/predictor/OUTLOOK.md`).

The outlook computes the mean V2-H score over 2022 to 2025 in each 1 km cell and its four-year standard deviation as a second layer. It is a 2022–2025 climatology, not a weather or case forecast. Its backtest predicts year Y from earlier years using last year or the mean of earlier years. The freeze record was written at 2026-11-29T23:18:52Z [`docs/predictor/OUTLOOK.md`].

### 3.13 Step 13: Hotspot statistics (HOT-01)

*Inherited vs. 2026 work:* Wholly new 2026 work (`scripts/hotspots/hot01.py`).

HOT-01 computes global Moran's I and local indicators of spatial association (LISA) on `log(API + 0.1)` for Madhya Pradesh, Maharashtra, and Karnataka (2022 to 2025). Neighbours use queen contiguity. Tests use 9,999 permutations, seed 20261130, and Benjamini–Hochberg correction at q ≤ 0.05 within each state-year [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T01:13Z].

### 3.14 Step 14: Area map tool

*Inherited vs. 2026 work:* Tarun and Samarth configured one state at a time in `scripts/multi-state/state_config.py`. We built a single-command pack builder (`scripts/area/`, documented in `docs/area_tool.md`) that generates V2-H scores, the 2022–2025 outlook, and the 2026 forecast for any Indian state or district:

```sh
/usr/bin/python -m scripts.area --state "Madhya Pradesh" --district Betul --out runs/area/betul
```

**Flow.** The tool: (1) matches the state or district in `output.shp` (accepting current names such as Odisha, Chhattisgarh, and Puducherry); (2) checks that Earth Engine exports exist; (3) scores each year with frozen V2-H (`scripts/v2/habitat.py`, unchanged); (4) computes the 2022–2025 outlook using `scripts/v2/outlook.py`; and (5) joins the frozen 2026 forecast by boundary `objectid`. A district pack is cut from the whole-state build because rule N1 fills climate gaps inside the state.

**Outputs and new states.** Each pack writes `area_districts.csv`, one map sheet (`map.png`, `map.pdf`) on the fixed 0–0.60 suitability scale of the QGIS atlas, a README stating state-specific limits, and a SHA-256 manifest with the command and git commit. If exports are missing, the tool generates a state-boxed Earth Engine script and exits with code 3 (for example, listing 6 missing exports and box `[9270, 2698, 9836, 3070]` for Bihar [`docs/planning/checks/area_tool_2026-12-07/missing_exports_Bihar.txt`]).

### 3.15 Step 15: Next-year pipeline (work in progress)

*Inherited vs. 2026 work:* Wholly new work in progress (`docs/planning/NEW_YEAR_PLAN.md`).

To let a future student add a new year (such as 2026) without altering scripts hashed in `selection.json`, a small wrapper module (`scripts/newyear.py`) and updated `outlook.py` year arguments are in development. Running `python -m scripts.newyear <year> --check` inspects raw exports and observation CSVs per state without writing files, and `--run` builds the new V2-H layers, updates the multi-year outlook, and scores the 2026 forecast when the 2026 table becomes available (documented in `docs/NEW_YEAR_RUNBOOK.md`).

## 4. Software and data sources with URLs

### 4.1 Software, libraries, and data sources

Table 10 lists all software, libraries, Earth Engine datasets, and data sources used in this project and in the inherited 2023 project, together with their observed versions and URLs.

Table 10. Software, Python libraries, Earth Engine datasets, and epidemiological data sources.

| Name | Version (observed) | URL | What it was used for |
|---|---|---|---|
| Python | 3.14.8 (`software_versions.txt`); 3.x in 2023 project | `https://www.python.org/` | Parsing, models, statistics, QGIS automation, tests, HTML/PDF build |
| NumPy | 2.5.4 (`software_versions.txt`) | `https://numpy.org/` | Array math, raster algebra, AHP eigenvector weights (2023 & 2026) |
| pandas | 2.3.3 (`software_versions.txt`) | `https://pandas.pydata.org/` | Observation tables, crosswalk joins, predictor panels (2023 & 2026) |
| SciPy | 1.18.1 (`software_versions.txt`) | `https://scipy.org/` | Spearman rho, partial rho, Mann–Whitney U, differential evolution (2023 & 2026) |
| openpyxl | 3.1.5 (`software_versions.txt`) | `https://openpyxl.readthedocs.io/` | Reading NCVBDC and state `.xlsx` workbooks (2023 & 2026) |
| GeoPandas | 1.1.4 (`software_versions.txt`) | `https://geopandas.org/` | Vector spatial joins, district boundary handling |
| Shapely | 2.2.0 (`software_versions.txt`) | `https://shapely.readthedocs.io/` | Polygon geometry operations |
| pyproj | 3.8.0 (`software_versions.txt`) | `https://pyproj4.github.io/pyproj/` | Coordinate reference transforms and geodetic areas |
| Matplotlib | 3.11.2 (`software_versions.txt`) | `https://matplotlib.org/` | Report figures (`docs/report/figures/`) and raster previews |
| GDAL (`osgeo.gdal`) | 3.13.3 (`software_versions.txt`) | `https://gdal.org/` | GeoTIFF reading/writing, rasterization, zonal summaries |
| QGIS | 3.44.15 (saved `.qgz`); 4.2.3 on build host; 3.4 in 2023 slides | `https://qgis.org/` | Interactive `.qgz` projects, styling, Raster Calculator, `native:zonalstatisticsfb`, PyQGIS rendering |
| Poppler `pdftotext` & `pdftoppm` | 26.10.0 (`software_versions.txt`) | `https://poppler.freedesktop.org/` | Layout-preserving extraction of NCVBDC 2025 PDF; PDF page rendering |
| Git | 2.56.0 (`software_versions.txt`) | `https://git-scm.com/` | Version control (`docs/planning/TEAM_PLAN.md`) |
| GitHub | private repo `f1ytrp/india-mosquito-mapping` | `https://github.com/f1ytrp/india-mosquito-mapping` | Code hosting and `model-inputs-v1` archive release |
| Chromium | 155.0.8059.84 (`software_versions.txt`) | `https://www.chromium.org/` | Headless HTML-to-PDF rendering (`docs/report/build_pdf.py`) |
| Google Earth Engine | Cloud Code Editor (JS API) | `https://code.earthengine.google.com` | Satellite and climate layer export (`scripts/gee/export_raw_layers.js`, and 2023 exports) |
| CHIRPS Daily | `UCSB-CHG/CHIRPS/DAILY` | `https://developers.google.com/earth-engine/datasets/catalog/UCSB-CHG_CHIRPS_DAILY` | Monsoon and monthly rainfall (V1, V2 monthly exports) |
| MODIS Terra LST | `MODIS/061/MOD11A2` | `https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD11A2` | 8-day 1 km day/night LST (V1) |
| MODIS Terra Vegetation | `MODIS/061/MOD13A2` | `https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD13A2` | 16-day 1 km NDVI (V1) |
| MODIS Terra Reflectance | `MODIS/061/MOD09A1` | `https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD09A1` | 8-day surface reflectance for NDMI (V1) |
| Sentinel-2 SR Harmonized | `COPERNICUS/S2_SR_HARMONIZED` | `https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED` | Monsoon NDVI, NDMI, MNDWI water mask (V1) |
| ERA5-Land Monthly Aggregated | `ECMWF/ERA5_LAND/MONTHLY_AGGR` | `https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_MONTHLY_AGGR` | Monthly 2 m air temperature and dewpoint for RH (V2-H, V1 C+) |
| JRC Global Surface Water | `JRC/GSW1_4/GlobalSurfaceWater` | `https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_GlobalSurfaceWater` | Permanent and seasonal 30 m water occurrence (V1) |
| WorldPop 2020 | `WorldPop/GP/100m/pop` | `https://developers.google.com/earth-engine/datasets/catalog/WorldPop_GP_100m_pop` | 2020 100 m population density (V1) |
| WorldPop R2025A | `WorldPop/GP/100m/R2025A/v1/pop` | `https://developers.google.com/earth-engine/datasets/catalog/WorldPop_GP_100m_R2025A_v1_pop` | Year-matched 100 m population (V1 C+, V2 extra) |
| ESA WorldCover v200 | `ESA/WorldCover/v200` | `https://developers.google.com/earth-engine/datasets/catalog/ESA_WorldCover_v200` | 2021 10 m tree and built-up cover shares (V2-H) |
| MERIT Hydro v1.0.1 | `MERIT/Hydro/v1_0_1` | `https://developers.google.com/earth-engine/datasets/catalog/MERIT_Hydro_v1_0_1` | 3 arc-sec upstream drainage area for streams ≥ 10 km² (V2-H) |
| SRTM GL1 DEM | `USGS/SRTMGL1_003` | `https://developers.google.com/earth-engine/datasets/catalog/USGS_SRTMGL1_003` | 30 m elevation (V1) |
| OpenLandMap USDA Soil | `OpenLandMap/SOL/SOL_GRTGROUP_USDA-SOILTAX_C/v01` | `https://developers.google.com/earth-engine/datasets/catalog/OpenLandMap_SOL_SOL_GRTGROUP_USDA-SOILTAX_C_v01` | Soil taxonomy tested for dropped V2-S comparator |
| NCVBDC Malaria Index | - | `https://ncvbdc.mohfw.gov.in/index1.php?lang=1&level=1&sublinkid=5784&lid=3689` | Official portal for 2022–2025 annual malaria reports |
| NCVBDC Malaria Report 2023 | - | `https://ncvbdc.mohfw.gov.in/Doc/Malaria-AnnualReport-2023.pdf` | 2023 district malaria report |
| NCVBDC Malaria Report 2024 | - | `https://ncvbdc.mohfw.gov.in/Doc/Malaria-Annual-Report-2024.pdf` | 2024 district malaria report |
| NCVBDC Malaria Report 2025 | - | `https://ncvbdc.mohfw.gov.in/WriteReadData/l892s/87226817751785920429.pdf` | 2025 district malaria table (PDF only) |
| Kerala DHS IDSP 2024 | - | `https://dhs.kerala.gov.in/wp-content/uploads/2025/06/IDSP-Annual-Data-2024.pdf` | Second-source cross-check for Kerala 2024 |
| SimpleMaps | - | `https://simplemaps.com` | Source note recorded in `data/boundaries/source-shapefiles/license_gis.txt` |

Sources: [`docs/planning/checks/present_2026-12-11/software_versions.txt`, `requirements.txt`, `scripts/gee/export_raw_layers.js`, `docs/reports/Malaria_MCE_Presentation.pptx`, `docs/planning/RESEARCH_STARTERS.md`, `data/retrieval-2026-11-06/sources.csv`, `data/observations/malaria_ncvbdc_2025_notes.md`, `docs/planning/SOURCE_CHECKS_2026-11-07.csv`].

### 4.2 Reproducibility and workspace organization

- **Code:** Observation scripts are in `scripts/observations/`, version 1 and version 2 in `scripts/pilot/` and `scripts/v2/`, the predictor in `scripts/predictor/`, hotspots in `scripts/hotspots/`, Earth Engine exports in `scripts/gee/`, the area map tool in `scripts/area/`, and the QGIS builders in `scripts/build_qgis_atlas.py`, `scripts/build_demo_project.py`, and `scripts/build_next_year_layers.py`. Tests are in `tests/`.
- **Check folders:** Each work step saved its outputs in a dated folder under `docs/planning/checks/`. The newest observation work is in `national_2026-12-01`, `rest_2026-12-01`, `andhra_2026-12-05`, `national_fallback_2026-12-06`, `demo_national_2026-12-06`, and `jk_style_2026-12-06`.
- **Freeze records:** The V2 record (`docs/planning/checks/v2-freeze-2026-11-29/selection.json`), the predictor freeze, the forecast freeze (`data/predictor/forecast_2026/forecast_freeze.json`), and the outlook freeze (`data/suitability_outlook/outlook_freeze.json`) store SHA-256 hashes. A plain re-run into a frozen folder is refused.
- **QGIS projects:** `maps/interactive/india-district-malaria.qgz` (national map), `maps/interactive/malaria-demonstration.qgz` (demonstration), and `maps/interactive/india-mosquito-atlas.qgz` (atlas). The national project was saved by QGIS 3.44.15 and reopens with 0 invalid layers [`docs/planning/checks/jk_style_2026-12-06/reopen_check.txt`].
- **Poppler vs Xpdf:** The B10 check found that the Xpdf `pdftotext` shipped with Git for Windows lays out the 2025 PDF differently and failed 154 of 155 rows, so the parsers require Poppler `pdftotext` [`docs/planning/HANDOFF_B.md`, B10 entry].
- **Two lanes:** The two authors worked in two parallel branches with shared-file rules [`docs/planning/TEAM_PLAN.md`]. One author handled exports, models, and QGIS projects; the other author handled observations, crosswalks, papers, and independent checks.
- **Second computer:** The area map tool ran again on the collaborator's Windows computer. Every district value agreed within 1.2e-13, and 23 of 30 rasters were identical byte for byte [`docs/planning/checks/b12_2026-12-07/RESULT.md`].
- **Data and code availability:** Code, parsed tables, layers, and check folders live in a private Git repository shared by the authors; access can be given on request. NCVBDC annual reports are public government documents. The Maharashtra Public Health Department note is marked "For Internal Circulation Only" and was used for cross-checks only (Section 3.1). Earth Engine rasters are not all stored in Git due to size; `scripts/gee/` and `scripts/area/` recreate them from public datasets.

## 5. Results

### 5.1 Coverage

The observation maps cover all 36 states and union territories in 682 district map units, with four years, 2022 to 2025 [`docs/planning/checks/national_fallback_2026-12-06/build_output.txt`, `docs/planning/checks/national_fallback_2026-12-06/reopen_check.txt`]. Table 11 lists the map units by state.

Table 11. Map units by state in the national district layer.

| State or union territory | Map units | State or union territory | Map units |
|---|---:|---|---:|
| Chhattisgarh | 26 | Gujarat | 33 |
| Jharkhand | 24 | Karnataka | 30 |
| Kerala | 14 | Madhya Pradesh | 50 |
| Maharashtra | 35 | Mizoram | 8 |
| Odisha | 30 | Tripura | 8 |
| Andhra Pradesh | 13 | Arunachal Pradesh | 15 |
| Assam | 27 | Manipur | 9 |
| Meghalaya | 11 | Nagaland | 11 |
| Bihar | 38 | Haryana | 21 |
| Himachal Pradesh | 12 | Punjab | 22 |
| Rajasthan | 33 | Uttar Pradesh | 75 |
| Uttarakhand | 13 | Andaman and Nicobar Islands | 3 |
| Chandigarh | 1 | Delhi | 1 |
| Goa | 2 | Jammu and Kashmir | 21 |
| Ladakh | 2 | Lakshadweep | 1 |
| Puducherry | 4 | Sikkim | 4 |
| Tamil Nadu | 32 | Telangana | 31 |
| Dadra and Nagar Haveli and Daman and Diu | 3 | West Bengal | 19 |

Source: [`docs/planning/checks/national_fallback_2026-12-06/build_output.txt`].

In 2025, 680 of the 682 map units have an API and 74 map units reported 0 cases. The API basis is the NCVBDC population as printed for 625 units, the NCVBDC population after a group check for 13 units, and the Census 2011 population for 42 units [`docs/planning/checks/demo_national_2026-12-06/national_2025_facts.txt`]. Two map units have no API [`docs/planning/checks/demo_national_2026-12-06/national_2025_facts.txt`]: Bangalore, whose population stays unvalidated (Section 3.3), and the Jammu and Kashmir polygon "DATA NOT AVAILABLE", which has no reporting unit [`docs/report/REVIEW_B13.md`, claim 10]. The highest 2025 API values are Bijapur (Chhattisgarh) 30.56, Lawngtlai (Mizoram) 30.01, and Narayanpur (Chhattisgarh) 21.67. The most 2025 cases are in Pashchimi Singhbhum (Jharkhand), 16553, and Kalahandi (Odisha), 13034 [`docs/planning/checks/demo_national_2026-12-06/national_2025_facts.txt`]. Counts and rates pick different districts. Figure 1 shows the 2025 map.

![Figure 1](figures/fig1_national_api_2025.png)

Figure 1. Reported malaria by district, India, 2025: API (total cases per 1,000 people), 682 map units, national class limits pooled over 2022–2025. White = reported 0, grey = no validated rate (Bangalore), hatched = the Jammu and Kashmir polygon with no NCVBDC reporting unit. Script: `docs/report/figures/fig1_national_api_2025.py`.

The coverage table `docs/planning/STATE_COVERAGE.csv` listed malaria rows for 10 states when this report was first drafted. On 7 December 2026, rows for the other 26 states were added, so it now lists 36 states [`docs/planning/checks/coverage_2026-12-07/malaria_state_count.txt`]. Tamil Nadu 2025 is flagged: the printed state total gives 189 indigenous and 135 imported cases, while the district rows sum to 192 and 132 (324 in total either way) [`docs/planning/checks/coverage_2026-12-07/tn_2025_pdf_check.txt`].

### 5.2 Selection result

Table 12 shows the development selection of 23 November 2026 [`docs/planning/HANDOFF.md`, section "Update, 23 November 2026 - V2 inputs filed, V2-H for five states, development selection"].

Table 12. Spearman rho of the district score with the indigenous API, development years.

| Candidate | Jharkhand 2022 | Jharkhand 2023 | Madhya Pradesh 2022 | Madhya Pradesh 2023 | Mean |
|---|---:|---:|---:|---:|---:|
| V1 | −0.037 | 0.183 | 0.329 | 0.29 | 0.191 |
| V2-H | 0.472 | 0.61 | 0.327 | 0.27 | 0.42 |

V2-H was selected. The gain comes from Jharkhand; Madhya Pradesh is level [`docs/planning/HANDOFF.md`, same section]. The label "method chosen after the version 1 hold-out result was seen" stays on these results. Rule N1 changed the climate fill later, but the Madhya Pradesh and Jharkhand scores stayed bit-identical because those states have no empty cell inside [`docs/planning/DECISIONS.md`, entry of 29 November 2026 (2026-11-29T15:43Z)].

Earlier version 1 selections (2022 and 2023) were: Jharkhand OLD +0.0730, C+ +0.0139, and C− +0.0139 [`docs/planning/HANDOFF.md`, section "Update, 15 November 2026: JH-MODEL complete pending user review"], and Madhya Pradesh OLD +0.310 and C+ −0.015 [`docs/planning/HANDOFF.md`, section "Update, 15 November 2026 (night): MP-MODEL version 1 complete pending user review"].

### 5.3 Hold-out results: suitability

**Version 1 in the development states (2024 and 2025).** These years are development years for V2-H and are not a test of it. Table 13 shows the version 1 results against last year's API.

Table 13. Version 1 (OLD) and last year's API, rho with the API (95% interval).

| State and year | OLD | Last year's API | Source |
|---|---|---|---|
| Jharkhand 2024 (n = 24) | +0.013 (−0.45 to +0.41) | +0.944 (+0.82 to +0.98) | `docs/planning/HANDOFF.md`, JH-MODEL update |
| Jharkhand 2025 (n = 24) | +0.078 (−0.39 to +0.52) | +0.950 (+0.83 to +0.99) | `docs/planning/HANDOFF.md`, JH-MODEL update |
| Madhya Pradesh 2024 (n = 50) | +0.31 (+0.03 to +0.54) | +0.82 (+0.67 to +0.92) | `docs/planning/HANDOFF.md`, MP-MODEL update |
| Madhya Pradesh 2025 (n = 50) | +0.03 (−0.27 to +0.31) | +0.70 (+0.52 to +0.83) | `docs/planning/HANDOFF.md`, MP-MODEL update |

The Jharkhand pilot's own reading is that neither score ranks the districts like the reported malaria, and no score interval excludes zero [`docs/planning/HANDOFF.md`, JH-MODEL update].

**V2-H against version 1 and last year's rate (2024 and 2025 mean).** Table 14 shows the four states. The Odisha and Chhattisgarh numbers come from the transfer check, and the Maharashtra and Karnataka numbers from the primary hold-out check.

Table 14. Mean Spearman rho over 2024 and 2025.

| State | Version 1 | V2-H | Last year's rate | V2-H minus V1 (95% block interval) | V2-H minus last year's rate (95% block interval) | Source |
|---|---:|---:|---:|---|---|---|
| Odisha | −0.678 | +0.378 | +0.954 | +1.056 (+0.66 to +1.34), shown | −0.576 (−0.95 to −0.27), not shown | `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md` |
| Chhattisgarh | −0.161 | +0.832 | +0.968 | +0.993 (+0.32 to +1.48), shown | −0.136 (−0.30 to −0.05), not shown | `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md` |
| Maharashtra | +0.603 | +0.620 | +0.849 | +0.017 (−0.10 to +0.14), not shown | −0.229 (−0.45 to −0.08), not shown | `docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md` |
| Karnataka | +0.205 | +0.109 | +0.598 | −0.096 (−0.34 to +0.17), not shown | −0.489 (−0.88 to −0.05), not shown | `docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md` |

The reading is:

- V2-H is clearly better than version 1 in Odisha and Chhattisgarh. Part of the gain is that version 1 ranks the Odisha districts almost in reverse (rho about −0.68 in every year) [`docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`, Part 3].
- V2-H is not shown better than version 1 in Maharashtra or Karnataka.
- Last year's rate beats V2-H in all four states. After last year's rate is known, V2-H adds no clear information: every partial rho 95% interval crosses 0 in Maharashtra, Karnataka, Odisha, and Chhattisgarh [`docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md`, Part 3; `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`, Part 3].
- Chhattisgarh uses 21 of 26 units, and Odisha 29 of 30. Five Chhattisgarh units have case counts but no validated rate in this test: Bastar, Dakshin Bastar Dantewada, Surguja, Durg, and Raipur. Bastar and Dantewada are forest districts in the south, the region that V2-H is built to find [`docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`, Part 4]. The later national-map group check restores their rates, but the B9 test did not use it.
- Maharashtra uses 34 of 35 units, and Karnataka 29 of 30. Mumbai and Bangalore are left out [`docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md`, Part 4].

Figure 2 shows each year separately, with the number of districts.

![Figure 2](figures/fig2_holdout_rho.png)

Figure 2. Spearman rho (95% interval) of version 1, V2-H, and last year's API with the district API in the four test states, 2024 and 2025. Descriptive, not blind: these states' 2024–2025 values were opened in the predictor hold-out of 25 November 2026. Script: `docs/report/figures/fig2_holdout_rho.py`.

The tests compare many states, years, and candidates. No correction for multiple comparisons was applied to these intervals (only the hotspot analysis uses one, Section 3.13). The reading therefore rests on the pattern across states, not on any single interval.

### 5.4 Hold-out results: the predictor test

In development, the mean Spearman rho over the 8 common state-steps was B0 +0.608, B1 +0.637, M1 +0.581, M2 +0.577, and M3 +0.542. B1 scored highest, but the two best were within 0.05, so B0 was selected [`docs/predictor/REPORT.md`, section 3]. The environment score did not help (M2 +0.577 against M1 +0.581).

On the hold-out (8 primary state-steps), the mean rho was B0 +0.845, B1 +0.830, and M1 +0.779 [`docs/predictor/REPORT.md`, section 4]. Table 15 shows the paired differences.

Table 15. Hold-out differences from last year's rate (B0), 2,000 resamples (1,996 used).

| Candidate | Mean difference in rho | 95% interval |
|---|---:|---|
| B1 minus B0 | −0.016 | −0.046 to +0.017 |
| M1 minus B0 | −0.067 | −0.111 to −0.024 |

Source: [`docs/predictor/REPORT.md`, section 4].

The predictor therefore makes no claim over last year's rate [`docs/predictor/REPORT.md`, section 1]. Last year's rate ranks districts well almost everywhere (rho from +0.534 to +0.983 in the primary state-steps). Karnataka is the weakest state for every candidate: B0 +0.663 in 2024 and +0.534 in 2025 [`docs/predictor/REPORT.md`, section 4].

### 5.5 The 2026 forecast and its backtest

The forecast covers 408 units in 16 states [`docs/predictor/FORECAST.md`, section 5; `docs/demonstration/DEMO_SCRIPT.md`, section 6]. It expects 184679.0 indigenous cases in 2026, with a pooled 80% range of 145985.3 to 255845.2 [`docs/predictor/FORECAST.md`, section 5]. The pooled log-change bounds are q_low = −0.184760 and q_high = +0.229305, from 1257 steps. Of the map units, 64 are excluded and 8 Rajasthan units are unallocated [`docs/predictor/FORECAST.md`, section 5].

The backtest predicts 2025 from 2024 with an interval built from earlier steps only. It scores 408 units in 16 states. The pooled Spearman rho is +0.8259, the mean state rho is +0.7164, the pooled MAE of log API is 0.1215, and 0.7917 of the scored units fall inside the 80% range [`docs/predictor/FORECAST.md`, section 4]. Table 16 shows the states.

Table 16. 2025 backtest by state (pooled interval).

| State | Scored units | Spearman rho | MAE (log API) | Inside 80% range |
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

The ranking is good, but the range is badly calibrated within states (the pooled coverage, 0.7917, is close to 0.80): coverage is 0.3333 in Chhattisgarh and Odisha, and 1.0000 in several low-burden states. Bihar has no rank skill (rho −0.023). The report treats the case ranges as rough [`docs/predictor/FORECAST.md`, section 4; `docs/planning/DECISIONS.md`, entry of 29 November 2026 (2026-11-29T17:20Z)]. Figure 3 shows the states sorted by rho.

![Figure 3](figures/fig3_forecast_backtest.png)

Figure 3. Persistence forecast backtest, 2025 predicted from 2024: rank skill and share of units inside the 80% range, by state, sorted by rho. Descriptive, not blind (same label as Figure 2). Script: `docs/report/figures/fig3_forecast_backtest.py`.

**The forecast method on two years (added 9 December 2026).** Because the NCVBDC 2026 table is not yet published, the 2026 forecast cannot be scored before submission. Instead, the frozen procedure (`scripts/predictor/forecast.py`, code unchanged) ran as if made one year earlier, for 2024 and for 2025, using only steps before each target year. Table 17 shows the result [`docs/planning/checks/b18_2026-12-09/proxy_output.txt`, `docs/planning/checks/b18_2026-12-09/RESULT.md`].

Table 17. The forecast method run for 2024 and 2025 (pooled interval).

| Target year | Units (states) | Pooled rho | Mean state rho | MAE (log API) | Inside 80% range | Expected cases (80% range) | Actual cases |
|---|---:|---:|---:|---:|---:|---|---:|
| 2024 from 2023 | 408 (16) | +0.8377 | +0.7415 | 0.1339 | 0.7623 | 169086.0 (148632.2 to 260660.4) | 200587 |
| 2025 from 2024 | 408 (16) | +0.8259 | +0.7164 | 0.1215 | 0.7917 | 200587.0 (170423.9 to 303352.3) | 184679 |

- The ranking is almost the same in both years. Bihar is the exception in both (rho −0.213 and −0.023); its source prints 2 indigenous cases of 906 in 2024 [`docs/planning/STATE_COVERAGE.csv`, Bihar 2024 row].
- The range is wrong within states in both years: Odisha 0.3667 and 0.3333, Chhattisgarh 0.4762 and 0.3333 inside the range, and the low-burden states 1.0000.
- The actual national total falls inside the pooled range in both years. The point forecast was 31501 cases too low in 2024 and 15908 too high in 2025: persistence cannot see a change in the national trend.
- A broader check on the national map file (map rules, not the predictor panel) gives a pooled rho of +0.7478 between the 2024 and 2025 indigenous API over 619 map units in 34 states [`docs/planning/checks/b18_2026-12-09/proxy_output.txt`].

These two years are not a forward test because their values were known when the method was chosen. The first true forward test is still the 2026 score, and `scripts/predictor/score_forecast.py` is ready for it.

### 5.6 The outlook backtest

Table 18 shows the mean over the seven states [`docs/predictor/OUTLOOK.md`]: Madhya Pradesh, Jharkhand, Maharashtra, Karnataka, Kerala, Odisha, and Chhattisgarh.

Table 18. Outlook backtest: predicting the V2-H score of year Y.

| Target | Predictor | Years used | Cell rho | Cell MAE | District rho | District MAE |
|---|---|---:|---:|---:|---:|---:|
| 2024 | last year | 1 | 0.9864 | 0.0167 | 0.9438 | 0.0153 |
| 2024 | mean of earlier years | 2 | 0.9879 | 0.0153 | 0.9446 | 0.0145 |
| 2025 | last year | 1 | 0.9804 | 0.0188 | 0.9361 | 0.0167 |
| 2025 | mean of earlier years | 3 | 0.9911 | 0.0122 | 0.9690 | 0.0107 |

For scale, the standard deviation of district scores inside a state is 0.0487 for target 2025. The pattern of suitability barely changes from year to year. The test says nothing about malaria because it uses the same four years that built the layers [`docs/predictor/OUTLOOK.md`].

### 5.7 Hotspot results

Table 19 shows global Moran's I on the log scale and its pseudo p-value [`docs/planning/checks/hot01_2026-11-30/out/summary.csv`].

Table 19. Moran's I of log(API + 0.1).

| State | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|
| Madhya Pradesh | −0.0131 (p 0.388) | 0.0777 (p 0.1264) | 0.2266 (p 0.0096) | 0.0665 (p 0.1517) |
| Maharashtra | 0.228 (p 0.0067) | 0.254 (p 0.0077) | 0.2998 (p 0.0053) | 0.1951 (p 0.0277) |
| Karnataka | 0.0577 (p 0.0427) | 0.0955 (p 0.0538) | −0.0157 (p 0.2118) | 0.0656 (p 0.1735) |

The Maharashtra 2024 value uses total-case API. Maharashtra clustered in every year, and its significant LISA clusters are low-low groups in Marathwada. Madhya Pradesh clustered only in 2024, and Karnataka is weak. No high-high cluster passes the correction in Maharashtra [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T01:13Z]. Gadchiroli has the highest Maharashtra API, but only 3 neighbours inside the state, so its local test is weak (2022: p 0.031, q 0.1206) [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T01:13Z].

### 5.8 The national map

The national project shows the 682 map units with one colour scale pooled over 2022 to 2025. The API breaks are 0.0027, 0.0071, 0.021, 0.088, and 57. The total-case breaks are 4, 12, 34, 140, and 27209 [`docs/planning/checks/jk_style_2026-12-06/build_output.txt`]. Two kinds of grey remain: the nine Kashmir-division districts in 2022 and 2023, and Bangalore in 2022, 2023, and 2025 [`docs/demonstration/DEMO_SCRIPT.md`, "Likely questions"].

### 5.9 Area map tool verification

The area map tool (`scripts/area/`, Section 3.14) passed five checks:

- **Same results as the checked runs.** A Kerala pack reproduced the checked runs of all four years and the checked outlook: "LARGEST RASTER DIFFERENCE: 0.0; district outlook mismatches: 0". The 14 district outlook rows had 0 differing fields [`docs/planning/checks/area_tool_2026-12-07/check_kerala_equality.txt`].
- **District pack equals the state run.** For the Betul district pack, every value compared with the checked Madhya Pradesh run was equal, including rank 7 in the state ("RESULT: all equal") [`docs/planning/checks/area_tool_2026-12-07/check_betul_district.txt`].
- **Tests.** The tool has 38 unit and end-to-end tests ("Ran 38 tests", "OK") [`docs/planning/checks/area_tool_2026-12-07/test_area_tool.txt`]. The full project suite passed: "Ran 256 tests", "OK (skipped=1)" [`docs/planning/checks/area_tool_2026-12-07/full_suite.txt`].
- **Run time.** A Kerala state pack took 19.612 s and a Madhya Pradesh pack took 1 min 39.620 s [`docs/planning/checks/area_tool_2026-12-07/timings.txt`].
- **Second computer.** Odisha, Chhattisgarh, and a Puri district pack were rebuilt on a Windows computer: district values agree within 1.2e-13 [`docs/planning/checks/b12_2026-12-07/RESULT.md`].
- **Seven new states.** On 9 December the tool built packs for Bihar, Uttar Pradesh, Rajasthan, Haryana, Punjab, Himachal Pradesh, and Uttarakhand after their Earth Engine exports were run; these packs feed Section 5.10 [`docs/planning/checks/b16_six_2026-12-09/RESULT.md`].

![Figure 4](figures/fig4_area_pack_odisha.png)

Figure 4. One area-tool map sheet (Odisha): expected V2-H suitability 2022–2025, spread between years, 2025 score, and the 2026 forecast. Descriptive, not blind (same label as Figure 2). Script: `docs/report/figures/fig4_area_pack_odisha.py`.

The tool adds no new science. It packages the frozen methods and states their limits in every README and map footer: V2-H is relative suitability, last year's case rate beat it in all four hold-out states, the outlook is a climatology, the 2026 forecast covers 16 states, and outside the six evaluated states the score is untested against cases.

### 5.10 The old state models against V2-H (seven states, 2023)

The project began with older AHP suitability models for Bihar, Haryana, Himachal Pradesh, Punjab, Rajasthan, Uttarakhand, and Uttar Pradesh (Section 2.3). On 9 December 2026 these were compared with V2-H for 2023 using the area map tool (Section 3.14) [`docs/planning/checks/b16_bihar_2026-12-09/RESULT.md`, `docs/planning/checks/b16_six_2026-12-09/RESULT.md`].

- **Scores.** The old 2023 rasters (`maps/interactive/<state>-malaria-2023.tif`) lie on the V2-H cell grid, so district means were computed on the same cells and districts without resampling. Uttar Pradesh has no stored raster; its old values are the stored district means of `UP_Suitability_ByDistrict.csv`, joined by name with 10 aliases for renamed districts (75 of 75 joined).
- **Outcome and baseline.** Indigenous API 2023 against the score; last year's (2022) indigenous API as the baseline. Spearman rho uses a 10,000-resample district bootstrap (seed 16). Himachal Pradesh uses total API because only 1 of its 12 districts had an indigenous case in 2023. Rows with fewer than 5 districts with cases are marked as too few.
- **Label.** Descriptive, not blind: these states' case data were used in predictor development [`docs/predictor/REPORT.md`].

Table 20. Rho with the district API 2023 (95% bootstrap interval).

| State | Districts (with cases) | Old model | V2-H | Last year's API | V2-H minus old |
|---|---:|---|---|---|---|
| Bihar | 38 (34) | −0.281 (−0.594 to +0.097) | −0.308 (−0.588 to +0.021) | +0.718 (+0.520 to +0.850) | −0.027 (−0.331 to +0.237) |
| Uttar Pradesh | 75 (71) | +0.202 (−0.045 to +0.421) | −0.019 (−0.228 to +0.195) | +0.823 (+0.702 to +0.893) | −0.220 (−0.427 to +0.014) |
| Rajasthan | 33 (30) | −0.433 (−0.672 to −0.101) | −0.144 (−0.509 to +0.246) | +0.750 (+0.517 to +0.886) | +0.289 (+0.036 to +0.564) |
| Haryana | 21 (15) | −0.407 (−0.763 to +0.069) | −0.460 (−0.796 to +0.016) | +0.522 (+0.100 to +0.830) | −0.053 (−0.361 to +0.190) |
| Punjab | 22 (10) | −0.208 (−0.600 to +0.239) | −0.174 (−0.652 to +0.314) | +0.596 (+0.214 to +0.877) | +0.034 (−0.283 to +0.314) |
| Himachal Pradesh, total API (too few) | 12 (3) | +0.431 (−0.045 to +0.833) | +0.552 (+0.070 to +0.860) | +0.471 (−0.006 to +1.000) | +0.120 (+0.000 to +0.373) |
| Uttarakhand (too few) | 13 (4) | +0.597 (+0.167 to +0.919) | +0.745 (+0.389 to +0.951) | +0.975 (+0.842 to +1.000) | +0.148 (+0.000 to +0.432) |

Source: [`docs/planning/checks/b16_six_2026-12-09/summary.txt`].

- Last year's rate beats both scores in the five states with enough cases; its interval lies above 0 in each of them.
- V2-H is clearly better than the old model only in Rajasthan, where the old model ranked districts in the reverse direction. In Uttar Pradesh the old model is ahead, but the interval reaches +0.014. In Bihar, Haryana, and Punjab the two cannot be told apart.
- The two scores agree with each other more than with cases: their rank correlation runs from +0.499 (Uttar Pradesh) to +0.963 (Himachal Pradesh) [the `compare_output.txt` file of each state].
- The first review's finding (Section 1) holds on the 2023 data of the area map tool: the old model's rho is negative in Rajasthan (−0.433) and Haryana (−0.407).

![Figure 5](figures/fig5_old_vs_new_rho.png)

Figure 5. Old suitability model, V2-H, and last year's API: Spearman rho (95% bootstrap interval) with the district API 2023 in the seven states that have an old model. Open markers: fewer than 5 districts with cases. Descriptive, not blind. Script: `docs/report/figures/fig5_old_vs_new_rho.py`.

### 5.11 Map atlas: all images generated

This atlas includes all 235 map images generated by the project outside Figures 1 to 5 (Figures 1 to 5 appear in Sections 5.1, 5.3, 5.5, 5.9 and 5.10 above) [`docs/planning/checks/present_2026-12-11/image_inventory.txt`]. Note: `runs/v2h-2026-11-29-superseded-no-rain-fill/` (28 images) and `runs/v2h-2026-11-23/*/preview.png` (20 images) are excluded because they were superseded by `runs/v2h-2026-11-29/` under rule N1.

#### National and shared sheets

##### National and shared sheets - 2023 (2 images)

![india-district-malaria-2023-api.png](../../maps/demonstration/india-district-malaria-2023-api.png)
![india-district-malaria-2023-total-cases.png](../../maps/demonstration/india-district-malaria-2023-total-cases.png)

##### National and shared sheets - 2025 (2 images)

![india-district-malaria-2025-api.png](../../maps/demonstration/india-district-malaria-2025-api.png)
![india-district-malaria-2025-total-cases.png](../../maps/demonstration/india-district-malaria-2025-total-cases.png)

##### National and shared sheets - 2026 / Outlook (3 images)

![Atlas QGIS review sheet_forecast.png](../../docs/planning/checks/qgis_review_2026-11-30/renders/sheet_forecast.png)
![Atlas QGIS review sheet_outlook.png](../../docs/planning/checks/qgis_review_2026-11-30/renders/sheet_outlook.png)
![Atlas QGIS review sheet_v2h.png](../../docs/planning/checks/qgis_review_2026-11-30/renders/sheet_v2h.png)

##### National and shared sheets - 2026 (8 images)

![QGIS review legend_2022_api.png](../../docs/planning/checks/b14_2026-12-08/render/legend_2022_api.png)
![QGIS review legend_2022_total.png](../../docs/planning/checks/b14_2026-12-08/render/legend_2022_total.png)
![QGIS review legend_2023_api.png](../../docs/planning/checks/b14_2026-12-08/render/legend_2023_api.png)

![QGIS review legend_2023_total.png](../../docs/planning/checks/b14_2026-12-08/render/legend_2023_total.png)
![QGIS review legend_2024_api.png](../../docs/planning/checks/b14_2026-12-08/render/legend_2024_api.png)
![QGIS review legend_2024_total.png](../../docs/planning/checks/b14_2026-12-08/render/legend_2024_total.png)

![QGIS review legend_2025_api.png](../../docs/planning/checks/b14_2026-12-08/render/legend_2025_api.png)
![QGIS review legend_2025_total.png](../../docs/planning/checks/b14_2026-12-08/render/legend_2025_total.png)

#### Andaman and Nicobar Islands

##### Andaman and Nicobar Islands - 2023 (2 images)

![andaman-and-nicobar-islands-malaria-2023-api.png](../../maps/demonstration/andaman-and-nicobar-islands-malaria-2023-api.png)
![andaman-and-nicobar-islands-malaria-2023-total-cases.png](../../maps/demonstration/andaman-and-nicobar-islands-malaria-2023-total-cases.png)

##### Andaman and Nicobar Islands - 2025 (2 images)

![andaman-and-nicobar-islands-malaria-2025-api.png](../../maps/demonstration/andaman-and-nicobar-islands-malaria-2025-api.png)
![andaman-and-nicobar-islands-malaria-2025-total-cases.png](../../maps/demonstration/andaman-and-nicobar-islands-malaria-2025-total-cases.png)

##### Andaman and Nicobar Islands - 2022-2025 summary (1 image)

![QGIS review sheet_Andaman_And_Nicobar_Islands.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Andaman_And_Nicobar_Islands.png)

#### Andhra Pradesh

##### Andhra Pradesh - 2023 (2 images)

![andhra-pradesh-malaria-2023-api.png](../../maps/demonstration/andhra-pradesh-malaria-2023-api.png)
![andhra-pradesh-malaria-2023-total-cases.png](../../maps/demonstration/andhra-pradesh-malaria-2023-total-cases.png)

##### Andhra Pradesh - 2025 (2 images)

![andhra-pradesh-malaria-2025-api.png](../../maps/demonstration/andhra-pradesh-malaria-2025-api.png)
![andhra-pradesh-malaria-2025-total-cases.png](../../maps/demonstration/andhra-pradesh-malaria-2025-total-cases.png)

##### Andhra Pradesh - 2022-2025 summary (1 image)

![QGIS review sheet_Andhra_Pradesh.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Andhra_Pradesh.png)

#### Arunachal Pradesh

##### Arunachal Pradesh - 2023 (2 images)

![arunachal-pradesh-malaria-2023-api.png](../../maps/demonstration/arunachal-pradesh-malaria-2023-api.png)
![arunachal-pradesh-malaria-2023-total-cases.png](../../maps/demonstration/arunachal-pradesh-malaria-2023-total-cases.png)

##### Arunachal Pradesh - 2025 (2 images)

![arunachal-pradesh-malaria-2025-api.png](../../maps/demonstration/arunachal-pradesh-malaria-2025-api.png)
![arunachal-pradesh-malaria-2025-total-cases.png](../../maps/demonstration/arunachal-pradesh-malaria-2025-total-cases.png)

##### Arunachal Pradesh - 2022-2025 summary (1 image)

![QGIS review sheet_Arunachal_Pradesh.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Arunachal_Pradesh.png)

#### Assam

##### Assam - 2023 (2 images)

![assam-malaria-2023-api.png](../../maps/demonstration/assam-malaria-2023-api.png)
![assam-malaria-2023-total-cases.png](../../maps/demonstration/assam-malaria-2023-total-cases.png)

##### Assam - 2025 (2 images)

![assam-malaria-2025-api.png](../../maps/demonstration/assam-malaria-2025-api.png)
![assam-malaria-2025-total-cases.png](../../maps/demonstration/assam-malaria-2025-total-cases.png)

##### Assam - 2022-2025 summary (1 image)

![QGIS review sheet_Assam.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Assam.png)

#### Bihar

##### Bihar - 2023 (3 images)

![bihar-malaria-2023-api.png](../../maps/demonstration/bihar-malaria-2023-api.png)
![bihar-malaria-2023-total-cases.png](../../maps/demonstration/bihar-malaria-2023-total-cases.png)
![Bihar 2023 old vs V2-H (scores_2023_preview.png)](../../docs/planning/checks/b16_bihar_2026-12-09/pack/scores_2023_preview.png)

##### Bihar - 2025 (2 images)

![bihar-malaria-2025-api.png](../../maps/demonstration/bihar-malaria-2025-api.png)
![bihar-malaria-2025-total-cases.png](../../maps/demonstration/bihar-malaria-2025-total-cases.png)

##### Bihar - 2022-2025 summary (1 image)

![QGIS review sheet_Bihar.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Bihar.png)

##### Bihar - 2026 / Outlook (1 image)

![render_forecast_api_bihar.png](../../docs/planning/checks/atlas_next_year_2026-11-30/render_forecast_api_bihar.png)

#### Chandigarh

##### Chandigarh - 2023 (2 images)

![chandigarh-malaria-2023-api.png](../../maps/demonstration/chandigarh-malaria-2023-api.png)
![chandigarh-malaria-2023-total-cases.png](../../maps/demonstration/chandigarh-malaria-2023-total-cases.png)

##### Chandigarh - 2025 (2 images)

![chandigarh-malaria-2025-api.png](../../maps/demonstration/chandigarh-malaria-2025-api.png)
![chandigarh-malaria-2025-total-cases.png](../../maps/demonstration/chandigarh-malaria-2025-total-cases.png)

##### Chandigarh - 2022-2025 summary (1 image)

![QGIS review sheet_Chandigarh.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Chandigarh.png)

#### Chhattisgarh

##### Chhattisgarh - 2022 (1 image)

![V2-H Chhattisgarh-2022 (preview.png)](../../runs/v2h-2026-11-29/Chhattisgarh-2022/preview.png)

##### Chhattisgarh - 2022-2023 (1 image)

![b7_chhattisgarh_2022_2023.png](../../docs/planning/checks/b7_2026-11-22/b7_chhattisgarh_2022_2023.png)

##### Chhattisgarh - 2023 (3 images)

![chhattisgarh-malaria-2023-api.png](../../maps/demonstration/chhattisgarh-malaria-2023-api.png)
![chhattisgarh-malaria-2023-total-cases.png](../../maps/demonstration/chhattisgarh-malaria-2023-total-cases.png)
![V2-H Chhattisgarh-2023 (preview.png)](../../runs/v2h-2026-11-29/Chhattisgarh-2023/preview.png)

##### Chhattisgarh - 2024 (1 image)

![V2-H Chhattisgarh-2024 (preview.png)](../../runs/v2h-2026-11-29/Chhattisgarh-2024/preview.png)

##### Chhattisgarh - 2025 (1 image)

![V2-H Chhattisgarh-2025 (preview.png)](../../runs/v2h-2026-11-29/Chhattisgarh-2025/preview.png)

#### Dadra and Nagar Haveli and Daman and Diu

##### Dadra and Nagar Haveli and Daman and Diu - 2023 (2 images)

![the-dadra-and-nagar-haveli-and-daman-and-diu-malaria-2023-api.png](../../maps/demonstration/the-dadra-and-nagar-haveli-and-daman-and-diu-malaria-2023-api.png)
![the-dadra-and-nagar-haveli-and-daman-and-diu-malaria-2023-total-cases.png](../../maps/demonstration/the-dadra-and-nagar-haveli-and-daman-and-diu-malaria-2023-total-cases.png)

##### Dadra and Nagar Haveli and Daman and Diu - 2025 (2 images)

![the-dadra-and-nagar-haveli-and-daman-and-diu-malaria-2025-api.png](../../maps/demonstration/the-dadra-and-nagar-haveli-and-daman-and-diu-malaria-2025-api.png)
![the-dadra-and-nagar-haveli-and-daman-and-diu-malaria-2025-total-cases.png](../../maps/demonstration/the-dadra-and-nagar-haveli-and-daman-and-diu-malaria-2025-total-cases.png)

##### Dadra and Nagar Haveli and Daman and Diu - 2022-2025 summary (2 images)

![QGIS review closeup_The_Dadra_And_Nagar_Haveli_And_Daman_And_Diu.png](../../docs/planning/checks/b14_2026-12-08/render/closeup_The_Dadra_And_Nagar_Haveli_And_Daman_And_Diu.png)
![QGIS review sheet_The_Dadra_And_Nagar_Haveli_And_Daman_And_Diu.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_The_Dadra_And_Nagar_Haveli_And_Daman_And_Diu.png)

#### Delhi

##### Delhi - 2023 (2 images)

![delhi-malaria-2023-api.png](../../maps/demonstration/delhi-malaria-2023-api.png)
![delhi-malaria-2023-total-cases.png](../../maps/demonstration/delhi-malaria-2023-total-cases.png)

##### Delhi - 2025 (2 images)

![delhi-malaria-2025-api.png](../../maps/demonstration/delhi-malaria-2025-api.png)
![delhi-malaria-2025-total-cases.png](../../maps/demonstration/delhi-malaria-2025-total-cases.png)

##### Delhi - 2022-2025 summary (1 image)

![QGIS review sheet_Delhi.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Delhi.png)

#### Goa

##### Goa - 2023 (2 images)

![goa-malaria-2023-api.png](../../maps/demonstration/goa-malaria-2023-api.png)
![goa-malaria-2023-total-cases.png](../../maps/demonstration/goa-malaria-2023-total-cases.png)

##### Goa - 2025 (2 images)

![goa-malaria-2025-api.png](../../maps/demonstration/goa-malaria-2025-api.png)
![goa-malaria-2025-total-cases.png](../../maps/demonstration/goa-malaria-2025-total-cases.png)

##### Goa - 2022-2025 summary (1 image)

![QGIS review sheet_Goa.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Goa.png)

#### Gujarat

##### Gujarat - 2022-2023 (1 image)

![b8_gujarat_2022_2023.png](../../docs/planning/checks/b8_2026-11-22/b8_gujarat_2022_2023.png)

##### Gujarat - 2023 (2 images)

![gujarat-malaria-2023-api.png](../../maps/demonstration/gujarat-malaria-2023-api.png)
![gujarat-malaria-2023-total-cases.png](../../maps/demonstration/gujarat-malaria-2023-total-cases.png)

#### Haryana

##### Haryana - 2023 (3 images)

![haryana-malaria-2023-api.png](../../maps/demonstration/haryana-malaria-2023-api.png)
![haryana-malaria-2023-total-cases.png](../../maps/demonstration/haryana-malaria-2023-total-cases.png)
![Haryana 2023 old vs V2-H (scores_2023_preview.png)](../../docs/planning/checks/b16_six_2026-12-09/Haryana/pack/scores_2023_preview.png)

##### Haryana - 2025 (2 images)

![haryana-malaria-2025-api.png](../../maps/demonstration/haryana-malaria-2025-api.png)
![haryana-malaria-2025-total-cases.png](../../maps/demonstration/haryana-malaria-2025-total-cases.png)

##### Haryana - 2022-2025 summary (1 image)

![QGIS review sheet_Haryana.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Haryana.png)

#### Himachal Pradesh

##### Himachal Pradesh - 2023 (3 images)

![himachal-pradesh-malaria-2023-api.png](../../maps/demonstration/himachal-pradesh-malaria-2023-api.png)
![himachal-pradesh-malaria-2023-total-cases.png](../../maps/demonstration/himachal-pradesh-malaria-2023-total-cases.png)
![Himachal Pradesh 2023 old vs V2-H (scores_2023_preview.png)](../../docs/planning/checks/b16_six_2026-12-09/Himachal_Pradesh/pack/scores_2023_preview.png)

##### Himachal Pradesh - 2025 (2 images)

![himachal-pradesh-malaria-2025-api.png](../../maps/demonstration/himachal-pradesh-malaria-2025-api.png)
![himachal-pradesh-malaria-2025-total-cases.png](../../maps/demonstration/himachal-pradesh-malaria-2025-total-cases.png)

##### Himachal Pradesh - 2022-2025 summary (1 image)

![QGIS review sheet_Himachal_Pradesh.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Himachal_Pradesh.png)

#### Jammu and Kashmir

##### Jammu and Kashmir - 2023 (2 images)

![jammu-and-kashmir-malaria-2023-api.png](../../maps/demonstration/jammu-and-kashmir-malaria-2023-api.png)
![jammu-and-kashmir-malaria-2023-total-cases.png](../../maps/demonstration/jammu-and-kashmir-malaria-2023-total-cases.png)

##### Jammu and Kashmir - 2025 (2 images)

![jammu-and-kashmir-malaria-2025-api.png](../../maps/demonstration/jammu-and-kashmir-malaria-2025-api.png)
![jammu-and-kashmir-malaria-2025-total-cases.png](../../maps/demonstration/jammu-and-kashmir-malaria-2025-total-cases.png)

##### Jammu and Kashmir - 2022-2025 summary (1 image)

![QGIS review sheet_Jammu_And_Kashmir.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Jammu_And_Kashmir.png)

#### Jharkhand

##### Jharkhand - 2022 (1 image)

![V2-H Jharkhand-2022 (preview.png)](../../runs/v2h-2026-11-29/Jharkhand-2022/preview.png)

##### Jharkhand - 2023 (3 images)

![jharkhand-malaria-2023-api.png](../../maps/demonstration/jharkhand-malaria-2023-api.png)
![jharkhand-malaria-2023-total-cases.png](../../maps/demonstration/jharkhand-malaria-2023-total-cases.png)
![V2-H Jharkhand-2023 (preview.png)](../../runs/v2h-2026-11-29/Jharkhand-2023/preview.png)

##### Jharkhand - 2024 (6 images)

![jharkhand-pilot-2024-baseline-api-2023.png](../../maps/demonstration/jharkhand-pilot-2024-baseline-api-2023.png)
![jharkhand-pilot-2024-corrected-district-score.png](../../maps/demonstration/jharkhand-pilot-2024-corrected-district-score.png)
![jharkhand-pilot-2024-old-district-score.png](../../maps/demonstration/jharkhand-pilot-2024-old-district-score.png)

![jharkhand-pilot-2024-old-score-1km.png](../../maps/demonstration/jharkhand-pilot-2024-old-score-1km.png)
![jharkhand-pilot-2024-outcome-api-2024.png](../../maps/demonstration/jharkhand-pilot-2024-outcome-api-2024.png)
![V2-H Jharkhand-2024 (preview.png)](../../runs/v2h-2026-11-29/Jharkhand-2024/preview.png)

##### Jharkhand - 2025 (3 images)

![jharkhand-malaria-2025-api.png](../../maps/demonstration/jharkhand-malaria-2025-api.png)
![jharkhand-malaria-2025-total-cases.png](../../maps/demonstration/jharkhand-malaria-2025-total-cases.png)
![V2-H Jharkhand-2025 (preview.png)](../../runs/v2h-2026-11-29/Jharkhand-2025/preview.png)

##### Jharkhand - 2022-2025 summary (1 image)

![Jharkhand-v2h-malaria-suitability.png](../../runs/v2h-2026-11-23/sheets/Jharkhand-v2h-malaria-suitability.png)

#### Karnataka

##### Karnataka - 2022 (1 image)

![V2-H Karnataka-2022 (preview.png)](../../runs/v2h-2026-11-29/Karnataka-2022/preview.png)

##### Karnataka - 2023 (3 images)

![karnataka-malaria-2023-api.png](../../maps/demonstration/karnataka-malaria-2023-api.png)
![karnataka-malaria-2023-total-cases.png](../../maps/demonstration/karnataka-malaria-2023-total-cases.png)
![V2-H Karnataka-2023 (preview.png)](../../runs/v2h-2026-11-29/Karnataka-2023/preview.png)

##### Karnataka - 2024 (1 image)

![V2-H Karnataka-2024 (preview.png)](../../runs/v2h-2026-11-29/Karnataka-2024/preview.png)

##### Karnataka - 2025 (3 images)

![karnataka-malaria-2025-api.png](../../maps/demonstration/karnataka-malaria-2025-api.png)
![karnataka-malaria-2025-total-cases.png](../../maps/demonstration/karnataka-malaria-2025-total-cases.png)
![V2-H Karnataka-2025 (preview.png)](../../runs/v2h-2026-11-29/Karnataka-2025/preview.png)

##### Karnataka - 2022-2025 summary (2 images)

![Karnataka-v2h-malaria-suitability.png](../../runs/v2h-2026-11-23/sheets/Karnataka-v2h-malaria-suitability.png)
![Karnataka-malaria-suitability.png](../../runs/malaria-maps-2026-11-22/Karnataka/Karnataka-malaria-suitability.png)

#### Kerala

##### Kerala - 2022 (1 image)

![V2-H Kerala-2022 (preview.png)](../../runs/v2h-2026-11-29/Kerala-2022/preview.png)

##### Kerala - 2023 (3 images)

![kerala-malaria-2023-api.png](../../maps/demonstration/kerala-malaria-2023-api.png)
![kerala-malaria-2023-total-cases.png](../../maps/demonstration/kerala-malaria-2023-total-cases.png)
![V2-H Kerala-2023 (preview.png)](../../runs/v2h-2026-11-29/Kerala-2023/preview.png)

##### Kerala - 2024 (1 image)

![V2-H Kerala-2024 (preview.png)](../../runs/v2h-2026-11-29/Kerala-2024/preview.png)

##### Kerala - 2025 (3 images)

![kerala-malaria-2025-api.png](../../maps/demonstration/kerala-malaria-2025-api.png)
![kerala-malaria-2025-total-cases.png](../../maps/demonstration/kerala-malaria-2025-total-cases.png)
![V2-H Kerala-2025 (preview.png)](../../runs/v2h-2026-11-29/Kerala-2025/preview.png)

##### Kerala - 2022-2025 summary (2 images)

![Kerala-v2h-malaria-suitability.png](../../runs/v2h-2026-11-23/sheets/Kerala-v2h-malaria-suitability.png)
![Kerala-malaria-suitability.png](../../runs/malaria-maps-2026-11-22/Kerala/Kerala-malaria-suitability.png)

#### Ladakh

##### Ladakh - 2023 (2 images)

![ladakh-malaria-2023-api.png](../../maps/demonstration/ladakh-malaria-2023-api.png)
![ladakh-malaria-2023-total-cases.png](../../maps/demonstration/ladakh-malaria-2023-total-cases.png)

##### Ladakh - 2025 (2 images)

![ladakh-malaria-2025-api.png](../../maps/demonstration/ladakh-malaria-2025-api.png)
![ladakh-malaria-2025-total-cases.png](../../maps/demonstration/ladakh-malaria-2025-total-cases.png)

##### Ladakh - 2022-2025 summary (1 image)

![QGIS review sheet_Ladakh.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Ladakh.png)

#### Lakshadweep

##### Lakshadweep - 2023 (2 images)

![lakshadweep-malaria-2023-api.png](../../maps/demonstration/lakshadweep-malaria-2023-api.png)
![lakshadweep-malaria-2023-total-cases.png](../../maps/demonstration/lakshadweep-malaria-2023-total-cases.png)

##### Lakshadweep - 2025 (2 images)

![lakshadweep-malaria-2025-api.png](../../maps/demonstration/lakshadweep-malaria-2025-api.png)
![lakshadweep-malaria-2025-total-cases.png](../../maps/demonstration/lakshadweep-malaria-2025-total-cases.png)

##### Lakshadweep - 2022-2025 summary (2 images)

![QGIS review closeup_Lakshadweep.png](../../docs/planning/checks/b14_2026-12-08/render/closeup_Lakshadweep.png)
![QGIS review sheet_Lakshadweep.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Lakshadweep.png)

#### Madhya Pradesh

##### Madhya Pradesh - 2022 (1 image)

![V2-H MadhyaPradesh-2022 (preview.png)](../../runs/v2h-2026-11-29/MadhyaPradesh-2022/preview.png)

##### Madhya Pradesh - 2023 (3 images)

![madhya-pradesh-malaria-2023-api.png](../../maps/demonstration/madhya-pradesh-malaria-2023-api.png)
![madhya-pradesh-malaria-2023-total-cases.png](../../maps/demonstration/madhya-pradesh-malaria-2023-total-cases.png)
![V2-H MadhyaPradesh-2023 (preview.png)](../../runs/v2h-2026-11-29/MadhyaPradesh-2023/preview.png)

##### Madhya Pradesh - 2024 (1 image)

![V2-H MadhyaPradesh-2024 (preview.png)](../../runs/v2h-2026-11-29/MadhyaPradesh-2024/preview.png)

##### Madhya Pradesh - 2025 (3 images)

![madhya-pradesh-malaria-2025-api.png](../../maps/demonstration/madhya-pradesh-malaria-2025-api.png)
![madhya-pradesh-malaria-2025-total-cases.png](../../maps/demonstration/madhya-pradesh-malaria-2025-total-cases.png)
![V2-H MadhyaPradesh-2025 (preview.png)](../../runs/v2h-2026-11-29/MadhyaPradesh-2025/preview.png)

##### Madhya Pradesh - 2022-2025 summary (1 image)

![MadhyaPradesh-v2h-malaria-suitability.png](../../runs/v2h-2026-11-23/sheets/MadhyaPradesh-v2h-malaria-suitability.png)

##### Madhya Pradesh - 2026 / Outlook (2 images)

![render_outlook_district_mp.png](../../docs/planning/checks/atlas_next_year_2026-11-30/render_outlook_district_mp.png)
![render_outlook_raster_mp.png](../../docs/planning/checks/atlas_next_year_2026-11-30/render_outlook_raster_mp.png)

#### Maharashtra

##### Maharashtra - 2022 (1 image)

![V2-H Maharashtra-2022 (preview.png)](../../runs/v2h-2026-11-29/Maharashtra-2022/preview.png)

##### Maharashtra - 2023 (3 images)

![maharashtra-malaria-2023-api.png](../../maps/demonstration/maharashtra-malaria-2023-api.png)
![maharashtra-malaria-2023-total-cases.png](../../maps/demonstration/maharashtra-malaria-2023-total-cases.png)
![V2-H Maharashtra-2023 (preview.png)](../../runs/v2h-2026-11-29/Maharashtra-2023/preview.png)

##### Maharashtra - 2024 (1 image)

![V2-H Maharashtra-2024 (preview.png)](../../runs/v2h-2026-11-29/Maharashtra-2024/preview.png)

##### Maharashtra - 2025 (3 images)

![maharashtra-malaria-2025-api.png](../../maps/demonstration/maharashtra-malaria-2025-api.png)
![maharashtra-malaria-2025-total-cases.png](../../maps/demonstration/maharashtra-malaria-2025-total-cases.png)
![V2-H Maharashtra-2025 (preview.png)](../../runs/v2h-2026-11-29/Maharashtra-2025/preview.png)

##### Maharashtra - 2022-2025 summary (2 images)

![Maharashtra-v2h-malaria-suitability.png](../../runs/v2h-2026-11-23/sheets/Maharashtra-v2h-malaria-suitability.png)
![Maharashtra-malaria-suitability.png](../../runs/malaria-maps-2026-11-22/Maharashtra/Maharashtra-malaria-suitability.png)

#### Manipur

##### Manipur - 2023 (2 images)

![manipur-malaria-2023-api.png](../../maps/demonstration/manipur-malaria-2023-api.png)
![manipur-malaria-2023-total-cases.png](../../maps/demonstration/manipur-malaria-2023-total-cases.png)

##### Manipur - 2025 (2 images)

![manipur-malaria-2025-api.png](../../maps/demonstration/manipur-malaria-2025-api.png)
![manipur-malaria-2025-total-cases.png](../../maps/demonstration/manipur-malaria-2025-total-cases.png)

##### Manipur - 2022-2025 summary (1 image)

![QGIS review sheet_Manipur.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Manipur.png)

#### Meghalaya

##### Meghalaya - 2023 (2 images)

![meghalaya-malaria-2023-api.png](../../maps/demonstration/meghalaya-malaria-2023-api.png)
![meghalaya-malaria-2023-total-cases.png](../../maps/demonstration/meghalaya-malaria-2023-total-cases.png)

##### Meghalaya - 2025 (2 images)

![meghalaya-malaria-2025-api.png](../../maps/demonstration/meghalaya-malaria-2025-api.png)
![meghalaya-malaria-2025-total-cases.png](../../maps/demonstration/meghalaya-malaria-2025-total-cases.png)

##### Meghalaya - 2022-2025 summary (1 image)

![QGIS review sheet_Meghalaya.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Meghalaya.png)

#### Mizoram

##### Mizoram - 2022-2023 (1 image)

![b8_mizoram_2022_2023.png](../../docs/planning/checks/b8_2026-11-22/b8_mizoram_2022_2023.png)

##### Mizoram - 2023 (2 images)

![mizoram-malaria-2023-api.png](../../maps/demonstration/mizoram-malaria-2023-api.png)
![mizoram-malaria-2023-total-cases.png](../../maps/demonstration/mizoram-malaria-2023-total-cases.png)

#### Nagaland

##### Nagaland - 2023 (2 images)

![nagaland-malaria-2023-api.png](../../maps/demonstration/nagaland-malaria-2023-api.png)
![nagaland-malaria-2023-total-cases.png](../../maps/demonstration/nagaland-malaria-2023-total-cases.png)

##### Nagaland - 2025 (2 images)

![nagaland-malaria-2025-api.png](../../maps/demonstration/nagaland-malaria-2025-api.png)
![nagaland-malaria-2025-total-cases.png](../../maps/demonstration/nagaland-malaria-2025-total-cases.png)

##### Nagaland - 2022-2025 summary (1 image)

![QGIS review sheet_Nagaland.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Nagaland.png)

#### Odisha

##### Odisha - 2022 (2 images)

![V2-H Odisha-2022 (preview.png)](../../runs/v2h-2026-11-29/Odisha-2022/preview.png)
![render_odisha_2022_v2h_raster.png](../../docs/planning/checks/atlas_next_year_2026-11-30/render_odisha_2022_v2h_raster.png)

##### Odisha - 2022-2023 (1 image)

![b7_odisha_2022_2023.png](../../docs/planning/checks/b7_2026-11-22/b7_odisha_2022_2023.png)

##### Odisha - 2023 (3 images)

![odisha-malaria-2023-api.png](../../maps/demonstration/odisha-malaria-2023-api.png)
![odisha-malaria-2023-total-cases.png](../../maps/demonstration/odisha-malaria-2023-total-cases.png)
![V2-H Odisha-2023 (preview.png)](../../runs/v2h-2026-11-29/Odisha-2023/preview.png)

##### Odisha - 2024 (1 image)

![V2-H Odisha-2024 (preview.png)](../../runs/v2h-2026-11-29/Odisha-2024/preview.png)

##### Odisha - 2025 (1 image)

![V2-H Odisha-2025 (preview.png)](../../runs/v2h-2026-11-29/Odisha-2025/preview.png)

#### Puducherry

##### Puducherry - 2023 (2 images)

![puducherry-malaria-2023-api.png](../../maps/demonstration/puducherry-malaria-2023-api.png)
![puducherry-malaria-2023-total-cases.png](../../maps/demonstration/puducherry-malaria-2023-total-cases.png)

##### Puducherry - 2025 (2 images)

![puducherry-malaria-2025-api.png](../../maps/demonstration/puducherry-malaria-2025-api.png)
![puducherry-malaria-2025-total-cases.png](../../maps/demonstration/puducherry-malaria-2025-total-cases.png)

##### Puducherry - 2022-2025 summary (2 images)

![QGIS review closeup_Puducherry.png](../../docs/planning/checks/b14_2026-12-08/render/closeup_Puducherry.png)
![QGIS review sheet_Puducherry.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Puducherry.png)

#### Punjab

##### Punjab - 2023 (3 images)

![punjab-malaria-2023-api.png](../../maps/demonstration/punjab-malaria-2023-api.png)
![punjab-malaria-2023-total-cases.png](../../maps/demonstration/punjab-malaria-2023-total-cases.png)
![Punjab 2023 old vs V2-H (scores_2023_preview.png)](../../docs/planning/checks/b16_six_2026-12-09/Punjab/pack/scores_2023_preview.png)

##### Punjab - 2025 (2 images)

![punjab-malaria-2025-api.png](../../maps/demonstration/punjab-malaria-2025-api.png)
![punjab-malaria-2025-total-cases.png](../../maps/demonstration/punjab-malaria-2025-total-cases.png)

##### Punjab - 2022-2025 summary (1 image)

![QGIS review sheet_Punjab.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Punjab.png)

#### Rajasthan

##### Rajasthan - 2023 (3 images)

![rajasthan-malaria-2023-api.png](../../maps/demonstration/rajasthan-malaria-2023-api.png)
![rajasthan-malaria-2023-total-cases.png](../../maps/demonstration/rajasthan-malaria-2023-total-cases.png)
![Rajasthan 2023 old vs V2-H (scores_2023_preview.png)](../../docs/planning/checks/b16_six_2026-12-09/Rajasthan/pack/scores_2023_preview.png)

##### Rajasthan - 2025 (2 images)

![rajasthan-malaria-2025-api.png](../../maps/demonstration/rajasthan-malaria-2025-api.png)
![rajasthan-malaria-2025-total-cases.png](../../maps/demonstration/rajasthan-malaria-2025-total-cases.png)

##### Rajasthan - 2022-2025 summary (1 image)

![QGIS review sheet_Rajasthan.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Rajasthan.png)

#### Sikkim

##### Sikkim - 2023 (2 images)

![sikkim-malaria-2023-api.png](../../maps/demonstration/sikkim-malaria-2023-api.png)
![sikkim-malaria-2023-total-cases.png](../../maps/demonstration/sikkim-malaria-2023-total-cases.png)

##### Sikkim - 2025 (2 images)

![sikkim-malaria-2025-api.png](../../maps/demonstration/sikkim-malaria-2025-api.png)
![sikkim-malaria-2025-total-cases.png](../../maps/demonstration/sikkim-malaria-2025-total-cases.png)

##### Sikkim - 2022-2025 summary (1 image)

![QGIS review sheet_Sikkim.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Sikkim.png)

#### Tamil Nadu

##### Tamil Nadu - 2023 (2 images)

![tamil-nadu-malaria-2023-api.png](../../maps/demonstration/tamil-nadu-malaria-2023-api.png)
![tamil-nadu-malaria-2023-total-cases.png](../../maps/demonstration/tamil-nadu-malaria-2023-total-cases.png)

##### Tamil Nadu - 2025 (2 images)

![tamil-nadu-malaria-2025-api.png](../../maps/demonstration/tamil-nadu-malaria-2025-api.png)
![tamil-nadu-malaria-2025-total-cases.png](../../maps/demonstration/tamil-nadu-malaria-2025-total-cases.png)

##### Tamil Nadu - 2022-2025 summary (1 image)

![QGIS review sheet_Tamil_Nadu.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Tamil_Nadu.png)

#### Telangana

##### Telangana - 2023 (2 images)

![telangana-malaria-2023-api.png](../../maps/demonstration/telangana-malaria-2023-api.png)
![telangana-malaria-2023-total-cases.png](../../maps/demonstration/telangana-malaria-2023-total-cases.png)

##### Telangana - 2025 (2 images)

![telangana-malaria-2025-api.png](../../maps/demonstration/telangana-malaria-2025-api.png)
![telangana-malaria-2025-total-cases.png](../../maps/demonstration/telangana-malaria-2025-total-cases.png)

##### Telangana - 2022-2025 summary (1 image)

![QGIS review sheet_Telangana.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Telangana.png)

#### Tripura

##### Tripura - 2022-2023 (1 image)

![b8_tripura_2022_2023.png](../../docs/planning/checks/b8_2026-11-22/b8_tripura_2022_2023.png)

##### Tripura - 2023 (2 images)

![tripura-malaria-2023-api.png](../../maps/demonstration/tripura-malaria-2023-api.png)
![tripura-malaria-2023-total-cases.png](../../maps/demonstration/tripura-malaria-2023-total-cases.png)

#### Uttar Pradesh

##### Uttar Pradesh - 2023 (3 images)

![uttar-pradesh-malaria-2023-api.png](../../maps/demonstration/uttar-pradesh-malaria-2023-api.png)
![uttar-pradesh-malaria-2023-total-cases.png](../../maps/demonstration/uttar-pradesh-malaria-2023-total-cases.png)
![Uttar Pradesh 2023 old vs V2-H (scores_2023_preview.png)](../../docs/planning/checks/b16_six_2026-12-09/Uttar_Pradesh/pack/scores_2023_preview.png)

##### Uttar Pradesh - 2025 (2 images)

![uttar-pradesh-malaria-2025-api.png](../../maps/demonstration/uttar-pradesh-malaria-2025-api.png)
![uttar-pradesh-malaria-2025-total-cases.png](../../maps/demonstration/uttar-pradesh-malaria-2025-total-cases.png)

##### Uttar Pradesh - 2022-2025 summary (1 image)

![QGIS review sheet_Uttar_Pradesh.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Uttar_Pradesh.png)

#### Uttarakhand

##### Uttarakhand - 2023 (3 images)

![uttarakhand-malaria-2023-api.png](../../maps/demonstration/uttarakhand-malaria-2023-api.png)
![uttarakhand-malaria-2023-total-cases.png](../../maps/demonstration/uttarakhand-malaria-2023-total-cases.png)
![Uttarakhand 2023 old vs V2-H (scores_2023_preview.png)](../../docs/planning/checks/b16_six_2026-12-09/Uttarakhand/pack/scores_2023_preview.png)

##### Uttarakhand - 2025 (2 images)

![uttarakhand-malaria-2025-api.png](../../maps/demonstration/uttarakhand-malaria-2025-api.png)
![uttarakhand-malaria-2025-total-cases.png](../../maps/demonstration/uttarakhand-malaria-2025-total-cases.png)

##### Uttarakhand - 2022-2025 summary (1 image)

![QGIS review sheet_Uttarakhand.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_Uttarakhand.png)

#### West Bengal

##### West Bengal - 2023 (2 images)

![west-bengal-malaria-2023-api.png](../../maps/demonstration/west-bengal-malaria-2023-api.png)
![west-bengal-malaria-2023-total-cases.png](../../maps/demonstration/west-bengal-malaria-2023-total-cases.png)

##### West Bengal - 2025 (2 images)

![west-bengal-malaria-2025-api.png](../../maps/demonstration/west-bengal-malaria-2025-api.png)
![west-bengal-malaria-2025-total-cases.png](../../maps/demonstration/west-bengal-malaria-2025-total-cases.png)

##### West Bengal - 2022-2025 summary (1 image)

![QGIS review sheet_West_Bengal.png](../../docs/planning/checks/b14_2026-12-08/render/sheet_West_Bengal.png)

#### Maps received from the 2023 project

The 33 maps below [`docs/planning/checks/present_2026-12-11/image_inventory.txt`] were created by Tarun Pillai and Samarth Lonar and committed in the initial repository baseline (`2026-11-06 Establish reproducible mosquito mapping baseline`). They are included here as received inputs, not as results generated by the 2026 pipeline.

##### Bihar (3 images)

![Bihar_comparison_map.png](../../maps/multi-state/Bihar_comparison_map.png)
![Bihar_govt_cases_map.png](../../maps/multi-state/Bihar_govt_cases_map.png)
![Bihar_suitability_map.png](../../maps/multi-state/Bihar_suitability_map.png)

##### Haryana (3 images)

![Haryana_comparison_map.png](../../maps/multi-state/Haryana_comparison_map.png)
![Haryana_govt_cases_map.png](../../maps/multi-state/Haryana_govt_cases_map.png)
![Haryana_suitability_map.png](../../maps/multi-state/Haryana_suitability_map.png)

##### Himachal Pradesh (3 images)

![HimachalPradesh_comparison_map.png](../../maps/multi-state/HimachalPradesh_comparison_map.png)
![HimachalPradesh_govt_cases_map.png](../../maps/multi-state/HimachalPradesh_govt_cases_map.png)
![HimachalPradesh_suitability_map.png](../../maps/multi-state/HimachalPradesh_suitability_map.png)

##### National multi-disease maps (disease-maps folder) (9 images)

![CHI_IR_AV.png](../../maps/disease-maps/CHI_IR_AV.png)
![CHI_IR_WE.png](../../maps/disease-maps/CHI_IR_WE.png)
![CHI_TREND.png](../../maps/disease-maps/CHI_TREND.png)

![DEN_IR_AV.png](../../maps/disease-maps/DEN_IR_AV.png)
![DEN_IR_WE.png](../../maps/disease-maps/DEN_IR_WE.png)
![DEN_TREND.png](../../maps/disease-maps/DEN_TREND.png)

![MAL_IR_AV.png](../../maps/disease-maps/MAL_IR_AV.png)
![MAL_IR_TREND.png](../../maps/disease-maps/MAL_IR_TREND.png)
![MAL_IR_WE.png](../../maps/disease-maps/MAL_IR_WE.png)

##### National multi-disease maps (multi-state folder) (6 images)

![CHI_IR_AV.png](../../maps/multi-state/CHI_IR_AV.png)
![CHI_TREND.png](../../maps/multi-state/CHI_TREND.png)
![DEN_IR_AV.png](../../maps/multi-state/DEN_IR_AV.png)

![DEN_IR_TREND.png](../../maps/multi-state/DEN_IR_TREND.png)
![DEN_IR_WE.png](../../maps/multi-state/DEN_IR_WE.png)
![MAL_IR_AV.png](../../maps/multi-state/MAL_IR_AV.png)

##### Punjab (3 images)

![Punjab_comparison_map.png](../../maps/multi-state/Punjab_comparison_map.png)
![Punjab_govt_cases_map.png](../../maps/multi-state/Punjab_govt_cases_map.png)
![Punjab_suitability_map.png](../../maps/multi-state/Punjab_suitability_map.png)

##### Rajasthan (3 images)

![Rajasthan_comparison_map.png](../../maps/multi-state/Rajasthan_comparison_map.png)
![Rajasthan_govt_cases_map.png](../../maps/multi-state/Rajasthan_govt_cases_map.png)
![Rajasthan_suitability_map.png](../../maps/multi-state/Rajasthan_suitability_map.png)

##### Uttarakhand (3 images)

![Uttarakhand_comparison_map.png](../../maps/multi-state/Uttarakhand_comparison_map.png)
![Uttarakhand_govt_cases_map.png](../../maps/multi-state/Uttarakhand_govt_cases_map.png)
![Uttarakhand_suitability_map.png](../../maps/multi-state/Uttarakhand_suitability_map.png)

### 5.12 Interpretation of the results

#### What the results mean

The main finding is negative: **environmental suitability did not beat last year's rate.** One test on held-out states, two analyses on development data, and one descriptive comparison all point the same way:

1. In the development states, version 1 had a weak or no link with reported rates, while last year's API was far stronger (Table 13).
2. In four held-out states, V2-H beat version 1 only where version 1 ranked districts negatively (Odisha and Chhattisgarh). Last year's rate beat V2-H in all four states (Table 14). This is the only test on states not used for selection.
3. The predictor test found that adding last year's tests and the version 1 score to last year's rate did not improve rank skill (Section 5.4). Its environment term (`M2`) was scored on 8 development state-steps only, with no interval.
4. In the seven states with an older model, last year's rate beat both the old model and V2-H wherever enough districts reported cases (Table 20, descriptive).

This outcome matches an expectation written before any model ran: last year's API predicts this year's API better than an environmental score because API persists across years [`docs/methods/jharkhand_malaria_method.md`, section 1].

#### Why: the evidence and our hypotheses

The repository files support these reasons (hypotheses are marked):

- **Different questions.** A suitability score describes where mosquitoes can live. Reported cases also reflect vector control, testing effort, imported infection, and reporting practices. The score includes no layer for spraying, bed nets, treatment, or testing intensity. A low count does not prove poor habitat [`docs/methods/malaria_method_v2.md`, section 11]. Sarkar et al. note that suitability "does not directly translate into an actual malaria case scenario" [`docs/planning/S01_REVIEW.md`, answer 1].
- **No hold-out test in the literature.** The S01 literature review found that no paper tests a suitability score against district case counts on held-out data [`docs/planning/S01_REVIEW.md`, answer 1]. Mayilsamy et al. (2025) correlate climate with cases over shared time trends with no hold-out [`docs/planning/S01_REVIEW.md`, section 5]. Comparing against last year's rate guards against shared-trend artefacts.
- **Weights are judgement.** None of the reviewed papers studies the Jharkhand environment, and the AHP weights come from studies of other regions (Mizoram, Assam, Odisha, Africa) [`docs/methods/jharkhand_malaria_method.md`, section 6]. The V2-H climate limits come from one national paper and are not fitted to local vectors [`docs/methods/malaria_method_v2.md`, section 11].
- **Forest and water.** Two statistical studies find higher malaria with higher forest or tree cover (Lalmalsawma et al. 2023; Sam et al. 2025), but both lack a hold-out test and neither studies Jharkhand [`docs/planning/S01_REVIEW.md`, "Main result in four lines"]. Dev and Manguin (2016) place *An. minimus* breeding in slow seepage streams within about 1 km of dwellings; a 1 km grid may miss such streams [`docs/planning/S01_REVIEW.md`, section 4]. V2-H adds tree share and stream proximity for this reason, gaining over version 1 in two states but not in the other two.
- **Version 1 inversion.** In Odisha, version 1 ranks districts nearly in reverse. The B9 notes link this to the version 1 elevation function scoring the forest plateau lowest [`docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`, Part 3; `docs/methods/malaria_method_v2.md`, section 3]. This cause was not directly tested in Odisha.
- **Persistence of the environment (hypothesis).** The outlook backtest shows that suitability barely varies between years (district rho 0.9690). A near-constant surface cannot explain year-to-year changes in rates; it can only capture stable spatial differences, which last year's rate already encodes. This explanation is untested.
- **Small samples.** Each state has about 20 to 50 districts in the tests, giving wide confidence intervals [`docs/demonstration/DEMO_SCRIPT.md`, "Limits to say out loud"].

Positive findings remain clear. Checked observation maps cover all 36 states and union territories of India. V2-H ranks districts better than version 1 in two of four test states. Low-rate districts form significant clusters in Maharashtra. The outlook layer is stable and serves as an environment map where case data are absent (without case validation there) [`docs/methods/jharkhand_malaria_method.md`, section 1]. The persistence forecast ranks districts well in both checked years (Table 17). The supported scientific claim is: the environment score describes where mosquitoes can live, while last year's rate is the better predictor of reported cases [`docs/planning/DECISIONS.md`, entry of 30 November 2026 (2026-11-30T00:18Z)].

#### Comparison with published studies

Eight published Indian district (or finer) malaria studies that relate the environment to malaria or predict cases were compared with this project; the full comparison table, per-study summaries, and source quotes are in `docs/report/LITERATURE_COMPARISON.md` [`docs/planning/checks/b17_2026-12-08/lit_quotes.txt`].

- **What this project adds.** None of the eight studies records its model before evaluation; this project froze V2-H with SHA-256 hashes of 180 files before scoring test states. Five studies report no test at all, one reports only in-sample error, one compares models by AIC on the same data, and one performs a qualitative check; this project evaluates on states excluded from selection. None of the eight compares its environmental score against last year's rate. This project also publishes a forecast with an empirical range, runs a backtest, and traces every number to a repository file line.
- **Where this project does less.** Our tests are not blind. Four annual tables cannot resolve seasonality, unlike monthly studies. The model lacks household, socio-economic, and intervention layers. District polygons on a mixed-vintage shapefile are coarser than sub-centre studies. The suitability model covers seven states rather than all of India, and we do not build a mechanistic transmission model.

## 6. Conclusion and future prospects

### 6.1 Conclusion

1. **National district maps are complete and checked.** The observation layers cover all 36 states and union territories across 682 map units from 2022 to 2025 [`docs/planning/checks/national_fallback_2026-12-06/build_output.txt`].
2. **Data auditing fixed critical input issues.** Cross-checking NCVBDC totals and state records resolved the 2022/2024 year swap in Uttar Pradesh [`docs/planning/HANDOFF_B.md`], exposed population anomalies in Maharashtra, Karnataka, and Rajasthan, and unified reporting units onto `output.shp` without splitting counts.
3. **V2-H fixes version 1 inversions in two states but adds no skill over last year's rate.** V2-H outperformed version 1 in Odisha (+1.056 in mean rho) and Chhattisgarh (+0.993) and fixed the negative Rajasthan score of the 2023 AHP model (+0.289 gain over old), but showed no clear advantage in Maharashtra or Karnataka (Table 14, Table 20).
4. **Last year's rate is the best available case predictor.** Last year's API ranked districts better than both suitability scores in all four hold-out and transfer states (Section 5.3). In the seven states with an older model, it beat both the old model and V2-H wherever there were enough cases (Section 5.10). The predictor test found nothing that beat it [`docs/predictor/REPORT.md`].
5. **The 2026 forecast uses persistence with a rough empirical range.** The frozen 2026 forecast covers 408 units in 16 states (184679.0 expected indigenous cases; 80% range 145985.3 to 255845.2) [`docs/predictor/FORECAST.md`]. Retrospective runs on 2024 and 2025 achieved pooled Spearman rho of +0.8377 and +0.8259, though within-state 80% calibration fails in high-burden states (Table 17).
6. **The suitability outlook describes stable habitat, not cases.** Over seven states, the 2022–2025 mean V2-H score barely shifts from year to year (district rho 0.9690 in 2025 backtest) [`docs/predictor/OUTLOOK.md`].
7. **The area map tool makes V2-H reproducible.** Any state or district pack runs in one command, reproduces checked rasters to 0.0 difference in Kerala, and agrees within 1.2e-13 across machines [`docs/planning/checks/area_tool_2026-12-07/check_kerala_equality.txt`, `docs/planning/checks/b12_2026-12-07/RESULT.md`].

### 6.2 Limitations

1. **The method was chosen after version 1 results were seen.** The label "method chosen after the version 1 hold-out result was seen" applies to every V2-H result of Madhya Pradesh and Jharkhand [`docs/methods/malaria_method_v2.md`, status block]. V2 was written after Madhya Pradesh and Jharkhand version 1 results were known (written 2026-11-16T12:07Z).
2. **The tests are not blind.** The predictor run opened the 2024 and 2025 values of Maharashtra, Karnataka, Kerala, Odisha, Chhattisgarh, Gujarat, Mizoram, and Tripura on 25 November 2026, before the V2 freeze. The freeze record carries this disclosure, so the tests are "fixed before they were run, with the exposure disclosed" [`docs/planning/DECISIONS.md`, entries of 26 and 29 November 2026]. In addition, the team had already seen the observation maps [`docs/methods/malaria_method_v2.md`, section 2].
3. **Breaches of the team plan.** TEAM_PLAN rule 4 forbade printing or correlating hold-out values before the V2 freeze record. The predictor run broke this rule [`docs/planning/DECISIONS.md`, 2026-11-29T15:28Z]. The V2 selection step parsed the 2022–2024 observation file into memory before dropping later-state 2024 rows [`docs/planning/DECISIONS.md`, 2026-11-29T15:43Z], and the Maharashtra/Karnataka protocol stage parsed a GeoJSON holding case fields into memory [`docs/planning/DECISIONS.md`, 2026-11-30T00:18Z].
4. **Review of the protocol text.** The authors has not read the Maharashtra and Karnataka protocol text. The first author ran the evaluation before the protocol text was reviewed [`docs/planning/DECISIONS.md`, entry of 30 November 2026 (2026-11-30T00:18Z)].
5. **Small samples and wide intervals.** Each state has about 20 to 50 districts (Chhattisgarh 21, Odisha 29, Karnataka 29, Maharashtra 34) [`docs/demonstration/DEMO_SCRIPT.md`].
6. **Boundary vintage.** `output.shp` is older than current reporting units. New districts aggregate into old parents, and split parts that moved across parents draw in the wrong old parent (Andhra Pradesh, Section 3.3). Census 2011 attributes cannot validate new districts.
7. **Imputed and fallback denominators.** Some rates use an imputed denominator (Sindhudurg 845.5 thousand) or Census 2011 population (42 of 682 map units in 2025), making Census-fallback rates slightly high [`docs/demonstration/DEMO_SCRIPT.md`, "Likely questions"]. The 2025 Maharashtra `Mc#` rule rests on a user-approved overlap hypothesis not proved in the PDF [`docs/planning/DECISIONS.md`, 13 November 2026].
8. **Source problems stay as printed.** Karnataka 2025 and Tamil Nadu 2025 splits do not sum to printed splits. Maharashtra 2024 indigenous split is unreliable. Jharkhand reports zero imported cases.
9. **Reported cases are not infections.** Testing effort, diagnosis place, and reporting vary by district and year. Kerala reports almost no indigenous cases, carrying little signal [`docs/methods/malaria_method_v2.md`, section 9.3].
10. **Different rules in the predictor panel.** Units lacking Census 2011 values are unflagged, no denominator is imputed, and Maharashtra 2025 `Mc#` population is excluded [`docs/predictor/REPORT.md`, section 7]. Karnataka scores 29 of 36 units and Chhattisgarh 21 of 33.
11. **Environment tested on few steps.** `M2` and `M3` were scored on 8 development state-steps only, with no hold-out environment tables [`docs/predictor/REPORT.md`, section 6].
12. **Forecast limits.** The forecast is annual persistence only, poorly calibrated inside high-burden states (Section 5.5), unprojected in population [`docs/predictor/FORECAST.md`, section 6], and covers 16 states rather than 36.
13. **Outlook limits.** The outlook uses the same four years that built the layers, has no dated pre-backtest method record, and has an untested stability mechanism [`docs/predictor/OUTLOOK.md`].
14. **Freeze and reproducibility gaps.** The predictor freeze fails verification (open decision 2). A Windows machine without exports verifies 150 of 180 freeze files [`docs/planning/checks/national_2026-12-01/verify_freeze_output.txt`], December observation tests ran as a failing 27-test subset (Section 3.2), and `core.autocrlf=true` breaks text checks [`docs/planning/HANDOFF_B.md`, 2026-11-30T03:44Z].
15. **Stale project documents.** Several documents are out of date (Appendix C).
16. **Elevation citations.** Four references cited for elevation thresholds in the six old state models are unconfirmed (Section 3.2); those models remain unmodified [`docs/demonstration/STATUS.md`].
17. **QGIS review.** Scripted rendering and value checks passed all 104 layers of the 26 states added on 7 December ("rows: 104; rows with a problem: 0") [`docs/planning/checks/b14_2026-12-08/qgis_review_output.txt`], but a person has not reviewed every layer in desktop QGIS [`docs/demonstration/STATUS.md`].
18. **National population denominator.** Work item `SHARED-01` was not completed before submission; national rates use D5, the 14-district group check, and Census 2011 fallback (Section 3.3) [`docs/planning/SLICES.csv`].
19. **Multiple comparisons.** Only HOT-01 applies a multiple-testing correction; suitability intervals are uncorrected (Section 5.3).
20. **No forward test yet.** All scored years existed when methods were chosen. The 2026 forecast awaits the NCVBDC 2026 report (Section 5.5).
21. **Old-model comparison.** Uttar Pradesh old values use stored district means on older polygons rather than recomputation on the V2-H grid, and two of the seven states have fewer than 5 districts with cases (Section 5.10).

### 6.3 Open decisions

> **Open decisions for the authors or the professor. These are not settled.**
>
> 1. **Showing 2024 and 2025 for the five V2 hold-out states** in the atlas and demonstration (options A, B, or keep hiding). The draft decision awaits the authors' reply [`docs/planning/DRAFT_release_2024_2025_decision.md`]. The national project already shows these years under delegated option A [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T19:47Z].
> 2. **The predictor freeze check.** `freeze.verify()` fails because `population_check.csv` changed after the freeze. The authors chooses between a disclosure and a signed addendum [`docs/planning/DECISIONS.md`, 2026-11-29T17:20Z, item 3].
> 3. **Professor confirmation.** The professor has not confirmed the authors's answers of 12 November 2026 to `PROFESSOR_ISSUES.md` [`docs/planning/PROFESSOR_ISSUES.md`]. Whether 2019–2022 papers are acceptable where no newer paper exists (C4) also stays open.
> 4. **A newer district boundary file** for Andhra Pradesh and other states requires a download decision [`docs/planning/HANDOFF_B.md`, entry of 2026-12-05T12:25Z].
> 5. **The group check for 14 parent districts** could replace the D5 flag in the state layers; undecided [`docs/planning/HANDOFF_B.md`, entry of 2026-12-06T05:53Z].
> 6. **The SHARED-02 code change** (Punjab Malerkotla into Sangrur in the six-state script) remains an unapplied proposal [`docs/planning/HANDOFF_B.md`, entry of 2026-11-30T01:09Z].
> 7. **Gaps in the guards:** `verify_freeze.py` is not hashed, and `holdout_mhka.py` lacks a started-marker [`docs/planning/DECISIONS.md`, 2026-11-29T22:30Z and 2026-11-30T00:18Z].
> 8. **QGIS review and rehearsal.** A desktop inspection by a person and a demonstration rehearsal remain open [`docs/demonstration/DEMO_SCRIPT.md`, `docs/planning/checks/b14_2026-12-08/qgis_review_output.txt`].
>
> Items 1 and 2, the D5 missing-Census rule (Section 3.2), and the Tamil Nadu 2025 split have one-page decision briefs [`docs/planning/decision_briefs_2026-12-08.md`]. Under every option, no predictor result changes (item 2) and no Tamil Nadu district rank changes.
> 9. **Population direction.** Published papers give no evidence on the population effect sign for forest malaria, and the Jharkhand pilot could not resolve it [`docs/planning/S01_REVIEW.md`, section 2; `docs/planning/HANDOFF.md`, JH-MODEL update].

### 6.4 Future prospects

1. **Score the 2026 forecast** once NCVBDC publishes the 2026 table. `scripts/predictor/score_forecast.py` is ready for this first true forward test [`docs/predictor/FORECAST.md`, `docs/planning/DRAFT_release_2024_2025_decision.md`]. Section 5.5 summarizes expected performance from 2024 and 2025 checks.
2. **Build the 2026 suitability layers.** Add 2026 to the Earth Engine export after December climate data complete around mid-January 2027 (assumption to verify), run one small test export first, and add 2026 as a backtest target [`docs/predictor/OUTLOOK.md`].
3. **Run the next-year pipeline (work in progress).** Complete and verify the wrapper `python -m scripts.newyear <year> --check / --run` (`scripts/newyear.py` and `docs/NEW_YEAR_RUNBOOK.md`) so future students can validate new exports, compute new V2-H layers, update the multi-year outlook, and score the 2026 forecast without editing frozen `selection.json` scripts [`docs/planning/NEW_YEAR_PLAN.md`].
4. **Test M2 and M3 on more steps** using full Earth Engine exports under a new protocol version [`docs/predictor/REPORT.md`, section 8].
5. **Add a seasonal climate outlook** to the expected score using a new data source and decision [`docs/predictor/OUTLOOK.md`].
6. **Close data gaps:** adopt a newer boundary file, apply the group check to state layers, apply Punjab Malerkotla, diagnose Uttar Pradesh coverage (`up02_coverage.py`), and complete `SHARED-01` [`docs/planning/SLICES.csv`, `docs/planning/HANDOFF_B.md`].
7. **Extend hotspot analysis across state borders** so border districts such as Gadchiroli keep all neighbours [`docs/planning/HANDOFF_B.md`, 2026-11-30T01:13Z].
8. **Test open scientific hypotheses:** day LST as a forest proxy and the mechanism behind outlook stability [`docs/planning/HANDOFF.md`, MP-MODEL update; `docs/predictor/OUTLOOK.md`].
9. **Acquire monthly or seasonal case data** to enable early-warning modelling that annual tables cannot support [`docs/predictor/FORECAST.md`, section 6].

## 7. References

Only papers that are in `papers/` or in `docs/planning/S01_MATRIX.csv` appear here. Details follow the reference notes in `papers/recent/*.md` and the matrix.

- Chabot-Couture G, Nigmatulina K, Eckhoff P. 2014. An Environmental Data Set for Vector-Borne Disease Modeling and Epidemiology. *PLoS ONE* 9(4): e94741. doi:10.1371/journal.pone.0094741. [`papers/recent/chabot-couture_2014.md`]
- Chand G, Chaudhary NK, Soan V, et al. 2015. Transmission dynamics & epidemiology of malaria in two tribal districts in Madhya Pradesh, India. *Indian Journal of Medical Research* 141(5): 556–566. doi:10.4103/0971-5916.159513. [`papers/v2/chand2015_ijmr_PMC4510753.xml`]
- Dev V, Manguin S. 2016. Biology, distribution and control of *Anopheles* (*Cellia*) *minimus* in the context of malaria transmission in northeastern India. *Parasites & Vectors* 9: 585. doi:10.1186/s13071-016-1878-6. [`papers/recent/dev2016.md`]
- Garske T, Ferguson NM, Ghani AC. 2013. Estimating Air Temperature and Its Influence on Malaria Transmission across Africa. *PLoS ONE* 8(2): e56487. doi:10.1371/journal.pone.0056487. [`papers/recent/garske2013.md`]
- Kar NP, Kumar A, Singh OP, Carlton JM, Nanda N. 2014. A review of malaria transmission dynamics in forest ecosystems. *Parasites & Vectors* 7: 265. doi:10.1186/1756-3305-7-265. [`papers/recent/kar2014.md`]
- Kothawale DR, Rajeevan M. 2017. Monthly, seasonal and annual rainfall time series for all-India, homogeneous regions and meteorological subdivisions: 1871–2016. Indian Institute of Tropical Meteorology, Research Report RR-138. [`papers/v2/iitm_rr138_kothawale_rajeevan_2017.pdf`]
- Lalmalsawma P, Balasubramani K, James MM, Pautu L, Prasad KA, Sarma DK, Balabaskaran Nina P. 2023. Malaria hotspots and climate change trends in the hyper-endemic malaria settings of Mizoram along the India–Bangladesh borders. *Scientific Reports* 13: 4538. doi:10.1038/s41598-023-31632-6. [`papers/recent/lalmalsawma2023.md`]
- Linnenbrink J, Milà C, Ludwig M, Meyer H. 2024. kNNDM CV: k-fold nearest-neighbour distance matching cross-validation for map accuracy estimation. *Geoscientific Model Development* 17(15): 5897–5912. doi:10.5194/gmd-17-5897-2024. [`papers/recent/linnenbrink2024.md`]
- Mayilsamy M, Parthasarathy R, Veeramanoharan R, Rajaiah P. 2025. Impact of climatic factors on the occurrence of malaria in hyper, high, moderate and low endemic States in India from 1995 to 2023. *Malaria Journal* 24: 113. doi:10.1186/s12936-025-05326-5. [`papers/recent/mayilsamy2025.md`]
- Mohanty AK, Naik A, Govekar A, Mazumdar D, Prakash PT, Sawant S, Mahatme K, Bharti PK, Balasubramani K, Nina PB. 2025. Spatiotemporal epidemiology of indigenous and imported malaria cases in Goa, western India. *Malaria Journal* 24: 46. doi:10.1186/s12936-024-05232-2 (the matrix records the DOI as unverified on the publisher page). [`papers/recent/mohanty_2025.md`]
- Parihar RS, Bal PK, Saini A, Mishra SK, Thapliyal A. 2022. Potential future malaria transmission in Odisha due to climate change. *Scientific Reports* 12: 9048. doi:10.1038/s41598-022-13166-5. [`papers/recent/parihar2022.md`]
- Ramasamy A, Thiruvengadam K, Viswan KA, Sharma R, Nagarajan SA, Yadav CP, Sharma A, Rahi M. 2025. Hotspot districts of persistent *Plasmodium vivax* malaria pose a formidable challenge to malaria elimination in India. *The Lancet Regional Health – Southeast Asia* 41: 100662. doi:10.1016/j.lansea.2025.100662. [`papers/recent/ramasamy2025.md`]
- Sam AK, Keshri N, Pal Bhowmick I, Anvikar A, Phuleria HC. 2025. Mapping malaria risk in India between 2019 and 2023: a tool for the public to track malaria. *Scientific Reports* 15: 42956. doi:10.1038/s41598-025-25671-4. [`papers/recent/sam2025.md`]
- Sarkar S, Singh P, Lingala MAL, Verma P, Dhiman RC. 2019. Malaria risk map for India based on climate, ecology and geographical modelling. *Geospatial Health* 14: 767. doi:10.4081/gh.2019.767. [`papers/Malaria risk Map in India.pdf`]
- Sarkar S, Gangare V, Singh P, Dhiman RC. 2019. Shift in Potential Malaria Transmission Areas in India, Using the Fuzzy-Based Climate Suitability Malaria Transmission (FCSMT) Model under Changing Climatic Conditions. *International Journal of Environmental Research and Public Health* 16(18): 3474. doi:10.3390/ijerph16183474. [`papers/recent/sarkar2019.md`]
- Villena OC, Ryan SJ, Murdock CC, Johnson LR. 2022. Temperature impacts the environmental suitability for malaria transmission by *Anopheles gambiae* and *Anopheles stephensi*. *Ecology* 103(8): e3685. doi:10.1002/ecy.3685. [`papers/recent/villena2022.md`]

Not used for claims: Abbasi (2025, *Royal Society Open Science* 12: 250536) and Boulton et al. (2022, *Nature Climate Change* 12: 271–278). The S01 review marks Abbasi as "Do not cite for claims" and Boulton as "Not relevant" [`docs/planning/S01_REVIEW.md`].

## Appendix A. Decisions

Source for all entries: `docs/planning/DECISIONS.md`. Dates are in 2026.

| ID | One line |
|---|---|
| D1 | Years: 2022 to 2025; never mix years in one layer. |
| D2 | Diseases: malaria, dengue and chikungunya (approved 8 Nov); narrowed by the 14 Nov decision. |
| D3 | Boundaries: use `output.shp`; aggregate new units up into the old parent; never split a count. |
| D4 | Case definition: indigenous cases are the model outcome; maps show total and indigenous layers with warnings. |
| D5 | Rates: NCVBDC population of the same row and year; Census 2011 ratio check (0.9 to 1.6); imputation and unvalidated-rate rules. |
| D6 | Model pilot: Jharkhand; old and corrected method; choose on 2022 and 2023 before 2024 is seen. |
| D7 | Dengue and chikungunya scope for the demonstration (out of scope after 14 Nov). |
| 12 Nov, A1 to B5 | The authors' answers to `PROFESSOR_ISSUES.md` (Maharashtra note, case definition, methods, population errors, marks, aggregate-up, dengue definition). |
| 12 Nov, after GEO-01 | "Nashik MC#" maps to Nagpur; Karnataka dengue not for the demonstration; Sindhudurg 2024 imputed. |
| 13 Nov | MAL-2025 source rules (page index, tests examined, persons). |
| 13 Nov, option 2 | 2025 Maharashtra: Mc# cases added; Mc# population left out of the denominator. |
| 14 Nov | Karnataka 2025 split recorded as `SOURCE_MISMATCH`. |
| 14 Nov | Malaria only. |
| 15 Nov | Build malaria models for Madhya Pradesh, Maharashtra and Karnataka. |
| 15 Nov | Kerala malaria model too, with the imported-case warning. |
| 15 Nov | Madhya Pradesh version 1 uses the Jharkhand method. |
| 19 Nov | Version 2 method approved (section 14, 8 items); changes allowed before the freeze. |
| 21 Nov | Scope for the seven core states; Gujarat, Mizoram and Tripura as observation maps; exports managed by the lead author. |
| 22 Nov | V2-H stream-grid spacing at the centre of each latitude band; same-day maps for three states. |
| 23 Nov | D5 with a missing Census 2011 value: use the NCVBDC population and record `census_unavailable`. |
| 23 Nov | V2-S left out under drop rule 1; development selection only. |
| 26 Nov | V2 pre-freeze: rule N1 (NaN fill), D5 wording, shared hold-out exposure. |
| 29 Nov | Reconciliation of conflicting entries (D5 rule of 23 Nov applies; hold-out exposed since 25 Nov). |
| 29 Nov | V2 freeze record written; rule N1 built in; selection V2-H. |
| 29 Nov | 2026 forecast built; atlas rebuilt on N1 scores; predictor freeze check fails (disclosure). |
| 29 Nov | Verifier fixes; freeze record regenerated. |
| 29 Nov | Authors confirm the 26 Nov items 1 to 3. |
| 30 Nov | B9 transfer check accepted; two points kept. |
| 30 Nov | Suitability outlook built; task B10 added. |
| 30 Nov | Maharashtra and Karnataka hold-out check done; next-year layers in the atlas. |
| Draft, 30 Nov | Release of 2024 and 2025 layers for the five hold-out states: open (`docs/planning/DRAFT_release_2024_2025_decision.md`). |

## Appendix B. File map

| Path | Content |
|---|---|
| `data/disease-reports/` | NCVBDC annual reports (Excel and PDF), other disease files |
| `data/observations/` | Parsed observation tables, crosswalks and population checks (sub-folders `ap`, `ne`, `older`, `rest`, `wb`, `crosswalk`, `kerala`) |
| `data/boundaries/india-districts/output.shp` | District boundary file (693 polygons) |
| `data/predictor/` | Predictor panels and the 2026 forecast (`forecast_2026/`) |
| `data/suitability_outlook/` | Outlook rasters, district table, backtest and freeze record |
| `exports/gee-exports/` | Earth Engine rasters by state (not all in Git) |
| `runs/v2h-2026-11-29/` | V2-H scores under rule N1 (in Git) |
| `maps/interactive/` | QGIS projects and layer files; `national/` holds the national district layer |
| `maps/demonstration/` | Exported map images |
| `scripts/observations/` | Parsers, crosswalk, layer builder, state batches, national project |
| `scripts/pilot/`, `scripts/v2/` | Version 1 and version 2 models, selection, freeze, hold-out and transfer checks, outlook |
| `scripts/predictor/` | Predictor panels, evaluation, forecast, scoring |
| `scripts/hotspots/hot01.py` | Moran's I and LISA |
| `scripts/gee/` | Earth Engine export scripts |
| `scripts/area/` | Area map tool (`python -m scripts.area`) |
| `scripts/newyear.py` | Next-year pipeline wrapper (work in progress) |
| `tests/` | Unit tests and project checks |
| `docs/methods/` | Method files (`jharkhand_malaria_method.md`, `malaria_method_v2.md`, `gee_export.md`) |
| `docs/predictor/` | `REPORT.md`, `FORECAST.md`, `OUTLOOK.md` |
| `docs/planning/` | `DECISIONS.md`, `HANDOFF.md`, `HANDOFF_B.md`, `SLICES.csv`, `STATE_COVERAGE.csv`, `PROFESSOR_ISSUES.md`, `S01_REVIEW.md`, `S01_MATRIX.csv`, `TEAM_PLAN.md`, `NEW_YEAR_PLAN.md` |
| `docs/planning/checks/` | Dated check folders with the saved outputs behind each number |
| `docs/demonstration/` | `DEMO_SCRIPT.md`, `STATUS.md` |
| `docs/reports/` | Earlier 2023 reports, presentations, and methodology files |

## Appendix C. Document gaps found while writing this draft

- `README.md` and `PROJECT_GUIDE.md` still describe the project as six 2023 state models and say that scripts were not run [`README.md`, `PROJECT_GUIDE.md`].
- `docs/predictor/REPORT.md` says "nothing merged into `main`" and that the authors is not recorded as agreeing. Pull request 21 merged the report, and the authors confirmed the 26 November items on 29 November [`docs/predictor/REPORT.md`, `docs/planning/DECISIONS.md`].
- Fixed on 7 December 2026: `docs/planning/STATE_COVERAGE.csv` had malaria rows for 10 states. It now lists 36 [`docs/planning/checks/coverage_2026-12-07/malaria_state_count.txt`].
- Fixed on 7 December 2026: `docs/methods/malaria_method_v2.md`, section 6, gave the old coastal fill rule (10 cells). A dated status note now marks it as replaced by rule N1 (20 cells, same state) and points to the hold-out results [`docs/planning/DECISIONS.md`, `docs/methods/malaria_method_v2.md`].
- `docs/demonstration/DEMO_SCRIPT.md` says the demonstration hides 2024 and 2025 for five states, and `docs/demonstration/STATUS.md` says "V2 inputs are pending" for three states. The V2-H layers exist.
- Two different papers carry the label "Sarkar 2019" (`docs/planning/S01_MATRIX.csv` and `docs/methods/malaria_method_v2.md`). Section 7 lists both.
