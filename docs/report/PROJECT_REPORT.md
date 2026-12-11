# District-level malaria mapping in India: reported cases, environmental suitability and a persistence forecast, 2022 to 2025

**Authors:** Muskan Vikas Bhagotra (2024B1A10784P) and Aaditya R Nair (2024B1AB0755P), MSc. Biological Sciences, Birla Institute of Technology and Science (BITS) Pilani, Pilani, Rajasthan, India.

**Supervisor:** Prof. Vishal Saxena, BITS Pilani.

**Acknowledgement:** The 2023 state suitability models summarized in Section 2.2 and compared in Section 5.4 were developed in an earlier project by Tarun Pillai and Samarth Lonar under the supervision of Prof. Vishal Saxena.

**Date:** 11 December 2026.

## Abstract

We built checked district-level malaria observation maps for India from annual National Centre for Vector Borne Diseases Control (NCVBDC) tables for 2022 to 2025. After parsing, total verification, and boundary crosswalking, the national maps cover 36 states and union territories across 682 map units. We then tested whether environmental suitability scores explain district-level reported malaria rates. We evaluated two suitability formulations: a fuzzy Analytic Hierarchy Process score (Version 1) derived from earlier 2023 state work, and an unweighted physical habitat score (Version 2, V2-H). After selecting V2-H on development data from Madhya Pradesh and Jharkhand (2022 to 2023) and freezing the code and inputs with SHA-256 hashes, we compared both suitability scores against last year's annual parasite incidence (API) across four test states for 2024 to 2025. V2-H outperformed Version 1 in Odisha and Chhattisgarh, showed no clear gain in Maharashtra or Karnataka, and lost to last year's API in all four states. In seven northern states with older 2023 AHP models, neither the old model nor V2-H ranked 2023 districts as accurately as the 2022 rate wherever enough districts reported cases. In a separate predictor comparison, no tested covariate beat last year's rate, so our 2026 forecast repeats the 2025 API with an empirical 80% range. Retrospective runs of the forecast procedure on 2024 and 2025 achieved pooled Spearman rank correlations of +0.8377 and +0.8259, although within-state 80% calibration failed in high-burden states. For 2026, the model predicts 184679.0 indigenous cases across 408 units in 16 states (80% pooled range 145985.3 to 255845.2), with each unit's predicted API equal to its 2025 API.

## 1. Background of the work

India accounted for approximately 79% of malaria cases in South-East Asia in 2023 (WHO 2023, as cited in Pillai and Lonar 2023). Reported malaria burden varies sharply across Indian districts and across years. National NCVBDC tables report district-level cases, blood tests, and populations, while state averages conceal local transmission foci. District maps are needed so vector control teams can locate where cases occur.

An observation map and an environmental suitability map answer separate questions. An observation map displays reported cases and API from surveillance records. A suitability map estimates where temperature, humidity, vegetation, water, and terrain support the mosquito vector. Each suitability map carries a warning that it is not a forecast of cases, and observation maps and suitability maps must not be treated as interchangeable.

This project grew out of six 2023 state suitability models (Bihar, Haryana, Himachal Pradesh, Punjab, Rajasthan, and Uttarakhand) and Uttar Pradesh work developed by Tarun Pillai and Samarth Lonar. An initial audit of those models found negative rank correlations between predicted suitability and reported malaria rates in Rajasthan (-0.42) and Haryana (-0.35) (values from our own audit; the 2023 project itself reported -0.427 and -0.358, Table 1), alongside missing satellite export scripts and data-table errors. We rebuilt the national observation pipeline, developed and froze a new physical habitat model (V2-H), and tested whether environmental scores improve on persistence forecasting.

## 2. Introduction

### 2.1 Aims

We pursued five aims under a malaria-only scope set on 14 November 2026:

- Build total-checked district observation maps of malaria cases and API for all of India from 2022 to 2025.
- Formulate an environmental suitability score and evaluate it on test states held out from selection.
- Test whether environmental or testing variables forecast next year's district rate better than last year's rate.
- Produce a documented 2026 case forecast and a multi-year suitability outlook.
- Record all methodological decisions, source checks, and limitations for reproducibility.

### 2.2 Work received from Tarun Pillai and Samarth Lonar

The earlier 2023 project by Tarun Pillai (20222B1A40898P) and Samarth Lonar (2022B1A41587P) constructed state-adapted Multi-Criteria Evaluation (MCE) models using fuzzy-normalized environmental layers and Analytic Hierarchy Process (AHP) weights in QGIS 3.4 and Python 3.x (Pillai and Lonar 2023). They scored nine layers: CHIRPS rainfall (`Rain`), water distance (`WaterDist`), MODIS land surface temperature (`LST`), `NDVI`, `NDMI`, WorldPop 2020 population density (`PopDensity`), JRC permanent water proximity (`WaterProx_JRC`), SRTM elevation (`Elevation`), and JRC seasonal water (`SeasonalWater`, replacing `NDWI` in their multi-state framework while Uttar Pradesh retained `NDWI`). Pairwise comparison matrices yielded state-specific weights with consistency ratios (CR) below 0.02 in the six multi-state models and UP v2 (Table 1).

Table 1. State-adapted AHP weights (%) and 2023 validation Spearman rho from the 2023 project.

| Criterion or metric | UP v1 | UP v2 | Uttarakhand | Punjab | Haryana | Bihar | Rajasthan | Himachal Pradesh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Rain | 28.26 | 7.10 | 4.9 | 7.4 | 7.8 | 4.9 | 7.3 | 5.3 |
| WaterDist | 19.15 | 12.11 | 9.1 | 21.5 | 14.4 | 4.9 | 12.8 | 9.2 |
| LST | 14.47 | 6.81 | 4.9 | 7.4 | 7.8 | 4.3 | 7.3 | 5.3 |
| NDVI | 8.66 | 19.60 | 15.2 | 7.4 | 7.8 | 16.5 | 4.0 | 14.3 |
| NDMI | 5.51 | 18.80 | 15.2 | 7.4 | 7.8 | 16.5 | 4.0 | 14.3 |
| PopDensity | 6.04 | 19.60 | 9.1 | 12.7 | 14.4 | 18.6 | 12.8 | 5.3 |
| WaterProx_JRC | 3.88 | 9.70 | 5.5 | 12.7 | 14.4 | 16.5 | 22.3 | 5.8 |
| Elevation | 2.49 | 1.90 | 27.1 | 2.1 | 2.0 | 9.0 | 7.3 | 37.3 |
| SeasonalWater / NDWI | 11.55 | 4.30 | 9.1 | 21.5 | 23.8 | 8.8 | 22.3 | 3.3 |
| CR | 0.0242 | 0.0116 | 0.0060 | 0.0113 | 0.0069 | 0.0050 | 0.0028 | 0.0088 |
| Districts (n) | 75 | 75 | 13 | 22 | 22 | 38 | 33 | 12 |
| 2023 Cases | 9,918 | 9,918 | 24 | 44 | 85 | 1,234 | 2,263 | 2 |
| 2023 AHP rho | +0.249 (IR) | +0.2885 (IR) | +0.597 | -0.243 | -0.358 | +0.228 | -0.427 | +0.393 |
| 2023 Optimised rho | - | +0.3848 (IR) | +0.819 | +0.252 | +0.114 | +0.346 | -0.050 | +0.400 |

