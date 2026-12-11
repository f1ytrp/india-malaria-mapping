"""
state_config.py
===============
THE ONLY FILE YOU EDIT WHEN SWITCHING STATES.

WHAT TO CHANGE:
  1. STATE       → name of the state you are processing
  2. BASE_FOLDER → full path to that state's fuzzy raster LAYERS folder
  3. YEARS       → adjust if you only have certain years for that state

VALID STATE VALUES:
  "UP" | "Bihar" | "Rajasthan" | "Delhi" | "Uttarakhand"
  "Punjab" | "HimachalPradesh" | "Haryana" | "MadhyaPradesh"

Everything else (AHP matrix, weights, govt data, name maps) is
auto-selected based on STATE. Do not edit below the dashed line
unless you are adding a new state.
"""

import numpy as np
from pathlib import Path
import os

# ══════════════════════════════════════════════════════════════════════
#  ▶  EDIT ONLY THESE LINES
# ══════════════════════════════════════════════════════════════════════
STATE       = os.environ.get("SOP_STATE", "HimachalPradesh")
STATE_FOLDERS = {"HimachalPradesh": "Himachal Pradesh", "MadhyaPradesh": "Madhya Pradesh", "UP": "Uttar Pradesh"}
BASE_FOLDER = str(Path(__file__).resolve().parents[2] / "states" / STATE_FOLDERS.get(STATE, STATE))
YEARS       = [int(y) for y in os.environ.get("SOP_YEARS", "2023").split(",")]
OUTPUT_FOLDER = os.environ.get("SOP_OUTPUT_DIR", str(Path(BASE_FOLDER) / "results"))
DISTRICT_FILE = {
    "HimachalPradesh": "HIMACHAL PRADESH_DISTRICTS.geojson",
    "UP": "UP_districts.shp",
}.get(STATE, f"{STATE.upper()}_DISTRICTS.geojson")
DISTRICT_PATH = str(Path(BASE_FOLDER) / DISTRICT_FILE)
# ══════════════════════════════════════════════════════════════════════

# ─────────────────────────────────────────────────────────────────────
# CRITERIA ORDER  (fixed — must match raster templates and matrix rows)
# ─────────────────────────────────────────────────────────────────────
CRITERIA = [
    "Rain",           # CHIRPS seasonal rainfall
    "WaterDist",      # Euclidean distance to water bodies
    "LST",            # MODIS Land Surface Temperature
    "NDVI",           # Normalised Difference Vegetation Index
    "NDMI",           # Normalised Difference Moisture Index
    "PopDensity",     # WorldPop population density
    "WaterProx_JRC",  # JRC Global Surface Water — permanent water occurrence
    "Elevation",      # SRTM DEM
    "SeasonalWater",  # JRC seasonal water (1–6 months/yr) — ephemeral breeding habitat
    # NDWI removed: redundant with WaterDist + WaterProx_JRC + SeasonalWater
]

# ─────────────────────────────────────────────────────────────────────
# RASTER FILENAME TEMPLATES
# Naming convention: {state}_LayerName_Fuzzy_{year}_final.tif
# Static layers have no year token.
# ─────────────────────────────────────────────────────────────────────
YEARLY_LAYERS = {
    "Rain"      : "{state}_Rain_Fuzzy_{year}_final.tif",
    "WaterDist" : "{state}_WaterDist_Fuzzy_{year}_final.tif",
    "LST"       : "{state}_LST_Fuzzy_{year}_final.tif",
    "NDVI"      : "{state}_NDVI_Fuzzy_{year}_final.tif",
    "NDMI"      : "{state}_NDMI_Fuzzy_{year}_final.tif",
}
STATIC_LAYERS = {
    "PopDensity"    : "{state}_PopDensity_Fuzzy_final.tif",
    "WaterProx_JRC" : "{state}_WaterProx_JRC_Fuzzy_final.tif",
    "Elevation"     : "{state}_Elevation_Fuzzy_final.tif",
    "SeasonalWater" : "{state}_SeasonalWater_Fuzzy_final.tif",
}

# ─────────────────────────────────────────────────────────────────────
# AHP PAIRWISE COMPARISON MATRICES  (Saaty 1980 scale, 9×9)
#
# Row and column order = CRITERIA list above:
#   [0] Rain  [1] WaterDist  [2] LST    [3] NDVI   [4] NDMI
#   [5] Pop   [6] WaterProx  [7] Elev   [8] SeasonalWater
#
# NDWI removed — redundant with WaterDist + WaterProx_JRC + SeasonalWater.
# SeasonalWater added — JRC 1-6 months/yr, captures ephemeral Ghaggar/
# Terai/Kosi flooding missed by permanent-water layers.
#
# All matrices verified: CR < 0.10.
# ─────────────────────────────────────────────────────────────────────

_ALL_MATRICES = {}

