"""
qgis_apply_weights.py
=====================
Run in QGIS Python Console → Show Editor → Paste → Run

Reads AHP weights and paths from state_config.py, then:
  1. Loads all fuzzy raster layers into QGIS
  2. Computes weighted suitability raster for each year via Raster Calculator
  3. Saves output to BASE_FOLDER/results/

HOW TO RUN:
  1. Set STATE and BASE_FOLDER in state_config.py
  2. Open QGIS → Python Console → Show Editor
  3. Paste this entire script → Run

IMPORTANT — PATH TO state_config.py:
  Change CONFIG_PATH below to match where you saved scripts/multi-state.
"""

import os
import sys
import numpy as np
from osgeo import gdal

# ── Point to your pipeline_scripts folder ─────────────────────────
CONFIG_PATH = (os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals()
               else os.path.join(os.environ.get("SOP_PROJECT_ROOT", os.getcwd()), "scripts", "multi-state"))
if not os.path.isfile(os.path.join(CONFIG_PATH, "state_config.py")):
    raise FileNotFoundError("Open this file in the QGIS script editor, or run scripts/run_baseline.py from the project.")
# ──────────────────────────────────────────────────────────────────

if CONFIG_PATH not in sys.path:
    sys.path.insert(0, CONFIG_PATH)

from state_config import (
    STATE, BASE_FOLDER, YEARS, CRITERIA,
    AHP_MATRIX, YEARLY_LAYERS, STATIC_LAYERS, OUTPUT_FOLDER
)

from qgis.core import QgsProject, QgsRasterLayer
from qgis.analysis import QgsRasterCalculator, QgsRasterCalculatorEntry

# ── Compute weights from matrix ────────────────────────────────────
def compute_weights(M):
    col_sums = M.sum(axis=0)
    return (M / col_sums).mean(axis=1)

weights_arr = compute_weights(AHP_MATRIX)
AHP_WEIGHTS = dict(zip(CRITERIA, weights_arr))

# ── Setup ──────────────────────────────────────────────────────────
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

print("=" * 60)
print(f"SUITABILITY MAPPING — {STATE}")
print(f"BASE_FOLDER : {BASE_FOLDER}")
print(f"OUTPUT      : {OUTPUT_FOLDER}")
print(f"YEARS       : {YEARS}")
print("=" * 60)
print()
print("AHP WEIGHTS:")
for c, w in sorted(AHP_WEIGHTS.items(), key=lambda x: -x[1]):
    bar = "█" * int(w * 50)
    print(f"  {c:<16s}  {w:.4f}  ({w*100:5.1f}%)  {bar}")
print()

# ── STEP 1: Load all rasters into QGIS ────────────────────────────
print("Loading layers...")
loaded_layers = {}

for year in YEARS:
    for crit, template in YEARLY_LAYERS.items():
        fname = template.format(state=STATE, year=year)
        fpath = os.path.join(BASE_FOLDER, fname)
        lname = os.path.splitext(fname)[0]
        if os.path.exists(fpath):
            rl = QgsRasterLayer(fpath, lname)
            if rl.isValid():
                QgsProject.instance().addMapLayer(rl)
                loaded_layers[lname] = fpath
                print(f"  OK: {fname}")
            else:
                print(f"  INVALID: {fname}")
        else:
            print(f"  MISSING: {fname}")

for crit, template in STATIC_LAYERS.items():
    fname = template.format(state=STATE)
    fpath = os.path.join(BASE_FOLDER, fname)
    lname = os.path.splitext(fname)[0]
    if os.path.exists(fpath):
        rl = QgsRasterLayer(fpath, lname)
        if rl.isValid():
            QgsProject.instance().addMapLayer(rl)
            loaded_layers[lname] = fpath
            print(f"  OK: {fname}")
        else:
            print(f"  INVALID: {fname}")
    else:
        print(f"  MISSING: {fname}")

print(f"\nLoaded {len(loaded_layers)} layers total.\n")

