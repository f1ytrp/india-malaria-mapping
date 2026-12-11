"""
PyQGIS Preprocessing Script - UP Disease Suitability Layers
============================================================
Does in one run:
  1. Reprojects all TIFs → EPSG:32644
  2. Resamples Pop Density (100m) and Elevation (30m) → 1000m
  3. Clips all layers to UP boundary (up_state)

HOW TO RUN:
  QGIS → Plugins → Python Console → click the editor icon (top of console)
  → Open this file → Run (green play button)

NO PATH EDITING NEEDED — paths are auto-detected from loaded QGIS layers.
"""

import os
from qgis.core import QgsProject
import processing

# ─────────────────────────────────────────────
# AUTO-DETECT PATHS FROM LOADED QGIS LAYERS
# ─────────────────────────────────────────────
sample_layer  = QgsProject.instance().mapLayersByName('UP_LST_Fuzzy_2022')[0]
INPUT_FOLDER  = os.path.dirname(sample_layer.source())
OUTPUT_FOLDER = os.path.join(INPUT_FOLDER, 'processed')

boundary_layer = QgsProject.instance().mapLayersByName('up_state')[0]
BOUNDARY_SHP   = boundary_layer.source()

print(f"Input folder  : {INPUT_FOLDER}")
print(f"Output folder : {OUTPUT_FOLDER}")
print(f"Boundary SHP  : {BOUNDARY_SHP}\n")

# ─────────────────────────────────────────────
TARGET_CRS      = "EPSG:32644"
TARGET_RES      = 1000
HIGH_RES_LAYERS = ["UP_PopDensity_Fuzzy", "UP_Elevation_Fuzzy"]

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

tif_files = [f for f in os.listdir(INPUT_FOLDER)
             if f.lower().endswith(".tif") and not f.endswith(".aux.xml")]

print(f"Found {len(tif_files)} TIF files. Starting processing...\n")

for tif in tif_files:
    input_path = os.path.join(INPUT_FOLDER, tif)
    name       = os.path.splitext(tif)[0]
    is_highres = any(h in name for h in HIGH_RES_LAYERS)

    print(f"━━━ {name} ━━━")

    # ── Step 1 + 2: Reproject → EPSG:32644 (+ resample if high-res) ─────────
    reproj_path = os.path.join(OUTPUT_FOLDER, f"{name}_32644.tif")

    warp_params = {
        'INPUT'             : input_path,
        'SOURCE_CRS'        : None,
        'TARGET_CRS'        : TARGET_CRS,
        'RESAMPLING'        : 5 if is_highres else 2,  # Average for downscale, Bilinear otherwise
        'NODATA'            : None,
        'TARGET_RESOLUTION' : TARGET_RES if is_highres else None,
        'OPTIONS'           : 'COMPRESS=LZW',
        'DATA_TYPE'         : 6,   # Float32
        'TARGET_EXTENT'     : None,
        'TARGET_EXTENT_CRS' : None,
        'MULTITHREADING'    : True,
        'OUTPUT'            : reproj_path
    }

    print(f"  [1/3] Reprojecting{'+ resampling to 1km' if is_highres else ''}...")
    processing.run("gdal:warpreproject", warp_params)

    # ── Step 2b: Align 1000m layers to exact 1000m grid ─────────────────────
    if not is_highres:
        aligned_path = os.path.join(OUTPUT_FOLDER, f"{name}_32644_1km.tif")
        processing.run("gdal:warpreproject", {
            'INPUT'             : reproj_path,
            'SOURCE_CRS'        : TARGET_CRS,
            'TARGET_CRS'        : TARGET_CRS,
            'RESAMPLING'        : 2,
            'NODATA'            : None,
            'TARGET_RESOLUTION' : TARGET_RES,
            'OPTIONS'           : 'COMPRESS=LZW',
            'DATA_TYPE'         : 6,
            'MULTITHREADING'    : True,
            'OUTPUT'            : aligned_path
        })
        print(f"  [2/3] Aligned to exact 1000m grid...")
        os.remove(reproj_path)
        reproj_path = aligned_path
    else:
        print(f"  [2/3] Resolution set in Warp (high-res layer, skipping align step)")

    # ── Step 3: Clip to UP Boundary ──────────────────────────────────────────
    clipped_path = os.path.join(OUTPUT_FOLDER, f"{name}_final.tif")
    processing.run("gdal:cliprasterbymasklayer", {
        'INPUT'            : reproj_path,
        'MASK'             : BOUNDARY_SHP,
        'SOURCE_CRS'       : TARGET_CRS,
        'TARGET_CRS'       : TARGET_CRS,
        'NODATA'           : -9999,
        'ALPHA_BAND'       : False,
        'CROP_TO_CUT_LINE' : True,
        'KEEP_RESOLUTION'  : True,
        'SET_RESOLUTION'   : False,
        'OPTIONS'          : 'COMPRESS=LZW',
        'DATA_TYPE'        : 6,
        'OUTPUT'           : clipped_path
    })
    print(f"  [3/3] Clipped to UP boundary")

    # Clean up intermediate file
    if os.path.exists(reproj_path) and reproj_path != clipped_path:
        os.remove(reproj_path)

    print(f"  ✓ Done → {os.path.basename(clipped_path)}\n")

print("=" * 60)
print(f"ALL DONE. {len(tif_files)} layers processed.")
print(f"Load the *_final.tif files from:\n{OUTPUT_FOLDER}")