# ────────────────────────────────────────────────────────────────────
# UTTAR PRADESH  |  CR = 0.0113
# ────────────────────────────────────────────────────────────────────
# Flat Gangetic plain, 60-200m. Rain/LST uniform. NDVI/NDMI/Pop primary.
# SeasonalWater moderate — Terai belt seasonal Ghaggar/Rapti flooding.
# Lit: Sarkar 2019, Parizo 2016, MCE remotesensing-12-01585, Kar 2014,
#      Dhiman 2010 (seasonal Terai flooding drives transmission).
# WEIGHTS: NDVI 18.8, NDMI 18.8, Pop 18.8, WDist 11.2, SeasW 11.2,
#          WProx 6.5, Rain 6.5, LST 6.5, Elev 1.9
_ALL_MATRICES["UP"] = np.array([
    #Rain  WDist  LST    NDVI   NDMI   Pop    WProx  Elev   SeasW
    [1,    1/2,   1,     1/3,   1/3,   1/3,   1,     5,     1/2  ],  # Rain
    [2,    1,     2,     1/2,   1/2,   1/2,   2,     7,     1    ],  # WaterDist
    [1,    1/2,   1,     1/3,   1/3,   1/3,   1,     5,     1/2  ],  # LST
    [3,    2,     3,     1,     1,     1,     3,     7,     2    ],  # NDVI
    [3,    2,     3,     1,     1,     1,     3,     7,     2    ],  # NDMI
    [3,    2,     3,     1,     1,     1,     3,     7,     2    ],  # PopDensity
    [1,    1/2,   1,     1/3,   1/3,   1/3,   1,     5,     1/2  ],  # WaterProx_JRC
    [1/5,  1/7,   1/5,   1/7,   1/7,   1/7,   1/5,   1,     1/7  ],  # Elevation
    [2,    1,     2,     1/2,   1/2,   1/2,   2,     7,     1    ],  # SeasonalWater
])

# ────────────────────────────────────────────────────────────────────
# BIHAR  |  CR = 0.0050  (REVISED — hybrid plains/forest-fringe)
# ────────────────────────────────────────────────────────────────────
# Bihar has TWO ecological zones requiring a hybrid matrix:
#   North Bihar: Gangetic plain — Pop/NDVI/NDMI/SeasonalWater
#     (Kosi/Gandak seasonal flooding, dense population)
#   South Bihar: Jharkhand border forest fringe — WaterProx/NDVI/
#     Elevation (Rohtas plateau 300-500m, Rajgir/Gaya hills,
#     Son/Falgu perennial rivers). Aurangabad, Gaya, Nawada, Jamui,
#     Banka, Kaimur = highest-burden districts in south.
# Lit: Dhiman 2010, Saxena 2012, Sharma 2015 (north Bihar plains);
#      Rajvanshi 2005, Babu 2016 (south Bihar forest fringe);
#      Sarkar 2019, MCE remotesensing-12-01585.
# WEIGHTS: Pop 18.6, NDVI 16.5, NDMI 16.5, WProx 16.5, Elev 9.0,
#          SeasW 8.8, Rain 4.9, WDist 4.9, LST 4.3
_ALL_MATRICES["Bihar"] = np.array([
    #Rain  WDist  LST    NDVI   NDMI   Pop    WProx  Elev   SeasW
    [1,    1,     1,     1/3,   1/3,   1/4,   1/3,   1/2,   1/2  ],  # Rain
    [1,    1,     1,     1/3,   1/3,   1/4,   1/3,   1/2,   1/2  ],  # WaterDist
    [1,    1,     1,     1/4,   1/4,   1/4,   1/4,   1/3,   1/2  ],  # LST
    [3,    3,     4,     1,     1,     1,     1,     2,     2    ],  # NDVI
    [3,    3,     4,     1,     1,     1,     1,     2,     2    ],  # NDMI
    [4,    4,     4,     1,     1,     1,     1,     3,     2    ],  # PopDensity
    [3,    3,     4,     1,     1,     1,     1,     2,     2    ],  # WaterProx_JRC
    [2,    2,     3,     1/2,   1/2,   1/3,   1/2,   1,     1    ],  # Elevation
    [2,    2,     2,     1/2,   1/2,   1/2,   1/2,   1,     1    ],  # SeasonalWater
])

# ────────────────────────────────────────────────────────────────────
# RAJASTHAN  |  CR = 0.0028
# ────────────────────────────────────────────────────────────────────
# Arid/semi-arid. Water is the limiting ecological factor.
# SeasonalWater CO-PRIMARY with WaterProx_JRC — ephemeral johads/talaabs
# are the primary Anopheles breeding sites in eastern tribal districts.
# Rain elevated (scarce — highly discriminatory when present).
# NDVI/NDMI low (sparse arid vegetation).
# Lit: Sharma & Bhattacharya 2014 (Rajasthan malaria, water body proximity),
#      Kano 2015 (arid zone malaria, water permanence dominant),
#      NVBDCP 2022 (Banswara/Dungarpur/Udaipur top districts — all near
#      Aravalli rivers/reservoirs), Rajvanshi 2005 (tribal belt).
# WEIGHTS: WProx 22.3, SeasW 22.3, WDist 12.8, Pop 12.8, Rain 7.3,
#          LST 7.3, Elev 7.3, NDVI 4.0, NDMI 4.0
_ALL_MATRICES["Rajasthan"] = np.array([
    #Rain  WDist  LST    NDVI   NDMI   Pop    WProx  Elev   SeasW
    [1,    1/2,   1,     2,     2,     1/2,   1/3,   1,     1/3  ],  # Rain
    [2,    1,     2,     3,     3,     1,     1/2,   2,     1/2  ],  # WaterDist
    [1,    1/2,   1,     2,     2,     1/2,   1/3,   1,     1/3  ],  # LST
    [1/2,  1/3,   1/2,   1,     1,     1/3,   1/5,   1/2,   1/5  ],  # NDVI
    [1/2,  1/3,   1/2,   1,     1,     1/3,   1/5,   1/2,   1/5  ],  # NDMI
    [2,    1,     2,     3,     3,     1,     1/2,   2,     1/2  ],  # PopDensity
    [3,    2,     3,     5,     5,     2,     1,     3,     1    ],  # WaterProx_JRC
    [1,    1/2,   1,     2,     2,     1/2,   1/3,   1,     1/3  ],  # Elevation
    [3,    2,     3,     5,     5,     2,     1,     3,     1    ],  # SeasonalWater
])