Their deliverables included six state suitability GeoTIFFs, QGIS projects, pre-exported fuzzy rasters, multi-state and disease comparison maps (Figure 1), HTML dashboards, and Uttar Pradesh district tables. Their reports noted key limitations: optical JRC seasonal water misses monsoon flooding under clouds in Haryana and Bihar, single-year 2023 validation conflates vector control with habitat, rural layers miss urban *Anopheles stephensi* in western Rajasthan (Barmer 967 cases, Jaisalmer 191 cases), Bihar spans two distinct ecological zones, small sample sizes limit power in hill states, and UP 2024 rasters collapsed in variance (SD 0.039 against 0.109 in 2022 and 0.115 in 2023). No Google Earth Engine export script was included in the repository.

![Figure 1](figures/fig_s3_inherited_2023.png)

Figure 1. Inherited 2023 AHP suitability maps received from Tarun Pillai and Samarth Lonar for six northern Indian states: (a) Bihar, (b) Haryana, (c) Himachal Pradesh, (d) Punjab, (e) Rajasthan, and (f) Uttarakhand. Each state used its own AHP matrix and colour scale.

We retained the six 2023 state models unmodified as reference outputs and adopted the 9-layer fuzzy AHP method as our Version 1 baseline. We made four changes to resolve the problems identified in our initial audit. First, we replaced per-state Excel files with total-checked national NCVBDC 2022 to 2025 tables joined through a unified crosswalk, fixing an undetected 2022/2024 column swap in the inherited Uttar Pradesh table across all 75 districts. Second, we wrote a raw-unit Google Earth Engine export script because day LST scored against air-temperature thresholds produced 41% zero cells in Rajasthan and the repository lacked export code. Third, we replaced subjective AHP weights (whose elevation citations could not be verified) with V2-H, an unweighted physical habitat index. Fourth, we introduced SHA-256 frozen selection records, spatial block-bootstrap evaluation against last year's API, persistence forecasting, and hotspot testing.

## 3. Methods

Figure 2 summarizes the 15-step workflow linking epidemiological tables, satellite exports, suitability scoring, evaluation, forecasting, and packaging.

![Figure 2](figures/fig_s1_workflow.png)

Figure 2. Overview of the study pipeline from NCVBDC tables and Google Earth Engine exports through observation maps, Version 1 and V2-H scoring, freeze verification, hold-out evaluation, persistence forecasting, outlook, hotspots, and the area map tool.

### Step 1: Source tables

Where the 2023 project relied on per-state spreadsheets for 2023 only, we assembled national NCVBDC district malaria workbooks for 2022 to 2024, the PDF-only NCVBDC 2025 report (SHA-256 starting `8e322071`), a Maharashtra Public Health Department note (2021 to 2024) for cross-checking corporations, and the Kerala Directorate of Health Services 2024 report. All district geometries and Census 2011 attributes (`distcode` and `totalpopul`) came from a single 693-polygon national shapefile in WGS 84.

### Step 2: Parsing and total checks

Unlike the 2023 state spreadsheets, our parsers separate blank cells ("not reported") from reported zeros and check unit sums against printed state totals across all state-years. Across 2022 to 2024, all state-year sums passed except Andaman and Nicobar Islands 2023 (unit populations sum to 397 against 398 printed). In 2025, Tamil Nadu district rows sum to 192 indigenous and 132 imported cases against 189 and 135 printed (324 total either way), and Karnataka district rows sum to 450 indigenous and 244 imported cases against 455 and 239 printed (694 total). Second-route checks verified 408 of 408 forecast units, 155 of 155 sampled 2025 PDF lines, 168 of 168 Odisha/Chhattisgarh unit-years, and 195 Maharashtra/Karnataka unit-years. Unit tests passed before the December additions (218 tests on 30 November; 256 tests on 7 December, 1 skipped), while a 27-test subset on Windows failed 1 and errored 2 due to missing `pdftotext` and one Excel file.

We kept known source problems as printed: Gadchiroli (Maharashtra) switched from 5,866 indigenous and 0 imported cases in 2023 to 0 and 6,698 in 2024 (state indigenous fell from 15,206 to 1,724), so Maharashtra 2024 uses total cases; Jharkhand reported 0 imported cases across all 72 district rows and 3 state rows of 2022 to 2024; Kerala reported 21 of 954 indigenous cases in 2024 and 27 of 1,144 in 2025; Karnataka (Bagalkote: 2,115, 89, and 2,092 thousand) and Rajasthan (Alwar: 4679 to 2476 thousand) showed large population swings; Andhra Pradesh printed identical 2025 populations (2350262) for Srikakulam and Tirupati; Sindhudurg 2024 (634 thousand) was imputed as the 2022 to 2023 mean (845.5 thousand); and for Maharashtra 2025, `Mc#` cases were added while excluding overlapping Pune, Nagpur, and Thane `Mc#` populations (131,292,535 denominator vs 140,655,639 raw sum across 38 rows).

### Step 3: Crosswalk and denominators

