"""
qgis_apply_optimized_weights.py
Paste into QGIS Python Console → Open Editor
Regenerates suitability maps with data-driven optimized weights
Run AFTER you have run extract_per_layer_stats.py
"""
import os
from qgis.core import QgsProject
import processing

BASE_FOLDER = None
for lyr in QgsProject.instance().mapLayers().values():
    if lyr.type() == 1 and "final" in lyr.name().lower():
        BASE_FOLDER = os.path.dirname(lyr.source())
        break
if BASE_FOLDER is None:
    raise Exception("Load a fuzzy layer first so BASE_FOLDER auto-detects.")

OUTPUT_FOLDER = os.path.join(BASE_FOLDER, "results")
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

boundary_layer = None
for nm in ["up_state","UP_state","up state"]:
    layers = QgsProject.instance().mapLayersByName(nm)
    if layers: boundary_layer = layers[0]; break
if boundary_layer is None:
    raise Exception("Load the UP district shapefile (must be named up_state)")

DISTRICT_SHP = boundary_layer.source()
YEARS = [2022, 2023, 2024]

# ── OPTIMIZED WEIGHTS (data-driven, maximizes Spearman rho vs IR) ──
# These replaced AHP weights after differential_evolution optimization
# Key shift: NDVI/NDMI/PopDensity ↑↑  Rain/LST ↓↓ (UP flat plains effect)
OPT_WEIGHTS = {
    "Rain"          : 0.0100,
    "WaterDist"     : 0.1175,
    "LST"           : 0.0100,
    "NDWI"          : 0.0100,
    "NDVI"          : 0.2802,
    "NDMI"          : 0.2658,
    "PopDensity"    : 0.2625,
    "WaterProx_JRC" : 0.0538,
    "Elevation"     : 0.0100,
}

YEARLY_LAYERS = {
    "Rain"     : "UP_Rain_Fuzzy_{year}_final.tif",
    "WaterDist": "UP_WaterDist_Fuzzy_{year}_final.tif",
    "LST"      : "UP_LST_Fuzzy_{year}_final.tif",
    "NDWI"     : "UP_NDWI_Fuzzy_{year}_final.tif",
    "NDVI"     : "UP_NDVI_Fuzzy_{year}_final.tif",
    "NDMI"     : "UP_NDMI_Fuzzy_{year}_final.tif",
}
STATIC_LAYERS = {
    "PopDensity"    : "UP_PopDensity_Fuzzy_final.tif",
    "WaterProx_JRC" : "UP_WaterProx_JRC_Fuzzy_final.tif",
    "Elevation"     : "UP_Elevation_Fuzzy_final.tif",
}

for year in YEARS:
    print(f"\n── {year} ──────────────────────────────────")
    layer_map = {
        **{k: os.path.join(BASE_FOLDER, v.format(year=year)) for k,v in YEARLY_LAYERS.items()},
        **{k: os.path.join(BASE_FOLDER, v) for k,v in STATIC_LAYERS.items()}
    }
    formula_parts = []
    input_layers  = []
    for crit, weight in OPT_WEIGHTS.items():
        path = layer_map[crit]
        if not os.path.exists(path):
            print(f"  MISSING: {os.path.basename(path)} — skipping {crit}")
            continue
        lname = os.path.splitext(os.path.basename(path))[0]
        formula_parts.append(f'("{lname}@1" * {weight:.4f})')
        input_layers.append(path)

    formula = " +\n".join(formula_parts)
    out_path = os.path.join(OUTPUT_FOLDER, f"UP_Suitability_OPT_{year}.tif")
    processing.run("qgis:rastercalculator", {
        "EXPRESSION": formula,
        "LAYERS": input_layers,
        "CELLSIZE": 0,
        "EXTENT": None,
        "CRS": None,
        "OUTPUT": out_path
    })
    print(f"  Saved → {out_path}")

print("\n✓ All optimized suitability rasters generated.")
print("  Next: re-run classify_and_extract.py changing suit_path to UP_Suitability_OPT_{year}.tif")
print("  Then: re-run spearman_corrected.py to see improved correlation results")