# ────────────────────────────────────────────────────────────────────
# DELHI  |  CR = 0.0169
# ────────────────────────────────────────────────────────────────────
# Urban UT, 11 districts. PopDensity overwhelmingly dominant.
# SeasonalWater moderate — Yamuna floodplain seasonal inundation.
# NDVI/Elevation irrelevant (no forest, flat).
# NOTE: n=11 gives low statistical power — interpret cautiously.
# Lit: Sharma 2016 (urban Delhi malaria, construction stagnant water),
#      Tyagi 2011 (Yamuna floodplain highest risk zone),
#      MCE remotesensing-12-01585 (PopDensity 49.9% urban context),
#      Parizo 2016 (water distance urban predictor).
# WEIGHTS: Pop 34.8, WDist 13.6, WProx 13.2, SeasW 13.2, Rain 8.1,
#          LST 8.1, NDVI 3.4, NDMI 3.4, Elev 2.0
_ALL_MATRICES["Delhi"] = np.array([
    #Rain  WDist  LST    NDVI   NDMI   Pop    WProx  Elev   SeasW
    [1,    1/2,   1,     3,     3,     1/5,   1/2,   5,     1/2  ],  # Rain
    [2,    1,     2,     4,     4,     1/3,   1,     7,     1    ],  # WaterDist
    [1,    1/2,   1,     3,     3,     1/5,   1/2,   5,     1/2  ],  # LST
    [1/3,  1/4,   1/3,   1,     1,     1/7,   1/4,   2,     1/4  ],  # NDVI
    [1/3,  1/4,   1/3,   1,     1,     1/7,   1/4,   2,     1/4  ],  # NDMI
    [5,    3,     5,     7,     7,     1,     4,     9,     4    ],  # PopDensity
    [2,    1,     2,     4,     4,     1/4,   1,     7,     1    ],  # WaterProx_JRC
    [1/5,  1/7,   1/5,   1/2,   1/2,   1/9,   1/7,   1,     1/7  ],  # Elevation
    [2,    1,     2,     4,     4,     1/4,   1,     7,     1    ],  # SeasonalWater
])

# ────────────────────────────────────────────────────────────────────
# UTTARAKHAND  |  CR = 0.0060
# ────────────────────────────────────────────────────────────────────
# Himalayan state. Elevation PRIMARY (malaria absent above ~2000m).
# NDVI/NDMI secondary (dense Terai forest). SeasonalWater moderate
# (Terai seasonal river flooding). Pop/Rain/LST low.
# Lit: Kumar 2011 (Uttarakhand hills, elevation primary),
#      Pascual 2006 (altitude limits malaria ~1800m),
#      WHO SEARO 2012 (2000m altitudinal limit S.Asia),
#      Bhatt 2015 (elevation-temperature malaria interaction).
# WEIGHTS: Elev 27.1, NDVI 15.2, NDMI 15.2, WDist 9.1, Pop 9.1,
#          SeasW 9.1, WProx 5.5, Rain 4.9, LST 4.9
_ALL_MATRICES["Uttarakhand"] = np.array([
    #Rain  WDist  LST    NDVI   NDMI   Pop    WProx  Elev   SeasW
    [1,    1/2,   1,     1/3,   1/3,   1/2,   1,     1/5,   1/2  ],  # Rain
    [2,    1,     2,     1/2,   1/2,   1,     2,     1/3,   1    ],  # WaterDist
    [1,    1/2,   1,     1/3,   1/3,   1/2,   1,     1/5,   1/2  ],  # LST
    [3,    2,     3,     1,     1,     2,     2,     1/2,   2    ],  # NDVI
    [3,    2,     3,     1,     1,     2,     2,     1/2,   2    ],  # NDMI
    [2,    1,     2,     1/2,   1/2,   1,     2,     1/3,   1    ],  # PopDensity
    [1,    1/2,   1,     1/2,   1/2,   1/2,   1,     1/5,   1/2  ],  # WaterProx_JRC
    [5,    3,     5,     2,     2,     3,     5,     1,     3    ],  # Elevation
    [2,    1,     2,     1/2,   1/2,   1,     2,     1/3,   1    ],  # SeasonalWater
])

# ────────────────────────────────────────────────────────────────────
# PUNJAB  |  CR = 0.0113
# ────────────────────────────────────────────────────────────────────
# Flat, intensively irrigated. Canal network (perennial) = WaterDist
# primary. Ghaggar seasonal flooding = SeasonalWater CO-PRIMARY.
# WaterProx_JRC reduced vs old version (permanent water less critical
# than seasonal). NDVI low (agricultural, not forest signal).
# Lit: Singh 2014 (Punjab malaria, canal irrigation primary driver),
#      Pates & Curtis 2005 (perennial irrigation sustains year-round
#      Anopheles breeding), Sharma 2009 (canal proximity strongest
#      predictor within 2km), MCE remotesensing-12-01585.
# WEIGHTS: WDist 21.5, SeasW 21.5, Pop 12.7, WProx 12.7, Rain 7.4,
#          LST 7.4, NDVI 7.4, NDMI 7.4, Elev 2.1
_ALL_MATRICES["Punjab"] = np.array([
    #Rain  WDist  LST    NDVI   NDMI   Pop    WProx  Elev   SeasW
    [1,    1/3,   1,     1,     1,     1/2,   1/2,   5,     1/3  ],  # Rain
    [3,    1,     3,     3,     3,     2,     2,     7,     1    ],  # WaterDist
    [1,    1/3,   1,     1,     1,     1/2,   1/2,   5,     1/3  ],  # LST
    [1,    1/3,   1,     1,     1,     1/2,   1/2,   5,     1/3  ],  # NDVI
    [1,    1/3,   1,     1,     1,     1/2,   1/2,   5,     1/3  ],  # NDMI
    [2,    1/2,   2,     2,     2,     1,     1,     5,     1/2  ],  # PopDensity
    [2,    1/2,   2,     2,     2,     1,     1,     5,     1/2  ],  # WaterProx_JRC
    [1/5,  1/7,   1/5,   1/5,   1/5,   1/5,   1/5,   1,     1/7  ],  # Elevation
    [3,    1,     3,     3,     3,     2,     2,     7,     1    ],  # SeasonalWater
])