Instead of separate per-state boundary files used in 2023, we built explicit crosswalks linking every reporting unit to the mixed-vintage 693-polygon shapefile via five rules (`exact`, `rename`, `aggregate_up`, `union_polygons`, `unallocated`), never splitting a count. The initial five-state crosswalk mapped 476 of 488 malaria rows (12 unallocated, including Karnataka project units A.M.U. and U.K.P.N. holding 2, 11, and 6 cases in 2022 to 2024); the twelve-state crosswalk contained 451 rows (294 exact, 99 renames, 54 aggregate-up, 4 union). In Chhattisgarh, 6 newer districts joined parents and 3 formed one union (26 map units from 27 polygons); in Andhra Pradesh, 26 (2022 to 2024) and 28 (2025) reporting districts aggregated into 13 old headquarters polygons (8 new districts also drew land from a second old district); in Maharashtra, Mumbai merged two polygons and Nashik `Mc#` mapped to Nagpur; in Jammu and Kashmir, 9 Kashmir-division districts lacked 2022 to 2023 rows and one polygon ("DATA NOT AVAILABLE") had no reporting unit in any year; Daman and Diu and Dadra and Nagar Haveli were combined in memory. Rates used NCVBDC row populations checked against Census 2011 polygon sums (median ratio 1.19 in the first five states; ratio outside 0.9 to 1.6 in two or more years left a unit unvalidated, leaving Bangalore unvalidated in 2022, 2023, and 2025). Missing-Census units kept NCVBDC populations; December layers applied Census 2011 fallback (58 unit-years in the twelve-state group, 10 in Andhra Pradesh, 8 in West Bengal), and the national map added a 14-district parent-plus-child group check restoring 55 district-years in Chhattisgarh, Gujarat, and Tripura.

### Step 4: Observation maps

Where the 2023 project produced static case maps for six states, we built interactive QGIS layers and static exports for all 36 states and union territories across 2022 to 2025. Each state-year provides total-case and indigenous-case layers (with warning titles where splits are unreliable), grey shading for missing rates, and white for reported zeros. All layers now sit in one QGIS project (405 layers, each with a relative data path; saved by QGIS 4.2.3), in which the national district map is the top group; it pools all 682 map units onto a single 2022 to 2025 scale with hatched styling for the unmapped Jammu and Kashmir polygon and opens on the 2025 API for all of India.

### Step 5: Version 1 suitability (inherited AHP method)

We adopted the 2023 9-layer fuzzy AHP architecture as Version 1 using the frozen Jharkhand weights (NDVI 0.162, NDMI 0.162, Temperature 0.151, Elevation 0.151, Rain 0.103, WaterDist 0.087, WaterProx_JRC 0.087, PopDensity 0.049, SeasonalWater 0.049; CR = 0.0066). Fuzzy membership functions followed the 2023 rules: June to September rain linear 0 to 1500 mm, day LST trapezoid 18, 22, 30, and 35 °C, MODIS calendar NDVI linear 0.1 to 0.7, MODIS calendar NDMI linear -1 to 1, WorldPop 2020 persons per 100 m cell divided by 2000, SRTM elevation linear from 1 at 100 m to 0 at 800 m, water distance linear with 4903 m and 5000 m caps, and seasonal water share. In Jharkhand and Madhya Pradesh, we also tested corrected variants (`C+`, `C-`) substituting ERA5-Land June to September 2 m air temperature (trapezoid 18, 24, 28, and 32 °C) and year-matched WorldPop R2025A population. All evaluation states used the frozen Jharkhand OLD specification as Version 1.

### Step 6: Earth Engine exports

Because no export script remained from 2023, we wrote a unified Google Earth Engine JavaScript script exporting raw physical bands on the default WGS 84 1 km grid (100 m for population, 30 m for elevation). Local fuzzy reconstruction reproduced stored Bihar 2023 LST (MAE 0), elevation, population density, and JRC water proximity (MAE 0.0015), and matched CHIRPS rainfall (MAE 0.009, r = 0.9995). We avoided Sentinel-2 QA60 composites in Version 2 after observing cloud-mask shifts in Jharkhand (mean NDVI jumped from 0.15 and 0.18 in 2022 to 2023 to 0.42 and 0.47 in 2024 to 2025). For Version 2, the script exported 36 monthly climate bands per year (CHIRPS rainfall, ERA5-Land 2 m air temperature, and relative humidity derived from dewpoint), ESA WorldCover v200 10 m tree and built-up shares, and MERIT Hydro upstream drainage area.

### Step 7: Version 2 suitability (V2-H)

V2-H is a new unweighted physical habitat model approved on 19 November 2026. For each 1 km cell and year, `H_r = (tree_share + stream_proximity) / 2`, `H_u = builtup_share`, `C` is the 12-month mean of `f_T(T_month) * f_RH(RH_month)`, and `score = C * max(H_r, H_u)`. Temperature `f_T` uses a trapezoid at 18, 24, 28, and 32 °C and relative humidity `f_RH` uses a trapezoid at 40, 55, 80, and 95% from Sarkar et al. (2019a). Streams are MERIT Hydro cells with upstream area at least 10 km² (an unverified threshold), with proximity decaying linearly over 1000 m based on *An. minimus* literature (Dev and Manguin 2016). Rule N1 fills missing monthly climate pixels from the nearest valid pixel in the same state up to 20 cells away (maximum observed 16.28 cells). Districts below 90% valid mask area are excluded from primary evaluation. A second candidate, V2-S (adapted from Sarkar et al. 2019a), was dropped before outcome evaluation because unlabelled soil codes covered 44.407% of Kerala, exceeding the 10% limit.

### Step 8: Selection and freeze

Development selection used only Madhya Pradesh and Jharkhand for 2022 and 2023. The candidate with the highest mean Spearman rho against indigenous API won, breaking ties within 0.05 in the fixed order V1, V2-H, V2-S. We froze the selection record with SHA-256 hashes across 180 files, regenerating the record on 29 November 2026 (22:19:12Z) after a verifier fix without altering the selection.

### Step 9: Evaluation design

Extending the 2023 single-year correlation design, we assigned states to fixed roles: Madhya Pradesh and Jharkhand (2022 to 2023) for selection, Maharashtra and Karnataka (2024 to 2025) for primary hold-out, Odisha and Chhattisgarh (2024 to 2025) for transfer checks, and Kerala (2024 to 2025) for description only due to imported cases. Because the 25 November predictor run opened 2024 and 2025 outcomes before the V2 freeze, the tests were fixed before they were run, but they were not blind. We report this exposure with every result. Outcome was indigenous API (total-case API for Maharashtra 2024, and total-case baseline for Maharashtra 2025), compared against Version 1 and last year's API via Spearman rho, partial rho after last year's API, and top-vs-bottom quartile means. Confidence intervals came from a paired 1 degree by 1 degree spatial block bootstrap (2,000 resamples, seed 20261116). V2-H succeeded only if the full 95% block interval of the difference lay above zero. Transfer and hold-out evaluations wrote output records once each (29 November, 22:50:25Z and 23:44:17Z).

