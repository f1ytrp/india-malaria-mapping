# Jharkhand malaria pilot: method decisions and evaluation plan (S04B)

Status: **APPROVED by the user on 14 November 2026, all eight items in section 8, no changes.** The evaluation rules (section 5) are fixed. Do not change a weight, function, candidate or rule after any result is seen.
Written: 14 November 2026, **before any Jharkhand model result** and before any comparison of Jharkhand case data with a score. What I looked at to write it: S01 notes, DIAG-01 (other states), the Bihar reproduction results (S04A), and the value ranges of the 2023 Jharkhand input rasters (not case data). I did not compute any Jharkhand score.
Evidence: `docs/planning/S01_REVIEW.md` (14 relevant papers, helper notes; PDFs not re-read by me). Kar 2014 has been read (14 November 2026, night) and changes no decision: it supports caution about one forest sign, "closer to water means more vectors" and testing both population signs. The Boulton 2022 note is not a disease paper. The Brock paper was not supplied and is low priority.
Decisions already made: DECISIONS D4 (indigenous cases are the outcome), D6 (old and corrected method, choose on 2023 before 2024 is seen), the user's choice (b) for population on 14 November 2026.

## 1. What the pilot is and is not

- It scores the **environmental suitability** of each 1 km cell for malaria and averages it by district. It is not a case forecast.
- Evaluation compares the district scores with reported cases. With 24 districts, a rank correlation has a wide uncertainty (about ±0.4 at 95%). Results are reported with that uncertainty and no pass or fail claim.
- Expectation, stated now: last year's API will predict this year's API better than any environmental score, because API is persistent. The environmental model is useful where no case data exist. The pilot reports how far behind the baseline it is.

## 2. Inputs available for Jharkhand (S04A exports, `exports/gee-exports/Jharkhand/`)

Yearly (1 km): rain (calendar year and June–September), day LST (calendar, June–September), night LST, 2 m air temperature `t2m` (calendar, June–September), MODIS NDVI and NDMI (calendar, June–September), Sentinel-2 June–September NDVI and NDMI, distance to water (MNDWI, June–September). Static: JRC water distance and fractions. Elevation (about 30 m). Population: static 2020 and year-matched WorldPop R2025A for 2022–2025.
Years: 2022, 2023, 2024, 2025. No forest or tree-cover layer was exported.

## 3. Two methods

Both use the **same nine criteria positions and the same AHP weights** (section 4). They differ only in the items below, so any difference in result comes from these items.

### 3.1 Old method (reference, unchanged rules)

The documented functions in `scripts/gee/fuzzy.py`, applied to Jharkhand. Four of the nine layers were reproduced exactly or nearly (S04A, Bihar 2023). Four were not. For those four, Jharkhand uses the best available candidate and carries the Bihar error as stated uncertainty.

| Criterion | Input | Function | Bihar reproduction (S04A) |
| --- | --- | --- | --- |
| Rain | `rain_jjas_mm` | linear 0 mm to 1500 mm. The Jharkhand export may leave out 30 September (about 0 to 78 mm in Bihar). | Reproduced exactly in Bihar with the 30 September end date; Jharkhand differs slightly |
| Temperature | `lstday_cal_C` (day LST, calendar year) | trapezoid 18, 22, 30, 35 °C | Exact |
| NDVI | `ndvi_modis_cal` | linear 0.1 to 0.7 | **Not reproduced.** Best Bihar candidate (Sentinel-2 calendar NDVI) was not exported for Jharkhand. MODIS calendar NDVI had Bihar MAE 0.247 |
| NDMI | `ndmi_modis_cal` | linear −1 to 1 | **Not reproduced.** MODIS calendar NDMI had Bihar MAE 0.030 (best candidate 0.013) |
| PopDensity | `pop2020_gp` | persons per cell / 2000, higher = more suitable | Exact |
| Elevation | `elevation` | 1 at 100 m or below, 0 at 800 m or above | Exact |
| WaterDist | `dist_occ50_m` | 1 − distance / 4903 m | **Not reproduced** (Bihar MAE 0.075) |
| WaterProx_JRC | `dist_occ50_m` | 1 − distance / 5000 m | Close (MAE 0.0015) |
| SeasonalWater | `frac_seas1to6` | identity | **Not reproduced** (MAE 0.268) |

### 3.2 Corrected method: what changes and why

