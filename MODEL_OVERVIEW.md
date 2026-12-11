# How the disease-mapping project works

This overview describes the existing files and code, not a scientific validation. There are two related activities: mapping recorded disease indicators on India boundaries, and estimating environmental suitability for malaria in selected states. Their maps should not be treated as interchangeable.

## 1. Mapping reported disease indicators

`states/Uttar Pradesh/qgis-projects/mal.qgz` is an India-level QGIS project. Its layers refer to the boundary shapefile `data/boundaries/source-shapefiles/in.shp` and sheets named Malaria, Dengue and Chikungunya in `data/disease-reports/All Diseases.xlsx`. The project stores joins between the boundary layers and the spreadsheet layers and has map layers with names such as `MAL_IR_AV` and `DEN_IR_WE`. The existing exported products are in `maps/disease-maps/` and `maps/multi-state/`.

In principle, QGIS joins a disease table to geographic features using an identifier and colors each area according to a value (a choropleth). The stored joins and map names show the intended approach, but their correctness, geographic coverage, exact indicator definitions, and whether the joins still match have not been verified in QGIS. Names like `IR_AV`, `IR_WE` and `TREND` suggest different summaries; consult the source spreadsheet and methodology before interpreting them.

## 2. Estimating environmental suitability

The more detailed model uses a grid of environmental raster layers, each pixel holding a spatial measurement or a derived score. Inputs vary by workflow and include rainfall, land-surface temperature, vegetation (NDVI), moisture (NDMI), water (NDWI), proximity to water, seasonal water, elevation and population density. Existing script comments cite sources such as CHIRPS rainfall, MODIS temperature, JRC water, SRTM elevation and WorldPop population; the actual provenance, dates and preparation of each existing raster still need checking.

Fuzzy transformation puts different inputs onto a common suitability scale. In QGIS, the AHP-based multi-state script computes a weighted sum of these layers. AHP weights come from a matrix of relative importance judgments; the scripts calculate weights and a consistency measure. The result is a continuous suitability raster, which can be classified into categories and summarized for each district with zonal statistics. The UP workflow has separate scripts and both AHP and data-optimized variants. The multi-state and UP criteria differ, so do not assume their scores or outputs are directly comparable.

The environmental score describes modeled suitability under the chosen inputs and weights. It is not a measured case count or a proven probability that someone will contract a disease. Suitability results in the files primarily concern malaria; dengue and chikungunya data do not automatically make this a validated model for those diseases.

## 3. Validation and comparison

The district summaries can be joined by district name to government malaria spreadsheets and compared using Spearman rank correlation and other statistics. The UP code also considers testing intensity; `spearman_corrected.py` defines one IR measure as cases per 1,000 people tested, while its API calculation uses population. Other files may use labels differently: inspect definitions and years rather than assuming all `IR` columns mean the same thing.

The optional optimization script chooses weights to improve agreement with observed malaria indicators. Evaluating those weights on the same data used to choose them can exaggerate performance; a held-out year or area is needed for an independent assessment. A correlation in a script, dashboard or map title is not independently verified here.

## Scope and current readiness

- Existing detailed 2023 state work includes Bihar, Haryana, Himachal Pradesh, Punjab, Rajasthan and Uttarakhand; Delhi has a spreadsheet. The separate UP workflow has 2022–2024 materials. This is not yet a complete district-level model of all India.
- QGIS, PyQGIS/Processing, NumPy, pandas, SciPy, Excel-reading support and, for some maps, GeoPandas and Matplotlib are needed for different parts. They were not available for an end-to-end run in the current environment; specific versions and a dependency environment remain to be established.
- The repaired UP project references and configuration were checked structurally, not opened in QGIS. One Rajasthan project references a missing raster with the exact name `Rajasthan_Suitability_AHP_2023.tif`. The existing `Rajasthan_Suitability_AHP_2023-004.tif` has not been established as equivalent.
- Original QGIS project copies are in `docs/original-qgis-projects/`. Several scripts can write outputs or remove intermediate files; work with backups and review paths before execution. Existing graphics and results are historical outputs, not newly regenerated results.

A useful next milestone is a reproducible run for one state and year: verify source layers and district boundaries, create the suitability raster in QGIS, extract district summaries, match them to independently sourced disease data, and record the steps and results. Only then extend to other states.