### Step 10: Predictor test

We tested five candidates for predicting `log(API + 0.1)` in the next year: `B0` (last year's rate), `B1` (two-year mean), `M1` (ridge regression on last year's API, blood tests, and state effects across penalty grid 0.01, 0.1, 1, 10, 100), `M2` (`M1` plus Version 1 score), and `M3` (`M2` plus prior-year change). Selection maximized mean Spearman rho over 8 development state-steps with a 0.05 parsimony margin favouring simpler models (`B0` first). We wrote the protocol, the selection, the freeze record and the hold-out results in that order on 25 November 2026, between 22:16:02Z and 22:38:09Z.

### Step 11: 2026 forecast

Following Step 10, the 2026 forecast repeats each unit's 2025 indigenous API as its point estimate and derives an 80% uncertainty range from the 10th and 90th percentiles of pooled historical one-year log changes, clamped to hold the point forecast. Expected cases multiply forecast API by 2025 NCVBDC population. The forecast freeze record was written on 29 November 2026 (17:36:01Z).

### Step 12: Suitability outlook

The suitability outlook computes the 2022 to 2025 cell-wise mean and standard deviation of V2-H scores (first for the seven test states, later also for seven northern states) as a climatology rather than a case or weather forecast. A backtest predicted year Y suitability from last year or the mean of prior years. Its freeze record was written on 29 November 2026 (23:18:52Z).

### Step 13: Hotspot statistics

For Madhya Pradesh, Maharashtra, and Karnataka (2022 to 2025), we computed global Moran's I and Local Indicators of Spatial Association (LISA) on `log(API + 0.1)` using queen contiguity, 9,999 permutations, seed 20261130, and Benjamini-Hochberg false discovery rate correction (q <= 0.05 within each state-year).

### Step 14: Area map tool

While the 2023 workflow configured states individually, we built a single-command pack tool generating V2-H yearly scores, the 2022 to 2025 outlook, 2026 forecast joins, a four-panel map sheet on the fixed 0 to 0.60 scale, district tables, and a SHA-256 manifest for any Indian state or district. When Earth Engine exports are absent (for example, 6 missing exports and pixel box [9270, 2698, 9836, 3070] for Bihar), the tool writes a state-boxed export script and exits cleanly.

### Step 15: Next-year pipeline

A next-year wrapper tool (`newyear`) is finished. It lets future analysts validate incoming annual Earth Engine exports and observation CSVs per state without writing any file (`--check`), run V2-H and multi-year outlook updates (`--run`), and put a new year into the QGIS project (`--publish`), without altering the frozen selection, forecast and outlook records. A dry run on 2025 reproduced the frozen outputs exactly (7 states, 4 files each, and 17 outlook files equal); the 2026 check lists the 2026 observation table and exports as missing, so no file is written. When 2026 is added, the outlook becomes the mean of all years. The runbook states that suitability is not a case forecast.

## 4. Software and data sources

Table 2 lists all software, Python libraries, Earth Engine datasets, and epidemiological data sources used in our 2026 pipeline and in the inherited 2023 project.

Table 2. Software, Python libraries, Earth Engine datasets, and data sources with URLs.

| Name | Version or dataset ID | URL | Role |
|---|---|---|---|
| Python | 3.14.8 (3.x in 2023) | `https://www.python.org/` | Parsing, modelling, statistics, automation, PDF build |
| NumPy / pandas / SciPy | 2.5.4 / 2.3.3 / 1.18.1 | `https://numpy.org/` ; `https://pandas.pydata.org/` ; `https://scipy.org/` | Arrays, tables, Spearman, partial rho, Mann-Whitney, DE |
| openpyxl / Matplotlib | 3.1.5 / 3.11.2 | `https://openpyxl.readthedocs.io/` ; `https://matplotlib.org/` | Workbook reading, figures, preview sheets |
| GeoPandas / Shapely / pyproj | 1.1.4 / 2.2.0 / 3.8.0 | `https://geopandas.org/` ; `https://shapely.readthedocs.io/` ; `https://pyproj4.github.io/pyproj/` | Vector joins, geometries, projections |
| GDAL (`osgeo.gdal`) | 3.13.3 | `https://gdal.org/` | GeoTIFF processing, rasterization, zonal checks |
| QGIS | 4.2.3 (saved and host); 3.44.15 (earlier saves); 3.4 (2023) | `https://qgis.org/` | Interactive mapping, styling, Raster Calculator, zonal stats |
| Poppler (`pdftotext`, `pdftoppm`) | 26.10.0 | `https://poppler.freedesktop.org/` | Layout PDF parsing (Xpdf failed 154/155 rows) and page renders |
| Git / GitHub / Chromium | 2.56.0 / private repository / 155.0.8059.84 | `https://git-scm.com/` ; `https://github.com/` ; `https://www.chromium.org/` | Version control, data releases, PDF build |
| Google Earth Engine | Code Editor (JS API) | `https://code.earthengine.google.com` | Cloud extraction of V1 and V2 rasters (2023 and 2026) |
| CHIRPS Daily | `UCSB-CHG/CHIRPS/DAILY` | `https://developers.google.com/earth-engine/datasets/catalog/UCSB-CHG_CHIRPS_DAILY` | Monsoon and monthly rainfall (V1, V2 monthly) |
| MODIS LST / NDVI / Reflectance | `MODIS/061/MOD11A2`, `MOD13A2`, `MOD09A1` | `https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD11A2` | Day LST, NDVI, NDMI (V1) |
| Sentinel-2 SR Harmonized | `COPERNICUS/S2_SR_HARMONIZED` | `https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED` | Monsoon NDVI, NDMI, MNDWI water mask (V1) |
| ERA5-Land Monthly Aggregated | `ECMWF/ERA5_LAND/MONTHLY_AGGR` | `https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_MONTHLY_AGGR` | Monthly 2 m temperature and dewpoint RH (V2-H, V1 C+) |
| JRC Global Surface Water | `JRC/GSW1_4/GlobalSurfaceWater` | `https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_GlobalSurfaceWater` | Permanent and seasonal 30 m water occurrence (V1) |
| WorldPop 2020 & R2025A | `WorldPop/GP/100m/pop` & `R2025A/v1/pop` | `https://developers.google.com/earth-engine/datasets/catalog/WorldPop_GP_100m_pop` | 100 m population density (V1 and V1 C+ / V2) |
| ESA WorldCover v200 | `ESA/WorldCover/v200` | `https://developers.google.com/earth-engine/datasets/catalog/ESA_WorldCover_v200` | 2021 10 m tree and built-up cover shares (V2-H) |
| MERIT Hydro v1.0.1 | `MERIT/Hydro/v1_0_1` | `https://developers.google.com/earth-engine/datasets/catalog/MERIT_Hydro_v1_0_1` | 3 arc-sec upstream drainage area for streams (V2-H) |
| SRTM GL1 DEM | `USGS/SRTMGL1_003` | `https://developers.google.com/earth-engine/datasets/catalog/USGS_SRTMGL1_003` | 30 m elevation (V1) |
| OpenLandMap USDA Soil | `OpenLandMap/SOL/SOL_GRTGROUP_USDA-SOILTAX_C/v01` | `https://developers.google.com/earth-engine/datasets/catalog/OpenLandMap_SOL_SOL_GRTGROUP_USDA-SOILTAX_C_v01` | Soil groups checked for dropped V2-S |
| NCVBDC Malaria Reports | Index, 2023, 2024, 2025 | `https://ncvbdc.mohfw.gov.in/index1.php?lang=1&level=1&sublinkid=5784&lid=3689` ; `https://ncvbdc.mohfw.gov.in/WriteReadData/l892s/87226817751785920429.pdf` | District cases, tests, and populations (2022 to 2025) |
| Kerala DHS IDSP & SimpleMaps | 2024 report & boundary license | `https://dhs.kerala.gov.in/wp-content/uploads/2025/06/IDSP-Annual-Data-2024.pdf` ; `https://simplemaps.com` | Kerala cross-check and shapefile source note |

