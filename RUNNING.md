# Run an existing state model on Arch Linux

This project estimates environmental suitability. It does not simulate infections over time. The first run uses the existing Himachal Pradesh malaria inputs for 2023.

## Open the interactive desktop atlas

Run this in your desktop terminal:

```bash
cd india-malaria-mapping
qgis maps/interactive/india-mosquito-atlas.qgz
```

The atlas has 220 layers. The group “State models — malaria suitability, version 2 V2-H (2022–2025)” holds the V2-H scores for Madhya Pradesh, Jharkhand, Maharashtra, Karnataka and Kerala (off at startup; turn it on and pick one layer per state). The “New states - malaria observations” group covers ten states with total cases, indigenous cases and API from the NCVBDC annual reports. Maharashtra, Karnataka, Kerala, Odisha and Chhattisgarh show 2022–2023 while the V2 freeze is pending. The other five states show 2022–2025. Grey means no data. White means reported zero. Open Layer Notes for population flags, unallocated reporting units and sum checks. In the India case group, choose dengue or chikungunya for 2022–2024 or malaria for 2022–2023. The atlas opens on 2024 dengue.

Directly below the Kerala malaria group, "Kerala - DHS observations 2024 (choose one layer)" adds four layers: confirmed dengue and reported chikungunya counts, and their rates per 100,000 using checked NCVBDC 2024 district population. It is off by default. Turn on the parent observation group and this Kerala group, then choose one layer. Probable dengue is separate in the checked tables and is not mapped. The relative files in `data/observations/kerala/` must stay with the repository when moving the atlas.

"State models - Jharkhand malaria (pilot)" (16 layers, off by default, one visible layer at a time) shows the JH-MODEL pilot for 2022–2025: for each year the old-method score and the corrected-method score (1 km), then the two district-mean layers. All 16 layers use one colour scale. The score is relative environmental suitability, not a case count and not a forecast. The held-out test (2024 and 2025) found no clear link between either score and reported district malaria; last year's API is a far better guide. Read the layer notes (right-click the layer, Layer Notes) for the results and the limits. Run notes: `states/Jharkhand/results/malaria-pilot/RUN_NOTES.md`.

"State models - Madhya Pradesh malaria (version 1: Jharkhand weights, not justified for Madhya Pradesh)" (17 layers, off by default) shows the MP-MODEL version 1 run for 2022–2025. The first layer is the district outline; it stays on top. The subgroup "Scores (choose one layer)" holds the same 16 layers as the Jharkhand group (old and corrected method, 1 km and district mean), one visible at a time. The method is the Jharkhand method without change; no weight is justified for Madhya Pradesh. The corrected score has no value in about 23% of the cells (no population value there), so many corrected district means are flagged. The held-out test found a weak link for the old score in 2024 only; no score adds detectable information to last year's API. Read the layer notes. Run notes: `states/Madhya Pradesh/results/malaria-pilot/RUN_NOTES.md`.

Turn on “State models — malaria suitability, version 1 (2022–2025)” for the new Maharashtra, Karnataka and Kerala rasters. Expand a state and choose its 1 km suitability raster or district mean. The 2025 raster is selected by default. To see these scores clearly, turn off the national group and “New states - malaria observations”.

For the professor demonstration, open the same project, `maps/interactive/india-mosquito-atlas.qgz`. The top group is the national district map and opens on 2025 API for all of India; the other groups are off at start. Rebuild with `/usr/bin/python scripts/build_qgis_atlas.py`; this also writes the map exports in `maps/demonstration/` and the status table `docs/demonstration/STATUS.md`. Check it with `/usr/bin/python tests/check_qgis_atlas.py`. The project needs QGIS 4.2 or later.

Use the mouse wheel to zoom. Use the Pan Map tool to move the map. Select a visible vector layer and use Identify Features to inspect an area. Right-click that layer and select Open Attribute Table to inspect its records.

For detailed models, turn off the India case group and turn on State models — malaria suitability, 2023. Expand it to see Himachal Pradesh, Bihar, Haryana, Punjab, Rajasthan and Uttarakhand. Expand a state, right-click its suitability raster and select Zoom to Layer. Select its district layer and use Identify Features or Open Attribute Table to read district mean suitability. All six state groups can be shown together. Their AHP weights differ, so scores are not calibrated for comparisons between states.