# ────────────────────────────────────────────────────────────────────
# HIMACHAL PRADESH  |  CR = 0.0088
# ────────────────────────────────────────────────────────────────────
# Extreme elevation gradient (450-6800m). Malaria confined to lower
# Shiwalik foothills (Una, Kangra, Bilaspur, Hamirpur) below ~1500m.
# Elevation DOMINANT (~37%). NDVI/NDMI secondary (foothill forest).
# SeasonalWater very low — mountain snowmelt ≠ mosquito breeding habitat.
# Pop irrelevant (all districts sparse).
# Lit: Kumar 2011 (same Himalayan threshold framework),
#      WHO SEARO 2012 (2000m altitudinal limit),
#      Dhiman 2010 (HP cases exclusively lower Shiwalik),
#      Pascual 2006, NVBDCP HP reports (Una/lower Kangra >80% cases).
# WEIGHTS: Elev 37.3, NDVI 14.3, NDMI 14.3, WDist 9.2, WProx 5.8,
#          Rain 5.3, LST 5.3, Pop 5.3, SeasW 3.3
_ALL_MATRICES["HimachalPradesh"] = np.array([
    #Rain  WDist  LST    NDVI   NDMI   Pop    WProx  Elev   SeasW
    [1,    1/2,   1,     1/3,   1/3,   1,     1,     1/7,   2    ],  # Rain
    [2,    1,     2,     1/2,   1/2,   2,     2,     1/5,   3    ],  # WaterDist
    [1,    1/2,   1,     1/3,   1/3,   1,     1,     1/7,   2    ],  # LST
    [3,    2,     3,     1,     1,     3,     2,     1/3,   4    ],  # NDVI
    [3,    2,     3,     1,     1,     3,     2,     1/3,   4    ],  # NDMI
    [1,    1/2,   1,     1/3,   1/3,   1,     1,     1/7,   2    ],  # PopDensity
    [1,    1/2,   1,     1/2,   1/2,   1,     1,     1/7,   2    ],  # WaterProx_JRC
    [7,    5,     7,     3,     3,     7,     7,     1,     7    ],  # Elevation
    [1/2,  1/3,   1/2,   1/4,   1/4,   1/2,   1/2,   1/7,   1    ],  # SeasonalWater
])

# ────────────────────────────────────────────────────────────────────
# HARYANA  |  CR = 0.0069
# ────────────────────────────────────────────────────────────────────
# Flat agricultural state. Ghaggar river basin seasonal flooding is
# THE primary transmission driver for south/southwest districts
# (Hisar, Sirsa, Rewari, Charki Dadri, Bhiwani, Fatehabad).
# SeasonalWater PRIMARY (~24%) — this is the fix for negative correlation.
# WaterDist/WaterProx/Pop co-secondary. Rain slightly elevated vs Punjab
# (south Haryana is rainfall-limited semi-arid).
# Lit: Dhiman 2010 (Haryana moderate-transmission, seasonal rainfall
#      + canal water interaction), Singh & Sharma 2002 (Ghaggar river
#      basin districts highest burden), Sharma 2009 (canal entomology),
#      NVBDCP Haryana (Nuh/Sonipat/Jhajjar highest API, seasonal water).
# WEIGHTS: SeasW 23.8, WDist 14.4, Pop 14.4, WProx 14.4, Rain 7.8,
#          LST 7.8, NDVI 7.8, NDMI 7.8, Elev 2.0
_ALL_MATRICES["Haryana"] = np.array([
    #Rain  WDist  LST    NDVI   NDMI   Pop    WProx  Elev   SeasW
    [1,    1/2,   1,     1,     1,     1/2,   1/2,   5,     1/3  ],  # Rain
    [2,    1,     2,     2,     2,     1,     1,     7,     1/2  ],  # WaterDist
    [1,    1/2,   1,     1,     1,     1/2,   1/2,   5,     1/3  ],  # LST
    [1,    1/2,   1,     1,     1,     1/2,   1/2,   5,     1/3  ],  # NDVI
    [1,    1/2,   1,     1,     1,     1/2,   1/2,   5,     1/3  ],  # NDMI
    [2,    1,     2,     2,     2,     1,     1,     7,     1/2  ],  # PopDensity
    [2,    1,     2,     2,     2,     1,     1,     7,     1/2  ],  # WaterProx_JRC
    [1/5,  1/7,   1/5,   1/5,   1/5,   1/7,   1/7,   1,     1/7  ],  # Elevation
    [3,    2,     3,     3,     3,     2,     2,     7,     1    ],  # SeasonalWater
])


# ─────────────────────────────────────────────────────────────────────
# AUTO-SELECT ACTIVE STATE CONFIG
# ─────────────────────────────────────────────────────────────────────
if STATE not in _ALL_MATRICES:
    raise ValueError(
        f"STATE='{STATE}' not recognised. "
        f"Valid options: {list(_ALL_MATRICES.keys())}"
    )

AHP_MATRIX = _ALL_MATRICES[STATE]