| Change | Corrected method | Evidence (S01) |
| --- | --- | --- |
| **Temperature input** | 2 m air temperature `t2m_jjas_C` (June–September mean) instead of calendar-year day LST. Membership: **trapezoid 18, 24, 28, 32 °C**. | Day LST reads about 5 °C above air temperature (Garske 2013, Table 3). Response rises then falls (Villena 2022; Sarkar 2019: 18–32 °C, plateau 24–28 °C). Cases peak June–September (Lalmalsawma 2023; Dev & Manguin 2016). Jharkhand 2023 June–September `t2m` is 25.4 to 30.6 °C (1st to 99th percentile). Calendar-year `t2m` (22.5 to 26.8 °C) would score about 1 everywhere and add no spread. **Hypothesis, untested:** the old LST function scored hotter cells lower because day LST read above its 30 °C limit. |
| **Population** | Year-matched WorldPop R2025A for the same year. Direction is tested in two ways (section 5.3). | S01 found no evidence for a direction in forest malaria. User choice (b). |
| **Everything else** | Same as the old method. | No paper supports a change. Details below. |

Kept the same, with reasons:
- **Forest cover: not added as a new criterion.** Evidence for MORE malaria with tree or forest cover is moderate (Sam 2025 Fig. 4; Lalmalsawma 2023 Table 2), and not tested on held-out data. NDVI and NDMI already score denser, wetter vegetation higher, so a forest layer would count the same effect twice. It would also need a new export. First improvement after the pilot, if the user wants it. **Decision for the user (section 8).**
- **Water layers: kept as documented.** Dev & Manguin 2016 points to slow seepage streams within about 1 km of houses. A 1 km water layer cannot see them, and no paper gives Jharkhand-scale evidence for a replacement.
- **Rain: kept.** Direction unresolved in the papers (Mayilsamy 2025 Table 1). The weight is moderate.
- **Elevation: kept.** Lalmalsawma finds LESS malaria with elevation (aIRR 0.997 per metre, one steep gradient). The old function already does this.

## 4. AHP weights (the same for both methods)

Written from the S01 evidence, not from case data. Importance scores (1 to 9): NDVI 6, NDMI 6, Temperature 5, Elevation 5, Rain 4, WaterDist 3, WaterProx_JRC 3, PopDensity 2, SeasonalWater 2. The matrix entries are the score ratios rounded to the nearest Saaty value. Population and SeasonalWater get the lowest weights.

| | Rain | WaterDist | Temp | NDVI | NDMI | Pop | WProx | Elev | SeasW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Rain | 1 | 1 | 1 | 1/2 | 1/2 | 2 | 1 | 1 | 2 |
| WaterDist | 1 | 1 | 1/2 | 1/2 | 1/2 | 2 | 1 | 1/2 | 2 |
| Temp | 1 | 2 | 1 | 1 | 1 | 3 | 2 | 1 | 3 |
| NDVI | 2 | 2 | 1 | 1 | 1 | 3 | 2 | 1 | 3 |
| NDMI | 2 | 2 | 1 | 1 | 1 | 3 | 2 | 1 | 3 |
| PopDensity | 1/2 | 1/2 | 1/3 | 1/3 | 1/3 | 1 | 1/2 | 1/3 | 1 |
| WaterProx_JRC | 1 | 1 | 1/2 | 1/2 | 1/2 | 2 | 1 | 1/2 | 2 |
| Elevation | 1 | 2 | 1 | 1 | 1 | 3 | 2 | 1 | 3 |
| SeasonalWater | 1/2 | 1/2 | 1/3 | 1/3 | 1/3 | 1 | 1/2 | 1/3 | 1 |

Weights (column-normalised mean): NDVI 0.162, NDMI 0.162, Temperature 0.151, Elevation 0.151, Rain 0.103, WaterDist 0.087, WaterProx_JRC 0.087, PopDensity 0.049, SeasonalWater 0.049. Weights are rounded to 4 decimals in the raster formula, as in the existing models.
**Consistency ratio 0.0066** (RI 1.45 for 9 criteria). This is low partly because the matrix comes from one set of scores. It shows the matrix has no contradictions and does not show the weights are right.
NDVI and NDMI together carry 32% of the weight. That follows the forest and vegetation evidence, and it is the weight most open to challenge. Weights are not changed after any result is seen.

## 5. Evaluation plan (fixed before results)

### 5.1 Outcome and unit
- **Primary outcome:** district indigenous API, cases per 1,000 population, from the MAL-MAP table and layers (NCVBDC population, D5 rules). For Jharkhand all printed cases are indigenous (0 imported printed, "reporting note, not a verified zero"), so it equals total API.
- **Secondary outcome:** indigenous cases per 1,000 slides plus RDTs examined (the old validation rate).
- Unit: the 24 Jharkhand districts. A district with a null API (for example an unvalidated denominator) is left out of that test and reported.
- Score per district: mean of the valid 1 km cell scores. Every criterion must be valid in a cell, as in the existing QGIS backend. Report each district's share of valid cells.