The India layers show reported case counts from the existing local workbook. They do not use its incorrect population columns. Their source case records still need independent checks. The state raster shows environmental suitability. Neither display is a validated probability of infection.

To run one supported state again and rebuild the atlas:

```bash
/usr/bin/python scripts/run_baseline.py --state Bihar --backend qgis --check
/usr/bin/python scripts/run_baseline.py --state Bihar --backend qgis
/usr/bin/python scripts/build_qgis_atlas.py
```

The malaria observation layers do not need a model run. Build them first with `/usr/bin/python -I scripts/observations/build_malaria_layers.py` (it also checks that mapped values plus unallocated units equal each printed state total). The atlas builder then adds them; without those files it omits the group and says so. When it adds Kerala malaria, it also imports the checked `data/observations/kerala/kerala_2024.qlr`. Run `/usr/bin/python -I scripts/observations/kerala_layers.py --check` to check those saved Kerala layers; rebuild instructions are in that directory's README.

The state pilots (Jharkhand; Madhya Pradesh version 1) have their own steps (`scripts/pilot/`). They need the Earth Engine exports in `exports/gee-exports/<State>/`. Run them in this order; `select` must come before `holdout`, and each writes its record once. For Madhya Pradesh add `--state MadhyaPradesh` to the build; the other steps read the state from the run folder:

```bash
/usr/bin/python scripts/pilot/jharkhand.py build                 # scores for 2022-2025; prints the new run folder
/usr/bin/python scripts/pilot/qa.py --run runs/<run>             # calculation checks
/usr/bin/python scripts/pilot/bihar_check.py --out runs/<run>/bihar_regression.json   # Bihar 2023 regression check
/usr/bin/python scripts/pilot/evaluate.py select  --run runs/<run>
/usr/bin/python scripts/pilot/evaluate.py holdout --run runs/<run>
/usr/bin/python scripts/pilot/publish.py --run runs/<run>        # map files and tables
/usr/bin/python scripts/build_qgis_atlas.py
```

Replace Bihar with Haryana, Punjab, Rajasthan, Uttarakhand or HimachalPradesh as needed. Each run writes a fresh folder under runs/. The atlas builder uses the latest completed 2023 malaria run for each state. It skips failed or unfinished runs and reports states with no completed run. Check the calculation and atlas paths with `/usr/bin/python tests/check_qgis_atlas.py` after all six have completed. Reopen the project in QGIS after rebuilding; an already open window keeps its old layer list.

Rebuilding needs the original India boundary shapefile and `All Diseases.xlsx`, which are outside the six-state input release. Keep the prepared files in maps/interactive and the Kerala data directory in its repository location so the relative paths work.

To make a map pack (V2-H suitability, outlook and the frozen 2026 forecast) for any state or one district, run `/usr/bin/python -m scripts.area --list`, then `/usr/bin/python -m scripts.area --state Kerala --out runs/area/kerala`. If Earth Engine exports are missing it writes the export script and the steps instead. See `docs/area_tool.md`.

## Restore input data after cloning

Source files alone are insufficient. The original workspace can publish the six input archives with `bash scripts/push_model_data.sh`. Once the private `model-inputs-v1` release exists, run:

```bash
gh auth login
python scripts/model_data.py restore --state HimachalPradesh
```

The restore command checks archive and file SHA-256 hashes. It preserves existing input files and stops if their contents differ. Omit `--state` to restore all six supported states. Use `python scripts/model_data.py verify` to check all restored inputs. System software still needs installation as described below.

## Installation

Run these commands in your normal desktop terminal:

```bash
cd india-malaria-mapping
bash scripts/install_arch.sh
```

The installer updates the installed Arch system and installs QGIS, pandas, SciPy, Excel support, GeoPandas and Matplotlib. A full update keeps library versions compatible. QGIS dependencies supply NumPy, GDAL and PyQGIS. Rasterio is not required. The installer stops if installation fails. It then checks actual imports using `/usr/bin/python`.

Do not use a virtual environment for this workflow. Use `/usr/bin/python` with the Arch packages.

If installation fails with mirror errors, keep the final error lines. Package updates or mirror changes may need a separate step after diagnosis.

## Check and run

Check imports and input paths:

```bash
/usr/bin/python scripts/run_baseline.py --check
```

Run the existing AHP and district-statistics scripts:

```bash
/usr/bin/python scripts/run_baseline.py
```

The command creates a fresh timestamped folder under `runs/`. It does not replace existing results. It chooses QGIS when its Python interface loads. Otherwise, it uses GDAL without Qt. Both methods use the existing AHP matrix and source rasters.

