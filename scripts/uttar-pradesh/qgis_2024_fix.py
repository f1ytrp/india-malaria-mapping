"""
QGIS PYTHON CONSOLE SCRIPT
Fix 2024 Suitability Variance Collapse
Run this in QGIS > Plugins > Python Console > Open Editor

ROOT CAUSE: 2024 fuzzy layers have compressed range (likely CHIRPS/MODIS
inter-annual variance was lower in 2024, pushing fuzzy outputs toward 0.4-0.6).
This script: (1) diagnoses which layers are compressed, (2) re-stretches them,
(3) recomputes the 2024 suitability map with proper variance.
"""
import os
from qgis.core import QgsProject, QgsRasterLayer
import processing

# ─── CONFIG ──────────────────────────────────────────────
BASE_FOLDER = None
for lyr in QgsProject.instance().mapLayers().values():
    if lyr.type() == 1 and 'final' in lyr.name().lower():
        BASE_FOLDER = os.path.dirname(lyr.source())
        break

if BASE_FOLDER is None:
    raise Exception("Could not detect BASE_FOLDER. Open a fuzzy layer first.")

OUTPUT_FOLDER = os.path.join(BASE_FOLDER, 'results')
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

YEAR = 2024

FUZZY_LAYERS_2024 = {
    'Rain'      : f'UP_Rain_Fuzzy_{YEAR}_final.tif',
    'WaterDist' : f'UP_WaterDist_Fuzzy_{YEAR}_final.tif',
    'LST'       : f'UP_LST_Fuzzy_{YEAR}_final.tif',
    'NDWI'      : f'UP_NDWI_Fuzzy_{YEAR}_final.tif',
    'NDVI'      : f'UP_NDVI_Fuzzy_{YEAR}_final.tif',
    'NDMI'      : f'UP_NDMI_Fuzzy_{YEAR}_final.tif',
}

STATIC_LAYERS = {
    'PopDensity'    : 'UP_PopDensity_Fuzzy_final.tif',
    'WaterProx_JRC' : 'UP_WaterProx_JRC_Fuzzy_final.tif',
    'Elevation'     : 'UP_Elevation_Fuzzy_final.tif',
}

# AHP weights (validated CR < 0.10)
AHP_WEIGHTS = {
    'Rain'       : 0.2826,
    'WaterDist'  : 0.1915,
    'LST'        : 0.1447,
    'NDWI'       : 0.1155,
    'NDVI'       : 0.0866,
    'NDMI'       : 0.0551,
    'PopDensity' : 0.0604,
    'WaterProx_JRC': 0.0388,
    'Elevation'  : 0.0249,
}

# ─── STEP 1: DIAGNOSE EACH LAYER ──────────────────────────
print("="*60)
print("STEP 1: LAYER STATISTICS DIAGNOSIS")
print("="*60)

all_layers = {**FUZZY_LAYERS_2024, **STATIC_LAYERS}

for name, fname in all_layers.items():
    fpath = os.path.join(BASE_FOLDER, fname)
    if not os.path.exists(fpath):
        print(f"  MISSING: {fname}")
        continue
    result = processing.run("native:rasterlayerstatistics", {
        'INPUT': fpath,
        'BAND': 1
    })
    mn   = result.get('MIN', 'N/A')
    mx   = result.get('MAX', 'N/A')
    std  = result.get('STD_DEV', 'N/A')
    flag = "⚠ LOW VARIANCE" if isinstance(std, float) and std < 0.05 else "OK"
    print(f"  {name:<18} min={mn:.3f}  max={mx:.3f}  std={std:.4f}  {flag}")

# ─── STEP 2: RE-STRETCH LOW-VARIANCE LAYERS ──────────────────────────
print("\n" + "="*60)
print("STEP 2: RE-STRETCH 2024 LAYERS TO FULL 0-1 RANGE")
print("="*60)

stretched_paths = {}

for name, fname in all_layers.items():
    fpath = os.path.join(BASE_FOLDER, fname)
    if not os.path.exists(fpath):
        stretched_paths[name] = None
        continue

    result = processing.run("native:rasterlayerstatistics", {'INPUT': fpath, 'BAND': 1})
    mn = result.get('MIN', 0)
    mx = result.get('MAX', 1)
    std_val = result.get('STD_DEV', 0)

    if name in FUZZY_LAYERS_2024 and isinstance(std_val, float) and std_val < 0.08:
        # Stretch this layer
        out_path = os.path.join(OUTPUT_FOLDER, f'UP_{name}_Stretched_{YEAR}.tif')
        range_val = mx - mn if (mx - mn) > 0 else 1
        formula = f'("{fname.replace(".tif","")}@1" - {mn}) / {range_val}'
        
        processing.run("qgis:rastercalculator", {
            'EXPRESSION': formula,
            'LAYERS': [fpath],
            'CELLSIZE': 0,
            'EXTENT': None,
            'CRS': None,
            'OUTPUT': out_path
        })
        stretched_paths[name] = out_path
        print(f"  ✓ Stretched {name}: [{mn:.3f}, {mx:.3f}] → [0, 1]  saved → {os.path.basename(out_path)}")
    else:
        stretched_paths[name] = fpath
        print(f"  → {name}: std OK or static layer, using original")

# ─── STEP 3: RECOMPUTE 2024 SUITABILITY ──────────────────────────
print("\n" + "="*60)
print("STEP 3: RECOMPUTE 2024 SUITABILITY WITH STRETCHED LAYERS")
print("="*60)

layers_for_calc = []
formula_parts   = []

for name, weight in AHP_WEIGHTS.items():
    path = stretched_paths.get(name)
    if path is None:
        print(f"  SKIPPING {name} — layer missing")
        continue
    lyr = QgsRasterLayer(path, name)
    if not lyr.isValid():
        print(f"  INVALID: {name}")
        continue
    layers_for_calc.append(path)
    # Use layer name as reference in formula
    lyr_name = os.path.splitext(os.path.basename(path))[0]
    formula_parts.append(f'("{lyr_name}@1" * {weight})')

formula = " + ".join(formula_parts)
print(f"\nFormula preview (first 200 chars):")
print(formula[:200] + "...")

out_suit = os.path.join(OUTPUT_FOLDER, f'UP_Suitability_AHP_{YEAR}_FIXED.tif')

processing.run("qgis:rastercalculator", {
    'EXPRESSION': formula,
    'LAYERS': layers_for_calc,
    'CELLSIZE': 0,
    'EXTENT': None,
    'CRS': None,
    'OUTPUT': out_suit
})

print(f"\n✓ Fixed 2024 suitability saved → {out_suit}")
print("\nNEXT: Re-run classify_and_extract.py pointing at UP_Suitability_AHP_2024_FIXED.tif")
print("Then re-run spearman_final.py with the updated district CSV.")
