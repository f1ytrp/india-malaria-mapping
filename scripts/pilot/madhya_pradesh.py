"""MP-MODEL version 1: settings of the Madhya Pradesh malaria pilot.

User decision, 15 November 2026 (docs/planning/DECISIONS.md): version 1 uses the
approved Jharkhand method without change (docs/methods/jharkhand_malaria_method.md:
same criteria, functions, AHP weights and test plan). Candidates: OLD and C+ only.
C- is dropped (in Jharkhand it ranked the districts exactly like C+).

This file holds settings only. jharkhand.use('MadhyaPradesh') copies them over
the Jharkhand settings. Build:

  /usr/bin/python scripts/pilot/jharkhand.py build --state MadhyaPradesh
"""
import jharkhand as jh

STATE = 'MadhyaPradesh'
NAME = 'Madhya Pradesh'
SLICE = 'MP-MODEL'
EXPORTS = jh.ROOT / 'exports' / 'gee-exports' / 'MadhyaPradesh'
DISTRICTS = 50                 # polygons of output.shp; Agar Malwa, Niwari and Mauganj are inside their parent
AREA_KM2 = 308252              # official state area
VERSION_NOTE = 'Jharkhand weights, not justified for Madhya Pradesh (version 1)'
ADDED_UNITS = True             # GEO-01 crosswalk: Agar Malwa > Shajapur, Niwari > Tikamgarh, Mauganj (2024 only) > Rewa
HOTSPOTS = ()                  # the Jharkhand hotspot check does not apply
CANDIDATES = {'OLD': jh.OLD, 'C+': jh.C_PLUS}

PUBLISH = {
    'group': 'State models - Madhya Pradesh malaria (version 1: Jharkhand weights, not justified for Madhya Pradesh)',
    'title': 'Madhya Pradesh v1',
    'outline': 'Madhya Pradesh | district outlines (stay on top of the score layers)',
    'method': 'docs/methods/jharkhand_malaria_method.md, used without change for Madhya Pradesh version 1 '
              '(user decision, 15 November 2026, docs/planning/DECISIONS.md)',
    'limits': [
        'Limit: the criteria, functions and weights are the Jharkhand ones. No paper was read for Madhya Pradesh. '
        'They are not justified for Madhya Pradesh. A version 2 with its own weights is planned.',
        'Limit: 50 districts. Read the interval beside each correlation.',
        'Limit: four of the nine layers (NDVI, NDMI, WaterDist, SeasonalWater) are not exact copies of the earlier '
        'Bihar method. The "old method" is a reconstruction, not a replay.',
        'Limit: NDVI and NDMI are MODIS calendar-year means. They may differ from what the older models used.',
        'Limit: NCVBDC counts depend on testing effort and reporting. Read the slide rate beside the API.',
        'Limit: three polygons hold added reporting units (Agar Malwa in Shajapur, Niwari in Tikamgarh, and '
        'Mauganj in Rewa in 2024 only). Their cases, tests and population are added. Narmadapuram is the polygon '
        'Hoshangabad.',
        'Limit: the 2025 population denominator and case definition follow the MAL-2025 notes.',
        'Limit: WorldPop R2025A is an alpha release. Its district totals are compared with the NCVBDC population '
        'in population_check_worldpop.csv (no denominator was changed).',
    ],
}
