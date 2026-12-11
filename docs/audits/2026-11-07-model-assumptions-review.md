# Review of model weights, sources and temperature assumptions

Reviewed 7 November 2026. This is an assessment, not a corrected model release.
No source rasters, disease records, existing model outputs or atlas layers were changed.

## Main finding

The documented method contains a credible mismatch between daytime satellite
land-surface temperature (LST) and biological temperature thresholds. The
available evidence does not establish that this mismatch causes the negative
Rajasthan and Haryana associations. Removing the existing LST contribution
leaves both associations negative. The original raw acquisitions and executable
export workflow are missing, so the exact temperature history behind each fuzzy
raster cannot be recovered from this repository alone.

The main model needs a method/provenance revision before new states inherit it.
That revision should examine input transformations as well as weights.

## What the model actually does

There are two separate products:

1. India reported-case choropleths: spreadsheet case counts joined to state
   boundaries. These do not use the AHP environmental weights.
2. Detailed malaria suitability: environmental/population rasters transformed
   to 0–1 scores, combined by state-specific weights, then averaged by district
   and compared with surveillance records.

The supported runner covers six states in 2023: Himachal Pradesh, Bihar,
Haryana, Punjab, Rajasthan and Uttarakhand. UP has a separate 2022–2024 workflow.
Delhi has a matrix and workbook but no complete detailed raster workflow here.
Having a matrix entry is not proof of a working state model.

For cell p, the main score is:

`S(p) = sum_i w_i * f_i(x_i(p))`

`x_i` is a measurement, `f_i` converts it into suitability, and `w_i` controls
its contribution. A weight of 0.20 and a fuzzy score of 0.80 contribute 0.16.
This does not mean that the factor causes 20% of disease or that the cell has
a 16% infection probability. The model is a fuzzy multicriteria weighted overlay,
not a fitted disease-probability model.

The overlay requires all nine inputs to be valid. Missing input means NoData.
A valid zero score remains a numeric input. Because the sum is additive, zero
temperature suitability does not force the combined score to zero: other
factors can compensate. This needs an explicit ecological justification if
temperature is meant to be a necessary transmission constraint.

## Sources and what is actually known

The products below are identified in config comments and methodology documents.
This is evidence of the intended method, not a verified acquisition manifest
for every supplied raster.

| Input | Stated source or derivation | Role / unresolved detail |
| --- | --- | --- |
| Rain | CHIRPS | Rainfall supporting breeding water; seasonal versus annual period and aggregation need verification. |
| WaterDist | Distance from mapped water; documents mention Sentinel-2/MNDWI and config mentions water proximity | Exact mask, distance units, grid and transformation are not retained as executable export code. |
| LST | MODIS; embedded example uses `MODIS/061/MOD11A2`, `LST_Day_1km` | Ground/canopy surface temperature, not 2 m air temperature. Another report names MOD11A1. |
| NDVI | Satellite vegetation index | Documents variously name Sentinel-2/Landsat and MODIS MOD13A2; exact state-raster source unresolved. |
| NDMI | Satellite moisture index | Documents variously name Sentinel-2 and MODIS MOD09A1; proxy for vegetation moisture, not a direct humidity observation. |
| PopDensity | WorldPop; 2020 in embedded example | Source is people per small grid cell; density conversion and aggregation require checking. |
| WaterProx_JRC | JRC Global Surface Water | Permanent/historical water proximity. Product band, threshold and exact transform need retention. |
| Elevation | SRTM | Altitude proxy; species/region-specific membership is needed. |
| SeasonalWater | JRC water; config describes 1–6 months of water presence | Static structural layer in project reports, not a 2023 flood observation. Exact derivation unresolved. |

GEE is the processing platform, not the original scientific data producer.
Generally the same global products can be clipped to each state; a new state
does not require a completely different data provider for every factor.

The government comparison uses district indigenous malaria counts, population,
B.S. collected and RDT fields from supplied government workbooks. Most states
load their workbook; Uttarakhand uses matching hardcoded reference values.
The supplied NCVBDC annual reports are the local surveillance reference.
The currently named IR is indigenous cases per 1,000 (B.S. collected + RDT),
not cases per 1,000 residents. API uses cases divided by population in thousands.
Collected versus examined samples still needs resolution. These denominators
are distinct from the raster population layer used as a predictor.

## How the weights are decided