The two authors divided the work: one author ran the exports, models and QGIS projects, and the other the observation tables, crosswalks, literature and independent checks. An independent reproduction of the area map tool on a Windows machine matched all district values within 1.2e-13 and produced byte-identical rasters in 23 of 30 outputs.

## 5. Results

### 5.1 Observation coverage and national map

The national observation maps cover all 36 states and union territories across 682 map units from 2022 to 2025 (Figure 3). In 2025, 680 units carry a validated API (625 from printed NCVBDC populations, 13 from the parent-child group check, and 42 from Census 2011 fallback). Of these 680 units, 74 reported zero cases. Two units have no 2025 API: Bangalore (unvalidated population) and the Jammu and Kashmir polygon "DATA NOT AVAILABLE" (no reporting unit). District counts and rates identify different hotspots: the highest 2025 APIs occur in Bijapur, Chhattisgarh (30.56), Lawngtlai, Mizoram (30.01), and Narayanpur, Chhattisgarh (21.67), whereas the highest case counts occur in Pashchimi Singhbhum, Jharkhand (16553) and Kalahandi, Odisha (13034).

![Figure 3](figures/fig_s2_national_api.png)

Figure 3. Reported district-level malaria API (total cases per 1,000 people) across 682 Indian map units for (a) 2022, (b) 2023, (c) 2024, and (d) 2025 on pooled national class limits (0.0027, 0.0071, 0.021, 0.088, and 57). White indicates reported zero, grey indicates unvalidated rates, and hatching indicates the unmapped Jammu and Kashmir polygon.

### 5.2 V2-H scores and selection

On the 2022 to 2023 development data, V2-H achieved a mean Spearman rho of 0.42 against indigenous API (Jharkhand 0.472 and 0.61; Madhya Pradesh 0.327 and 0.27), outperforming Version 1 at 0.191 (Jharkhand -0.037 and 0.183; Madhya Pradesh 0.329 and 0.29). The gain came from Jharkhand while Madhya Pradesh stayed level. Earlier Version 1 pilot selections yielded mean rho of +0.0730 (OLD) against +0.0139 (C+ and C-) in Jharkhand, and +0.310 (OLD) against -0.015 (C+) in Madhya Pradesh. Figure 4 displays 2025 V2-H suitability across all seven modelled states on a shared scale.

![Figure 4](figures/fig_s4_v2h_2025.png)

Figure 4. V2-H environmental habitat suitability at 1 km resolution in 2025 across the seven modelled states on a shared display scale, with district boundaries overlaid in grey.

### 5.3 Hold-out and transfer suitability tests

Table 3 summarizes the 2024 to 2025 suitability evaluations. In the development states (where 2024 to 2025 are not hold-out years for V2-H), Version 1 OLD correlated weakly with API in Jharkhand (+0.013 and +0.078) and Madhya Pradesh (+0.31 and +0.03), far below last year's API (+0.944, +0.950, +0.82, and +0.70). Across the four test states (Table 3), V2-H beat Version 1 in Odisha (+1.056 difference in mean rho, 95% block interval +0.66 to +1.34) and Chhattisgarh (+0.993, +0.32 to +1.48), largely because Version 1 ranked Odisha districts nearly in reverse (rho about -0.68). V2-H showed no clear gain over Version 1 in Maharashtra (+0.017, -0.10 to +0.14) or Karnataka (-0.096, -0.34 to +0.17). Last year's rate beat V2-H in all four states, and every partial rho interval for V2-H after accounting for last year's rate crossed zero. Figure 5 compares Odisha V1, V2-H, and 2025 indigenous API spatially, and Figure 6 shows year-by-year correlations across all four test states.

Table 3. Mean Spearman rho over 2024 and 2025 with 95% paired block-bootstrap intervals.

| State (units scored) | Version 1 | V2-H | Last year's rate | V2-H minus V1 (95% interval) | V2-H minus last year's rate (95% interval) |
|---|---:|---:|---:|---|---|
| Odisha (29 of 30) | -0.678 | +0.378 | +0.954 | +1.056 (+0.66 to +1.34) | -0.576 (-0.95 to -0.27) |
| Chhattisgarh (21 of 26) | -0.161 | +0.832 | +0.968 | +0.993 (+0.32 to +1.48) | -0.136 (-0.30 to -0.05) |
| Maharashtra (34 of 35) | +0.603 | +0.620 | +0.849 | +0.017 (-0.10 to +0.14) | -0.229 (-0.45 to -0.08) |
| Karnataka (29 of 30) | +0.205 | +0.109 | +0.598 | -0.096 (-0.34 to +0.17) | -0.489 (-0.88 to -0.05) |

![Figure 5](figures/fig_s5_odisha_compare.png)

