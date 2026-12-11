# Comparison with published Indian district malaria studies (Lane B task B17, part B)

Written 8 December 2026 by Lane B.

## How the numbers here were checked

- Every number from a paper has a key in square brackets (for example [KU1]).
- `docs/planning/checks/b17_2026-12-08/lit_quotes.txt` prints the exact line behind each key. It was made by `lit_quotes.py` in the same folder: `rows: 25; problems: 0`.
- **Papers whose PDF is in `papers/`** (Kumar 2017, Gahwai 2025, Pradhan 2016, Parihar 2019, Sarkar 2019):
  - the line comes from `pdftotext -layout -f N -l N`, one PDF page at a time;
  - the printed journal page comes from the same page's footer (`page_footers.txt`).
- **Papers whose PDF is not on the Lane B machine** (Sam 2025, Lalmalsawma 2023, Ramasamy 2025):
  - the number is quoted from the reading note in `papers/recent/*.md`, with the page that the note gives;
  - these numbers are marked "(note)" and were **not** re-checked against the PDF.
- Design facts (years, units, model, evaluation) come from the paper's row in `docs/planning/S01_MATRIX.csv` (keys KU3, GA3, PR3, PA3 and RA3).

**Label for our results:** our test results are descriptive, not blind: these states' 2024-2025 values were opened in the predictor hold-out of 25 November 2026 (`docs/planning/DECISIONS.md`, 26 November 2026).

## Which studies

- **The question:** published studies of malaria in India at district level, or finer, that relate the environment to malaria or predict it. These are the closest to what this project does.
- **Selected:** 8 rows of `S01_MATRIX.csv`.
- **Left out:**
  - **state-level studies** (Mayilsamy 2025);
  - **studies outside India** (Garske 2013, Villena 2022, Chabot-Couture 2014, Linnenbrink 2024, Boulton 2022);
  - **reviews** (Kar 2014, Dev 2016, Abbasi 2025);
  - **entomology or prevalence surveys of a few villages without a case-based test**: Sahu 2013, Sahu 2017, Baig 2025, Singh 2025, Pradhan N 2019, Nanda 2012, Kareemi 2021, Chourasia 2017, Rahi 2024, Mohanty AK 2026, Jain 2014 and Palo 2025;
  - **Mohanty 2025 (Goa)**, which tests no association.

## Table 1. What each study predicted, how it tested, and what it found

| Study | Area, unit, years | What it relates or predicts | How it was tested | Main finding (with page) |
|---|---|---|---|---|
| Sam et al. 2025, *Sci Rep* | All India, district, annual; 667 districts in 2019 (p.2) [SA3, note] | API, AFI and AVI from land cover, MERRA-2 weather and NFHS-5 household data; zero-inflated Poisson per region | In-sample MSE only: "MSEs < 0.3 for AVI, between 0.15 and 2.6 for API" (p.7) [SA1, note]. No train/test split, no hold-out, no baseline [SA4, note] | Tree cover risk ratio for API 1.4 (Central) and 2.7 (North-east) (Fig. 4) [SA2, note] |
| Lalmalsawma et al. 2023, *Sci Rep* | Mizoram, 385 sub-centres (p2) [LA1, note], 2015-2021 | Malaria cases from temperature, humidity, elevation and land cover; quasi-Poisson | No held-out or spatial validation [LA3, note] | Dense forest IRR 0.370 unadjusted becomes 3.843 adjusted: the direction reverses (p3) [LA2, note] |
| Kumar et al. 2017, *J Parasit Dis* | Chhattisgarh, 18 districts, monthly, 2011-10 to 2013-12 [KU3] | Monthly cases from forest cover, humidity, temperature and wind; fixed-effect panel negative binomial | Models compared by AIC [KU2]; no hold-out [KU3] | Final model: forest cover IRR 1.033 (1.024–1.042) (printed p.123, PDF p.3) [KU1] |
| Gahwai et al. 2025, *Trans R Soc Trop Med Hyg* | Chhattisgarh, five regions and district maps, 2015-01 to 2023-12 [GA3] | API by region and year; GEE incidence rate ratios | None (descriptive) [GA3] | Annual decline of 25% (IRR 0.75; 95% CI 0.71 to 0.79) [GA1]; Bastar IRR 12.5 (3.7 to 43.0) against the central region [GA2] (printed p.1335, PDF p.1) |
| Pradhan et al. 2016, *PLoS ONE* | Odisha, all districts, 2003-2013, forecast 2014-2016 [PR3] | Incidence trend before and after a programme change; interrupted time series | No environmental test; trend forecast only [PR3] | State incidence fell from 10.82/1000 to 5.28/1000 over 2003–2013 [PR1], while the blood examination rate stayed at 11.25% to 11.77% [PR2] (p.1 of 16) |
| Parihar et al. 2019, *Sci Rep* | Odisha, district-wise maps from 1° and 0.25° grids, simulation 2000-2013 [PA3] | Entomological inoculation rate and vector density from the VECTRI process model [PA2] | No comparison with reported cases [PA3] | Population density held fixed at 269 for the whole state (PDF p.4) [PA1] |
| Sarkar et al. 2019, *Geospatial Health* | All India, risk zones from GIS layers; climate suitability by fuzzy logic | Five malaria risk zones from AHP-weighted ecological layers | "validated through both primary and secondary" data (printed p.287) [SK3]: mean API 2010-2012, outbreak districts and a microscopy survey "support" the map (p.289) [SK2]; no metric | About 13% of the country under very high risk (p.281) [SK1] |
| Ramasamy et al. 2025, *Lancet Reg Health SE Asia* (Comment) | All India, district, 2000–2023 (p.1) [RA2, note] | Persistent *P. vivax* hotspot districts; national interrupted time series | None [RA3] | 13 hotspot districts in 6 states (p.1–2) [RA1, note] |

