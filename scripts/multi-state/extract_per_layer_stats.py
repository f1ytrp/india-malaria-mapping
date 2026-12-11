"""
extract_per_layer_stats.py
==========================
Run in QGIS Python Console → Show Editor → Paste → Run

Outputs (in BASE_FOLDER/results/):
  per_layer_district_means.csv     — used by optimize_weights.py
  {STATE}_Suitability_ByDistrict_{year}.csv — used by spearman_validate.py

UPDATE CONFIG_PATH and DISTRICT_SHP when switching states.
"""

import os, sys, csv

CONFIG_PATH = (os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals()
               else os.path.join(os.environ.get("SOP_PROJECT_ROOT", os.getcwd()), "scripts", "multi-state"))
if not os.path.isfile(os.path.join(CONFIG_PATH, "state_config.py")):
    raise FileNotFoundError("Open this file in the QGIS script editor, or run scripts/run_baseline.py from the project.")

if CONFIG_PATH not in sys.path:
    sys.path.insert(0, CONFIG_PATH)

from state_config import (
    STATE, BASE_FOLDER, YEARS,
    YEARLY_LAYERS, STATIC_LAYERS, DISTRICT_FIELD, DISTRICT_PATH, OUTPUT_FOLDER
)

DISTRICT_SHP = DISTRICT_PATH

from qgis.core import QgsVectorLayer, NULL
import processing

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

print("=" * 60)
print(f"ZONAL STATISTICS — {STATE}")
print(f"Shapefile : {DISTRICT_SHP}")
print(f"Output    : {OUTPUT_FOLDER}")
print("=" * 60)

if not os.path.exists(DISTRICT_SHP):
    raise FileNotFoundError(
        f"District shapefile not found: {DISTRICT_SHP}\n"
        f"Update DISTRICT_SHP at the top of this script."
    )

def zonal_mean(raster_path, col_name):
    prefix   = f"z_{col_name[:8]}_"
    out_gpkg = os.path.join(OUTPUT_FOLDER, f"zonal_{col_name}.gpkg")
    processing.run("native:zonalstatisticsfb", {
        "INPUT": DISTRICT_SHP, "INPUT_RASTER": raster_path,
        "RASTER_BAND": 1, "COLUMN_PREFIX": prefix,
        "STATISTICS": [2], "OUTPUT": out_gpkg
    })
    zonal      = QgsVectorLayer(out_gpkg, f"z_{col_name}", "ogr")
    mean_field = f"{prefix}mean"
    if not zonal.isValid():
        raise RuntimeError(f"Cannot read zonal result: {out_gpkg}")
    result     = {}
    for feat in zonal.getFeatures():
        dname = str(feat[DISTRICT_FIELD]).strip()
        val   = feat[mean_field]
        result[dname] = round(float(val), 6) if val is not None and val != NULL else None
    return result

print("\nPART A: Per-layer zonal statistics...")

all_extractions = []
for year in YEARS:
    for crit, template in YEARLY_LAYERS.items():
        fname = template.format(state=STATE, year=year)
        fpath = os.path.join(BASE_FOLDER, fname)
        col   = f"{crit}_{year}"
        if os.path.exists(fpath):
            all_extractions.append((col, fpath))
        else:
            print(f"  MISSING: {fname}")

for crit, template in STATIC_LAYERS.items():
    fname = template.format(state=STATE)
    fpath = os.path.join(BASE_FOLDER, fname)
    if os.path.exists(fpath):
        all_extractions.append((crit, fpath))
    else:
        print(f"  MISSING: {fname}")

district_data = {}
for col_name, raster_path in all_extractions:
    means = zonal_mean(raster_path, col_name)
    for dname, val in means.items():
        if dname not in district_data:
            district_data[dname] = {}
        district_data[dname][col_name] = val
    print(f"  ✓ {col_name}")

all_cols = [col for col, _ in all_extractions]
csv_path = os.path.join(OUTPUT_FOLDER, "per_layer_district_means.csv")
with open(csv_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["District"] + all_cols)
    for dname in sorted(district_data.keys()):
        row = [dname] + [district_data[dname].get(c, "") for c in all_cols]
        writer.writerow(row)
print(f"\nSaved → {csv_path}  ({len(district_data)} districts)")

print("\nPART B: Suitability raster zonal statistics...")
for year in YEARS:
    suit_path = os.path.join(OUTPUT_FOLDER, f"{STATE}_Suitability_AHP_{year}.tif")
    if not os.path.exists(suit_path):
        print(f"  MISSING: {suit_path}\n  → Run qgis_apply_weights.py first.")
        continue
    means = zonal_mean(suit_path, f"suit_{year}")
    print(f"  ✓ Suitability {year}: {len(means)} districts")
    out_csv = os.path.join(OUTPUT_FOLDER, f"{STATE}_Suitability_ByDistrict_{year}.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["district", "suit_mean"])
        for dname in sorted(means.keys()):
            writer.writerow([dname, means[dname]])
    print(f"  Saved → {out_csv}")

print(f"\n{'='*60}\nDONE — {STATE}\nNEXT STEP: Run spearman_validate.py\n{'='*60}")