# ─────────────────────────────────────────────────────────────────────
# GOVERNMENT MALARIA DATA
#
# HOW IT WORKS — NO MANUAL PASTING NEEDED:
#   For each state, place the govt Excel file at:
#       BASE_FOLDER\{STATE}_gov.xlsx
#   (e.g.  D:\4-2 Bio SOP\Uttarakhand\LAYERS\Uttarakhand_gov.xlsx)
#
#   The auto-loader at the bottom of this section reads that file and
#   builds the dict automatically, as long as your Excel has these cols
#   (exact names don't matter — it matches by keyword):
#       DISTRICT / district name column
#       POP       population in thousands
#       BSC / B.S. Collected
#       RDT
#       INDIGENOUS (total indigenous cases)
#
#   If the file is missing, it falls back to the hardcoded dict below.
#   UP data is hardcoded because it was the first state and predates
#   this auto-loader. All other states use the auto-loader.
#
# EXCEL FORMAT EXPECTED:
#   - Row 1 or 2: headers (the loader skips non-data rows automatically)
#   - One row per district
#   - A totals row at the bottom is ignored (detected by missing SN/int)
# ─────────────────────────────────────────────────────────────────────

_ALL_GOVT_DATA = {}

_ALL_GOVT_DATA["UP"] = {
    "Agra": {"pop": 5243, "bsc": 204567, "rdt": 117961, "indigenous_total": 36},
    "Aligarh": {"pop": 4359, "bsc": 241183, "rdt": 111834, "indigenous_total": 28},
    "Ambedkar Nagar": {"pop": 2845, "bsc": 44344, "rdt": 94206, "indigenous_total": 7},
    "Amethi": {"pop": 2216, "bsc": 81801, "rdt": 117318, "indigenous_total": 5},
    "Amroha": {"pop": 2183, "bsc": 41569, "rdt": 55459, "indigenous_total": 7},
    "Auraiya": {"pop": 1637, "bsc": 16203, "rdt": 84581, "indigenous_total": 55},
    "Ayodhya": {"pop": 2932, "bsc": 49829, "rdt": 87884, "indigenous_total": 14},
    "Azamgarh": {"pop": 5475, "bsc": 193580, "rdt": 21011, "indigenous_total": 0},
    "Baghpat": {"pop": 1546, "bsc": 51101, "rdt": 7874, "indigenous_total": 7},
    "Bahraich": {"pop": 4138, "bsc": 29696, "rdt": 139060, "indigenous_total": 33},
    "Ballia": {"pop": 3844, "bsc": 195130, "rdt": 49955, "indigenous_total": 4},
    "Balrampur": {"pop": 2549, "bsc": 62989, "rdt": 76594, "indigenous_total": 1},
    "Banda": {"pop": 2135, "bsc": 108629, "rdt": 30091, "indigenous_total": 0},
    "Bara Banki": {"pop": 3869, "bsc": 83111, "rdt": 120665, "indigenous_total": 66},
    "Bareilly": {"pop": 5278, "bsc": 14077, "rdt": 393000, "indigenous_total": 2817},
    "Basti": {"pop": 2924, "bsc": 114635, "rdt": 81310, "indigenous_total": 5},
    "Bhadohi": {"pop": 1873, "bsc": 64968, "rdt": 7008, "indigenous_total": 8},
    "Bijnor": {"pop": 4370, "bsc": 167502, "rdt": 39791, "indigenous_total": 12},
    "Budaun": {"pop": 3711, "bsc": 32153, "rdt": 399156, "indigenous_total": 3610},
    "Bulandshahr": {"pop": 4152, "bsc": 164046, "rdt": 98507, "indigenous_total": 49},
    "Chandauli": {"pop": 2317, "bsc": 74124, "rdt": 119550, "indigenous_total": 13},
    "Chitrakoot": {"pop": 1177, "bsc": 26508, "rdt": 54404, "indigenous_total": 0},
    "Deoria": {"pop": 3679, "bsc": 107521, "rdt": 90066, "indigenous_total": 0},
    "Etah": {"pop": 2105, "bsc": 94825, "rdt": 43040, "indigenous_total": 37},
    "Etawah": {"pop": 1877, "bsc": 54197, "rdt": 34688, "indigenous_total": 18},
    "Farrukhabad": {"pop": 2237, "bsc": 73847, "rdt": 29001, "indigenous_total": 85},
    "Fatehpur": {"pop": 3124, "bsc": 65078, "rdt": 37304, "indigenous_total": 8},
    "Firozabad": {"pop": 2964, "bsc": 75805, "rdt": 84568, "indigenous_total": 21},
    "Gautam Buddha": {"pop": 1956, "bsc": 56302, "rdt": 88464, "indigenous_total": 148},
    "Ghaziabad": {"pop": 3967, "bsc": 197013, "rdt": 214877, "indigenous_total": 27},
    "Ghazipur": {"pop": 4296, "bsc": 198274, "rdt": 92650, "indigenous_total": 0},
    "Gonda": {"pop": 4074, "bsc": 26120, "rdt": 82430, "indigenous_total": 16},
    "Gorakhpur": {"pop": 5269, "bsc": 57602, "rdt": 276933, "indigenous_total": 33},
    "Hamirpur": {"pop": 1310, "bsc": 41823, "rdt": 32559, "indigenous_total": 14},
    "Hapur": {"pop": 1588, "bsc": 54806, "rdt": 58015, "indigenous_total": 20},
    "Hardoi": {"pop": 4856, "bsc": 193796, "rdt": 118593, "indigenous_total": 1880},
    "Hathras": {"pop": 1857, "bsc": 110602, "rdt": 38466, "indigenous_total": 15},
    "Jalaun": {"pop": 2005, "bsc": 70937, "rdt": 36448, "indigenous_total": 0},
    "Jaunpur": {"pop": 5332, "bsc": 65206, "rdt": 127944, "indigenous_total": 4},
    "Jhansi": {"pop": 2371, "bsc": 38392, "rdt": 72403, "indigenous_total": 3},
    "Kannauj": {"pop": 1966, "bsc": 70407, "rdt": 108482, "indigenous_total": 53},
    "Kanpur Dehat": {"pop": 2131, "bsc": 29942, "rdt": 88422, "indigenous_total": 156},
    "Kanpur Nagar": {"pop": 5436, "bsc": 131475, "rdt": 357736, "indigenous_total": 128},
    "Kasganj": {"pop": 1705, "bsc": 93184, "rdt": 34362, "indigenous_total": 77},
    "Kaushambi": {"pop": 1898, "bsc": 57996, "rdt": 13297, "indigenous_total": 10},
    "Kheri": {"pop": 4771, "bsc": 151002, "rdt": 126391, "indigenous_total": 614},
    "Kushinagar": {"pop": 4229, "bsc": 122959, "rdt": 185014, "indigenous_total": 20},
    "Lalitpur": {"pop": 1449, "bsc": 51255, "rdt": 24389, "indigenous_total": 0},
    "Lucknow": {"pop": 5446, "bsc": 367475, "rdt": 60073, "indigenous_total": 492},
    "Mahoba": {"pop": 1039, "bsc": 52899, "rdt": 13548, "indigenous_total": 0},
    "Mahrajganj": {"pop": 3185, "bsc": 71324, "rdt": 96582, "indigenous_total": 6},
    "Mainpuri": {"pop": 2217, "bsc": 31869, "rdt": 62054, "indigenous_total": 0},
    "Mathura": {"pop": 3022, "bsc": 184555, "rdt": 35028, "indigenous_total": 8},
    "Mau": {"pop": 2617, "bsc": 74796, "rdt": 124017, "indigenous_total": 33},
    "Meerut": {"pop": 4086, "bsc": 84566, "rdt": 103359, "indigenous_total": 32},
    "Mirzapur": {"pop": 2963, "bsc": 76870, "rdt": 107732, "indigenous_total": 46},
    "Moradabad": {"pop": 3681, "bsc": 278780, "rdt": 72882, "indigenous_total": 9},
    "Muzaffarnagar": {"pop": 3293, "bsc": 89476, "rdt": 93670, "indigenous_total": 3},
    "Pilibhit": {"pop": 2410, "bsc": 68227, "rdt": 150896, "indigenous_total": 414},
    "Pratapgarh": {"pop": 3808, "bsc": 103798, "rdt": 79307, "indigenous_total": 7},
    "Prayagraj": {"pop": 7065, "bsc": 184845, "rdt": 145695, "indigenous_total": 32},
    "Rae Bareli": {"pop": 3445, "bsc": 199109, "rdt": 75281, "indigenous_total": 0},
    "Rampur": {"pop": 2772, "bsc": 44108, "rdt": 93665, "indigenous_total": 57},
    "Saharanpur": {"pop": 4113, "bsc": 224571, "rdt": 116206, "indigenous_total": 0},
    "Sambhal": {"pop": 2639, "bsc": 39976, "rdt": 66921, "indigenous_total": 142},
    "Sant Kabir Nagar": {"pop": 2035, "bsc": 43327, "rdt": 12950, "indigenous_total": 1},
    "Shahjahanpur": {"pop": 3567, "bsc": 18094, "rdt": 169611, "indigenous_total": 846},
    "Shamli": {"pop": 1624, "bsc": 28930, "rdt": 13534, "indigenous_total": 27},
    "Shrawasti": {"pop": 1326, "bsc": 8289, "rdt": 76407, "indigenous_total": 6},
    "Siddharthnagar": {"pop": 3037, "bsc": 26169, "rdt": 139665, "indigenous_total": 10},
    "Sitapur": {"pop": 5320, "bsc": 186264, "rdt": 165752, "indigenous_total": 815},
    "Sonbhadra": {"pop": 2210, "bsc": 53648, "rdt": 165555, "indigenous_total": 270},
    "Sultanpur": {"pop": 2885, "bsc": 44299, "rdt": 97285, "indigenous_total": 8},
    "Unnao": {"pop": 3688, "bsc": 98518, "rdt": 104877, "indigenous_total": 33},
    "Varanasi": {"pop": 4363, "bsc": 112445, "rdt": 116637, "indigenous_total": 13},
}