**This project** (for the same columns):
- **Area, unit, years:** 36 states and union territories, 682 map units, 2022 to 2025 (Figure 1).
- **What it predicts:** the district rank of the indigenous API, from a habitat score (V2-H), compared with version 1 and with last year's API.
- **How it was tested:** the method was frozen with hashed files before the test, then run on four states not used to choose it. These results are descriptive, not blind.
- **Main finding:**
  - Last year's API ranked districts better than V2-H in all four states (Figure 2).
  - The persistence forecast ranks 2025 districts with pooled rho +0.8259, and 0.7917 of units fall inside its 80% range (Figure 3; `data/predictor/forecast_2026/backtest_summary.txt`).

## One paragraph per study

**Sam et al. 2025.**
- The closest study in scope: a national district model built from NCVBDC data, land cover and household surveys, with 667 districts in 2019 [SA3, note].
- It reports risk ratios such as 1.4 and 2.7 for tree cover [SA2, note].
- Its only evaluation is in-sample mean squared error ("MSEs < 0.3 for AVI, between 0.15 and 2.6 for API") [SA1, note], with no hold-out and no last-year baseline [SA4, note].
- Its tree-cover direction agrees with V2-H's idea that forest habitat matters.
- It cannot say whether the model ranks districts better than last year's rate. On that question our test says that V2-H does not.

**Lalmalsawma et al. 2023.**
- Works at a finer unit than ours (385 sub-centres in Mizoram) [LA1, note].
- Finds more malaria with dense forest after adjustment, but the dense-forest IRR is 0.370 before adjustment and 3.843 after [LA2, note]. The sign depends on what else is in the model.
- There is no held-out or spatial validation [LA3, note].
- This is the same kind of fragile environmental association that our version 1 showed: it ranked Odisha districts almost in reverse.

**Kumar et al. 2017.**
- A district-month panel for 18 Chhattisgarh districts over 27 months [KU3].
- Its final model gives forest cover an IRR of 1.033 (1.024–1.042) [KU1].
- Models are chosen by AIC [KU2], and nothing is tested on a later period or another place [KU3].
- In our Chhattisgarh transfer check, V2-H (which uses tree share) ranked districts well, but last year's API ranked them better (Figure 2). Kumar et al. had no such baseline.

**Gahwai et al. 2025.**
- Describes Chhattisgarh 2015-2023: an annual decline of 25% (IRR 0.75) [GA1], and incidence in Bastar 12.5 times that of the central region [GA2].
- It is descriptive [GA3].
- It supports our observation maps: southern Chhattisgarh districts (Bijapur, Narayanpur, Sukma) have the highest API in our 2025 layer (`docs/planning/checks/demo_national_2026-12-06/national_2025_facts.txt`).
- Its strong regional persistence fits our finding that last year's rate is hard to beat.