`scripts/multi-state/state_config.py` contains a hardcoded pairwise matrix for
each state. An entry of 3 says the row factor was judged three times as
important as the column factor; its reciprocal entry is 1/3. The code divides
each matrix column by its sum, then averages each normalized row to produce
weights. This is the normalized-column/row-average AHP approximation, rather
than a direct principal-eigenvector calculation despite some script wording.

The arithmetic does not choose the ecological judgments. Those were supplied
when the matrices were written. Comments cite papers and state ecology, but
there is no complete, traceable source or expert-elicitation record supporting
every numeric pairwise judgment. Several comments explicitly refer to known
high-burden districts; Haryana's comment says seasonal water is a fix for a
negative correlation. Independence from case-data-informed revision therefore
cannot be assumed.

Rounded percentage weights derived from current matrices:

| Factor | HP | Bihar | Haryana | Punjab | Rajasthan | Uttarakhand |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rain | 5.25 | 4.88 | 7.77 | 7.37 | 7.28 | 4.91 |
| WaterDist | 9.22 | 4.88 | 14.39 | 21.50 | 12.79 | 9.05 |
| LST | 5.25 | 4.26 | 7.77 | 7.37 | 7.28 | 4.91 |
| NDVI | 14.35 | 16.54 | 7.77 | 7.37 | 4.03 | 15.24 |
| NDMI | 14.35 | 16.54 | 7.77 | 7.37 | 4.03 | 15.24 |
| PopDensity | 5.25 | 18.56 | 14.39 | 12.69 | 12.79 | 9.05 |
| WaterProx_JRC | 5.77 | 16.54 | 14.39 | 12.69 | 22.27 | 5.46 |
| Elevation | 37.30 | 8.96 | 1.97 | 2.12 | 7.28 | 27.09 |
| SeasonalWater | 3.27 | 8.83 | 23.82 | 21.50 | 22.27 | 9.05 |

Small deviations from 100% are rounding. The raster formula rounds weights to
four decimals. All six matrices pass the code's CR < 0.10 threshold. That checks
internal consistency, not scientific correctness or predictive performance.

The intended rationale is altitude in mountain states, water availability in
arid/irrigated states, and vegetation/moisture/population in plains/forest-edge
settings. These are hypotheses to support and evaluate, not measured causal
percentages. Effective spatial influence also depends on the fuzzy layer's
variation: a nearly constant or tiny input contributes little to rankings even
with a large nominal weight.

UP's legacy AHP has NDWI instead of SeasonalWater and much higher rainfall
weight (about 28%). Do not apply the multi-state UP matrix as if it describes
the stored legacy UP results.

The optional optimization scripts fit weights to improve agreement with case
records. Evaluating on those same records is an in-sample result. Similarity
between optimized and AHP weights does not independently validate either.

## Temperature concern: documented evidence

`docs/reports/GEE_Methodology (1).docx`, sections 3.3.2 and 3.4.1, gives the
MODIS scale conversion and a trapezoid with breakpoints 18, 22, 30 and 35 °C.
`docs/reports/Malaria_UP_Full_Guide_v2.docx`, Step 1.3, contains embedded GEE code
selecting `LST_Day_1km` and applying the same rule:

| Temperature | Fuzzy score |
| --- | ---: |
| At/below 18 °C | 0 |
| Between 18 and 22 °C | `(T - 18) / 4` |
| 22–30 °C | 1 |
| Between 30 and 35 °C | `(35 - T) / 5` |
| At/above 35 °C | 0 |

The conversion `raw * 0.02 - 273.15` is consistent with MODIS documentation.
Correct Celsius conversion does not turn surface temperature into air temperature.

A hot exposed surface can be substantially warmer than nearby air and mosquito
resting sites. An illustrative surface at 38 °C and air at 29 °C would receive
0 and 1 respectively under this rule. This example explains the mismatch; it
is not an observed pair of readings from these states.

Biological thermal curves also depend on vector, parasite and temperature
fluctuation. Mordecai 2013 is an important nonlinear-temperature reference,
not a direct calibration of every Indian vector/parasite pair or satellite LST.
The paper cited as the national model uses temperature/humidity climate
suitability; its thresholds are not automatically satellite-surface thresholds.

Other local documents describe different temperature limits (for example an
upper limit of 40 °C), sensors and time periods. One GEE guide uses a combined
2022–2024 window; another describes separate monsoon composites. Neither
document alone proves how every year-labelled state input was exported.

## Tests on the actual six-state rasters

Reproduce from repository root:

```bash
/usr/bin/python docs/audits/2026-11-07-model-assumptions-check.py > /tmp/model-assumptions.json
```