Figure 5. Odisha 2025 district comparison: (a) Version 1 (OLD) score, (b) V2-H habitat score, and (c) reported indigenous API. Version 1 scores coastal plains high and plateau districts low, reversing the reported burden gradient, whereas V2-H aligns more closely with eastern and southern forest districts.

![Figure 6](figures/fig2_holdout_rho.png)

Figure 6. Spearman rho (95% interval) for Version 1, V2-H, and last year's API against reported district API in Odisha, Chhattisgarh, Maharashtra, and Karnataka for 2024 and 2025 (descriptive, not blind).

### 5.4 Old 2023 state models against V2-H in seven states

Comparing the seven inherited 2023 AHP state models against V2-H and the 2022 API baseline (10,000-resample district bootstrap, seed 16) confirmed the initial audit findings on 2023 data (Table 4, Figure 7). The old model remained negative in Rajasthan (-0.433) and Haryana (-0.407). V2-H was clearly better than the old model only in Rajasthan (+0.289, 95% interval +0.036 to +0.564), while last year's API beat both suitability scores in all five states with at least 10 active districts. Himachal Pradesh (3 districts with total cases, 1 indigenous) and Uttarakhand (4 districts) had too few active districts for reliable ranking. The two suitability scores correlated more strongly with each other (+0.499 in Uttar Pradesh to +0.963 in Himachal Pradesh) than with malaria cases.

Table 4. 2023 Spearman rho (95% bootstrap interval) in seven states with older AHP models.

| State | Districts (active) | Old model | V2-H | Last year's API | V2-H minus old |
|---|---:|---|---|---|---|
| Bihar | 38 (34) | -0.281 (-0.594 to +0.097) | -0.308 (-0.588 to +0.021) | +0.718 (+0.520 to +0.850) | -0.027 (-0.331 to +0.237) |
| Uttar Pradesh | 75 (71) | +0.202 (-0.045 to +0.421) | -0.019 (-0.228 to +0.195) | +0.823 (+0.702 to +0.893) | -0.220 (-0.427 to +0.014) |
| Rajasthan | 33 (30) | -0.433 (-0.672 to -0.101) | -0.144 (-0.509 to +0.246) | +0.750 (+0.517 to +0.886) | +0.289 (+0.036 to +0.564) |
| Haryana | 21 (15) | -0.407 (-0.763 to +0.069) | -0.460 (-0.796 to +0.016) | +0.522 (+0.100 to +0.830) | -0.053 (-0.361 to +0.190) |
| Punjab | 22 (10) | -0.208 (-0.600 to +0.239) | -0.174 (-0.652 to +0.314) | +0.596 (+0.214 to +0.877) | +0.034 (-0.283 to +0.314) |
| Himachal Pradesh (total API) | 12 (3) | +0.431 (-0.045 to +0.833) | +0.552 (+0.070 to +0.860) | +0.471 (-0.006 to +1.000) | +0.120 (+0.000 to +0.373) |
| Uttarakhand | 13 (4) | +0.597 (+0.167 to +0.919) | +0.745 (+0.389 to +0.951) | +0.975 (+0.842 to +1.000) | +0.148 (+0.000 to +0.432) |

![Figure 7](figures/fig5_old_vs_new_rho.png)

Figure 7. Old 2023 AHP suitability model, V2-H, and last year's (2022) API correlated against 2023 district API in seven northern states. Open markers indicate states with fewer than 5 districts reporting cases.

### 5.5 Predictor test and 2026 forecast

In predictor development over 8 state-steps, mean Spearman rho was +0.608 for `B0`, +0.637 for `B1`, +0.581 for `M1`, +0.577 for `M2`, and +0.542 for `M3`. Because `B1` and `B0` differed by less than 0.05, the parsimony rule selected `B0`, and adding the Version 1 score (`M2`) gave no improvement over `M1`. On the 8 primary hold-out state-steps, mean rho was +0.845 for `B0`, +0.830 for `B1` (`B1 - B0` = -0.016, 95% interval -0.046 to +0.017 across 1,996 used of 2,000 resamples), and +0.779 for `M1` (`M1 - B0` = -0.067, -0.111 to -0.024). Across individual primary state-steps, `B0` rho ranged from +0.534 (Karnataka 2025) to +0.983. The two lowest values were both in Karnataka (+0.534 in 2025 and +0.663 in 2024).

The frozen 2026 persistence forecast covers 408 units across 16 states (64 map units excluded, 8 unallocated Rajasthan units) and projects 184679.0 indigenous cases in 2026 (80% pooled range 145985.3 to 255845.2, derived from log-change bounds q_low = -0.184760 and q_high = +0.229305 across 1257 steps). Running the identical procedure retrospectively on 2024 and 2025 achieved strong district ranking (pooled rho +0.8377 and +0.8259; Table 5, Figure 8) except in Bihar (-0.213 and -0.023, where 2024 printed 2 indigenous cases out of 906). Within-state 80% calibration failed in high-burden states such as Odisha (0.3667 and 0.3333) and Chhattisgarh (0.4762 and 0.3333), while low-burden states hit 1.0000. On the national map file (619 units in 34 states), 2024 against 2025 indigenous API gave a pooled rho of +0.7478. Figure 9 maps the 2026 point forecast.

Table 5. Retrospective performance of the frozen persistence forecast procedure on 2024 and 2025 (408 units, 16 states).

| Target year | Pooled rho | Mean state rho | MAE (log API) | Inside 80% range | Expected cases (80% range) | Actual cases |
|---|---:|---:|---:|---:|---|---:|
| 2024 from 2023 | +0.8377 | +0.7415 | 0.1339 | 0.7623 | 169086.0 (148632.2 to 260660.4) | 200587 |
| 2025 from 2024 | +0.8259 | +0.7164 | 0.1215 | 0.7917 | 200587.0 (170423.9 to 303352.3) | 184679 |

![Figure 8](figures/fig3_forecast_backtest.png)

Figure 8. Persistence forecast 2025 backtest by state (sorted by Spearman rho): rank skill and share of units falling inside the empirical 80% uncertainty interval.

![Figure 9](figures/fig_s7_forecast_2026.png)

Figure 9. Point forecast of 2026 district indigenous malaria API across 408 scored units in 16 states (2025 persistence). Grey areas represent excluded or unmodelled districts.

### 5.6 Suitability outlook

Across the seven V2-H test states, cell and district suitability scores change little between years (Figure 10, Table 6). In the 2025 backtest, the mean of the three earlier years (2022 to 2024) predicted the 2025 district scores with mean rho 0.9690 and MAE 0.0107 (against an average within-state district standard deviation of 0.0487). Because the backtest uses the same four years that built the layers, it measures environmental stability rather than disease skill.