**Pradhan et al. 2016.**
- Studies Odisha districts with an interrupted time series.
- Incidence fell from 10.82/1000 to 5.28/1000 over 2003–2013 [PR1], while the blood examination rate stayed at 11.25% to 11.77% [PR2].
- It shows that programme effort changes reported incidence. This is one reason why reported cases are not a pure measure of habitat (report section 6.2).
- It tests no environmental predictor [PR3].

**Parihar et al. 2019.**
- Simulates transmission in Odisha with the VECTRI process model [PA2], holding population density at 269 for the whole state [PA1].
- It is not compared with reported cases [PA3].
- Our V2-H is also mechanism-based (climate limits and habitat). The difference is that we compared it with reported district rates and with a baseline.

**Sarkar et al. 2019 (Geospatial Health).**
- Builds a national AHP risk map and finds about 13% of the country at very high risk [SK1].
- Its "validation" [SK3] is a statement that the API of 2010-2012, outbreak districts and a microscopy survey support the map [SK2], with no number for agreement.
- Our version 1 uses the same family of method (fuzzy layers and AHP weights). Our test gives the number that this paper does not: version 1 had mean rho −0.678 in Odisha and +0.205 in Karnataka for 2024–2025 (descriptive, not blind; `docs/planning/checks/b9_2026-11-30/RUN_NOTES.md`, `docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md`).

**Ramasamy et al. 2025.**
- A Comment article that names 13 persistent *P. vivax* hotspot districts in 6 states over 2000–2023 [RA1, RA2, note].
- It has no model and no test [RA3].
- Its core idea, that the same districts stay high year after year, is the persistence that makes last year's rate our best predictor.

## Where this project adds something

1. **A method fixed before the test.** The V2 choice was recorded with SHA-256 hashes of 180 files before the test states were scored (report section 4.4). None of the eight studies records its model before evaluation.
2. **Tests on states not used to choose the method.** V2-H was chosen on Madhya Pradesh and Jharkhand and then scored on Maharashtra, Karnataka, Odisha and Chhattisgarh. Among the studies above:
   - five have no test at all (Lalmalsawma, Gahwai, Pradhan, Parihar, Ramasamy);
   - one reports only in-sample error (Sam);
   - one compares models by AIC on the same data (Kumar);
   - one has a qualitative check (Sarkar).
3. **A last-year baseline.** No study above compares its environmental model with last year's rate. Our main result is that comparison.
4. **A forecast with a stated range and a backtest** (Figure 3), and a frozen 2026 forecast that can be scored when the 2026 report appears.
5. **Every source number traced to a file line**, including the national observation maps for all 36 states and union territories.

## Where this project does less

1. **The tests are not blind.** The test states' 2024–2025 values were opened before the V2 freeze (descriptive, not blind). A clean test exists only for the 2026 forecast.
2. **Fewer years and coarser time.** Four annual tables (2022–2025) against 27 months in Kumar 2017, 2015 to 2023 in Gahwai 2025 and 2000 to 2023 in Ramasamy 2025 [KU3, GA3, RA2]. We cannot study seasonality.
3. **No household, socio-economic or intervention data.** Sam 2025 uses household survey variables such as bed-net use ("% households using ITN", p.6, in `papers/recent/sam2025.md`; note), and Pradhan 2016 models the programme change [PR3]. Our score has no layer for control, testing or nets (report section 6.2).
4. **Coarser unit than sub-centre studies.** Lalmalsawma 2023 works with 385 sub-centres [LA1, note]. Our unit is the district, on a boundary file of mixed vintage.
5. **The suitability model covers 7 states, not all of India.** Sam 2025 fits models for three regions that span more states [SA3, note], although it also leaves some states out (S01_MATRIX: "Jharkhand in no model region").
6. **No process model.** Unlike Parihar 2019 [PA2], we do not simulate transmission, so we cannot say why districts differ, only how they rank.

## Rows for the owner

- `PROJECT_REPORT.md` section 6.2 or a new section 6.4: add a short paragraph and this table, or cite this file.
- `REPORT_SOURCES.md`: if numbers from this file are copied into the report, add rows that point to `docs/planning/checks/b17_2026-12-08/lit_quotes.txt`.
- Lane A (owner machine): re-check the "(note)" numbers of Sam 2025, Lalmalsawma 2023 and Ramasamy 2025 against their PDFs, which are not on the Lane B machine.