The GDAL run creates the suitability GeoTIFF, district CSV tables, `district_suitability.geojson`, `suitability.png`, `validation.txt` and `validation.json`. The QGIS run creates zonal GeoPackages and `baseline.qgz`. Both write `run.json` only after the complete workflow succeeds.

To select GDAL explicitly:

```bash
/usr/bin/python scripts/run_baseline.py --backend gdal
```

For a GDAL run, open `suitability.png` in an image viewer. The GeoTIFF and GeoJSON can also be opened in a working QGIS installation. For a QGIS run, open `baseline.qgz`. Select the suitability layer and use Zoom to Layer. You can change a grey display through Layer Properties, Symbology, Singleband pseudocolor.

Run another existing state:

```bash
/usr/bin/python scripts/run_baseline.py --state Bihar
```

Supported states: HimachalPradesh, Bihar, Haryana, Punjab, Rajasthan and Uttarakhand. UP has a separate workflow. New states need input data and configuration first. The government-data configuration used by this runner is for 2023.

## Changes for this run

- State and output settings support `SOP_STATE`, `SOP_YEARS` and `SOP_OUTPUT_DIR`.
- The main QGIS scripts no longer use this computer's absolute path as their console fallback.
- District paths are shared through configuration.
- Missing required rasters stop the weighted calculation.
- The weighted calculation uses the core QGIS raster calculator API instead of a Processing provider ID.
- The output grid uses the existing LST raster's CRS, extent and dimensions. This avoids automatically using the much finer elevation grid. Resolution can differ from historical output, so numerical equivalence is not assumed.
- QGIS inputs are aligned explicitly with exact nearest-neighbor sampling and source overviews disabled. Non-finite values become explicit NoData before calculation. The result requires valid values in every criterion. Earlier QGIS outputs could show scores where NaN inputs had been treated as zero. Use the new runs and rebuilt atlas; old outputs are preserved for comparison.
- Validation and optimization reject years other than 2023 with the current records.
- Git ignores local software caches and regenerated runs.

## Verification status

On 6 November 2026, the Himachal Pradesh 2023 model completed with the GDAL backend. All nine rasters were read. All 12 districts matched government records. The output test checked 25 calculated pixels against original raster samples and checked the district exports. Python syntax and structural path checks pass.

The verified output is `runs/HimachalPradesh-2023-20261106T151552809819Z/`. Run its check with:

```bash
/usr/bin/python tests/check_baseline_output.py runs/HimachalPradesh-2023-20261106T151552809819Z
```

The association with population-based malaria incidence is rho=0.3930, p=0.2063, n=12. It is not statistically significant. Only two indigenous cases are recorded in the supplied workbook. One district has zero recorded tests. Its testing-based rate is unavailable; the association calculation now excludes that undefined rate without discarding its population-based record. The code does not change the source workbook. A zero lower-quartile median no longer produces a misleading ratio.

GDAL uses nearest-neighbor sampling on the LST grid, with exact coordinate transformations and source overviews disabled. District means use pixel centers. Historical QGIS results may differ because of grid and polygon sampling choices. These differences are recorded in `run.json`.

The Omarchy update resolved the Qt mismatch. QGIS 4.2.3 and Qt 6.12 now load. The QGIS backend completed on 6 November 2026 in `runs/HimachalPradesh-2023-20261106T180051089875Z/`. It contains `baseline.qgz`. The standalone runner forces offscreen Qt settings and registers only its required native processing provider. This avoids desktop display requirements in a batch run. It does not change desktop settings.

All six supported states were run again after the NoData fix on 6 November 2026: Himachal Pradesh (12 districts), Bihar (38), Haryana (22), Punjab (22), Rajasthan (33) and Uttarakhand (13). These are the supplied boundary datasets, not a claim that district definitions are current. Uttarakhand's boundary name Udham Singh Nagar is mapped explicitly to Udam Singh Nagar in the supplied government reference. Source files are unchanged.

`tests/check_qgis_atlas.py` checks the 22 relative layer paths, one-to-one district joins, 25 independently sampled native-pixel calculations per state, and complete raster coverage against required valid inputs. These are software and calculation checks. The earlier workbook population errors and independent scientific validation remain separate tasks.

Large raw model inputs are not in this repository. The small portable atlas files have explicit Git ignore exceptions.