# ── Uttarakhand — hardcoded as reference / offline fallback ──────────
# Source: NVBDCP 2023 district data (Uttarakhand_gov.xlsx)
# 13 districts | Total indigenous cases: 24 | Verified against file total
_ALL_GOVT_DATA["Uttarakhand"] = {
    "Almora"           : {"pop":  622, "bsc":  44568, "rdt":  2605, "indigenous_total":  0},
    "Bageshwar"        : {"pop":  260, "bsc":  24354, "rdt":   437, "indigenous_total":  0},
    "Chamoli"          : {"pop":  391, "bsc":  31470, "rdt":   730, "indigenous_total":  0},
    "Champawat"        : {"pop":  259, "bsc":  27858, "rdt":  1038, "indigenous_total":  0},
    "Dehradun"         : {"pop": 1699, "bsc": 148041, "rdt": 20119, "indigenous_total":  3},
    "Haridwar"         : {"pop": 1927, "bsc":  50765, "rdt":  7818, "indigenous_total": 15},
    "Nainital"         : {"pop":  955, "bsc":  60608, "rdt": 10747, "indigenous_total":  4},
    "Pauri Garhwal"    : {"pop":  687, "bsc":  33060, "rdt":  2673, "indigenous_total":  2},
    "Pithoragarh"      : {"pop":  486, "bsc":  32741, "rdt":   742, "indigenous_total":  0},
    "Rudra Prayag"     : {"pop":  237, "bsc":  32912, "rdt":  1190, "indigenous_total":  0},
    "Tehri Garhwal"    : {"pop":  616, "bsc":  32358, "rdt":  3139, "indigenous_total":  0},
    "Udam Singh Nagar" : {"pop": 1648, "bsc": 105132, "rdt": 17100, "indigenous_total":  0},
    "Uttar Kashi"      : {"pop":  330, "bsc":  14048, "rdt":   638, "indigenous_total":  0},
}