### 5.2 Years
- **Choose on 2022 and 2023.** Candidates are compared on these two years only.
- **Hold out 2024 and 2025.** 2025 is the newer year (MAL-2025). Neither year is opened until section 5.4 is written down.

### 5.3 Candidates and the selection rule
Three candidates, fixed now:
- **OLD:** the old method (section 3.1) with population `pop2020_gp`, direction as old (more people, higher score).
- **C+:** corrected method, year-matched population, same direction as old.
- **C−:** corrected method, year-matched population, **reversed direction** (1 at no people, 0 at 2000 persons per cell or more). This is the test of option (b).

Rule: compute the Spearman rank correlation between the district score and the 2022 API, and again with the 2023 API, for each candidate. Pick the candidate with the highest **mean** of the two correlations. If the two best candidates are within 0.05, pick the one that changes least from the old method (OLD, then C+, then C−). The result and the numbers are written to the run notes **before** 2024 or 2025 data are used. No weight, function or candidate changes afterwards.

### 5.4 What is reported on 2024 and 2025 (both years, no choice among them)
For OLD and the selected corrected candidate (and C+ and C− for completeness):
1. Spearman rank correlation with API and with the slide rate, with a 95% interval from resampling the 24 districts (2,000 resamples).
2. **Baseline:** last year's API (2023 for 2024, 2024 for 2025), same correlation and interval.
3. Partial rank correlation of the score with API after removing last year's API, to show whether the score adds anything beyond persistence.
4. Quartile check: mean API of the top and bottom quarter of districts by score.
5. A descriptive check: where the six persistent *P. vivax* hotspot districts named in Ramasamy 2025 (Latehar, Hazaribagh, Palamu, Giridih, Garhwa, Chatra) rank on the score. Not a test (ranking pool and years not stated in that paper; it is a Comment article).
6. Weak, zero and negative results are reported as they are.

### 5.5 Calculation checks
- Spot-check at least 25 cell values against the inputs, as in `tests/check_qgis_atlas.py`.
- NoData stays NoData. A cell with a missing input is not scored as 0.
- Report valid-cell coverage per district. Flag a district under 90% coverage.
- Re-run the Bihar 2023 case through the same code and compare it with the stored raster, as a regression check on the pipeline.

## 6. Known limits (to say out loud)
- 24 districts. Intervals are wide. A correlation of 0.3 may not be distinguishable from 0.
- Four of the nine layers are not exact copies of the Bihar method (section 3.1). The Jharkhand "old method" is therefore a reconstruction, not a replay.
- None of the 14 papers studies Jharkhand's environment. Most evidence is from other settings (Mizoram, Assam, Odisha, Africa). Weights are judgement, written from that evidence.
- NDVI and NDMI from MODIS calendar-year means may differ from what the older models used (Bihar error above).
- NCVBDC counts depend on testing effort and reporting. Check the slide rate beside API.
- The 2025 population denominator and the 2025 case definition (mass-screening cases, if any) follow the MAL-2025 notes.
- The WorldPop R2025A state-total check (decision D5) is not done. It needs Earth Engine.

## 7. What JH-MODEL will produce
Per year 2022–2025 and per candidate: the 1 km score raster, the district means and valid-cell coverage, the correlations above, and a run folder with a manifest. Layers go into the atlas under "State models - Jharkhand malaria (pilot)", with the old and the selected corrected score shown side by side. Only one session edits `run_baseline.py`, `build_qgis_atlas.py` and `state_config.py` at a time.

## 8. Approval list (approved 14 November 2026, no changes)
1. Both methods use the **same AHP weights** (section 4), so only the intended changes differ.
2. Temperature: air temperature, June–September mean, trapezoid 18/24/28/32 °C.
3. **Forest layer is not added** (section 3.2). The alternative is one more small Earth Engine export and a new criterion.
4. Water layers and rain stay as documented. Four layers carry the Bihar error as stated uncertainty.
5. Population: three candidates OLD, C+, C−, chosen on 2022–2023 only.
6. Outcome is indigenous API. Slide rate is secondary.
7. Hold out 2024 and 2025. The baseline is last year's API. Results include 95% intervals and are reported even if weak.
8. NDVI and NDMI use MODIS calendar-year values for Jharkhand (no new export). The alternative is a Sentinel-2 export like the Bihar round 2.
