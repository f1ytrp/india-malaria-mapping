import os, csv
from qgis.core import QgsProject, QgsVectorLayer
import processing

# ── Auto-detect paths ─────────────────────────────
BASE_FOLDER = None
for lyr in QgsProject.instance().mapLayers().values():
    if lyr.type() == 1 and 'final' in lyr.name().lower():
        BASE_FOLDER = os.path.dirname(lyr.source())
        break

if BASE_FOLDER is None:
    raise Exception("Could not detect BASE_FOLDER")

OUTPUT_FOLDER = os.path.join(BASE_FOLDER, 'results')
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

boundary_layer = None
for nm in ['up_state', 'UP_state', 'up state']:
    layers = QgsProject.instance().mapLayersByName(nm)
    if layers:
        boundary_layer = layers[0]
        break

if boundary_layer is None:
    raise Exception("Boundary layer not found")

DISTRICT_SHP = boundary_layer.source()

# ── LAYERS ─────────────────────────────
YEARLY_LAYERS = {
    'Rain'      : 'UP_Rain_Fuzzy_{year}_final.tif',
    'WaterDist' : 'UP_WaterDist_Fuzzy_{year}_final.tif',
    'LST'       : 'UP_LST_Fuzzy_{year}_final.tif',
    'NDWI'      : 'UP_NDWI_Fuzzy_{year}_final.tif',
    'NDVI'      : 'UP_NDVI_Fuzzy_{year}_final.tif',
    'NDMI'      : 'UP_NDMI_Fuzzy_{year}_final.tif',
}

STATIC_LAYERS = {
    'PopDensity'    : 'UP_PopDensity_Fuzzy_final.tif',
    'WaterProx_JRC' : 'UP_WaterProx_JRC_Fuzzy_final.tif',
    'Elevation'     : 'UP_Elevation_Fuzzy_final.tif',
}

YEARS = [2022, 2023, 2024]

# ── FIXED DISTRICT FIELD ─────────────────────────────
def get_name_field(layer):
    return "district"

# ── COLLECT FILES ─────────────────────────────
all_extractions = []

for year in YEARS:
    for layer_name, template in YEARLY_LAYERS.items():
        fname = template.format(year=year)
        fpath = os.path.join(BASE_FOLDER, fname)
        col   = f'{layer_name}_{year}'
        if os.path.exists(fpath):
            all_extractions.append((col, fpath))
        else:
            print(f"Missing: {fname}")

for layer_name, fname in STATIC_LAYERS.items():
    fpath = os.path.join(BASE_FOLDER, fname)
    if os.path.exists(fpath):
        all_extractions.append((layer_name, fpath))
    else:
        print(f"Missing: {fname}")

print(f"Extracting {len(all_extractions)} layers...\n")

district_data = {}

# ── ZONAL STATS ─────────────────────────────
for col_name, raster_path in all_extractions:
    prefix = f'z_{col_name[:8]}_'
    out_gpkg = os.path.join(OUTPUT_FOLDER, f'zonal_{col_name}.gpkg')

    processing.run("native:zonalstatisticsfb", {
        'INPUT'        : DISTRICT_SHP,
        'INPUT_RASTER' : raster_path,
        'RASTER_BAND'  : 1,
        'COLUMN_PREFIX': prefix,
        'STATISTICS'   : [2],
        'OUTPUT'       : out_gpkg
    })

    zonal = QgsVectorLayer(out_gpkg, f'z_{col_name}', 'ogr')
    mean_field = f'{prefix}mean'
    name_field = get_name_field(zonal)

    for feat in zonal.getFeatures():
        district_name = str(feat[name_field]).strip()

        # minor fix
        if district_name == "Kushi Nagar":
            district_name = "Kushinagar"

        val = feat[mean_field]

        if district_name not in district_data:
            district_data[district_name] = {}

        district_data[district_name][col_name] = round(float(val), 6) if val is not None else None

    print(f"✓ {col_name}")

# ── SAVE CSV ─────────────────────────────
all_cols = [col for col, _ in all_extractions]
csv_path = os.path.join(OUTPUT_FOLDER, 'per_layer_district_means.csv')

with open(csv_path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['District'] + all_cols)

    for district in sorted(district_data.keys()):
        row = [district] + [district_data[district].get(c, '') for c in all_cols]
        writer.writerow(row)

print(f"\nSaved → {csv_path}")
print(f"{len(district_data)} districts")