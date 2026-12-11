# Data retrieval started on 6 November 2026

This folder contains extracted public counts and a download manifest. It does not contain four completed state datasets or maps. Original workbooks have not been changed.

## Files and checks

- `kerala_2024_district_counts.csv`: transcribed from the official Kerala DHS annual report, printed pages 3-16. January-December 2024. Source spellings are preserved. Dengue includes confirmed cases only. The district sums match the report's state counts: dengue 20,674; malaria 952; chikungunya 29. Death sums are 128, 6 and 2. Population, incidence and boundary joins are still needed. These malaria counts are not established as indigenous-only counts.
- `mizoram_2024_dengue_reporting_units.csv`: transcribed from the official programme page's January-December 2024 table. The total is 744 positive cases and one death. Nine local reporting-unit rows contain 743 cases; one case belongs to Other State. Aizawl East and West are reporting units. Do not join these labels directly to current civil districts. Other State has no local polygon.
- `sources.csv`: source URLs, access status and next actions. A located URL is not a completed download.

Binary downloads from the local terminal failed because DNS was unavailable. The inspected tables were read online. Original PDFs and GIS inputs still need downloading. PDF screenshot inspection was attempted; the 2023 report screenshot failed and the 2024 screenshot did not give a usable image. Transcription checks used the extracted PDF text and reported totals.

## Proposed scope for five days

Use malaria, dengue and chikungunya, which are already in this project. These are not every mosquito-borne disease. Four states give twelve disease/state maps for one year. Incidence and case-count versions would give twenty-four map exports. Prefer 2024 if complete comparable records can be secured for every selected state.

Candidate states: Kerala, Karnataka, Maharashtra and Mizoram. Kerala has the strongest retrieved starting data. Karnataka needs final district records. Maharashtra needs district/corporation reconciliation and remaining disease tables. Mizoram needs a health-area to boundary crosswalk. Final state selection remains conditional on these checks. Do not label these four as ready for mapping.

Planning estimate: 30-40 focused hours for twelve case-count maps and targeted existing-data corrections if records and boundaries are secured early. Allow 40-60 hours for population incidence, more extensive reconciliation and a basic interactive presentation. These are estimates, not promises. Twelve separately evaluated suitability models are not a reliable five-day target from the current environment.

Day 1: freeze scope and year; acquire source data; audit the existing workbook error; confirm software access. Day 2: reconcile geographic units and population; complete one pilot state. Day 3: apply the checked workflow to the remaining states. Day 4: recalculate affected existing indicators; regenerate affected maps; check totals and joins. Day 5: finish map layouts, sources, limitations and submission materials. If a state's data remain unavailable after Day 1, replace that candidate or explicitly reduce the geographic detail.

## Recent research and access limits

1. James et al. (9 June 2026), *Spatial distribution and risk assessment of dengue incidence at district level across major climatic zones in India*. PLOS One. DOI: https://doi.org/10.1371/journal.pone.0350325 . Supports district incidence and spatial analysis. The availability statement points to the article and supporting files. Listed supplements include climate classes and derived spatial statistics; a complete annual district case table was not verified. Do not assume it supplies all raw case records.
2. Venkatesh et al. (22 October 2026), *An integrated GIS and remote-sensing framework for district-level dengue risk assessment in northern India*. Tropical Medicine and Health. https://doi.org/10.1186/s41182-026-01096-1 . Directly relevant to AHP. Its Gorakhpur index had weak, non-significant concordance with observed incidence. The authors explicitly reject interpreting it as a validated incidence predictor. Underlying study data require a request.
3. Sophia et al. (2026), *Climate Informed Dengue Prediction and Future Risk Under a Changing Monsoon Climate in Kerala, India*. GeoHealth. https://doi.org/10.1029/2026GH001893 . The availability statement points to Kerala DHS, IMD and ERA5. It also identifies https://doi.org/10.5281/zenodo.20096919 for data and code. The Zenodo record could not be opened here; its files and geographic detail remain unverified. This is a route to inspect, not a completed download.
4. *Spatial epidemiology of dengue and chikungunya in Karnataka using GIS-based analysis* (2025). https://pmc.ncbi.nlm.nih.gov/articles/PMC12372493/ . Covers 2021-2024 and both diseases. Search-index text identifies public health records and adjusted district populations. Full-text access hit a browser challenge; supplementary raw-data access was not verified.
5. Singh et al. (5 November 2026), *A district-level spatio-temporal trends and forecasting study of dengue in India, 2010-2024*. IJMR. https://doi.org/10.25259/IJMR_11_2026 . Data were obtained through RTI and are not publicly downloadable. Do not make this dataset a dependency for a five-day deadline.

These papers are a recent starter list, not a completed literature review for all three diseases. Retain malaria-specific evidence already in the project and verify its citations before adopting weights.

## Existing corrections

The earlier workbook inspection found that all 36 rows in the 2024 population column of both the dengue and chikungunya sheets equal malaria case counts. Re-source population rather than blindly copying another unverified sheet. Recalculate annual incidence, defined averages and trends. Preserve original files and write corrected outputs separately. Use cases / population in persons * 100000 for incidence per 100,000. Distinguish probable from confirmed cases and imported from indigenous cases.

Different official sources can disagree. For example, Kerala DHS reports 16,766 confirmed dengue cases for 2023 while the inspected NCVBDC table reports 17,426. Preserve both values with their definitions and dates. Do not adjust district records merely to force a match. For the supplied Kerala 2024 data, the state dengue count agrees at 20,674.

IDSP outbreak reports are records of detected outbreaks. Their case sums must not be substituted for complete annual disease counts. Never sum successive cumulative daily reports. Use one final cumulative report or calculate checked increments.

## Download order

1. Save the original Kerala annual PDF.
2. Save the original Maharashtra district/corporation PDF.
3. Obtain Karnataka's final full-year district report.
4. Save the Mizoram source page and obtain matching reporting-area boundaries or a documented crosswalk.
5. Obtain boundary files and matching-year population data for selected states.
6. Obtain remaining malaria and chikungunya district tables.
7. Download environmental rasters only if suitability modeling is required.

For maps, missing reports remain missing. Do not convert missing records into zeros. Use common units, a clear reporting period and comparable color scales. A map is complete only after its joins and source values are checked.
