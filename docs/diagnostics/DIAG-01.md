# DIAG-01: per-layer diagnostic on the six existing runs

Source: `docs/audits/2026-11-07-model-assumptions-check.json` (made by `2026-11-07-model-assumptions-check.py` from the latest completed run of each state). No model was re-run and no weight was changed. This file only re-tabulates numbers that already exist.

Method facts (from the check script): the district mean of each of the nine fuzzy layers uses a common valid-cell mask (GDAL pixel centres, so it can differ slightly from QGIS zonal means). The observed rate is indigenous cases per 1,000 slides plus RDTs tested (2023, government workbook). Spearman rho, n = number of districts. With n between 9 and 38, a small rho is not evidence of anything.

## 1. Does LST collapse to 0 in hot states?

Share of valid cells where the LST fuzzy value is 0 or 1:

| State | LST = 0 (%) | LST = 1 (%) | LST layer mean |
|---|---|---|---|
| HimachalPradesh | 61.2 | 25.7 | 0.330 |
| Bihar | 0.0 | 38.0 | 0.832 |
| Haryana | 0.3 | 68.3 | 0.931 |
| Punjab | 0.0 | 99.3 | 0.999 |
| Rajasthan | 41.0 | 3.9 | 0.299 |
| Uttarakhand | 36.8 | 40.9 | 0.539 |

## 2. Layer-by-layer: district mean versus observed rate (Spearman rho, n)

| Layer | HimachalPradesh | Bihar | Haryana | Punjab | Rajasthan | Uttarakhand |
|---|---|---|---|---|---|---|
| Rain | +0.00 (p 1.00, n 11) | +0.09 (p 0.60, n 38) | -0.38 (p 0.08, n 22) | -0.34 (p 0.13, n 22) | -0.09 (p 0.60, n 33) | +0.78 (p 0.00, n 13) |
| WaterDist | -0.40 (p 0.22, n 11) | +0.18 (p 0.29, n 38) | +0.08 (p 0.73, n 22) | -0.21 (p 0.34, n 22) | -0.24 (p 0.17, n 33) | -0.58 (p 0.04, n 13) |
| LST | +0.45 (p 0.16, n 11) | +0.03 (p 0.87, n 38) | -0.37 (p 0.09, n 22) | -0.39 (p 0.07, n 22) | -0.44 (p 0.01, n 33) | +0.45 (p 0.12, n 13) |
| NDVI | +0.20 (p 0.56, n 11) | +0.09 (p 0.59, n 38) | -0.35 (p 0.11, n 22) | -0.17 (p 0.45, n 22) | -0.04 (p 0.82, n 33) | +0.50 (p 0.08, n 13) |
| NDMI | -0.50 (p 0.12, n 11) | +0.11 (p 0.49, n 38) | -0.40 (p 0.06, n 22) | -0.12 (p 0.58, n 22) | -0.34 (p 0.05, n 33) | -0.43 (p 0.14, n 13) |
| PopDensity | +0.30 (p 0.37, n 11) | +0.09 (p 0.58, n 38) | -0.29 (p 0.19, n 22) | -0.23 (p 0.31, n 22) | -0.41 (p 0.02, n 33) | +0.56 (p 0.05, n 13) |
| WaterProx_JRC | -0.30 (p 0.37, n 11) | +0.21 (p 0.21, n 38) | -0.16 (p 0.47, n 22) | -0.06 (p 0.81, n 22) | -0.13 (p 0.48, n 33) | -0.38 (p 0.21, n 13) |
| Elevation | +0.50 (p 0.12, n 11) | +0.08 (p 0.62, n 38) | +0.19 (p 0.41, n 22) | +0.25 (p 0.25, n 22) | +0.01 (p 0.95, n 33) | +0.64 (p 0.02, n 13) |
| SeasonalWater | +0.20 (p 0.56, n 11) | +0.20 (p 0.23, n 38) | -0.15 (p 0.50, n 22) | -0.03 (p 0.89, n 22) | -0.35 (p 0.05, n 33) | +0.04 (p 0.90, n 13) |
| **Full model score** | +0.40 (p 0.22, n 11) | +0.23 (p 0.17, n 38) | -0.35 (p 0.11, n 22) | -0.23 (p 0.31, n 22) | -0.42 (p 0.01, n 33) | +0.60 (p 0.03, n 13) |

