"""
PyQGIS Preprocessing Script - UP Disease Suitability Layers
============================================================
Does in one run:
  1. Reprojects all TIFs → EPSG:32644
  2. Resamples Pop Density (100m) and Elevation (30m) → 1000m
  3. Clips all layers to UP_Boundary shapefile

HOW TO RUN:
  QGIS → Plugins → Python Console → click the editor icon (top of console)
  → Open this file → Run (green play button)

EDIT THE TWO PATHS BELOW BEFORE RUNNING.
"""

import os
from qgis.core import QgsRasterLayer, QgsVectorLayer
import processing

# ─────────────────────────────────────────────
# !! EDIT THESE TWO PATHS !!
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")) if "__file__" in globals() else "/home/flytrap/study/sop"
INPUT_FOLDER = os.path.join(ROOT, "states/Uttar Pradesh/gis-data")
OUTPUT_FOLDER = os.path.join(ROOT, "states/Uttar Pradesh/gis-data/processed-rebuild")
BOUNDARY_SHP = os.path.join(INPUT_FOLDER, "UP_Boundary.shp")
# ─────────────────────────────────────────────

TARGET_CRS      = "EPSG:32644"
TARGET_RES      = 1000          # metres — final resolution for everything
HIGH_RES_LAYERS = ["UP_PopDensity_Fuzzy", "UP_Elevation_Fuzzy"]  # need downsampling

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

tif_files = [f for f in os.listdir(INPUT_FOLDER)
             if f.lower().endswith(".tif") and not f.endswith(".aux.xml")]

print(f"Found {len(tif_files)} TIF files. Starting processing...\n")

for tif in tif_files:
    input_path = os.path.join(INPUT_FOLDER, tif)
    name       = os.path.splitext(tif)[0]
    
    # ── Step 1: Reproject → EPSG:32644 ──────────────────────────────────────
    reproj_path = os.path.join(OUTPUT_FOLDER, f"{name}_32644.tif")

    # For high-res layers also resample to 1000m in the same Warp call
    target_res = TARGET_RES if any(h in name for h in HIGH_RES_LAYERS) else None

    warp_params = {
        'INPUT'             : input_path,
        'SOURCE_CRS'        : None,          # auto-detect
        'TARGET_CRS'        : TARGET_CRS,
        'RESAMPLING'        : 2,             # 2 = Bilinear; use 5 (Average) for downsampling
        'NODATA'            : None,
        'TARGET_RESOLUTION' : target_res,   # None = keep native res for 1000m layers
        'OPTIONS'           : 'COMPRESS=LZW',
        'DATA_TYPE'         : 6,             # Float32
        'TARGET_EXTENT'     : None,
        'TARGET_EXTENT_CRS' : None,
        'MULTITHREADING'    : True,
        'OUTPUT'            : reproj_path
    }
    
    # Use Average resampling when downsampling high-res layers
    if target_res is not None:
        warp_params['RESAMPLING'] = 5        # Average

    print(f"[1/3] Reprojecting{' + resampling' if target_res else ''}: {tif}")
    result = processing.run("gdal:warpreproject", warp_params)

    # ── Step 2: Resample remaining 1000m layers to exact 1000m ──────────────
    # (Warp with no target_res keeps native CRS pixel size — align to exact 1000m)
    if target_res is None:
        aligned_path = os.path.join(OUTPUT_FOLDER, f"{name}_32644_1km.tif")
        align_params = {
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
        }
        print(f"[2/3] Aligning to 1000m grid: {name}")
        processing.run("gdal:warpreproject", align_params)
        os.remove(reproj_path)              # clean up intermediate
        reproj_path = aligned_path          # point to final reprojected file
    else:
        print(f"[2/3] Resolution already set in Warp step (high-res layer)")

    # ── Step 3: Clip to UP Boundary ─────────────────────────────────────────
    clipped_path = os.path.join(OUTPUT_FOLDER, f"{name}_final.tif")
    clip_params = {
        'INPUT'      : reproj_path,
        'MASK'       : BOUNDARY_SHP,
        'SOURCE_CRS' : TARGET_CRS,
        'TARGET_CRS' : TARGET_CRS,
        'NODATA'     : -9999,
        'ALPHA_BAND' : False,
        'CROP_TO_CUT_LINE'        : True,
        'KEEP_RESOLUTION'         : True,
        'SET_RESOLUTION'          : False,
        'OPTIONS'    : 'COMPRESS=LZW',
        'DATA_TYPE'  : 6,
        'OUTPUT'     : clipped_path
    }
    print(f"[3/3] Clipping to UP boundary: {name}")
    processing.run("gdal:cliprasterbymasklayer", clip_params)

    # Clean up intermediate reprojected file
    if os.path.exists(reproj_path) and reproj_path != clipped_path:
        os.remove(reproj_path)

    print(f"    ✓ Done → {os.path.basename(clipped_path)}\n")

print("=" * 60)
print(f"ALL DONE. Processed files saved to:\n{OUTPUT_FOLDER}")
print("Load the *_final.tif files into QGIS for MCE.")