The script aligns all inputs using the existing exact nearest-neighbour rule,
recomputes each weighted sum, and checks it against the latest completed QGIS
raster. All six masks match and maximum absolute formula error is below 3e-8.
It then summarizes pixels whose centers fall inside district polygons, using
the complete nine-layer mask for every baseline and ablation. Baseline ranks
match the six current reported associations. Pixel-center means can differ
slightly from QGIS polygon means. These are cell percentages, not exact area
percentages. Outputs are in `2026-11-07-model-assumptions-check.json`.

| State | Zero LST scores among usable cells | Mean LST score | Baseline rho | Rho removing only LST |
| --- | ---: | ---: | ---: | ---: |
| Himachal Pradesh | 61.18% | 0.330 | +0.400 | +0.400 |
| Bihar | 0.01% | 0.832 | +0.228 | +0.265 |
| Haryana | 0.31% | 0.931 | -0.351 | -0.299 |
| Punjab | 0.00% | 0.999 | -0.229 | -0.229 |
| Rajasthan | 40.96% | 0.299 | -0.424 | -0.355 |
| Uttarakhand | 36.78% | 0.539 | +0.597 | +0.597 |

Here rho compares district score with indigenous cases per 1,000 collected-plus-
RDT samples. Rajasthan has n=33; baseline p=0.0139, without-LST p=0.0424.
Haryana has n=22; baseline p=0.1089, without-LST p=0.1758. These nominal
p-values are descriptive and do not correct for spatial dependence, multiple
comparisons or model selection. Their changes do not test the significance
of an improvement between models.

The ablation keeps all other contributions fixed. Renormalizing all remaining
weights by their common sum would leave its ranks and Spearman rho unchanged.
This is a diagnostic, not a recommended replacement model. It cannot establish
the performance of a corrected air-temperature layer that has not been acquired.

Rajasthan shows extensive zero scores consistent with concern about a clipped
temperature response. However, fuzzy zero is ambiguous: it can represent a
cold value, a hot value or possibly an upstream processing choice. Without raw
temperatures and masks it is not a measured percentage above 35 °C. The same
warning is particularly important in mountain states. Haryana's low zero
fraction does not support widespread temperature-zeroing as its main problem.

## Other updates supported by this review

1. **Population units and effective influence.** The GEE example divides
   WorldPop people-per-cell by 2,000; another document describes a 2,000
   people/km² cap. These are inconsistent. A nominal 100 m cell is about
   0.01 km²; 20 people in it is about 2,000/km², while dividing 20 by 2,000
   gives only 0.01. Exact conversion must use actual cell area. Supplied
   population scores have means of 0.00092 in Rajasthan, 0.00256 in Haryana
   and 0.00560 in Bihar. This confirms a tiny numerical contribution, but the
   exact original unit error remains unproven without raw export lineage.
   Aggregate population counts by summation to a coarser grid before deriving
   density; ordinary nearest-neighbour sampling does not conserve people.
2. **Repeated water evidence.** WaterDist, WaterProx_JRC and SeasonalWater
   together receive about 57.3% in Rajasthan and 52.6% in Haryana. Shared
   information can therefore dominate. Measure redundancy on common masks,
   inspect source definitions and test removal/grouping. NDVI and NDMI also
   need a redundancy check. Correlation alone does not prove interchangeability.
3. **Citation/comparator error.** `SARKAR_2019` in `ahp_derive_weights.py` sums
   to 0.80 and assigns weights to factors not in the original Table 4. The
   original paper uses soil, forest, temperature plus humidity, rainfall, NDVI,
   slope and altitude. This table must be corrected or labelled as an adaptation
   with a full derivation. It is only a printed comparator; current overlay
   weights come from state matrices, so changing it alone will not fix maps.
4. **Temporal and quality-control provenance.** Verify annual versus monsoon
   windows, treatment of lag, raw product versions, MODIS quality flags and
   observation counts. JRC v1.4 historical data are not 2023 flooding. The
   GEE methodology's Sentinel-2 QA60-only mask also requires review: official
   documentation says QA60 is masked during 25 January 2022–28 February 2024.
   This is a plausible issue for that documented recipe, not a demonstrated
   explanation for any specific supplied raster's gaps.
5. **Existing known data issues.** Resolve UP year/version conflicts, Punjab's
   missing Malerkotla polygon, suspicious population denominators and the
   collected/examined testing definition. Preserve and quantify NoData gaps.