Table 6. Suitability outlook backtest across seven states.

| Target | Predictor | Years used | Cell rho | Cell MAE | District rho | District MAE |
|---|---|---:|---:|---:|---:|---:|
| 2024 | last year | 1 | 0.9864 | 0.0167 | 0.9438 | 0.0153 |
| 2024 | mean of earlier years | 2 | 0.9879 | 0.0153 | 0.9446 | 0.0145 |
| 2025 | last year | 1 | 0.9804 | 0.0188 | 0.9361 | 0.0167 |
| 2025 | mean of earlier years | 3 | 0.9911 | 0.0122 | 0.9690 | 0.0107 |

![Figure 10](figures/fig_s6_outlook.png)

Figure 10. Multi-year V2-H suitability outlook across the seven modelled states: (a) 2022 to 2025 mean habitat score and (b) four-year standard deviation.

V2-H and the outlook now also cover seven northern states (Uttar Pradesh, Bihar, Rajasthan, Haryana, Punjab, Himachal Pradesh and Uttarakhand), giving 14 states in total (Figure 11). These seven states lie outside the selection and hold-out tests, so their scores are untested. They were compared with cases only descriptively for 2023 (Section 5.4). Their outlook equals the outlook in each map pack, and no backtest exists for them. Visually, the highest scores lie along the Terai and Himalayan foothills and in north-eastern Bihar, and the lowest in the Thar desert and the high Himalaya.

![Figure 11](figures/fig_v2h_14_states_2025.png)

Figure 11. V2-H habitat suitability in 2025 for 14 states on the fixed 0 to 0.60 scale. The seven northern states lie outside the hold-out test.

### 5.7 Spatial hotspots

