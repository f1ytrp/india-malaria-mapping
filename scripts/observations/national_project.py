"""National district malaria map: layer builder and PNG exports for the unified QGIS atlas.

Inputs (read only): the checked observation layers of the mapped states
  maps/interactive/<state>-malaria-observations.geojson (10 shared states), maps/interactive/ne/, older/, wb/, rest/, ap/.
Output:
  maps/interactive/national/india-district-malaria.geojson   all map units in one file (outlines simplified by
      5e-4 degree for display, coordinates rounded to 5 decimals; every attribute value copied unchanged)
  maps/demonstration/india-district-malaria-<year>-<total-cases|api>.png   2023 and 2025 exports
The group "District malaria 2022-2025, all mapped states (choose one)" holds total cases and API for
2025, 2024, 2023, 2022 in a mutually exclusive subgroup; the class breaks are pooled over all states and the
four years (build_malaria_layers.breaks), so colours compare across states. States not yet mapped show plain grey.
All four years are shown for every state. Layer and style code is imported by scripts/build_qgis_atlas.py;
this script writes no separate .qgz project.

  /usr/bin/python scripts/observations/national_project.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts' / 'observations'))
sys.path.insert(0, str(ROOT / 'scripts' / 'multi-state'))

from shapely.geometry import mapping, shape  # noqa: E402

INTERACTIVE = ROOT / 'maps/interactive'
SOURCES = sorted(INTERACTIVE.glob('*-malaria-observations.geojson')) + sorted(
    p for folder in ('ne', 'older', 'wb', 'rest', 'ap') for p in (INTERACTIVE / folder).glob('*-malaria-observations.geojson'))
OUT_DIR = INTERACTIVE / 'national'
COMBINED = OUT_DIR / 'india-district-malaria.geojson'
STATES_LAYER = INTERACTIVE / 'india-reported-cases.geojson'
NATIONAL_GROUP = 'District malaria 2022-2025, all mapped states (choose one)'
NATIONAL_MEASURES_GROUP = 'Measure (choose one layer)'
YEARS = (2025, 2024, 2023, 2022)
MEASURES = (('total_cases', 'Total cases (indigenous + imported)', 'total-cases'),
            ('api', 'API, total cases per 1,000 population', 'api'))
TOLERANCE = 5e-4
OUTLINES = BACKGROUND = NO_REPORTING = None
NO_REPORTING_NAME = 'No NCVBDC reporting units'


def round_coords(obj, digits=5):
    if isinstance(obj, (list, tuple)):
        return [round_coords(o, digits) for o in obj]
    return round(obj, digits) if isinstance(obj, float) else obj


# Shared states (the 10 first observation states; their layers are read only, several are hashed by the V2 freeze).
# output.shp has polygons for districts created after 2011 with no Census 2011 value; their Census population is still
# in the 2011 parent polygon (docs/planning/checks/national_fallback_2026-12-06/polygons_4_states.txt). D5 therefore
# compares the parent's NCVBDC population with a Census figure that includes its children, flags it in every year and
# hides its rate. Here the check is made for the parent and its children together, as for the Meghalaya CENSUS_PAIRS:
# sum of NCVBDC populations / parent Census 2011, same 0.9-1.6 band and the same "flagged in 2 or more years" rule.
# Where the group passes, the parent's NCVBDC rate (total cases / its own NCVBDC population) is shown, flagged.
# Parent -> children: general knowledge (2012 Chhattisgarh and Tripura, 2013 Gujarat reorganisations); decision
# 6 Dec 2026, Lane B under the user's delegation. Morbi and Mahisagar also took land from a second district.
CENSUS_GROUPS = {
    'Chhattisgarh': {'Bastar': ('Kondagaon',), 'Dakshin Bastar Dantewada': ('Sukma',),
                     'Surguja': ('Balrampur', 'Surajpur'), 'Durg': ('Balod', 'Bemetra'),
                     'Raipur': ('Gariaband',)},   # Baloda Bazar is mapped with Raigarh
    'Gujarat': {'Sabar Kantha': ('Aravali',), 'Vadodara': ('Chhota Udaipur',), 'Rajkot': ('Morbi',),
                'Junagadh': ('Gir Somnath',), 'Jamnagar': ('Devbhumi Dwarka',), 'Panch Mahals': ('Mahisagar',)},
    'Tripura': {'West Tripura': ('Khowai', 'Sipahijula'), 'North Tripura': ('Unokoti',),
                'South Tripura': ('Gomati',)},
}
CENSUS_FILE = ROOT / 'data/observations/crosswalk/population_check.csv'
GROUP_LOG = []


def census_groups(features):
    import csv
    census = {}
    with open(CENSUS_FILE, encoding='utf-8', newline='') as handle:
        for r in csv.DictReader(handle):
            if r['census2011_population'] and '|' not in r['boundary_objectid']:
                census[(r['state'], r['boundary_objectid'])] = int(r['census2011_population'])
    shared = [f['properties'] for f in features if '/' not in f['properties']['source_layer'][len('maps/interactive/'):]]
    by_name = {(p['state'], p['district']): p for p in shared}
    for state, groups in CENSUS_GROUPS.items():
        for parent, children in groups.items():
            members = [by_name[(state, n)] for n in (parent, *children)]     # KeyError = a name that is not mapped
            head = members[0]
            c = census[(state, str(head['boundary_objectid']))]
            ratios = {}
            for y in (2022, 2023, 2024, 2025):
                pops = [m[f'population_000_source_{y}'] for m in members]
                ratios[y] = None if None in pops else sum(pops) / (c / 1000)
            bad = [y for y, r in ratios.items() if r is None or not 0.9 <= r <= 1.6]   # unrounded
            ratios = {y: None if r is None else round(r, 2) for y, r in ratios.items()}
            filled = []
            for y in (2022, 2023, 2024, 2025):
                pop, cases = head[f'population_000_source_{y}'], head[f'total_cases_{y}']
                if head[f'api_{y}'] is None and cases is not None and pop and len(bad) < 2:
                    head[f'api_{y}'] = float(f'{cases / pop:.4g}')
                    head[f'api_basis_{y}'] = 'NCVBDC (group check)'
                    text = (f'rate shown: NCVBDC population checked together with {", ".join(children)} (districts '
                            f'created after 2011, no Census 2011 value of their own): sum / Census 2011 of {parent} = '
                            f'{ratios[y]}; national map only, the state layer is unchanged')
                    head[f'flags_{y}'] = ' | '.join(t for t in (head[f'flags_{y}'], text) if t)
                    filled.append(y)
            GROUP_LOG.append((state, parent, children, c, ratios, filled))


def combine():
    GROUP_LOG.clear()
    features, states = [], []
    for path in SOURCES:
        data = json.loads(path.read_text(encoding='utf-8'))
        states.append((data['features'][0]['properties']['state'], len(data['features']), path.relative_to(ROOT).as_posix()))
        for f in data['features']:
            p = dict(f['properties'])
            for y in (2022, 2023, 2024, 2025):
                p.setdefault(f'api_basis_{y}', 'NCVBDC' if p.get(f'api_{y}') is not None else None)
            p['source_layer'] = path.relative_to(ROOT).as_posix()
            geom = shape(f['geometry']).simplify(TOLERANCE, preserve_topology=True)
            features.append({'type': 'Feature', 'properties': p, 'geometry': round_coords(mapping(geom))})
    census_groups(features)
    OUT_DIR.mkdir(exist_ok=True)
    COMBINED.write_text(json.dumps({'type': 'FeatureCollection', 'features': features}, ensure_ascii=False) + '\n',
                        encoding='utf-8')
    return features, states


def add_national_group(tree, project, position=0, features=None, states=None):
    """Build the national district malaria group and add it to the project at position."""
    from qgis.core import QgsFillSymbol, QgsLinePatternFillSymbolLayer, QgsSingleSymbolRenderer, QgsVectorLayer
    from qgis.PyQt.QtGui import QColor
    import build_malaria_layers as b
    from build_qgis_atlas import observation_renderer

    if features is None or states is None:
        features, states = combine()

    group = tree.insertGroup(position, NATIONAL_GROUP)
    background = QgsVectorLayer(str(STATES_LAYER), 'Not covered by the district layer', 'ogr')
    if not background.isValid():
        raise ValueError(f'cannot open {STATES_LAYER}')
    background.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
        {'color': '#f0f0f0', 'outline_color': '#ffffff', 'outline_width': '0.3'})))
    outlines = QgsVectorLayer(str(STATES_LAYER), 'State borders', 'ogr')
    if not outlines.isValid():
        raise ValueError(f'cannot open {STATES_LAYER}')
    outlines.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
        {'style': 'no', 'outline_color': '#333333', 'outline_width': '0.35'})))
    project.addMapLayer(outlines, False)
    group.addLayer(outlines).setItemVisibilityChecked(True)

    # The boundary file's polygon 'DATA NOT AVAILABLE' (Jammu And Kashmir) has no NCVBDC reporting unit in any year.
    # It gets its own hatched style above the measure layers, so it does not read as missing or unvalidated data
    # (user request, 6 Dec 2026).
    no_reporting = QgsVectorLayer(str(COMBINED), NO_REPORTING_NAME, 'ogr')
    no_reporting.setSubsetString("\"district\" = 'DATA NOT AVAILABLE'")
    if not no_reporting.isValid() or no_reporting.featureCount() != 1:
        raise ValueError('expected one DATA NOT AVAILABLE polygon')
    hatch = QgsFillSymbol.createSimple({'color': '#ffffff', 'outline_color': '#9a9a9a', 'outline_width': '0.26'})
    lines = QgsLinePatternFillSymbolLayer()
    lines.setLineAngle(45)
    lines.setDistance(1.2)
    lines.setColor(QColor('#9a9a9a'))
    hatch.appendSymbolLayer(lines)
    no_reporting.setRenderer(QgsSingleSymbolRenderer(hatch))
    no_reporting.setAbstract('Boundary-file polygon named DATA NOT AVAILABLE in Jammu And Kashmir: NCVBDC lists no '
                             'reporting unit for it in any year 2022-2025, so no cases or rate can be shown. Not the '
                             'same as grey (missing or not validated data of a reporting district).')
    project.addMapLayer(no_reporting, False)
    group.addLayer(no_reporting).setItemVisibilityChecked(True)

    measures = group.addGroup(NATIONAL_MEASURES_GROUP)
    breaks_used = {}
    exports = []
    pooled_breaks = {
        field: b.breaks([f['properties'][f'{field}_{y}'] for f in features for y in (2022, 2023, 2024, 2025)], 2)
        for field, _, _ in MEASURES
    }
    for year in YEARS:
        for field, label, word in MEASURES:
            breaks = pooled_breaks[field]
            breaks_used[(year, field)] = breaks
            title = f'India districts | Malaria {year} | {label}'
            layer = QgsVectorLayer(str(COMBINED), title, 'ogr')
            if not layer.isValid() or layer.featureCount() != len(features):
                raise ValueError(f'cannot open {COMBINED}')
            layer.setRenderer(observation_renderer(f'{field}_{year}', breaks))
            layer.setDisplayExpression('"district" || \' (\' || "state" || \')\'')
            layer.setMapTipTemplate(
                f'<b>[% "district" %]</b> - [% "state" %], NCVBDC {year}<br>'
                f'Total cases: [% coalesce("total_cases_{year}", \'no data\') %]<br>'
                f'Indigenous cases: [% coalesce("indigenous_cases_{year}", \'no data\') %]<br>'
                f'API per 1,000: [% coalesce("api_{year}", \'no data\') %] (population: [% coalesce("api_basis_{year}", \'-\') %])<br>'
                f'Flags: [% coalesce("flags_{year}", \'none\') %]')
            layer.setAbstract(f'NCVBDC annual malaria report {year}, all {len(states)} mapped states, one colour scale for the '
                              f'whole country (classes pooled over all states and 2022-2025). API = total cases per 1,000 '
                              f'population; where the NCVBDC population failed the check in the layers made by Lane B '
                              f'(north-east, older states, West Bengal, twelve-state batch, Andhra Pradesh), the Census 2011 population is used; in Chhattisgarh, Gujarat and Tripura old districts are checked together with the districts split from them (api_basis_{year}). Grey = no data or '
                              f'not validated; white = reported 0. Source layers and checks: docs/planning/HANDOFF_B.md.')
            project.addMapLayer(layer, False)
            measures.addLayer(layer)
            if year in (2025, 2023):
                exports.append((layer, title, ROOT / 'maps/demonstration' / f'india-district-malaria-{year}-{word}.png'))
    project.addMapLayer(background, False)
    group.addLayer(background).setItemVisibilityChecked(True)
    global OUTLINES, BACKGROUND, NO_REPORTING
    OUTLINES, BACKGROUND, NO_REPORTING = outlines, background, no_reporting
    measures.setIsMutuallyExclusive(True, 1)            # start: 2025 API
    measures.setItemVisibilityChecked(True)
    measures.setExpanded(True)
    group.setItemVisibilityChecked(True)
    group.setExpanded(True)
    return {
        'group': group,
        'outlines': outlines,
        'no_reporting': no_reporting,
        'background': background,
        'exports': exports,
        'breaks_used': breaks_used,
        'count': len(MEASURES) * len(YEARS) + 3,
    }


def main():
    from qgis.core import QgsApplication, QgsProject
    sys.path.insert(0, str(ROOT / 'scripts' / 'observations'))
    import ne_exports

    features, states = combine()
    print(f'{COMBINED.relative_to(ROOT)}: {len(features)} map units from {len(states)} states')
    for state, n, path in states:
        print(f'  {state}: {n} ({path})')
    print('census groups (shared states): parent + children, Census 2011 of parent, ratio 2022-2025, years filled:')
    for state, parent, children, c, ratios, filled in GROUP_LOG:
        print(f'  {state} | {parent} + {", ".join(children)} | {c} | {list(ratios.values())} | filled {filled}')
    print(f'  map-unit years filled: {sum(len(g[-1]) for g in GROUP_LOG)}')
    app = QgsApplication([], False)
    app.initQgis()
    project = QgsProject.instance()
    project.clear()
    project.setTitle('India district malaria 2022-2025 (NCVBDC), all mapped states, one national colour scale')
    info = add_national_group(project.layerTreeRoot(), project, 0, features=features, states=states)
    print(f'{COMBINED.relative_to(ROOT)}: {len(MEASURES) * len(YEARS)} measure layers + borders + no-reporting area + background (no .qgz written)')
    for (year, field), br in sorted(info['breaks_used'].items()):
        print(f'  breaks {field} (pooled 2022-2025, national): {br}')
    ne_exports.HANDOFF_ENTRY = 'national district map entry'
    for layer, title, path in info['exports']:
        ne_exports.LAYERS, ne_exports.NOTES_FILE = OUT_DIR, COMBINED.name
        export_national(project, layer, title, path, ne_exports)
        print(f'{path.relative_to(ROOT)}: {path.stat().st_size} bytes')
    project.clear()
    app.exitQgis()


def export_national(project, layer, title, path, ne_exports):
    """Same page layout as the state exports (ne_exports.export), zoomed to the whole country."""
    ne_exports.export(project, layer, title, path, above=(OUTLINES, NO_REPORTING), below=(BACKGROUND,),
                      extent_layer=BACKGROUND, legend_extra=(NO_REPORTING,))


if __name__ == '__main__':
    main()