6. **Evaluation and wording.** Freeze transformations and weights before
   evaluation. Hold out a year and/or spatial blocks, report uncertainty and
   compare with equal-weight and simpler baselines. Nine fitted weights with
   only a few dozen districts can overfit. Do not call a same-sample correlation
   predictive validation. State-specific scores are not calibrated for direct
   risk comparisons between states.

## Research for the five new states

Research is needed, but a new state does not automatically need more factors.
First choose disease, local vectors, target variable and period. Check existing
factor directions, thresholds, variation and coverage. Then add a candidate
only if evidence supports the mechanism, suitable spatial/year data exist, it
adds information beyond existing inputs and independent evaluation is feasible.

These are research candidates, not established findings from this audit:

| State / task | Questions worth investigating |
| --- | --- |
| Jharkhand malaria | Forest edge/land cover, local vector ecology, settlement exposure near forests, access to diagnosis and control. |
| Madhya Pradesh malaria | Forest versus agricultural zones, irrigation, terrain, seasonal breeding-water persistence and intervention coverage. |
| Maharashtra malaria | Whether a single state model can represent forested eastern districts, rural agriculture and urban settings. |
| Karnataka malaria or dengue | Separate forest/coastal/urban settings and local versus imported cases; choose disease-specific habitat predictors. |
| Kerala malaria or dengue | Local versus imported malaria; for dengue examine built-up land, water storage/container habitat, rainfall timing and humidity under an Aedes-specific method. |

Habitat, human exposure and surveillance/interventions have different roles.
An association with access to diagnosis may explain recorded cases without
being a mosquito-breeding mechanism. Avoid using sensitive social categories
as unexplained substitutes for ecological mechanisms.

For the immediate demonstration, retain checked observation maps and describe
the current AHP surfaces as exploratory suitability. Build one documented new-
state pilot after repairing the export method. There is no need to add complex
machine learning before the source/definition problems are resolved.

## Recommended temperature experiment and correction order

1. Recover the original GEE project if possible; otherwise version an explicit
   export reconstruction. Retain raw measurements and observation masks before
   fuzzy scoring. Compare against one existing state without claiming identity
   when the raw lineage is unavailable.
2. For temperature, compare the existing LST method with a documented 2 m
   air-temperature product and species-appropriate response; alternatively
   calibrate LST against air/field conditions before applying those thresholds.
   ERA5-Land has a `temperature_2m` band but a coarser native grid; resampling
   it to 1 km does not create independent 1 km climate information. Night LST
   or a simple day/night average is not automatically air temperature.
3. Compute the nonlinear response at the relevant time scale before averaging:
   generally `mean(f(T)) != f(mean(T))`. Test locally justified seasonality/lag
   where observations support it. Do not raise 35 °C solely to improve rho.
4. Resolve population units and missing masks; audit water definitions, rainfall
   periods and sensor quality. Save a source/transform register and named
   alternative model versions.
5. Justify/revise the AHP judgments and evaluate frozen alternatives on held-out
   observations. Keep the original baseline to measure changes honestly.

## External documentation checked

- [MOD11A2 bands, scale and quality flags](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD11A2).
- [WorldPop people-per-cell units](https://developers.google.com/earth-engine/datasets/catalog/WorldPop_GP_100m_pop).
- [Sentinel-2 SR and QA60 availability](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED).
- [JRC Global Surface Water v1.4 period and bands](https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_GlobalSurfaceWater).
- [CHIRPS daily rainfall units and native grid](https://developers.google.com/earth-engine/datasets/catalog/UCSB-CHG_CHIRPS_DAILY).
- [ERA5-Land air-temperature band and native grid](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_MONTHLY_AGGR).
- [Sarkar et al. 2019 original publication](https://www.geospatialhealth.net/gh/article/view/767); original Table 4 also inspected in local `papers/Malaria risk Map in India.pdf`.
- [Mordecai et al. 2013](https://onlinelibrary.wiley.com/doi/10.1111/ele.12015).
- [Malaria satellite-temperature interpretation](https://pmc.ncbi.nlm.nih.gov/articles/PMC8122067/).
- [Forest malaria in India](https://gh.bmj.com/content/bmjgh/6/5/e005391.full.pdf).
- [Sinka et al. dominant malaria vectors](https://pmc.ncbi.nlm.nih.gov/articles/PMC3349467/).
- [Kraemer et al. Aedes distribution](https://pmc.ncbi.nlm.nih.gov/articles/PMC4493616/).

The local documents provide method claims, not proof that all those steps were
executed. This review did not acquire replacement raw environmental data or
perform independent predictive validation.