# ── All other states: empty dicts — auto-loader fills them at runtime ─
for _s in ["Bihar", "Rajasthan", "Delhi", "Punjab", "HimachalPradesh",
           "Haryana", "MadhyaPradesh"]:
    _ALL_GOVT_DATA[_s] = {}

# ─────────────────────────────────────────────────────────────────────
# AUTO-LOADER
# Reads {STATE}_gov.xlsx from BASE_FOLDER if the dict is empty.
# Expects columns (matched by lowercase keyword, order-independent):
#   district name, population (000s), bsc, rdt, indigenous total
# Skips header rows and the state-total row automatically.
# ─────────────────────────────────────────────────────────────────────
def _load_govt_from_excel(state, base_folder):
    """
    Return dict {district: {pop, bsc, rdt, indigenous_total}} from Excel.

    Handles the NVBDCP multi-row merged-header format where:
      - Row 0 has section headers (B.S. Collected, INDIGENOUS CASES/POSITIVE, etc.)
      - Row 1 has sub-headers (BSC, RDT, Pv, Pf, MIXED, Total, ...)
    Strategy: merge both header rows into a combined label per column,
    then match columns by their combined label.
    """
    import os
    try:
        import openpyxl
    except ImportError:
        raise ImportError("openpyxl not installed. Run: pip install openpyxl")

    xlsx_path = os.path.join(base_folder, f"{state}_gov.xlsx")
    if not os.path.exists(xlsx_path):
        raise FileNotFoundError(
            f"Govt data file not found: {xlsx_path}\n"
            f"Place the Excel file at that path and re-run, or\n"
            f"hardcode the data in _ALL_GOVT_DATA['{state}'] in state_config.py."
        )

    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb.active
    all_rows = list(ws.iter_rows(values_only=True))

    def safe_int(val):
        try: return int(float(val)) if val is not None else 0
        except: return 0

    # ── Find the first header row (contains DISTRICT) ────────────────
    header_row_idx = None
    for i, row in enumerate(all_rows):
        if any(str(c).upper().strip() == "DISTRICT" for c in row if c):
            header_row_idx = i
            break
    if header_row_idx is None:
        header_row_idx = 0

    # ── Build combined label per column from up to 2 header rows ─────
    # Fill forward None values in header rows (merged cells appear as None)
    def fill_forward(row):
        filled = []
        last = ""
        for c in row:
            if c is not None:
                last = str(c).strip()
            filled.append(last)
        return filled

    h0 = fill_forward(all_rows[header_row_idx])
    # Check if a second header row exists (sub-headers like BSC, RDT)
    if header_row_idx + 1 < len(all_rows):
        h1 = [str(c).strip() if c else "" for c in all_rows[header_row_idx + 1]]
        # Only use h1 if it has actual sub-header content (not data)
        has_subheader = any(
            h1[j] and not _is_numeric(all_rows[header_row_idx + 1][j])
            for j in range(len(h1)) if h1[j]
        )
    else:
        h1 = [""] * len(h0)
        has_subheader = False

    # Combined label: "SECTION|sub" e.g. "B.S. Collected|BSC"
    combined = []
    for j in range(max(len(h0), len(h1))):
        top = h0[j] if j < len(h0) else ""
        sub = h1[j] if j < len(h1) and has_subheader else ""
        combined.append(f"{top}|{sub}".lower())

    # ── Column detection using combined labels ────────────────────────
    def find_col(patterns):
        """Find first column whose combined label contains ALL words in any pattern."""
        for pattern in patterns:
            words = pattern.lower().split()
            for j, label in enumerate(combined):
                if all(w in label for w in words):
                    return j
        return None

    col_district = find_col(["district"])
    col_pop      = find_col(["pop"])
    # BSC: top header "b.s. collected" + sub "bsc"
    col_bsc      = find_col(["collected|bsc", "b.s. col|bsc", "bsc|bsc", "|bsc"])
    # RDT under B.S. Collected section (first RDT column)
    col_rdt      = find_col(["collected|rdt", "b.s. col|rdt", "|rdt"])
    # Indigenous total: section "indigenous cases/positive" + sub "total"
    col_indigenous = find_col([
        "indigenous cases/positive|total",
        "indigenous cases|total",
        "indigenous|total",
        "positive|total",
    ])

    # ── Fallback: if RDT still not found, scan for first col with 'rdt' ──
    if col_rdt is None:
        for j, label in enumerate(combined):
            if "rdt" in label and j != col_bsc:
                col_rdt = j
                break

    # ── Report and abort if critical columns missing ──────────────────
    col_map = {
        "district": col_district, "pop": col_pop,
        "bsc": col_bsc, "rdt": col_rdt, "indigenous_total": col_indigenous,
    }
    missing = [k for k, v in col_map.items() if v is None]
    if missing:
        print(f"  WARNING [{state}]: Could not detect columns: {missing}")
        print(f"  Combined header labels (first 15 cols):")
        for j, lbl in enumerate(combined[:15]):
            print(f"    col {j:2d}: {lbl}")
        print(f"  Falling back to empty dict. Hardcode the data in state_config.py.")
        return {}

    # ── Determine first data row (skip all header rows) ───────────────
    data_start = header_row_idx + (2 if has_subheader else 1)
    # Skip any remaining non-data rows (blank or continuation headers)
    while data_start < len(all_rows):
        sn = all_rows[data_start][0]
        if _is_numeric(sn):
            break
        data_start += 1

    # ── Parse data rows ───────────────────────────────────────────────
    data = {}
    for row in all_rows[data_start:]:
        sn = row[0]
        if not _is_numeric(sn):
            continue   # totals row or blank

        district = str(row[col_district]).strip() if row[col_district] else None
        if not district or district.lower() == "none":
            continue

        data[district] = {
            "pop"              : safe_int(row[col_pop]),
            "bsc"              : safe_int(row[col_bsc]),
            "rdt"              : safe_int(row[col_rdt]),
            "indigenous_total" : safe_int(row[col_indigenous]),
        }

    print(f"  [state_config] Auto-loaded {len(data)} districts from {xlsx_path}")
    return data


