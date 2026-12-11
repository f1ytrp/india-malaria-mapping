# Project guide

This guide is a superficial inventory of the project, based on filenames, selected code and file hashes. Scripts were not run and the scientific results were not checked.

## Find your way around

- `states/`: one folder per state or territory, including Bihar, Delhi, Haryana, Himachal Pradesh, Punjab, Rajasthan, Uttar Pradesh and Uttarakhand. Add a folder here for each future state. The original multi-state downloads have been combined so each state's raster layers, QGIS projects, government spreadsheet and `results/` are together. Existing miscellaneous scripts and dashboards that were already inside a state folder remain there.
- `states/Uttar Pradesh/`: the separate UP workflow, with `gis-data/` (original layers and `processed/results/`), `boundaries/`, `qgis-projects/` and `tables/`. UP uses a somewhat different layout from the other states because it came from a separate workflow.
- `papers/`: research PDFs and reference images from the original papers folder, covering mosquito ecology, malaria, climate, land cover, remote sensing and GIS. Individual papers have not been reviewed. Annual disease reports and project reports are in `data/` and `docs/`, respectively.
- `scripts/multi-state/`: scripts previously split across the three downloads, now together. `scripts/uttar-pradesh/` contains the separate UP scripts and `helpers/`.
- `data/boundaries/`: shared district and other boundary shapefiles. Keep each shapefile's `.shp`, `.shx`, `.dbf`, `.prj` and other similarly named components together. `source-shapefiles/` also contains the source license.
- `data/disease-reports/`: government disease reports and related spreadsheets. `docs/reports/` contains project reports, presentations and methodology documents. `docs/notes/` contains the mosquito ecology notes.
- `maps/multi-state/` contains exported state comparisons and other images; `maps/disease-maps/` contains disease maps. `dashboards/uttar-pradesh/` contains HTML dashboards.
- `additional-copies/` folders retain files whose destination names collided. Every file was preserved. [FILE_MOVES.csv](FILE_MOVES.csv) gives its original and new path. `DUPLICATES.tsv` lists remaining byte-for-byte matches.

## Data terminology

LST is land surface temperature; NDVI, NDMI and NDWI are satellite-derived vegetation, moisture and water indices. Rainfall, elevation, population and distance to water are other inputs. `Fuzzy` files are scaled model input layers; `AHP` refers to the analytic hierarchy process used to assign weights. `zonal` outputs summarize raster values over areas such as districts. `.qgz` is a QGIS project; `.gpkg` is a spatial database; `.tif` is a raster; `.tif.aux.xml` is raster metadata.

## Python scripts and paths

The main multi-state scripts now use the reorganized paths. Change `STATE` and `YEARS` in `scripts/multi-state/state_config.py` for the state you want; its state folder is derived automatically. The QGIS console scripts use their own script directory when available and fall back to this workspace's absolute path. If the project moves to another machine, update that fallback or run scripts from the QGIS editor with their filename available. The UP terminal scripts point to the existing processed data and government workbook. UP QGIS scripts that auto-detect layers still require the appropriate layers loaded first.

The four UP QGIS projects have relative paths updated to point to the new locations; their original versions are retained in `docs/original-qgis-projects/`. The other state projects already use paths that resolve except `states/Rajasthan/Rajastan.qgz`, which references a missing `results/Rajasthan_Suitability_AHP_2023.tif`. A similarly named raster exists but its equivalence is unknown, so it was not substituted. `states/Uttarakhand/Untitled-3.py` remains an old deletion snippet with its old path intentionally left unchanged; do not run it.

`python tests/check_project_paths.py` checks selected config paths, UP QGIS data sources and Python syntax without external libraries. It does not open QGIS, check GIS data integrity, validate model results or guarantee that every workflow runs. QGIS and scientific Python libraries are not currently installed in the inspected environment. Some scripts create or overwrite outputs; review them before running. See [MODEL_OVERVIEW.md](MODEL_OVERVIEW.md) for a detailed explanation.

### Multi-state scripts (`scripts/multi-state/`)

| File | Role |
| --- | --- |
| `state_config.py` | Selects the state, input folder and years and holds criteria, weights and government-data settings. |
| `ahp_derive_weights.py` | Computes AHP weights and a consistency check. |
| `qgis_apply_weights.py` | Combines fuzzy input layers into suitability maps in QGIS. |
| `extract_per_layer_stats.py` | Extracts district summaries for layers and suitability maps in QGIS. |
| `spearman_validate.py` | Compares suitability with government malaria indicators using rank statistics. |
| `optimize_weights.py` | Searches for weights that improve agreement with available disease data. Evaluate results on independent data to avoid overstating performance. |
| `import sys.py`, `Untitled-0.py`, `Untitled-2.py`, `Untitled-3.py` | Small import, reload and troubleshooting snippets, not the main workflow. `states/Uttarakhand/Untitled-3.py` deletes matching zonal GeoPackages if run; inspect it carefully. |

### Uttar Pradesh scripts (`scripts/uttar-pradesh/`)

| File | Role |
| --- | --- |
| `preprocess_UP_layers.py` and `preprocess_UP_layers (1).py` | Alternative QGIS preprocessing scripts for projection, resampling and clipping. Compare before selecting one. |
| `ahp_weights.py` | Derives AHP criterion weights. |
| `extract_per_layer_stats.py` | Extracts district statistics from inputs in QGIS. |
| `optimize_weights.py` | Searches for data-driven weights from district statistics and malaria data. |
| `qgis_apply_optimized_weights.py` | Applies optimized weights in QGIS. |
| `qgis_2024_fix.py` | Attempts to address compressed 2024 suitability variation; its diagnosis and fix need checking. |
| `classify_and_extract (1).py`, `Untitled-0.py` | QGIS risk classification and district extraction variants. |
| `spearman_corrected.py` | Calculates associations using explicitly supplied CSV and spreadsheet paths. |
| `helpers/generate_maps.py` | Generates suitability, government-data and comparison maps from prepared inputs. |
| `helpers/import sys.py`, `spearman final` | Additional legacy helper or draft; inspect before using. |

QGIS scripts need QGIS's Python environment; statistical scripts use libraries including NumPy, pandas and SciPy. There is no verified dependency setup. Several scripts create or replace outputs, so review their paths and use a working copy.

## Next steps

1. Pick one state and one year, then inspect its boundaries, layers and case data. Check district-name matching and coordinate systems.
2. Configure and test the pipeline against a working copy; reconnect QGIS project layers and document any missing inputs. Record the software versions and exact commands.
3. Document the source, year and licensing of each dataset, and validate the scientific method and outputs.
4. When ready for Git, review `.gitignore` and the proposed staging list. Keep large rasters and generated data in external storage or deliberately use Git LFS; record links and checksums. Check redistribution rights for papers and datasets before publishing. Git has not been initialized.