# ── STEP 2: Generate weighted suitability rasters ──────────────────
for year in YEARS:
    print(f"--- Processing {year} ---")

    layer_map = {}
    for crit, template in YEARLY_LAYERS.items():
        layer_map[crit] = os.path.join(
            BASE_FOLDER, template.format(state=STATE, year=year)
        )
    for crit, template in STATIC_LAYERS.items():
        layer_map[crit] = os.path.join(
            BASE_FOLDER, template.format(state=STATE)
        )

    formula_parts = []
    input_layers  = []
    missing       = []

    for crit, weight in AHP_WEIGHTS.items():
        path = layer_map[crit]
        if not os.path.exists(path):
            missing.append(f"{crit} ({os.path.basename(path)})")
            continue
        lname = os.path.splitext(os.path.basename(path))[0]
        formula_parts.append(f'("{lname}@1" * {weight:.4f})')
        input_layers.append(path)

    if missing:
        raise FileNotFoundError(f"Required layers are missing: {missing}")

    formula = " + ".join(formula_parts)
    out_path = os.path.join(
        OUTPUT_FOLDER, f"{STATE}_Suitability_AHP_{year}.tif"
    )

    print(f"  Computing weighted sum ({len(formula_parts)} layers)...")
    # Use the core API, available in QGIS 3 and 4, rather than a provider ID.
    # Fix the grid to LST instead of allowing an implicit finest-resolution grid.
    reference = QgsRasterLayer(layer_map["LST"], "reference")
    if not reference.isValid():
        raise ValueError("Cannot open the LST reference grid")
    # Some supplied files contain NaN without a usable NoData definition.
    # QGIS can treat those samples as zero during resampling. Align explicitly
    # and mark every invalid value as NoData before the weighted calculation.
    # The same exact nearest-neighbor grid is used by the GDAL backend.
    gdal.UseExceptions()
    ref_ds = gdal.Open(layer_map["LST"])
    transform = ref_ds.GetGeoTransform()
    if transform[2] or transform[4]:
        raise ValueError("This workflow requires a north-up reference raster")
    width, height = ref_ds.RasterXSize, ref_ds.RasterYSize
    bounds = (transform[0], transform[3] + height * transform[5],
              transform[0] + width * transform[1], transform[3])
    aligned_folder = os.path.join(OUTPUT_FOLDER, "aligned-inputs")
    os.makedirs(aligned_folder, exist_ok=True)
    raster_layers = []
    for path in input_layers:
        aligned = gdal.Warp("", path, format="MEM", dstSRS=ref_ds.GetProjection(),
                            outputBounds=bounds, width=width, height=height,
                            resampleAlg="near", outputType=gdal.GDT_Float64,
                            dstNodata=-9999, errorThreshold=0, overviewLevel="NONE")
        band = aligned.GetRasterBand(1)
        values = band.ReadAsArray()
        valid = (band.GetMaskBand().ReadAsArray() != 0) & np.isfinite(values) & (values != -9999)
        if valid.any() and (values[valid].min() < -1e-6 or values[valid].max() > 1.000001):
            raise ValueError(f"Input outside fuzzy 0-1 range: {path}")
        band.WriteArray(np.where(valid, values, -9999))
        band.SetNoDataValue(-9999)
        aligned_path = os.path.join(aligned_folder, os.path.basename(path))
        aligned_ds = gdal.GetDriverByName("GTiff").CreateCopy(aligned_path, aligned,
                                                            options=["COMPRESS=LZW"])
        aligned_ds = None
        layer = QgsRasterLayer(aligned_path, os.path.splitext(os.path.basename(path))[0])
        if not layer.isValid():
            raise ValueError(f"Cannot open aligned input: {path}")
        raster_layers.append(layer)
    entries = []
    for layer in raster_layers:
        entry = QgsRasterCalculatorEntry()
        entry.ref = f"{layer.name()}@1"
        entry.raster = layer
        entry.bandNumber = 1
        entries.append(entry)
    calculator = QgsRasterCalculator(
        formula, out_path, "GTiff", reference.extent(), reference.crs(),
        reference.width(), reference.height(), entries,
        QgsProject.instance().transformContext(),
    )
    status = calculator.processCalculation()
    success = getattr(getattr(QgsRasterCalculator, "Result", QgsRasterCalculator), "Success")
    if status != success:
        raise RuntimeError(f"Raster calculation failed: {calculator.lastError()}")

    result_layer = QgsRasterLayer(
        out_path, f"{STATE}_Suitability_AHP_{year}"
    )
    if result_layer.isValid():
        QgsProject.instance().addMapLayer(result_layer)
        print(f"  SAVED + LOADED: {out_path}")
    else:
        print(f"  SAVED (could not reload into QGIS): {out_path}")

print()
print("=" * 60)
print(f"DONE — {STATE} suitability rasters in:")
print(f"  {OUTPUT_FOLDER}")
print()
print("NEXT STEP: Run extract_per_layer_stats.py")
print("=" * 60)