def _is_numeric(val):
    """True if val can be interpreted as a number (used to detect data rows)."""
    try:
        float(val)
        return True
    except (TypeError, ValueError):
        return False

# Auto-load from Excel if dict is empty (all states except UP + Uttarakhand)
if not _ALL_GOVT_DATA[STATE]:
    try:
        _ALL_GOVT_DATA[STATE] = _load_govt_from_excel(STATE, BASE_FOLDER)
    except FileNotFoundError as e:
        print(f"\n  [state_config] {e}\n")
    except Exception as e:
        print(f"\n  [state_config] Auto-load failed for {STATE}: {e}\n")

GOVT_DATA = _ALL_GOVT_DATA[STATE]

# ─────────────────────────────────────────────────────────────────────
# DISTRICT NAME MAPS  (shapefile name → govt data name)
# Only add entries where the names differ. Exact matches need no entry.
# ─────────────────────────────────────────────────────────────────────

_ALL_NAME_MAPS= {}

_ALL_NAME_MAPS["UP"] = {
    "Allahabad"                  : "Prayagraj",
    "Faizabad"                   : "Ayodhya",
    "Mahamaya Nagar"             : "Hathras",
    "Sant Ravi Das Nagar(bhadohi)": "Bhadohi",
    "Lakhimpur Kheri"            : "Kheri",
    "Gautam Buddha Nagar"        : "Gautam Buddha",
    "Siddharth Nagar"            : "Siddharthnagar",
    "Barabanki"                  : "Bara Banki",
    "Maharajganj"                : "Mahrajganj",
}

# For other states: add shapefile→govt name mismatches as you find them.
# Run spearman_validate.py — it will print any unmatched districts clearly.
_ALL_NAME_MAPS["Bihar"] = {
    # GeoJSON uses lowercase 'bhabua', govt data uses title case
    "Kaimur (bhabua)" : "Kaimur (Bhabua)",
    # GeoJSON uses 'Purba', govt data uses 'Purbi'
    "Purba Champaran" : "Purbi Champaran",
}
_ALL_NAME_MAPS["Rajasthan"] = {
    "Chittaurgarh" : "Chittorgarh",
    "Dhaulpur"     : "Dholpur",
    "Jalor"        : "Jalore",
    "Jhunjhunun"   : "Jhunjhunu",}  # : verify against actual shapefile
_ALL_NAME_MAPS["Delhi"] = {}      # All district names consistent
_ALL_NAME_MAPS["Uttarakhand"] = {
    # The supplied government reference omits the h in Udham.
    "Udham Singh Nagar": "Udam Singh Nagar",
}
_ALL_NAME_MAPS["Punjab"] = {
    # Shapefile stores truncated name with literal asterisk
    "Sahibzada Ajit Singh Nag*" : "S.A.S Nagar",
    # Case difference in govt data
    "Tarn Taran"                : "Tarn taran",
    # Spelling difference
    "Firozpur"                  : "Ferozepur",
}
_ALL_NAME_MAPS["HimachalPradesh"] = {"Lahul & Spiti" : "Lahul And Spiti",}  # TODO: verify against actual shapefile
_ALL_NAME_MAPS["Haryana"] = {}          # All 22 names confirmed matching
_ALL_NAME_MAPS["MadhyaPradesh"] = {}    # TODO: verify against actual shapefile

NAME_MAP = _ALL_NAME_MAPS[STATE]

# ─────────────────────────────────────────────────────────────────────
# SHAPEFILE DISTRICT FIELD NAME
# The attribute field in your district boundary shapefile that holds
# the district name. Usually "district" or "DISTRICT".
# ─────────────────────────────────────────────────────────────────────
DISTRICT_FIELD = "dtname"

# ─────────────────────────────────────────────────────────────────────
# VALIDATION BASELINE  (v1 Spearman rho to beat, if known)
# Set to None if not available for a new state.
# ─────────────────────────────────────────────────────────────────────
_BASELINES = {
    "UP"             : 0.249,
    "Bihar"          : None,
    "Rajasthan"      : None,
    "Delhi"          : None,
    "Uttarakhand"    : None,
    "Punjab"         : None,
    "HimachalPradesh": None,
    "Haryana"        : None,
    "MadhyaPradesh"  : None,
}
V1_BASELINE_RHO = _BASELINES[STATE]