## 3. PopDensity: negative where malaria is rural?

PopDensity rho (from table 2) and the share of cells at 0 or 1:

| State | rho | PopDensity = 0 (%) | = 1 (%) |
|---|---|---|---|
| HimachalPradesh | +0.30 (p 0.37, n 11) | 0.0 | 0.0 |
| Bihar | +0.09 (p 0.58, n 38) | 0.0 | 0.0 |
| Haryana | -0.29 (p 0.19, n 22) | 0.0 | 0.0 |
| Punjab | -0.23 (p 0.31, n 22) | 0.0 | 0.0 |
| Rajasthan | -0.41 (p 0.02, n 33) | 0.0 | 0.0 |
| Uttarakhand | +0.56 (p 0.05, n 13) | 0.0 | 0.0 |

## 4. Per-layer share of cells at 0 and at 1 (all layers)

| Layer | HimachalPradesh | Bihar | Haryana | Punjab | Rajasthan | Uttarakhand |
|---|---|---|---|---|---|---|
| Rain (0% / 1%) | 0 / 19 | 0 / 4 | 0 / 14 | 0 / 16 | 0 / 12 | 0 / 10 |
| WaterDist (0% / 1%) | 20 / 46 | 90 / 0 | 99 / 0 | 97 / 0 | 98 / 0 | 40 / 29 |
| LST (0% / 1%) | 61 / 26 | 0 / 38 | 0 / 68 | 0 / 99 | 41 / 4 | 37 / 41 |
| NDVI (0% / 1%) | 45 / 1 | 1 / 0 | 0 / 0 | 0 / 0 | 6 / 0 | 25 / 2 |
| NDMI (0% / 1%) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| PopDensity (0% / 1%) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| WaterProx_JRC (0% / 1%) | 40 / 5 | 80 / 1 | 97 / 0 | 90 / 1 | 87 / 0 | 61 / 3 |
| Elevation (0% / 1%) | 56 / 5 | 0 / 81 | 0 / 0 | 0 / 0 | 0 / 5 | 31 / 15 |
| SeasonalWater (0% / 1%) | 78 / 0 | 42 / 6 | 82 / 0 | 85 / 0 | 80 / 1 | 82 / 0 |

## Reading (numbers only; hypotheses are marked)

- LST: it is 0 on 61% (Himachal), 41% (Rajasthan) and 37% (Uttarakhand) of valid cells. In Haryana and Punjab it goes the other way: 68% and 99% of cells are 1, so the layer has almost no spread there. In Bihar 38% are 1 and 0% are 0. Only in Himachal, Rajasthan and Uttarakhand does LST collapse to 0 on a large share of cells.
- PopDensity: rho is negative in Haryana (-0.29), Punjab (-0.23) and Rajasthan (-0.41), and positive in Himachal (+0.30), Bihar (+0.09) and Uttarakhand (+0.56). Only Rajasthan (p 0.02) and Uttarakhand (p 0.05, positive) are near the usual 0.05 level. The sign is not the same in all states.
- Full model score: negative in Haryana, Punjab and Rajasthan (Rajasthan p 0.01); positive in the other three.
- Other layers worth noting: NDMI and PopDensity are never 0 or 1 (a narrow range); WaterDist and WaterProx_JRC are 0 on 80% to 99% of cells in the plains states; Elevation is 1 on 81% of Bihar. Hypotheses about cause (for example 'daytime LST is higher than air temperature') are NOT tested here; they belong in S04B and need S01 evidence.
- Caveat: the observed rate is a test-based rate for one year, from the district workbook. It is not API and not an independent validation.
