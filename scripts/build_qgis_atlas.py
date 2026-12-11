"""Build the unified portable QGIS atlas with national, observation, model, outlook, forecast, and dengue/chikungunya layers."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import shutil
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts' / 'observations'))
from run_baseline import STATES
import build_next_year_layers as next_year_layers
import national_project
import state_registry
import observations as obs


def normalized(value):
    text = str(value).strip().lower()
    if 'nagar haveli' in text and 'diu' in text:
        return 'dadra and nagar haveli and daman and diu'
    return ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))


OBSERVATION_COLORS = ('#ffffcc', '#fed976', '#fd8d3c', '#e31a1c', '#800026')
OBSERVATION_YEARS = (2025, 2024, 2023, 2022)
OBSERVATION_GROUP = 'New states - malaria observations'
MODEL_GROUP = 'State models — malaria suitability, 2023'
INDIA_GROUP_DEMO = 'India - reported malaria cases by state, local workbook (not validated; choose one layer)'
DENGUE_CHIK_GROUP = 'Dengue and chikungunya'
INDIA_DENGUE_CHIK_GROUP = 'India — dengue and chikungunya counts, local workbook (not validated; choose one layer)'
PILOT_ORDER = ('Jharkhand', 'MadhyaPradesh')
PILOT_SUFFIX = ' - held-out test found no clear link; reported API layers are at the end of this group'
PILOT_REFERENCES = (
    (2025, 'Jharkhand reported API 2025 (NCVBDC) | outcome of the 2025 hold-out | not a model'),
    (2024, "Jharkhand reported API 2024 (NCVBDC) | outcome of the 2024 hold-out; baseline (last year's API) for 2025 | not a model"),
    (2023, "Jharkhand reported API 2023 (NCVBDC) | baseline (last year's API) for 2024 | not a model"),
)
EXPORT_YEAR = 2023
PILOT_EXPORTS = (
    ('Jharkhand pilot | 2024 | OLD method | district mean score', 'jharkhand-pilot-2024-old-district-score'),
    ('Jharkhand pilot | 2024 | CORRECTED method (C+) | district mean score', 'jharkhand-pilot-2024-corrected-district-score'),
    ('Jharkhand pilot | 2024 | OLD method | suitability score, 1 km', 'jharkhand-pilot-2024-old-score-1km'),
    (PILOT_REFERENCES[1][1], 'jharkhand-pilot-2024-outcome-api-2024'),
    (PILOT_REFERENCES[2][1], 'jharkhand-pilot-2024-baseline-api-2023'),
)
REFERENCE_GROUP = 'State models — malaria suitability, version 1'
REFERENCE_STATES = ('Maharashtra', 'Karnataka', 'Kerala')
REFERENCE_LABEL = 'Jharkhand weights, not justified for this state (version 1)'
REFERENCE_FOLDER = 'malaria-v1-reference'
REFERENCE_RASTER_LIMITS = (0.30, 0.70)  # same display scale as the Madhya Pradesh V1 pilot
REFERENCE_DISTRICT_LIMITS = (0.225, 0.750)
REFERENCE_DISTRICT_STEP = 0.025
REFERENCE_SCORES = 'Scores (choose one layer)'
V1_NOTE = 'Frozen Jharkhand OLD method.'
V2H_GROUP_BASE = 'State models — malaria suitability, version 2 V2-H'
V2H_STATES = ('MadhyaPradesh', 'Jharkhand', 'Maharashtra', 'Karnataka', 'Kerala', 'Odisha', 'Chhattisgarh')
V2H_LABEL = ('V2-H habitat, selected on Madhya Pradesh and Jharkhand 2022–2023 (development data) '
             'after the version 1 hold-out result was seen; hold-out results: V2-H not shown better than '
             'version 1 in Maharashtra and Karnataka, better in Odisha and Chhattisgarh, and last year\'s '
             'rate better everywhere')
V2H_NOTE = 'V2-H = monthly climate index x max(forest-stream habitat, built-up share). docs/methods/malaria_method_v2.md 5.2.'
V2H_FOLDER = 'malaria-v2h'
V2H_LIMITS = (0.0, 0.60)
V2H_DISTRICT_STEP = 0.05
V2H_MORE_GROUP = 'State models — V2-H, 7 more states (2022–2025, outside the hold-out test)'
V2H_MORE_STATES = ('UttarPradesh', 'Bihar', 'Rajasthan', 'Haryana', 'Punjab', 'HimachalPradesh', 'Uttarakhand')
V2H_MORE_LABEL = ('V2-H habitat, the frozen method applied by the area tool (runs/area-shared/, built 9 December 2026); '
                  'not part of the hold-out test; a descriptive 2023 comparison found last year\'s rate better than '
                  'V2-H in all five of these states with enough cases (docs/planning/checks/b16_six_2026-12-09/RESULT.md)')
V2H_MORE_FOLDER = 'malaria-v2h-more'
V2H_MORE_METHOD = 'V2-H, outside hold-out'
V2H_MORE_YEARS = (2022, 2023, 2024, 2025)
OUTLOOK_MORE_GROUP = 'Next year: suitability outlook, 7 more states (outside the hold-out test)'
OUTLOOK_MORE_FOLDER = 'suitability-outlook-more'
OUTLOOK_MORE_NOTE = ('These 7 states were not part of the hold-out test and the outlook has no backtest here '
                     '(runs/area-shared/, maps/interactive/suitability-outlook-more/).')
OUTLOOK_GROUP = 'Next year: suitability outlook'
OUTLOOK_STATES = V2H_STATES
OUTLOOK_VECTOR_FOLDER = 'suitability-outlook'
OUTLOOK_SPREAD_LIMITS = (0.0, 0.08)
FORECAST_GROUP = 'Next year: 2026 forecast (persistence)'
FORECAST_FOLDER = 'forecast-2026'
FORECAST_TITLE_TEXT = 'persistence of 2025 plus an 80% range; not a model of mosquitoes'
FORECAST_API_BREAKS = (0.0, 0.1, 0.5, 2.0, 10.0)
FORECAST_CASES_BREAKS = (0.0, 10.0, 100.0, 500.0, 2500.0)
FORECAST_NOTE = ('Persistence forecast (B0): 2026 forecast API equals 2025 API, with an empirical 80% range '
                 'from pooled one-year log changes. Not a mechanistic model of mosquitoes. '
                 'Union units (504;518, 366;376) join to every polygon of the union with the same union forecast. '
                 'Population is 2025 NCVBDC, not projected.')
OBSERVATION_LAYERS = (('total', 'Total cases (indigenous + imported)'),
                      ('indigenous', 'Indigenous cases'),
                      ('api', 'API, total cases per 1,000 population'))
INDIA_MALARIA_YEARS = (2023, 2022)


def v2h_years(output=ROOT / 'maps' / 'interactive'):
    """Years shown in the V2-H group from years.json, defaulting to 2022-2025."""
    path = Path(output) / V2H_FOLDER / 'years.json'
    if not path.is_file():
        return OBSERVATION_YEARS
    years = tuple(sorted((int(y) for y in json.loads(path.read_text(encoding='utf-8'))['years']), reverse=True))
    if not years:
        raise ValueError(f'Empty years list in {path}')
    return years


def v2h_group_name(years):
    """Dynamic V2-H group title covering min(years)..max(years)."""
    return f'{V2H_GROUP_BASE} ({min(years)}–{max(years)})'


def outlook_meta(output=ROOT / 'maps' / 'interactive'):
    """Years and raster folder for the suitability outlook from outlook_meta.json."""
    path = Path(output) / OUTLOOK_VECTOR_FOLDER / 'outlook_meta.json'
    if not path.is_file():
        return tuple(sorted(OBSERVATION_YEARS)), ROOT / 'data' / 'suitability_outlook'
    data = json.loads(path.read_text(encoding='utf-8'))
    years = tuple(sorted(int(y) for y in data['years']))
    if not years:
        raise ValueError(f'Empty years list in {path}')
    outlook_dir = Path(data['outlook_dir'])
    if not outlook_dir.is_absolute():
        outlook_dir = ROOT / outlook_dir
    return years, outlook_dir


def outlook_title_text(years):
    return f'expected suitability (mean {years[0]}-{years[-1]}), not a weather or case forecast'


def outlook_note(years):
    span = f'{years[0]}-{years[-1]}'
    return (f'Expected suitability = mean V2-H score of {span} (climatology). '
            'Not a weather forecast and not a forecast of cases. Climate of the next year is not used. '
            f'Spread = standard deviation across {span} (0 to 0.08 scale).')


def observation_years(key):
    """All four NCVBDC years for every observation state (release A)."""
    return OBSERVATION_YEARS


def observation_renderer(field, breaks):
    """Grey = no data (null). White = reported 0. Then up to five classes."""
    from qgis.core import QgsFillSymbol, QgsRuleBasedRenderer

    def rule(root, expression, color, label):
        symbol = QgsFillSymbol.createSimple({'color': color, 'outline_color': '#666666', 'outline_width': '0.18'})
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, label))

    root = QgsRuleBasedRenderer.Rule(None)
    rule(root, f'"{field}" IS NULL', '#bdbdbd', 'No data (missing or not validated)')
    rule(root, f'"{field}" = 0', '#ffffff', '0 (reported zero)')
    last = len(OBSERVATION_COLORS) - 1
    low = 0
    for index, high in enumerate(breaks):
        shade = OBSERVATION_COLORS[round(index * last / (len(breaks) - 1)) if len(breaks) > 1 else 2]
        rule(root, f'"{field}" > {low} AND "{field}" <= {high}', shade, f'above {low:g} to {high:g}')
        low = high
    return QgsRuleBasedRenderer(root)


def check_observation_layers(output):
    """Accept PASS or the exact listed SOURCE_MISMATCH before writing output."""
    notes_path = output / 'new-states-malaria-notes.json'
    if not notes_path.is_file():
        return
    checks_path = ROOT / 'data' / 'observations' / 'malaria_layer_checks.csv'
    if not checks_path.is_file():
        raise ValueError('Missing data/observations/malaria_layer_checks.csv; run build_malaria_layers.py')
    with checks_path.open(newline='') as stream:
        results = list(csv.DictReader(stream))
    expected = {(state_registry.get(key).name, str(year), measure)
                for key in state_registry.OBSERVATION_STATES for year in OBSERVATION_YEARS
                for measure, _ in OBSERVATION_LAYERS}
    keys = [(r['state'], r['year'], r['layer']) for r in results]
    if len(keys) != len(expected) or set(keys) != expected or not all(obs.layer_check_accepted(r) for r in results):
        raise ValueError('Malaria layer checks require PASS or the exact listed SOURCE_MISMATCH; rebuild checked layers first.')
    table = obs.read(ROOT / 'data/observations/malaria_ncvbdc_2025.csv')
    printed = [r for r in table if r['state'] == 'Karnataka' and r['unit_type'] == obs.TOTAL_TYPE]
    units = [r for r in table if r['state'] == 'Karnataka' and r['unit_type'] != obs.TOTAL_TYPE]
    sums = {f: None if any(u[f] == '' for u in units) else sum(int(u[f]) for u in units)
            for f in obs.SOURCE_MISMATCH_VALUES}
    listed = len(printed) == 1 and obs.source_mismatch_matches(printed[0], sums)
    mismatches = [r for r in results if r['check'] == 'SOURCE_MISMATCH']
    if bool(mismatches) != listed:
        raise ValueError('SOURCE_MISMATCH must match the current Karnataka source components exactly.')


def add_kerala_observation_group(project, parent):
    """Import the checked DHS QLR into the dengue and chikungunya group."""
    from qgis.core import Qgis, QgsLayerDefinition, QgsLayerTreeRegistryBridge
    import kerala_layers as kerala

    output = ROOT / 'data' / 'observations' / 'kerala'
    expected = kerala.expected_geojson(output)
    checks = kerala.check_geojson(
        json.loads((output / kerala.GEOJSON).read_text()), expected,
        obs.read(output / 'observations_2024.csv'))
    if obs.read(output / kerala.CHECKS) != checks:
        raise ValueError('Kerala layer checks differ from the current checked data.')
    previous_ids = set(project.mapLayers())
    position = len(parent.children())
    insertion = QgsLayerTreeRegistryBridge.InsertionPoint(parent, position)
    okay, error = QgsLayerDefinition.loadLayerDefinition(
        str(output / kerala.QLR), project, parent,
        Qgis.LayerTreeInsertionMethod.AboveInsertionPoint, insertion)
    if not okay:
        raise ValueError(f'Cannot import Kerala observation layers: {error}')
    group = parent.findGroup(kerala.GROUP)
    added_ids = set(project.mapLayers()) - previous_ids
    if group is None or len(group.findLayers()) != 4 or len(added_ids) != 4:
        raise ValueError('Kerala QLR must add one group with exactly four layers.')
    for node, spec in zip(group.findLayers(), kerala.SPECS):
        layer = node.layer()
        if (layer is None or not layer.isValid() or layer.id() not in added_ids
                or layer.featureCount() != 14 or layer.name() != spec['title']
                or Path(layer.source()).resolve() != (output / kerala.GEOJSON).resolve()):
            raise ValueError(f'Kerala imported layer differs from its definition: {spec["field"]}')
    if group.parent() != parent or parent.children().index(group) != position:
        raise ValueError('Kerala observations must sit in the dengue and chikungunya group.')
    group.setIsMutuallyExclusive(True, 0)
    group.setItemVisibilityChecked(False)
    group.setExpanded(False)

    print('Added Kerala DHS 2024: four count/rate layers in dengue/chikungunya group; off by default.')


def add_observation_group(tree, project, output, position=1):
    """Group "New states - malaria observations": district layers from MAL-MAP. Returns the layer count."""
    from html import escape
    from qgis.core import QgsLayerNotesUtils, QgsVectorLayer
    notes_path = output / 'new-states-malaria-notes.json'
    if not notes_path.is_file():
        print('No malaria observation layers; run scripts/observations/build_malaria_layers.py. '
              'Group "New states - malaria observations" omitted.')
        return 0
    check_observation_layers(output)
    states = json.loads(notes_path.read_text())
    group = tree.insertGroup(position, OBSERVATION_GROUP)
    count = 0
    for key in state_registry.OBSERVATION_STATES:
        info = states[key]
        years = observation_years(key)
        state_group = group.addGroup(f'{info["name"]} - {info["features"]} map units, NCVBDC malaria {years[-1]}-{years[0]}')
        for year in years:
            for measure, title in OBSERVATION_LAYERS:
                spec = info['layers'][str(year)][measure]
                suffix = f' - WARNING: {spec["warning"]}' if spec['warning'] else ''
                layer = QgsVectorLayer(str(output / info['file']),
                                       f'{info["name"]} | Malaria {year} | {title}{suffix}', 'ogr')
                if not layer.isValid() or layer.featureCount() != info['features']:
                    raise ValueError(f'Cannot open malaria observation layer: {key} {year} {measure}')
                layer.setRenderer(observation_renderer(spec['field'], spec['breaks']))
                layer.setDisplayExpression('"district"')
                layer.setMapTipTemplate(
                    f'<b>[% "district" %]</b> - {info["name"]}, NCVBDC {year}<br>'
                    f'Source units: [% coalesce("source_units_{year}", \'none\') %]<br>'
                    f'Total cases: [% coalesce("total_cases_{year}", \'no data\') %]<br>'
                    f'Indigenous cases: [% coalesce("indigenous_cases_{year}", \'no data\') %]<br>'
                    f'API per 1,000: [% coalesce("api_{year}", \'no data\') %]<br>'
                    f'Population (000) used: [% coalesce("population_000_{year}", \'no data\') %]<br>'
                    f'Flags: [% coalesce("flags_{year}", \'none\') %]')
                layer.setAbstract(spec['notes'][0] + ' ' + spec['notes'][1])
                QgsLayerNotesUtils.setLayerNotes(layer, ''.join(f'<p>{escape(line)}</p>' for line in spec['notes']))
                project.addMapLayer(layer, False)
                state_group.addLayer(layer)
                count += 1
        state_group.setIsMutuallyExclusive(True, 0)   # first layer: newest available total cases
        state_group.setExpanded(False)
    group.setItemVisibilityChecked(False)
    group.setExpanded(False)

    return count


def style_pilot_raster(layer, limits, show_tails=False):
    from qgis.core import Qgis, QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer
    from qgis.PyQt.QtGui import QColor

    low, high = limits
    function = QgsColorRampShader(low, high)
    function.setColorRampType(Qgis.ShaderInterpolationMethod.Linear)
    last = len(OBSERVATION_COLORS) - 1
    items = []
    for i, color in enumerate(OBSERVATION_COLORS):
        value = low + (high - low) * i / last
        label = f'{value:.2f}'
        if show_tails and i in (0, last):
            label = ('≤ ' if i == 0 else '≥ ') + label
        items.append(QgsColorRampShader.ColorRampItem(value, QColor(color), label))
    function.setColorRampItemList(items)
    shader = QgsRasterShader(low, high)
    shader.setRasterShaderFunction(function)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    renderer.setClassificationMin(low)
    renderer.setClassificationMax(high)
    layer.setRenderer(renderer)


def pilot_district_renderer(field, limits, step):
    from qgis.core import QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsRendererRange
    from qgis.PyQt.QtGui import QColor

    low, high = limits
    classes = round((high - low) / step)
    last = len(OBSERVATION_COLORS) - 1
    ranges = []
    for i in range(classes):
        a, b = round(low + step * i, 3), round(low + step * (i + 1), 3)
        scaled = (i / (classes - 1)) * last
        index = min(int(scaled), last - 1)
        left, right = QColor(OBSERVATION_COLORS[index]), QColor(OBSERVATION_COLORS[index + 1])
        mix = [round(x + (y - x) * (scaled - index)) for x, y in zip(left.getRgb()[:3], right.getRgb()[:3])]
        symbol = QgsFillSymbol.createSimple({'color': QColor(*mix).name(),
                                             'outline_color': '#666666', 'outline_width': '0.18'})
        ranges.append(QgsRendererRange(a, b, symbol, f'{a:.3f} to {b:.3f}'))
    return QgsGraduatedSymbolRenderer(field, ranges)


def add_pilot_group(tree, project, output, position, state):
    """The pilot group of one state (registry entry) from scripts/pilot/publish.py.

    Returns (layer count, summary sentence for the project abstract).

    Off by default; one visible score layer at a time. For each year: old score, corrected
    score, old district means, corrected district means, so old and corrected sit
    side by side. All layers share one colour scale. If the notes name an outline layer,
    it is the first layer of the group (drawn on top) and the score layers are in a subgroup.
    """
    import hashlib
    from html import escape
    from qgis.core import QgsFillSymbol, QgsLayerNotesUtils, QgsRasterLayer, QgsVectorLayer
    notes_path = output / f'{state.slug}-pilot-notes.json'
    if not notes_path.is_file():
        print(f'No {state.name} pilot files; run scripts/pilot/publish.py. The {state.name} pilot group is omitted.')
        return 0, ''
    notes = json.loads(notes_path.read_text())
    for name, digest in notes['files_sha256'].items():
        if hashlib.sha256((output / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'{name} differs from the published pilot run; run scripts/pilot/publish.py again.')
    group = scores = tree.insertGroup(position, notes['group'])
    if notes.get('outline'):
        districts = next(spec['file'] for spec in notes['layers'] if spec['kind'] == 'district')
        outline = QgsVectorLayer(str(output / districts), notes['outline'], 'ogr')
        if not outline.isValid() or outline.featureCount() != notes['features']:
            raise ValueError(f'Cannot open pilot district layer: {notes["outline"]}')
        outline.renderer().setSymbol(QgsFillSymbol.createSimple(
            {'style': 'no', 'outline_color': '#303030', 'outline_width': '0.25'}))
        outline.setDisplayExpression('"district"')
        outline.setAbstract(f'District outlines of the {state.name} pilot. No value is shown. Choose a score layer below.')
        project.addMapLayer(outline, False)
        group.addLayer(outline)
        scores = group.addGroup('Scores (choose one layer)')
    label = f'{notes["label"]}<br>' if notes.get('label') else ''
    for spec in notes['layers']:
        if spec['kind'] == 'raster':
            layer = QgsRasterLayer(str(output / spec['file']), spec['title'])
            if not layer.isValid():
                raise ValueError(f'Cannot open pilot raster: {spec["file"]}')
            style_pilot_raster(layer, notes['raster_limits'])
        else:
            layer = QgsVectorLayer(str(output / spec['file']), spec['title'], 'ogr')
            if not layer.isValid() or layer.featureCount() != notes['features']:
                raise ValueError(f'Cannot open pilot district layer: {spec["title"]}')
            layer.setRenderer(pilot_district_renderer(spec['field'], notes['district_limits'],
                                                       notes['district_class_width']))
            year = spec['year']
            layer.setDisplayExpression('"district"')
            layer.setMapTipTemplate(
                f'<b>[% "district" %]</b> - {state.name} malaria pilot, {year}<br>{label}'
                f'Old method, district mean score: [% "old_{year}" %] ([% "coverage_pct_old_{year}" %]% of cells have a score)<br>'
                f'Corrected method, district mean score: [% "corrected_{year}" %] '
                f'([% "coverage_pct_corrected_{year}" %]% of cells have a score)<br>'
                f'Coverage flag: [% coalesce("flag_{year}", \'none\') %]<br>'
                f'Reported indigenous API {year} (NCVBDC): [% coalesce("api_{year}", \'no data\') %] cases per 1,000 persons<br>'
                f'Reported cases per 1,000 tests {year}: [% coalesce("slide_rate_{year}", \'no data\') %]<br>'
                'Score = relative environmental suitability (0 to 1). Not a case count. Not a forecast.')
        layer.setAbstract(spec['notes'][0] + ' ' + spec['notes'][1])
        QgsLayerNotesUtils.setLayerNotes(layer, ''.join(f'<p>{escape(line)}</p>' for line in spec['notes']))
        project.addMapLayer(layer, False)
        scores.addLayer(layer)
    scores.setIsMutuallyExclusive(True, 0)     # first layer: newest year, old method, 1 km score
    group.setItemVisibilityChecked(False)
    group.setExpanded(False)


    return len(notes['layers']) + bool(notes.get('outline')), notes['summary']


def add_reference_group(tree, project, output, position, group_name=REFERENCE_GROUP, states=REFERENCE_STATES,
                        folder=REFERENCE_FOLDER, label=REFERENCE_LABEL, note=V1_NOTE, method='OLD method',
                        suffix='V1-OLD', field_prefix='old', raster_limits=REFERENCE_RASTER_LIMITS,
                        district_limits=REFERENCE_DISTRICT_LIMITS, district_step=REFERENCE_DISTRICT_STEP,
                        years=OBSERVATION_YEARS):
    """Add state model scores (default: V1 OLD) in the same outline/score layout as the Madhya Pradesh pilot."""
    from qgis.core import QgsFillSymbol, QgsLayerNotesUtils, QgsRasterLayer, QgsVectorLayer

    notes = (f'<p>{label}.</p>'
             f'<p>{note} The score shows relative environmental suitability (0 to 1). '
             'Local predictive accuracy remains untested. Coverage is the share of cells with a score.</p>')
    assets = output / folder
    group = tree.insertGroup(position, group_name)
    for state in states:
        state_group = group.addGroup(state)
        source = assets / f'{state}-district-suitability.geojson'
        tag = '' if group_name == REFERENCE_GROUP else f'{method} | '   # unique titles across groups
        outline = QgsVectorLayer(str(source), f'{state} | {tag}District outlines', 'ogr')
        if not outline.isValid() or not outline.featureCount():
            raise ValueError(f'Cannot load district outlines from {source}')
        outline.renderer().setSymbol(QgsFillSymbol.createSimple(
            {'style': 'no', 'outline_color': '#303030', 'outline_width': '0.25'}))
        outline.setDisplayExpression('"district"')
        project.addMapLayer(outline, False)
        state_group.addLayer(outline)
        scores = state_group.addGroup(REFERENCE_SCORES)
        for year in years:
            path = assets / f'{state}-{year}-{suffix}.tif'
            title = f'{state} | {year} | {method}'
            raster = QgsRasterLayer(str(path), f'{title} | suitability score, 1 km', 'gdal')
            if not raster.isValid() or raster.bandCount() != 1 or raster.crs().authid() != 'EPSG:4326':
                raise ValueError(f'Cannot open the state model raster on its expected grid at {path}')
            style_pilot_raster(raster, raster_limits, show_tails=True)
            district = QgsVectorLayer(str(source), f'{title} | district mean score', 'ogr')
            field = f'{field_prefix}_{year}'
            if not district.isValid() or field not in district.fields().names():
                raise ValueError(f'Missing district score field {field} in {source}')
            district.setRenderer(pilot_district_renderer(field, district_limits, district_step))
            district.setDisplayExpression('"district"')
            district.setMapTipTemplate(
                f'<b>[% "district" %]</b> | {year}<br>'
                f'District mean score: [% format_number("{field}", 3) %]<br>'
                f'Valid cells: [% format_number("coverage_pct_{year}", 1) %]%<br>'
                f'[% coalesce("flag_{year}", \'\') %]')
            for layer in (raster, district):
                layer.setAbstract(f'{label}. Relative environmental suitability (0 to 1).')
                QgsLayerNotesUtils.setLayerNotes(layer, notes)
                project.addMapLayer(layer, False)
                scores.addLayer(layer)
        scores.setIsMutuallyExclusive(True, 0)
        scores.setExpanded(False)
        state_group.setExpanded(False)
    group.setItemVisibilityChecked(False)
    group.setExpanded(False)


def graduated_forecast_renderer(field, breaks, maximum, precision=2):
    """White = 0 (2025 reported zero), then five graduated classes on OBSERVATION_COLORS."""
    from qgis.core import QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsRendererRange

    ranges = []
    zero_symbol = QgsFillSymbol.createSimple({'color': '#ffffff', 'outline_color': '#666666', 'outline_width': '0.18'})
    ranges.append(QgsRendererRange(0.0, 0.0, zero_symbol, '0 (2025 reported zero)'))
    upper_bounds = [*breaks[1:], max(breaks[-1] + 1.0, float(maximum))]
    low = breaks[0]
    for color, high in zip(OBSERVATION_COLORS, upper_bounds):
        symbol = QgsFillSymbol.createSimple({'color': color, 'outline_color': '#666666', 'outline_width': '0.18'})
        fmt = f'.{precision}f' if precision else ',.0f'
        ranges.append(QgsRendererRange(low, high, symbol, f'above {low:{fmt}} to {high:{fmt}}'))
        low = high
    return QgsGraduatedSymbolRenderer(field, ranges)


RANK_LABELS = ('lowest fifth in its state', 'second fifth', 'middle fifth', 'fourth fifth', 'highest fifth in its state')


def rank_forecast_renderer():
    """Five equal classes of api_rank_in_state (0 to 1). Colours compare units inside one state only."""
    from qgis.core import QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsRendererRange

    ranges = []
    for i, (color, label) in enumerate(zip(OBSERVATION_COLORS, RANK_LABELS)):
        symbol = QgsFillSymbol.createSimple({'color': color, 'outline_color': '#666666', 'outline_width': '0.18'})
        # Ranks have 4 decimals, so a top bound 0.00001 below the next class keeps a rank of exactly 0.2, 0.4 ...
        # in the higher class and leaves no gap (QGIS bounds are inclusive on both sides).
        top = 1.0 if i == 4 else (i + 1) / 5 - 0.00001
        ranges.append(QgsRendererRange(i / 5, top, symbol, label))
    return QgsGraduatedSymbolRenderer('api_rank_in_state', ranges)


def add_outlook_group(tree, project, output, position, years=None, outlook_dir=None, states=OUTLOOK_STATES,
                      group_name=OUTLOOK_GROUP, vector_folder=OUTLOOK_VECTOR_FOLDER, extra_note=''):
    """Add suitability outlook layers (expected score, district means, spread); default: the 7 V2-H states."""
    from qgis.core import QgsFillSymbol, QgsLayerNotesUtils, QgsRasterLayer, QgsVectorLayer

    if years is None or outlook_dir is None:
        meta_years, meta_dir = outlook_meta(output)
        years = years if years is not None else meta_years
        outlook_dir = outlook_dir if outlook_dir is not None else meta_dir
    title_text = outlook_title_text(years)
    note_text = f'{outlook_note(years)} {extra_note}'.strip()
    notes_html = (f'<p>{note_text}</p>'
                  '<p>Expected score uses the same 0 to 0.60 palette as the V2-H layers for visual comparison. '
                  'Spread uses its own 0 to 0.08 scale. See docs/predictor/OUTLOOK.md.</p>')
    vector_dir = output / vector_folder
    group = tree.insertGroup(position, group_name)
    for state in states:
        state_group = group.addGroup(state)
        source = vector_dir / f'{state}-outlook.geojson'
        outline = QgsVectorLayer(str(source), f'{state} | Outlook | District outlines', 'ogr')
        if not outline.isValid() or not outline.featureCount():
            raise ValueError(f'Cannot load outlook district outlines from {source}')
        outline.renderer().setSymbol(QgsFillSymbol.createSimple(
            {'style': 'no', 'outline_color': '#303030', 'outline_width': '0.25'}))
        outline.setDisplayExpression('"district"')
        project.addMapLayer(outline, False)
        state_group.addLayer(outline)

        scores = state_group.addGroup(REFERENCE_SCORES)
        expected_raster = QgsRasterLayer(
            str(outlook_dir / f'{state}-expected-score.tif'),
            f'{state} | {title_text} | 1 km', 'gdal',
        )
        if not expected_raster.isValid() or expected_raster.bandCount() != 1 or expected_raster.crs().authid() != 'EPSG:4326':
            raise ValueError(f'Cannot open outlook expected-score raster for {state}')
        style_pilot_raster(expected_raster, V2H_LIMITS, show_tails=True)

        district = QgsVectorLayer(str(source), f'{state} | {title_text} | district mean', 'ogr')
        if not district.isValid() or 'expected_score' not in district.fields().names():
            raise ValueError(f'Cannot open outlook district layer for {state}')
        district.setRenderer(pilot_district_renderer('expected_score', V2H_LIMITS, V2H_DISTRICT_STEP))
        district.setDisplayExpression('"district"')
        district.setMapTipTemplate(
            '<b>[% "district" %]</b> | Suitability outlook<br>'
            f'Expected suitability ({years[0]}–{years[-1]} mean): [% format_number("expected_score", 3) %]<br>'
            'Lowest year: [% format_number("lowest_year", 3) %]; highest year: [% format_number("highest_year", 3) %]<br>'
            'Rank in state: [% coalesce("rank_in_state", \'excluded (<90%)\') %]<br>'
            'Below 90% in any year: [% "below_90_percent_any_year" %]<br>'
            '[% "note" %]')

        spread_raster = QgsRasterLayer(
            str(outlook_dir / f'{state}-score-spread.tif'),
            f'{state} | {title_text} | yearly spread (SD), 1 km', 'gdal',
        )
        if not spread_raster.isValid() or spread_raster.bandCount() != 1 or spread_raster.crs().authid() != 'EPSG:4326':
            raise ValueError(f'Cannot open outlook spread raster for {state}')
        style_pilot_raster(spread_raster, OUTLOOK_SPREAD_LIMITS, show_tails=True)

        for layer in (expected_raster, district, spread_raster):
            layer.setAbstract(note_text)
            QgsLayerNotesUtils.setLayerNotes(layer, notes_html)
            project.addMapLayer(layer, False)
            scores.addLayer(layer)
        scores.setIsMutuallyExclusive(True, 0)
        scores.setExpanded(False)
        state_group.setExpanded(False)
    group.setItemVisibilityChecked(False)
    group.setExpanded(False)


def add_forecast_group(tree, project, output, position, unallocated):
    """Add 2026 persistence forecast layers (API, expected cases, and excluded units) across 16 states."""
    from html import escape
    from qgis.core import QgsFillSymbol, QgsLayerNotesUtils, QgsVectorLayer

    forecast_path = output / FORECAST_FOLDER / 'forecast-2026.geojson'
    excluded_path = output / FORECAST_FOLDER / 'forecast-2026-excluded.geojson'
    forecast_data = json.loads(forecast_path.read_text(encoding='utf-8'))
    max_api = max(f['properties']['forecast_api'] for f in forecast_data['features'])
    max_cases = max(f['properties']['expected_cases_point'] for f in forecast_data['features'])
    unallocated_text = '; '.join(f'{s}: {u}' for s, u, _, _ in unallocated) if unallocated else 'none'
    notes_html = (
        f'<p>{escape(FORECAST_NOTE)}</p>'
        '<p>One national layer covers all 16 states so pooled empirical 80% ranges and cross-state '
        'burden compare on one scale. The third layer colours each state by its own ranking '
        '(fifths of the units inside the state): use it to see the pattern inside a low-rate state, not to compare states. '
        'See docs/predictor/FORECAST.md.</p>'
        f'<p>Unallocated excluded units with no boundary polygon ({len(unallocated)}): {escape(unallocated_text)}.</p>'
    )

    group = tree.insertGroup(position, FORECAST_GROUP)
    excluded = QgsVectorLayer(
        str(excluded_path),
        f'2026 excluded units (no valid 2025 rate) | {FORECAST_TITLE_TEXT}', 'ogr',
    )
    if not excluded.isValid() or not excluded.featureCount():
        raise ValueError(f'Cannot load excluded forecast units from {excluded_path}')
    excluded.renderer().setSymbol(QgsFillSymbol.createSimple(
        {'color': '#bdbdbd', 'outline_color': '#666666', 'outline_width': '0.18'}))
    excluded.setDisplayExpression('"unit"')
    excluded.setMapTipTemplate(
        '<b>[% "unit" %]</b> ([% "state" %])<br>'
        'Status: [% "kind" %]<br>'
        'Reason: [% "reason" %]<br>'
        '[% "model_note" %]')
    excluded.setAbstract(FORECAST_NOTE + f' Unallocated units without polygons: {len(unallocated)}.')
    QgsLayerNotesUtils.setLayerNotes(excluded, notes_html)
    project.addMapLayer(excluded, False)
    excluded_node = group.addLayer(excluded)
    excluded_node.setItemVisibilityChecked(True)

    measures = group.addGroup('Forecast measure (choose one layer)')
    map_tip = (
        '<b>[% "unit" %]</b> ([% "state" %]) | 2026 forecast<br>'
        'Forecast API (per 1,000): [% format_number("forecast_api", 4) %] '
        '(80% range: [% format_number("lower_api", 4) %] to [% format_number("upper_api", 4) %])<br>'
        '2025 API: [% format_number("api_2025", 4) %]<br>'
        'Expected indigenous cases: [% format_number("expected_cases_point", 1) %] '
        '(80% range: [% format_number("expected_cases_lower", 1) %] to [% format_number("expected_cases_upper", 1) %])<br>'
        'Rank of forecast API inside its state (0 low, 1 high): [% coalesce("api_rank_in_state", \'n/a\') %]<br>'
        'Population (000): [% format_number("population_000", 1) %] ([% "population_basis" %])<br>'
        'Flags: [% coalesce("flags", \'none\') %] | Method: [% "method" %]<br>'
        '[% coalesce("union_note", \'\') %]'
    )
    for title, field, breaks, maximum, precision in (
        (f'2026 forecast API (16 states) | {FORECAST_TITLE_TEXT}', 'forecast_api', FORECAST_API_BREAKS, max_api, 2),
        (f'2026 expected indigenous cases (16 states) | {FORECAST_TITLE_TEXT}',
         'expected_cases_point', FORECAST_CASES_BREAKS, max_cases, 0),
        (f'2026 forecast API, rank inside each state (colours do not compare states) | {FORECAST_TITLE_TEXT}',
         'api_rank_in_state', None, None, None),
    ):
        layer = QgsVectorLayer(str(forecast_path), title, 'ogr')
        if not layer.isValid() or not layer.featureCount():
            raise ValueError(f'Cannot load forecast layer from {forecast_path}')
        layer.setRenderer(rank_forecast_renderer() if field == 'api_rank_in_state'
                          else graduated_forecast_renderer(field, breaks, maximum, precision))
        layer.setDisplayExpression('"unit"')
        layer.setMapTipTemplate(map_tip)
        layer.setAbstract(FORECAST_NOTE)
        QgsLayerNotesUtils.setLayerNotes(layer, notes_html)
        project.addMapLayer(layer, False)
        measures.addLayer(layer)
    measures.setIsMutuallyExclusive(True, 0)
    measures.setExpanded(True)
    group.setItemVisibilityChecked(False)
    group.setExpanded(False)


def result_sentences(pilot):
    """Selection, the two hold-out results and the reading, from the notes of the first pilot layer."""
    notes = pilot['layers'][0]['notes']
    start = next(i for i, line in enumerate(notes) if line.startswith('Selection (2022 and 2023 only'))
    selection, *holdout = notes[start:start + 4]
    if not (holdout[0].startswith('Hold-out result 2024') and holdout[1].startswith('Hold-out result 2025')
            and holdout[2].startswith('Reading:')):
        raise ValueError('The pilot layer notes changed; update result_sentences()')
    return ' '.join([selection, *holdout])


def write_status(path=ROOT / 'docs' / 'demonstration' / 'STATUS.md', output=ROOT / 'maps' / 'interactive'):
    """One-page status table. Every case number and result comes from the checked tables and layer notes."""
    with (ROOT / 'docs/planning/STATE_COVERAGE.csv').open(newline='') as stream:
        coverage = list(csv.DictReader(stream))
    with (ROOT / 'data/observations/malaria_layer_checks.csv').open(newline='') as stream:
        checks = {(r['state'], r['year'], r['layer']): r['check'] for r in csv.DictReader(stream)}
    notes = json.loads((output / 'new-states-malaria-notes.json').read_text())
    pilot = json.loads((output / 'jharkhand-pilot-notes.json').read_text())
    mp_pilot = json.loads((output / 'madhya-pradesh-pilot-notes.json').read_text())
    v2h_yrs = sorted(v2h_years(output))
    outlook_yrs, _ = outlook_meta(output)
    names = [state_registry.get(key).name for key in state_registry.OBSERVATION_STATES]
    years = ('2022', '2023', '2024', '2025')
    ncvbdc = {(r['state'], r['year']): r for r in coverage
              if r['disease'] == 'malaria' and r['source_id'].startswith('ncvbdc_malaria_')}
    other = {(r['state'], r['disease']): r for r in coverage if r['disease'] != 'malaria' and r['year'] == '2024'}
    warnings = []
    lines = [
        '# Atlas and demonstration status',
        '',
        'Written by `scripts/build_qgis_atlas.py` from `docs/planning/STATE_COVERAGE.csv`, '
        '`data/observations/malaria_layer_checks.csv` and the layer notes. Do not edit by hand.',
        '',
        'Project: `maps/interactive/india-mosquito-atlas.qgz`. Map exports: `maps/demonstration/`. '
        'Demonstration scope: malaria only (user decision, 14 November 2026); Kerala 2024 DHS dengue/chikungunya '
        'and India workbook dengue/chikungunya counts remain in the bottom `Dengue and chikungunya` group (off at start).',
        '',
        'Status words: **verified** = each row was checked against the source and the rows add up to the printed '
        'state total. **partial** = shown, with a known limit that is named here. **needs_source** = no usable '
        'source; no map.',
        '',
        '## 1. Reported malaria by district (NCVBDC annual reports) - shown',
        '',
        'Cells show the source status and layer sum checks for total cases, indigenous cases and API population. '
        'When the coverage table lists counts, the cells also show total cases and the indigenous/imported split.',
        '',
        '| State | ' + ' | '.join(years) + ' |',
        '| --- |' + ' --- |' * len(years),
    ]
    for key, name in zip(state_registry.OBSERVATION_STATES, names):
        cells = []
        for year in years:
            row = ncvbdc[(name, year)]
            results = [checks[(name, year, layer)] for layer in ('total', 'indigenous', 'api')]
            check = 'checks PASS' if set(results) == {'PASS'} else 'checks ' + '/'.join(results)
            cell = f'**{row["source_status"]}**'
            if row['cases_total']:
                cell += f'; {row["cases_total"]} ({row["cases_indigenous"]} / {row["cases_imported"]})'
            cell += f'; {check}'
            for measure, spec in notes[key]['layers'][year].items():
                if spec['warning']:
                    warnings.append(f'- {name} {year}, {measure} layer: "{spec["warning"]}".')
                    cell += f'; {measure} WARNING: {spec["warning"]}'
            cells.append(cell)
        lines.append(f'| {name} | ' + ' | '.join(cells) + ' |')
    lines += [
        '',
        'Warnings that stay on the layer titles:',
        '',
        *warnings,
        '',
        'A status describes the source values and the sum checks. A warning limits one layer only: the total-cases '
        'check of that state and year still passes. The maps are checked by script; the user\'s review in desktop '
        'QGIS is pending (`map_status` = `layers_built_pending_review`). '
        'Population flags, added source units and unallocated reporting units are in each layer\'s notes.',
        '',
        'All four years (2022–2025) are shown for all ten observation states (release A). '
        'Kerala DHS 2024 is retained in `data/observations/kerala/` and in the bottom dengue and chikungunya group.',
        '',
        '## 2. Models and national map - shown',
        '',
        '| Product | Status | Honest reading |',
        '| --- | --- | --- |',
        '| National district malaria map 2022–2025 (36 states/UTs, 682 map units) | **partial** | '
        'Pooled national colour scale over all mapped states and 2022–2025 (`maps/interactive/national/india-district-malaria.geojson`). '
        'Census 2011 fallback or split-district group check used where NCVBDC population failed (`api_basis_<year>`). '
        'Open at start on 2025 API. |',
        '| Six state models, malaria suitability 2023 (Himachal Pradesh, Bihar, Haryana, Punjab, Rajasthan, '
        'Uttarakhand) | **partial** | The calculation is checked (native-pixel and district-join checks in `tests/check_qgis_atlas.py`). The method '
        'is the old one and was not corrected (decision, 12 November 2026). The score is relative environmental '
        'suitability. It is not a tested predictor of cases. Scores are not comparable between states. |',
        f'| Jharkhand malaria pilot 2022-2025, old and corrected method (run `{pilot["run"]}`) | **partial** | '
        'The calculation is checked. ' + result_sentences(pilot) + ' |',
        f'| Madhya Pradesh malaria pilot, version 1, 2022-2025, old and corrected method (run `{mp_pilot["run"]}`) | '
        f'**partial** | Label: {mp_pilot["label"]}. The calculation is checked. ' + result_sentences(mp_pilot) + ' |',
        '| India, malaria counts by state 2022–2023 (local workbook) | **partial** | Raw counts from '
        '`All Diseases.xlsx`. The source records are not validated. No rates. Off by default. |',
        '| Maharashtra, Karnataka and Kerala suitability models (version 1) | **partial** | Checked V1 OLD rasters and '
        'district means cover 2022–2025. V2-H layers are in the V2-H group below. |',
        f'| V2-H malaria habitat suitability, {v2h_yrs[0]}–{v2h_yrs[-1]} (Madhya Pradesh, Jharkhand, Maharashtra, Karnataka, '
        'Kerala, Odisha, Chhattisgarh) | **partial** | Rebuilt under rule N1 (`runs/v2h-2026-11-29/`). '
        'Selected on Madhya Pradesh and Jharkhand 2022–2023 development data after the version 1 hold-out result was seen '
        '(`docs/planning/checks/v2-freeze-2026-11-29/selection.json`). Transfer and hold-out results are in '
        '`docs/planning/checks/b9_2026-11-30/RUN_NOTES.md` and `docs/planning/checks/mhka_2026-11-29/evaluate_output.txt`: '
        'V2-H beat version 1 in Odisha and Chhattisgarh, showed no gain in Maharashtra and Karnataka, and last year\'s rate '
        'beat V2-H everywhere. Relative environmental suitability, not a forecast of cases. |',
        '| V2-H, 7 more states, 2022–2025 (Uttar Pradesh, Bihar, Rajasthan, Haryana, Punjab, Himachal Pradesh, '
        'Uttarakhand) | **partial** | The frozen V2-H method applied by the area tool (`runs/area-shared/`, '
        '`maps/interactive/malaria-v2h-more/`). Not part of the hold-out test. A descriptive 2023 comparison '
        '(`docs/planning/checks/b16_six_2026-12-09/RESULT.md`) found last year\'s rate better than V2-H in all five of '
        'these states with enough cases. Relative environmental suitability, not a forecast of cases. Their outlook '
        '(2022–2025 mean and spread, no backtest) is in its own group below the outlook. |',
        f'| Next year: suitability outlook (7 V2-H states, {outlook_yrs[0]}–{outlook_yrs[-1]}) | **partial** | '
        f'Mean V2-H score of {outlook_yrs[0]}–{outlook_yrs[-1]} plus standard deviation (`0` to `0.08` scale). '
        f'Climatology of {outlook_yrs[0]}–{outlook_yrs[-1]}, not a weather forecast and not a forecast of cases; '
        'climate of the next year is not used (`docs/predictor/OUTLOOK.md`). |',
        '| Next year: 2026 malaria forecast (16 states, persistence) | **partial** | Persistence of 2025 API '
        '(`B0`) plus an empirical 80% uncertainty range from pooled one-year log changes; 64 excluded map units '
        'appear separately (8 unallocated Rajasthan units have no polygon). Not a model of mosquitoes; '
        'population is 2025 NCVBDC, not projected. In the backtest (`docs/predictor/FORECAST.md`), calibration '
        'is poor in Chhattisgarh, Odisha, Jharkhand, Mizoram and Tripura. |',
        '',
        '## 3. Dengue and chikungunya 2024 - off at start (bottom group)',
        '',
        '| State | Dengue | Chikungunya |',
        '| --- | --- | --- |',
    ]
    for name in names:
        lines.append(f'| {name} | ' + ' | '.join(
            other.get((name, disease), {}).get('source_status', 'out_of_scope')
            for disease in ('dengue', 'chikungunya')) + ' |')
    lines += [
        '',
        'The Kerala 2024 layers (verified) and the India dengue and chikungunya count layers sit in the bottom '
        '`Dengue and chikungunya` group of `maps/interactive/india-mosquito-atlas.qgz` (off at start). '
        'Maharashtra is partial: a source is local but not parsed. No acquisition work continues.',
        '',
        '## 4. Method notes',
        '',
        '- Reported cases: NCVBDC annual malaria reports 2022-2025. API = total cases per 1,000 of the NCVBDC '
        'population of the same row and year. New districts and corporations are added to their old parent '
        'district; a count is never split. A missing value is not zero. Evidence: '
        '`data/observations/crosswalk/README.md`, `data/observations/malaria_ncvbdc_2025_notes.md`, '
        '`docs/planning/DECISIONS.md`.',
        '- Six state models: nine fuzzy layers with AHP weights, 2023. `MODEL_OVERVIEW.md`, `RUNNING.md`, '
        '`docs/diagnostics/DIAG-01.md`.',
        '- Jharkhand pilot: `docs/methods/jharkhand_malaria_method.md` (approved 14 November 2026) and '
        '`states/Jharkhand/results/malaria-pilot/RUN_NOTES.md`.',
        '- Madhya Pradesh version 1: the Jharkhand method without change (`docs/planning/DECISIONS.md`, '
        '15 November 2026). Its weights are not justified for Madhya Pradesh. '
        '`states/Madhya Pradesh/results/malaria-pilot/RUN_NOTES.md`.',
        '- Rebuild and check: `/usr/bin/python scripts/build_qgis_atlas.py`, then '
        '`/usr/bin/python tests/check_qgis_atlas.py`.',
        '',
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines))


def export_maps(project_path=ROOT / 'maps' / 'interactive' / 'india-mosquito-atlas.qgz',
                exports_dir=ROOT / 'maps' / 'demonstration'):
    """Reopen the saved project and render one PNG per chosen demonstration layer, with title and legend."""
    from qgis.core import (QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap,
                           QgsLayoutPoint, QgsLayoutSize, QgsLegendRenderer, QgsLegendStyle, QgsPrintLayout,
                           QgsProject, QgsUnitTypes)
    from qgis.PyQt.QtGui import QFont
    from osgeo import gdal

    project = QgsProject()
    if not project.read(str(project_path)):
        raise RuntimeError(f'Cannot reopen {project_path}')
    layers = {layer.name(): layer for layer in project.mapLayers().values()}
    if len(layers) != len(project.mapLayers()):
        raise ValueError('Layer titles must be unique')
    wanted = []
    for key in state_registry.OBSERVATION_STATES:
        entry = state_registry.get(key)
        for measure, word in (('Total cases (indigenous + imported)', 'total-cases'),
                              ('API, total cases per 1,000 population', 'api')):
            wanted.append((f'{entry.name} | Malaria {EXPORT_YEAR} | {measure}',
                           f'{entry.slug}-malaria-{EXPORT_YEAR}-{word}'))
    wanted += PILOT_EXPORTS
    outline = layers['Jharkhand pilot | 2024 | OLD method | district mean score']
    exports_dir.mkdir(parents=True, exist_ok=True)
    mm = QgsUnitTypes.LayoutMillimeters
    written = []
    for title, name in wanted:
        layer = layers[title]
        layout = QgsPrintLayout(project)
        layout.initializeDefaults()
        item = QgsLayoutItemMap(layout)
        item.attemptMove(QgsLayoutPoint(8, 24, mm))
        item.attemptResize(QgsLayoutSize(196, 178, mm))
        item.setLayers([layer])
        item.setCrs(layer.crs())
        item.zoomToExtent(outline.extent() if layer.type() != outline.type() else layer.extent())
        item.setScale(item.scale() * 1.06)
        layout.addLayoutItem(item)
        heading = QgsLayoutItemLabel(layout)
        heading.setText(title)
        bold = QFont('DejaVu Sans', 11)
        bold.setBold(True)
        heading.setFont(bold)
        heading.attemptMove(QgsLayoutPoint(8, 6, mm))
        heading.attemptResize(QgsLayoutSize(281, 16, mm))
        layout.addLayoutItem(heading)
        legend = QgsLayoutItemLegend(layout)
        legend.setAutoUpdateModel(False)
        legend.model().rootGroup().clear()
        node = legend.model().rootGroup().addLayer(layer)
        QgsLegendRenderer.setNodeLegendStyle(node, QgsLegendStyle.Hidden)
        legend.setWrapString(', ')
        legend.setTitle('Legend')
        legend.attemptMove(QgsLayoutPoint(208, 24, mm))
        layout.addLayoutItem(legend)
        note = QgsLayoutItemLabel(layout)
        note.setText(layer.abstract() + '\n\nStatus and limits: docs/demonstration/STATUS.md and the layer notes '
                     'in maps/interactive/india-mosquito-atlas.qgz.')
        note.setFont(QFont('DejaVu Sans', 7))
        note.attemptMove(QgsLayoutPoint(208, 110, mm))
        note.attemptResize(QgsLayoutSize(82, 92, mm))
        layout.addLayoutItem(note)
        settings = QgsLayoutExporter.ImageExportSettings()
        settings.dpi = 120
        path = exports_dir / f'{name}.png'
        gdal.PushErrorHandler('CPLQuietErrorHandler')
        result = QgsLayoutExporter(layout).exportToImage(str(path), settings)
        gdal.PopErrorHandler()
        if result != QgsLayoutExporter.Success:
            raise RuntimeError(f'Could not export {path}')
        written.append(path)
    project.clear()
    return written


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, help='Use this completed 2023 run for its state instead of the latest run')
    parser.add_argument('--skip-exports', action='store_true', help='Skip rendering maps/demonstration/*.png')
    args = parser.parse_args()
    check_observation_layers(ROOT / 'maps' / 'interactive')
    from check_runtime import main as check_runtime
    if check_runtime():
        return 1
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['QT_QPA_PLATFORMTHEME'] = ''
    os.environ['QT_STYLE_OVERRIDE'] = 'Fusion'
    import geopandas as gpd
    import openpyxl
    import pandas as pd
    from qgis.core import (Qgis, QgsApplication, QgsProject, QgsVectorLayer, QgsRasterLayer,
                           QgsFillSymbol, QgsGraduatedSymbolRenderer, QgsRendererRange,
                           QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer,
                           QgsReferencedRectangle, QgsMapSettings, QgsMapRendererParallelJob)
    from qgis.PyQt.QtGui import QColor
    from qgis.PyQt.QtCore import QSize
    selected_runs = {}
    for state in STATES:
        for path in sorted((ROOT / 'runs').glob(f'{state}-2023-*')):
            if not (path / 'run.json').is_file():
                continue
            manifest = json.loads((path / 'run.json').read_text())
            if (manifest.get('status') == 'completed' and manifest.get('state') == state
                    and manifest.get('year') == 2023 and manifest.get('disease') == 'malaria'):
                selected_runs[state] = path
    if args.run:
        run = args.run.resolve()
        manifest = json.loads((run / 'run.json').read_text())
        if (manifest.get('status') != 'completed' or manifest.get('state') not in STATES
                or manifest.get('year') != 2023 or manifest.get('disease') != 'malaria'):
            raise ValueError('Choose a completed supported malaria run for 2023.')
        selected_runs[manifest['state']] = run
    if not selected_runs:
        raise ValueError('Run scripts/run_baseline.py first.')
    missing_states = [state for state in STATES if state not in selected_runs]
    if missing_states:
        print('No completed run; omitted from atlas: ' + ', '.join(missing_states))
    output = ROOT / 'maps' / 'interactive'
    output.mkdir(parents=True, exist_ok=True)
    _, meta_outlook_dir = outlook_meta(output)
    _, _, _, unallocated_forecast = next_year_layers.write_all(output, outlook_dir=meta_outlook_dir)
    country = gpd.read_file(ROOT / 'data/boundaries/source-shapefiles/in.shp').to_crs('EPSG:4326')
    workbook = openpyxl.load_workbook(ROOT / 'data/disease-reports/All Diseases.xlsx', data_only=True)
    for disease in ('Malaria', 'Dengue', 'Chikungunya'):
        records = {normalized(row[1]): row for row in list(workbook[disease].values)[1:] if row[1]}
        names = country['name'].map(normalized)
        missing = [name for name in names if name not in records]
        if missing:
            raise ValueError(f'Unmatched India records for {disease}: {missing}')
        for year, column in ((2022, 3), (2023, 5), (2024, 7)):
            values = []
            for name in names:
                try:
                    value = float(str(records[name][column]).replace(',', '').strip())
                    values.append(value if math.isfinite(value) and value >= 0 else None)
                except (ValueError, TypeError):
                    values.append(None)
            country[f'{disease}_cases_{year}'] = values
    # Keep corrected display names without changing the source boundary file.
    combined = country['name'].str.lower().str.contains('nagar haveli')
    country.loc[combined, 'name'] = 'Dadra and Nagar Haveli and Daman and Diu'
    country['data_note'] = 'Local workbook reported counts; source records not independently revalidated. No incidence rates used.'
    india_path = output / 'india-reported-cases.geojson'
    country.to_file(india_path, driver='GeoJSON')
    models = []
    for state in STATES:
        if state not in selected_runs:
            continue
        run = selected_runs[state]
        entry = state_registry.get(state)
        name, slug = entry.name, entry.slug
        raster_path = output / f'{slug}-malaria-2023.tif'
        shutil.copyfile(run / f'{state}_Suitability_AHP_2023.tif', raster_path)
        districts = gpd.read_file(ROOT / entry.boundary.path)
        districts['district'] = districts['dtname'].str.strip()
        means = pd.read_csv(run / f'{state}_Suitability_ByDistrict_2023.csv')
        if set(districts['district']) != set(means['district']):
            raise ValueError(f'District boundary/result mismatch: {state}')
        districts = districts.merge(means[['district', 'suit_mean']], on='district', validate='one_to_one')
        if districts['suit_mean'].isna().any() or not districts['suit_mean'].between(0, 1.001).all():
            raise ValueError(f'Missing or invalid district suitability: {state}')
        district_path = output / f'{slug}-districts.geojson'
        districts.to_crs('EPSG:4326').to_file(district_path, driver='GeoJSON')
        models.append((state, name, raster_path, district_path, len(districts)))

    v2h_yrs = v2h_years(output)
    outlook_yrs, outlook_dir = outlook_meta(output)

    profile = ROOT / '.cache' / 'qgis-atlas'
    profile.mkdir(parents=True, exist_ok=True)
    app = QgsApplication([], False, str(profile))
    app.initQgis()
    project = QgsProject.instance()
    written_exports = []
    try:
        project.setTitle('India mosquito disease atlas — unified QGIS project')
        project.setFilePathStorage(Qgis.FilePathType.Relative)
        tree = project.layerTreeRoot()

        # 0. Top group: national district malaria map (visible at start: 2025 API, whole India).
        national_info = national_project.add_national_group(tree, project, 0)

        # 1. Observations: all four years (2022-2025) for all 10 states (release A).
        observation_layers = add_observation_group(tree, project, output, 1)
        obs_group = tree.findGroup(OBSERVATION_GROUP)

        # 2-3. Pilot groups: Jharkhand (with 3 reported API baseline/outcome copies) and Madhya Pradesh.
        pilot_layers, pilot_summary = {}, ''
        for position, key in enumerate(PILOT_ORDER, 2):
            pilot_layers[key], summary = add_pilot_group(tree, project, output, position, state_registry.get(key))
            pilot_summary += summary
        if pilot_layers.get('Jharkhand') and obs_group is not None:
            jh_notes = json.loads((output / 'jharkhand-pilot-notes.json').read_text())
            jh_pilot_group = tree.findGroup(jh_notes['group'])
            obs_by_name = {n.name(): n.layer() for n in obs_group.findLayers()}
            for year, title in PILOT_REFERENCES:
                source = obs_by_name[f'Jharkhand | Malaria {year} | API, total cases per 1,000 population']
                copy = source.clone()
                copy.setName(title)
                project.addMapLayer(copy, False)
                jh_pilot_group.addLayer(copy).setItemVisibilityChecked(False)
                pilot_layers['Jharkhand'] += 1
            jh_pilot_group.setName(jh_notes['group'] + PILOT_SUFFIX)

        # 4-7. V1 reference, V2-H, suitability outlook, 2026 forecast.
        add_reference_group(tree, project, output, len(PILOT_ORDER) + 2)
        add_reference_group(tree, project, output, len(PILOT_ORDER) + 3, v2h_group_name(v2h_yrs), V2H_STATES,
                            V2H_FOLDER, V2H_LABEL, V2H_NOTE, 'V2-H', 'V2H', 'v2h', V2H_LIMITS, V2H_LIMITS,
                            V2H_DISTRICT_STEP, years=v2h_yrs)
        add_reference_group(tree, project, output, len(PILOT_ORDER) + 4, V2H_MORE_GROUP, V2H_MORE_STATES,
                            V2H_MORE_FOLDER, V2H_MORE_LABEL, V2H_NOTE, V2H_MORE_METHOD, 'V2H', 'v2h', V2H_LIMITS,
                            V2H_LIMITS, V2H_DISTRICT_STEP, years=V2H_MORE_YEARS)
        add_outlook_group(tree, project, output, len(PILOT_ORDER) + 5, years=outlook_yrs, outlook_dir=outlook_dir)
        add_outlook_group(tree, project, output, len(PILOT_ORDER) + 6, years=V2H_MORE_YEARS,
                          outlook_dir=output / OUTLOOK_MORE_FOLDER, states=V2H_MORE_STATES,
                          group_name=OUTLOOK_MORE_GROUP, vector_folder=OUTLOOK_MORE_FOLDER,
                          extra_note=OUTLOOK_MORE_NOTE)
        add_forecast_group(tree, project, output, len(PILOT_ORDER) + 7, unallocated_forecast)

        # 8. Six 2023 state models.
        model_group = tree.addGroup(MODEL_GROUP)
        for state, name, raster_path, district_path, count in models:
            group = model_group.addGroup(f'{name} — {count} districts')
            raster = QgsRasterLayer(str(raster_path), f'{name} | Malaria suitability 2023 | relative score')
            if not raster.isValid():
                raise ValueError(f'Cannot open suitability raster: {state}')
            shader_function = QgsColorRampShader(0, 1)
            shader_function.setColorRampType(Qgis.ShaderInterpolationMethod.Linear)
            colors = [(0, '#ffffcc'), (0.25, '#fed976'), (0.5, '#fd8d3c'), (0.75, '#e31a1c'), (1, '#800026')]
            shader_function.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c), str(v)) for v, c in colors])
            shader = QgsRasterShader(0, 1)
            shader.setRasterShaderFunction(shader_function)
            renderer = QgsSingleBandPseudoColorRenderer(raster.dataProvider(), 1, shader)
            renderer.setClassificationMin(0)
            renderer.setClassificationMax(1)
            raster.setRenderer(renderer)
            project.addMapLayer(raster, False)
            boundary = QgsVectorLayer(str(district_path), f'{name} | District means — Identify Features', 'ogr')
            if not boundary.isValid() or boundary.featureCount() != count:
                raise ValueError(f'Cannot open district results: {state}')
            boundary.renderer().setSymbol(QgsFillSymbol.createSimple({'style': 'no', 'outline_color': '#303030', 'outline_width': '0.25'}))
            boundary.setDisplayExpression('"district"')
            boundary.setMapTipTemplate('<b>[% "district" %]</b><br>Mean suitability: [% "suit_mean" %]<br>Malaria model, 2023. Not a case count.')
            project.addMapLayer(boundary, False)
            group.addLayer(boundary)
            group.addLayer(raster)
            group.setExpanded(False)
        model_group.setItemVisibilityChecked(False)
        model_group.setExpanded(False)

        # 9-10. India malaria (local workbook), then bottom Dengue and chikungunya group (off at start).
        cases_group = tree.addGroup(INDIA_GROUP_DEMO)
        dengue_group = tree.addGroup(DENGUE_CHIK_GROUP)
        add_kerala_observation_group(project, dengue_group)
        india_dc_group = dengue_group.addGroup(INDIA_DENGUE_CHIK_GROUP)

        for disease in ('Dengue', 'Malaria', 'Chikungunya'):
            for year in (INDIA_MALARIA_YEARS if disease == 'Malaria' else (2024, 2023, 2022)):
                field = f'{disease}_cases_{year}'
                layer = QgsVectorLayer(str(india_path), f'{disease} | {year} | reported case counts (unvalidated source)', 'ogr')
                maximum = max(10001, float(country[field].max()))
                limits = (0, 100, 1000, 5000, 10000, maximum)
                ranges = []
                for index, color in enumerate(('#ffffcc', '#fed976', '#fd8d3c', '#e31a1c', '#800026')):
                    low, high = limits[index:index + 2]
                    symbol = QgsFillSymbol.createSimple({'color': color, 'outline_color': '#666666', 'outline_width': '0.18'})
                    ranges.append(QgsRendererRange(low, high, symbol, f'{low:,.0f}–{high:,.0f} cases'))
                layer.setRenderer(QgsGraduatedSymbolRenderer(field, ranges))
                layer.setDisplayExpression('"name"')
                layer.setMapTipTemplate(f'<b>[% "name" %]</b><br>{disease}, {year}: [% "{field}" %] reported cases<br>Local workbook; records need source review.')
                project.addMapLayer(layer, False)
                target_group = cases_group if disease == 'Malaria' else india_dc_group
                target_group.addLayer(layer)
        cases_group.setIsMutuallyExclusive(True, 0)
        cases_group.setItemVisibilityChecked(False)
        cases_group.setExpanded(False)
        india_dc_group.setIsMutuallyExclusive(True, 0)
        india_dc_group.setItemVisibilityChecked(False)
        india_dc_group.setExpanded(False)
        dengue_group.setItemVisibilityChecked(False)
        dengue_group.setExpanded(False)

        context = QgsVectorLayer(str(india_path), 'India reference — grey also shows missing case values', 'ogr')
        context.renderer().setSymbol(QgsFillSymbol.createSimple({'color': '#dddddd', 'outline_color': '#777777', 'outline_width': '0.2'}))
        project.addMapLayer(context)
        # The neutral reference goes below all colored layers.
        node = tree.findLayer(context.id())
        clone = node.clone()
        tree.removeChildNode(node)
        tree.addChildNode(clone)
        bg = national_info['background']
        view = bg.extent()
        view.scale(1.05)
        project.setCrs(bg.crs())
        project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(view, bg.crs()))
        metadata = project.metadata()
        outlook_span = f'{outlook_yrs[0]}–{outlook_yrs[-1]}'
        v2h_span = f'{min(v2h_yrs)}–{max(v2h_yrs)}'
        metadata.setAbstract('Unified India mosquito disease atlas. Opens on the national district malaria map '
                             '(2025 API, whole India, one pooled colour scale across all mapped states). '
                             'The group New states - malaria observations shows NCVBDC reported cases (total, indigenous) '
                             'and API per 1,000 population across ten states for 2022–2025 (release A). '
                             + pilot_summary +
                             'Three reported API layers at the end of the Jharkhand pilot group show the outcome and baseline. '
                             'State model layers show environmental suitability, not infection probability; '
                             'state weights differ so the six 2023 models are not calibrated for comparisons between states. '
                             f'The V2-H group covers {v2h_span}. '
                             f'The group Next year: suitability outlook shows {outlook_span} mean V2-H scores and spread '
                             'for seven states (not a weather or case forecast). '
                             'The group Next year: 2026 forecast (persistence) shows 2025 API persistence with an '
                             'empirical 80% range across 16 states plus excluded units (not a model of mosquitoes). '
                             'India malaria layers show raw case counts from the local workbook (not validated). '
                             'At the bottom, Dengue and chikungunya (off at start) holds Kerala DHS 2024 layers '
                             '(probable dengue stays separate and is not mapped) and India workbook dengue/chikungunya counts. '
                             'Status table: docs/demonstration/STATUS.md.')
        project.setMetadata(metadata)
        project_path = output / 'india-mosquito-atlas.qgz'
        if not project.write(str(project_path)):
            raise RuntimeError('Could not write the QGIS project')
        settings = QgsMapSettings()
        settings.setLayers(tree.checkedLayers())
        settings.setDestinationCrs(bg.crs())
        settings.setExtent(view)
        settings.setOutputSize(QSize(1000, 1100))
        settings.setBackgroundColor(QColor('white'))
        job = QgsMapRendererParallelJob(settings)
        job.start()
        job.waitForFinished()
        if not job.renderedImage().save(str(ROOT / '.cache' / 'atlas-preview.png')):
            raise RuntimeError('Could not render atlas preview')
        layer_count = len(project.mapLayers())
        project.clear()
        write_status(output=output)
        if not args.skip_exports:
            written_exports = export_maps(project_path=project_path)
        print(f'ATLAS READY: {project_path}\nLayers: {layer_count}; states/UTs: {len(country)}; '
              f'national layers: {national_info["count"]}; state models: {len(models)}; '
              f'model districts: {sum(model[4] for model in models)}; '
              f'malaria observation layers: {observation_layers}; pilot layers: {pilot_layers}; '
              f'demonstration exports: {len(written_exports)}')
        for state, name, _, _, count in models:
            print(f'  {name}: {count} districts; run {selected_runs[state].name}')
    finally:
        project.clear()
        app.exitQgis()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
