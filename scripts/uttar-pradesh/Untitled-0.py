import os
import csv
from qgis.core import QgsProject, QgsVectorLayer
import processing

# ─────────────────────────────────────────────
# AUTO-DETECT BASE FOLDER
# ─────────────────────────────────────────────
BASE_FOLDER = None
for lyr in QgsProject.instance().mapLayers().values():
    if lyr.type() == 1 and 'final' in lyr.name().lower():
        BASE_FOLDER = os.path.dirname(lyr.source())
        break

if BASE_FOLDER is None:
    raise Exception("Could not detect BASE_FOLDER from loaded raster layers.")

SUITABILITY_FOLDER = BASE_FOLDER
OUTPUT_FOLDER = os.path.join(BASE_FOLDER, 'results')
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# ─────────────────────────────────────────────
# FIND DISTRICT LAYER
# ─────────────────────────────────────────────
boundary_layer = None
for nm in ['up_state', 'UP_state', 'up state']:
    layers = QgsProject.instance().mapLayersByName(nm)
    if layers:
        boundary_layer = layers[0]
        break

if boundary_layer is None:
    raise Exception("Could not find 'up_state' layer.")

DISTRICT_SHP = boundary_layer.source()

YEARS = [2022, 2023, 2024]

RECLASS_TABLE = [
    0.00, 0.25, 1,
    0.25, 0.50, 2,
    0.50, 0.75, 3,
    0.75, 1.01, 4,
]

def get_name_field(layer):
    return "district"

classified_paths = {}

# ─────────────────────────────────────────────
# STEP 1: RECLASSIFY INTO RISK ZONES
# ─────────────────────────────────────────────
for year in YEARS:
    suit_path = os.path.join(SUITABILITY_FOLDER, f'UP_Suitability_AHP_{year}.tif')

    if not os.path.exists(suit_path):
        print(f"WARNING: {suit_path} not found — skipping")
        continue

    classified_path = os.path.join(OUTPUT_FOLDER, f'UP_RiskZones_{year}.tif')

    processing.run("native:reclassifybytable", {
        'INPUT_RASTER'      : suit_path,
        'RASTER_BAND'       : 1,
        'TABLE'             : RECLASS_TABLE,
        'NO_DATA'           : -9999,
        'RANGE_BOUNDARIES'  : 0,
        'NODATA_FOR_MISSING': True,
        'DATA_TYPE'         : 1,
        'OUTPUT'            : classified_path
    })

    classified_paths[year] = classified_path
    print(f"✓ Risk zones saved → {classified_path}")

# ─────────────────────────────────────────────
# STEP 2: DISTRICT-WISE ZONAL MEAN
# ─────────────────────────────────────────────
all_stats = {}

for year in YEARS:
    suit_path = os.path.join(SUITABILITY_FOLDER, f'UP_Suitability_AHP_{year}.tif')
    if not os.path.exists(suit_path):
        continue

    prefix = f's{year}_'
    zonal_output = os.path.join(OUTPUT_FOLDER, f'UP_Districts_Stats_{year}.gpkg')

    processing.run("native:zonalstatisticsfb", {
        'INPUT'        : DISTRICT_SHP,
        'INPUT_RASTER' : suit_path,
        'RASTER_BAND'  : 1,
        'COLUMN_PREFIX': prefix,
        'STATISTICS'   : [2],
        'OUTPUT'       : zonal_output
    })

    zonal_layer = QgsVectorLayer(zonal_output, f'Zonal_{year}', 'ogr')
    mean_field = f'{prefix}mean'
    name_field = get_name_field(zonal_layer)

    for feature in zonal_layer.getFeatures():
        district_name = str(feature.attribute(name_field)).strip()
        if district_name == "Kushi Nagar":
            district_name = "Kushinagar"

        mean_val = feature[mean_field]

        if district_name not in all_stats:
            all_stats[district_name] = {}

        all_stats[district_name][year] = round(float(mean_val), 4) if mean_val is not None else None

    print(f"✓ {year} processed")

# ─────────────────────────────────────────────
# STEP 3: EXPORT CSV
# ─────────────────────────────────────────────
def risk_label(val):
    if val is None:
        return 'N/A'
    if val < 0.25:
        return 'Low'
    if val < 0.50:
        return 'Medium'
    if val < 0.75:
        return 'High'
    return 'Very High'

csv_path = os.path.join(OUTPUT_FOLDER, 'UP_Suitability_ByDistrict.csv')

with open(csv_path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow([
        'District',
        'Mean_Suitability_2022', 'Mean_Suitability_2023', 'Mean_Suitability_2024',
        'Risk_Category_2022', 'Risk_Category_2023', 'Risk_Category_2024'
    ])

    for district in sorted(all_stats.keys()):
        v22 = all_stats[district].get(2022)
        v23 = all_stats[district].get(2023)
        v24 = all_stats[district].get(2024)

        writer.writerow([
            district,
            v22 if v22 is not None else '',
            v23 if v23 is not None else '',
            v24 if v24 is not None else '',
            risk_label(v22),
            risk_label(v23),
            risk_label(v24)
        ])

print(f"\nSaved → {csv_path}")
print(f"Districts: {len(all_stats)}")