Maharashtra showed significant global clustering in all four years (Moran's I from 0.1951 to 0.2998, p <= 0.0277), driven by low-low LISA clusters in Marathwada (Table 7, Figure 12). Madhya Pradesh clustered significantly only in 2024 (I = 0.2266, p = 0.0096), and Karnataka clustering was weak in all years (I <= 0.0955), with only 2022 reaching p < 0.05 (p = 0.0427). No high-high cluster passed Benjamini-Hochberg correction in Maharashtra; Gadchiroli had the highest API but only 3 within-state neighbours, yielding weak local significance (2022: p = 0.031, q = 0.1206).

Table 7. Global Moran's I of log(API + 0.1) and pseudo p-values (9,999 permutations).

| State | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|
| Madhya Pradesh | -0.0131 (p 0.388) | 0.0777 (p 0.1264) | 0.2266 (p 0.0096) | 0.0665 (p 0.1517) |
| Maharashtra | 0.228 (p 0.0067) | 0.254 (p 0.0077) | 0.2998 (p 0.0053) | 0.1951 (p 0.0277) |
| Karnataka | 0.0577 (p 0.0427) | 0.0955 (p 0.0538) | -0.0157 (p 0.2118) | 0.0656 (p 0.1735) |

![Figure 12](figures/fig_s8_hotspots.png)

Figure 12. Local Indicators of Spatial Association (LISA) cluster maps (Benjamini-Hochberg q <= 0.05) for Madhya Pradesh, Maharashtra, and Karnataka across 2022 to 2025.

### 5.8 Area map tool checks

The area map tool reproduced the checked Kerala runs across all four years and the outlook with 0.0 maximum raster difference and 0 differing fields across all 14 district outlook rows. A Betul district pack matched the full Madhya Pradesh run identically, including rank 7 in the state. The tool's 38 tests and the full 256-test suite (1 skipped) passed on 7 December 2026. Execution took 19.612 s for Kerala and 1 min 39.620 s for Madhya Pradesh, and Windows reproduction agreed within 1.2e-13. On 9 December 2026, the tool generated packs for all seven states used in Section 5.4. On 11 December 2026, an independent Linux reproduction rebuilt all seven of these states from the same raw exports (105 files compared; largest raster difference 1.49e-08, largest table difference 3.64e-12). Figure 13 shows the Odisha pack sheet.

![Figure 13](figures/fig4_area_pack_odisha.png)

Figure 13. Four-panel area map sheet for Odisha showing expected 2022 to 2025 V2-H suitability, inter-annual spread, 2025 V2-H score, and the 2026 persistence forecast.

### 5.9 Comparison with published studies

Comparing our pipeline against eight published Indian district or sub-district malaria studies (Sarkar et al. 2019a; Sarkar et al. 2019b; Parihar et al. 2022; Lalmalsawma et al. 2023; Mayilsamy et al. 2025; Mohanty et al. 2025; Ramasamy et al. 2025; Sam et al. 2025) highlights two differences. None of the eight published studies froze model code and inputs before evaluation, five included no out-of-sample test, and none compared environmental scores against last year's malaria rate. In contrast, our V2-H model froze 180 files before hold-out and transfer evaluation and tested directly against persistence. Conversely, our annual district tables cannot capture intra-annual seasonality or household, socio-economic, and vector-control interventions (such as indoor residual spraying or bed nets), cover only 14 states for habitat suitability (seven of them outside any hold-out test), and use a mixed-vintage district shapefile coarser than sub-centre studies.

### 5.10 Work completed

Between 6 November and 11 December 2026 we extended the project from district malaria maps for 7 states and 9 state-years to all 36 states and union territories and 144 state-years (Figure 14). Table 8 lists the outputs. We also built a web map of the results (Figure 15). It shows the reported cases and the V2-H suitability of each district, with the 2026 forecast.

Table 8. Outputs of the project, counted in the project repository on 11 December 2026 (11:32:40 UTC).

| Output | Count |
|---|---:|
| Commits (after the first commit of the received files) | 159 |
| Merged pull requests | 55 |
| Python and Earth Engine scripts added (lines of code) | 71 (16,134) |
| Unit tests | 287 |
| Dated check folders with saved outputs | 50 |
| Parsed observation tables (CSV) | 38 |
| Map images (PNG) made in this project | 143 |
| Raster layers (GeoTIFF) | 252 |
| QGIS projects | 1 |
| Recorded decisions | 31 |

![Figure 14](figures/fig_s9_coverage.png)

Figure 14. District malaria maps by state and year. Left: the maps that existed on 7 November 2026 (7 states, 9 state-years). Right: the maps at the end of the project (36 states and union territories, 144 state-years).

![Figure 15](figures/fig_s9_website.png)

Figure 15. Screenshots of the project web map. (a) Reported malaria API in 2024 with the panel for Gadchiroli, Maharashtra: four years of cases and API, and the 2026 forecast with its 80% range. (b) V2-H habitat suitability in 2025 for the seven modelled states, with the panel for Koraput, Odisha, that lists the reported API and the V2-H score of each year.

## 6. Conclusion and future prospects

### 6.1 Conclusion

We built checked 2022 to 2025 malaria observation maps covering 36 Indian states and union territories (682 map units) and audited source tables and boundary crosswalks. V2-H improved district ranking over the inherited fuzzy AHP method in Odisha and Chhattisgarh, and in Rajasthan it reduced the negative correlation of the 2023 model (from -0.433 to -0.144) without making it positive. Across every hold-out, transfer, seven-state comparison, and predictor evaluation, environmental suitability added no clear ranking skill over last year's malaria rate. Environmental suitability changes little between years (district rho 0.9690). A score that stays almost the same cannot explain why district rates rise or fall from one year to the next. It can only explain stable differences between districts, and last year's rate already contains these differences. Reported cases also depend on control measures, testing effort and reporting. We did not test this explanation directly. Sarkar et al. (2019b) state that suitability "does not directly translate into an actual malaria case scenario". Accordingly, the 2026 forecast uses last year's API with an empirical 80% range, while V2-H and the outlook serve strictly as relative habitat maps.

### 6.2 Main limitations

- The suitability evaluations were not blind: V2-H was formulated after Version 1 development results were known, and the 25 November predictor run exposed 2024 to 2025 hold-out outcomes before the 29 November freeze.
- Small state sample sizes (21 to 34 scored units in the test states) yield wide intervals, and multiple comparisons across states and years are uncorrected outside the hotspot analysis.
- The national shapefile predates several recent district splits, requiring parent aggregation and leaving Andhra Pradesh split boundaries approximate and Bangalore unvalidated.
- Source anomalies remain as printed (Maharashtra 2024 split, Jharkhand zero imported cases, Tamil Nadu and Karnataka 2025 split mismatches, and population swings); 42 units in 2025 rely on Census 2011 fallback denominators.
- Suitability scores omit control interventions, testing intensity, and vector-specific urban ecology, and cover 14 states rather than all of India; the seven northern states added to V2-H are untested.
- The 2026 persistence forecast covers 16 states and exhibits poor within-state 80% calibration in high-burden states.
- Scripted QGIS checks passed 104 state-year layers with 0 errors, but manual desktop inspection, a boundary update, and confirmation of open decisions remain pending, and opening the project in QGIS 3.44 is untested.

### 6.3 Future work

- Export 2026 Earth Engine climate layers after mid-January 2027 and run the finished next-year wrapper (`newyear --check`, `--run` and `--publish`) to generate 2026 V2-H maps, updated outlook layers, and forecast scores without modifying frozen selection files.
- Evaluate environmental predictor terms (`M2`, `M3`) across all 16 states using complete multi-year Earth Engine exports under a new protocol.
- Adopt an updated national district boundary shapefile, apply parent-child population group checks to individual state layers, and acquire monthly or sub-district surveillance data to support seasonal early-warning models.
- Extend LISA hotspot analysis across state borders so border districts such as Gadchiroli retain full neighbour sets.

## References

- Dev V, Manguin S. 2016. Biology, distribution and control of *Anopheles* (*Cellia*) *minimus* in the context of malaria transmission in northeastern India. *Parasites & Vectors* 9: 585. doi:10.1186/s13071-016-1878-6.
- Lalmalsawma P, Balasubramani K, James MM, Pautu L, Prasad KA, Sarma DK, Balabaskaran Nina P. 2023. Malaria hotspots and climate change trends in the hyper-endemic malaria settings of Mizoram along the India-Bangladesh borders. *Scientific Reports* 13: 4538. doi:10.1038/s41598-023-31632-6.
- Mayilsamy M, Parthasarathy R, Veeramanoharan R, Rajaiah P. 2025. Impact of climatic factors on the occurrence of malaria in hyper, high, moderate and low endemic States in India from 1995 to 2023. *Malaria Journal* 24: 113. doi:10.1186/s12936-025-05326-5.
- Mohanty AK, Naik A, Govekar A, Mazumdar D, Prakash PT, Sawant S, Mahatme K, Bharti PK, Balasubramani K, Nina PB. 2025. Spatiotemporal epidemiology of indigenous and imported malaria cases in Goa, western India. *Malaria Journal* 24: 46. doi:10.1186/s12936-024-05232-2.
- Parihar RS, Bal PK, Saini A, Mishra SK, Thapliyal A. 2022. Potential future malaria transmission in Odisha due to climate change. *Scientific Reports* 12: 9048. doi:10.1038/s41598-022-13166-5.
- Pillai T, Lonar S. 2023. Mosquito Ecological Suitability Mapping: North Indian States (State-Adapted AHP-MCE Framework, presentation and methodology reports supervised by Prof. V. Saxena, BITS Pilani).
- Ramasamy A, Thiruvengadam K, Viswan KA, Sharma R, Nagarajan SA, Yadav CP, Sharma A, Rahi M. 2025. Hotspot districts of persistent *Plasmodium vivax* malaria pose a formidable challenge to malaria elimination in India. *The Lancet Regional Health - Southeast Asia* 41: 100662. doi:10.1016/j.lansea.2025.100662.
- Sam AK, Keshri N, Pal Bhowmick I, Anvikar A, Phuleria HC. 2025. Mapping malaria risk in India between 2019 and 2023: a tool for the public to track malaria. *Scientific Reports* 15: 42956. doi:10.1038/s41598-025-25671-4.
- Sarkar S, Singh P, Lingala MAL, Verma P, Dhiman RC. 2019a. Malaria risk map for India based on climate, ecology and geographical modelling. *Geospatial Health* 14: 767. doi:10.4081/gh.2019.767.
- Sarkar S, Gangare V, Singh P, Dhiman RC. 2019b. Shift in Potential Malaria Transmission Areas in India, Using the Fuzzy-Based Climate Suitability Malaria Transmission (FCSMT) Model under Changing Climatic Conditions. *International Journal of Environmental Research and Public Health* 16(18): 3474. doi:10.3390/ijerph16183474.
- World Health Organization. 2023. World Malaria Report 2023. Geneva: WHO.
