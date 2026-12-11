"""Check portable layer paths, group structure, district joins, pixel calculations, clean reopen, and exports."""
import csv
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
from osgeo import gdal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts' / 'multi-state'))
sys.path.insert(0, str(ROOT / 'scripts' / 'observations'))
from run_baseline import STATES
from build_qgis_atlas import (DENGUE_CHIK_GROUP, EXPORT_YEAR, FORECAST_FOLDER, FORECAST_GROUP, FORECAST_TITLE_TEXT,
                              INDIA_DENGUE_CHIK_GROUP, INDIA_GROUP_DEMO, INDIA_MALARIA_YEARS, MODEL_GROUP,
                              OBSERVATION_COLORS, OBSERVATION_GROUP, OBSERVATION_LAYERS, OBSERVATION_YEARS,
                              OUTLOOK_GROUP, OUTLOOK_SPREAD_LIMITS, OUTLOOK_STATES, OUTLOOK_VECTOR_FOLDER,
                              PILOT_EXPORTS, PILOT_REFERENCES, PILOT_SUFFIX, REFERENCE_FOLDER, REFERENCE_GROUP,
                              REFERENCE_LABEL, REFERENCE_RASTER_LIMITS, REFERENCE_SCORES, REFERENCE_STATES,
                              V2H_FOLDER, V2H_LABEL, V2H_LIMITS, V2H_MORE_FOLDER, V2H_MORE_GROUP,
                              V2H_MORE_LABEL, V2H_MORE_METHOD, V2H_MORE_STATES, V2H_MORE_YEARS, V2H_STATES, check_observation_layers,
                              OUTLOOK_MORE_FOLDER, OUTLOOK_MORE_GROUP, OUTLOOK_MORE_NOTE,
                              observation_years, outlook_meta, outlook_title_text, v2h_group_name, v2h_years,
                              write_status)
from national_project import (MEASURES as NATIONAL_MEASURES, NATIONAL_GROUP, NATIONAL_MEASURES_GROUP,
                              NO_REPORTING_NAME, YEARS as NATIONAL_YEARS)
from state_registry import OBSERVATION_STATES
import state_registry
import observations as obs
import kerala_layers as kerala


# Registry key, place among the top groups, polygons, and texts that every score layer note must hold.
PILOTS = (
    ('Jharkhand', 2, 24, ('NOT a case count', 'Limit: 24 districts', 'not exact copies', 'testing effort',
                          'Every score interval', 'never scored as 0', 'under 90%')),
    ('MadhyaPradesh', 3, 50, ('NOT a case count', 'Jharkhand weights, not justified for Madhya Pradesh (version 1)',
                              'Limit: 50 districts', 'not exact copies', 'testing effort', 'Reading:',
                              'never scored as 0', 'under 90%')),
)


def check_national_group(document, layers, folder, index=0):
    """Check the top national district malaria group: borders, no-reporting area, 8 measure layers, background."""
    top = document.findall('./layer-tree-group/layer-tree-group')
    group = top[index]
    assert group.get('name') == NATIONAL_GROUP and group.get('checked') == 'Qt::Checked'
    by_id = {layer.findtext('id'): layer for layer in layers}
    children = [c for c in group if c.tag in ('layer-tree-layer', 'layer-tree-group')]
    assert [(c.tag, c.get('name'), c.get('checked')) for c in children] == [
        ('layer-tree-layer', 'State borders', 'Qt::Checked'),
        ('layer-tree-layer', NO_REPORTING_NAME, 'Qt::Checked'),
        ('layer-tree-group', NATIONAL_MEASURES_GROUP, 'Qt::Checked'),
        ('layer-tree-layer', 'Not covered by the district layer', 'Qt::Checked'),
    ]
    assert by_id[children[0].get('id')].findtext('datasource') == './india-reported-cases.geojson'
    assert by_id[children[1].get('id')].findtext('datasource').startswith('./national/india-district-malaria.geojson|subset=')
    assert by_id[children[3].get('id')].findtext('datasource') == './india-reported-cases.geojson'
    assert (folder / 'national/india-district-malaria.geojson').is_file()
    measures = children[2]
    assert measures.get('mutually-exclusive') == '1' and measures.get('mutually-exclusive-child') == '1'
    nodes = measures.findall('layer-tree-layer')
    expected_names = [f'India districts | Malaria {y} | {label}'
                      for y in NATIONAL_YEARS for _, label, _ in NATIONAL_MEASURES]
    assert [n.get('name') for n in nodes] == expected_names
    assert [n.get('checked') for n in nodes] == ['Qt::Unchecked', 'Qt::Checked'] + ['Qt::Unchecked'] * 6
    for node in nodes:
        layer = by_id[node.get('id')]
        assert layer.findtext('datasource') == './national/india-district-malaria.geojson'
    print(f'PASS national group: {len(nodes)} measure layers + borders + no-reporting area + background; start view 2025 API')


def check_pilot_group(document, layers, atlas, pilot, state, position, districts, required_texts):
    """The pilot group of one state: place, visibility, files, notes and values (JH-MODEL, MP-MODEL)."""
    top = document.findall('./layer-tree-group/layer-tree-group')
    group = scores = top[position]
    expected_name = pilot['group'] + PILOT_SUFFIX if state.key == 'Jharkhand' else pilot['group']
    assert group.get('name') == expected_name, (group.get('name'), expected_name)
    assert group.get('checked') == 'Qt::Unchecked'                      # off by default
    by_id = {layer.findtext('id'): layer for layer in layers}
    if pilot.get('outline'):                                            # outline first (drawn on top), scores in a subgroup
        children = [child for child in group if child.tag in ('layer-tree-layer', 'layer-tree-group')]
        assert [(c.tag, c.get('name'), c.get('checked')) for c in children] == [
            ('layer-tree-layer', pilot['outline'], 'Qt::Checked'), ('layer-tree-group', 'Scores (choose one layer)', 'Qt::Checked')]
        outline = by_id[children[0].get('id')]
        assert outline.findtext('datasource').split('|', 1)[0] == f'./{state.slug}-pilot-districts.geojson'
        assert outline.find(".//renderer-v2//Option[@name='style'][@value='no']") is not None   # outlines only, no fill
        scores = children[1]
        assert all(spec['title'].endswith(pilot['label']) for spec in pilot['layers'])     # the version label on each layer
    assert scores.get('mutually-exclusive') == '1' and scores.get('mutually-exclusive-child') == '0'
    nodes = scores.findall('layer-tree-layer')
    if state.key == 'Jharkhand':
        assert len(nodes) == 19
        assert [n.get('name') for n in nodes[:16]] == [spec['title'] for spec in pilot['layers']]
        assert [n.get('name') for n in nodes[16:]] == [title for _, title in PILOT_REFERENCES]
        assert [n.get('checked') for n in nodes] == ['Qt::Checked'] + ['Qt::Unchecked'] * 18
        score_nodes = nodes[:16]
    else:
        assert [n.get('name') for n in nodes] == [spec['title'] for spec in pilot['layers']] and len(nodes) == 16
        assert [n.get('checked') for n in nodes] == ['Qt::Checked'] + ['Qt::Unchecked'] * 15   # one visible layer
        score_nodes = nodes
    for first, second in zip(pilot['layers'][0::2], pilot['layers'][1::2]):               # old and corrected side by side
        assert (first['method'], second['method']) == ('old', 'corrected')
        assert (first['year'], first['kind']) == (second['year'], second['kind'])
    for node, spec in zip(score_nodes, pilot['layers']):
        layer = by_id[node.get('id')]
        assert layer.findtext('datasource').split('|', 1)[0] == f'./{spec["file"]}', layer.findtext('datasource')
        text = layer.find('userNotes').get('value', '')
        for required in required_texts:
            assert required in text, (spec['title'], required)
    for name, digest in pilot['files_sha256'].items():                  # the atlas files are the published run
        assert hashlib.sha256((atlas / name).read_bytes()).hexdigest() == digest, name
    results = ROOT / 'states' / state.name / 'results' / 'malaria-pilot'
    selection = json.loads((results / 'selection.json').read_text())
    holdout = json.loads((results / 'holdout.json').read_text())
    assert selection['written_utc'] < holdout['written_utc']             # selected before the hold-out years were opened
    assert holdout['selection_sha256'] == hashlib.sha256((results / 'selection.json').read_bytes()).hexdigest()
    assert pilot['selected_corrected'] == selection['selected_corrected'] and pilot['selected'] == selection['selected']
    with (results / 'district_scores.csv').open(newline='') as stream:
        table = {(r['candidate'], r['year'], int(r['objectid'])): r for r in csv.DictReader(stream)}
    assert hashlib.sha256((results / 'district_scores.csv').read_bytes()).hexdigest() == selection['district_scores_sha256']
    features = json.loads((atlas / f'{state.slug}-pilot-districts.geojson').read_text())['features']
    assert len(features) == districts and len({f['properties']['boundary_objectid'] for f in features}) == districts
    candidate = {'old': 'OLD', 'corrected': selection['selected_corrected']}
    for feature in features:
        p = feature['properties']
        for year in ('2022', '2023', '2024', '2025'):
            for method, name in candidate.items():
                row = table[(name, year, p['boundary_objectid'])]
                assert row['district'] == p['district']
                assert p[f'{method}_{year}'] == round(float(row['score_mean']), 4)
                assert p[f'coverage_pct_{method}_{year}'] == round(100 * float(row['coverage']), 1)
            assert (p[f'flag_{year}'] is not None) == (p[f'coverage_pct_corrected_{year}'] < 90)
    for spec in pilot['layers']:
        if spec['kind'] != 'raster':
            continue
        raster = gdal.Open(str(atlas / spec['file']))
        band = raster.GetRasterBand(1)
        values = band.ReadAsArray()
        valid = values != band.GetNoDataValue()
        assert band.GetNoDataValue() == -9999 and valid.any()
        assert values[valid].min() > 0 and values[valid].max() <= 1      # no missing input scored as 0
    print(f'PASS {state.name} pilot: {len(nodes)} score layers' + (' and the outline layer' if pilot.get('outline') else '')
          + f', off by default, one score layer visible; files equal the published run; '
          f'{districts} district joins; selection {selection["written_utc"]} before hold-out {holdout["written_utc"]}')


def check_reference_group(document, layers, folder, index=4, group_name=REFERENCE_GROUP, expected_states=REFERENCE_STATES,
                          reference_folder=REFERENCE_FOLDER, label=REFERENCE_LABEL, method='OLD method', suffix='V1-OLD',
                          field_prefix='old', limits=REFERENCE_RASTER_LIMITS, years=OBSERVATION_YEARS):
    """Check the portable layers, display scale, and default year of each state."""
    root = document.find('layer-tree-group')
    group = root.findall('layer-tree-group')[index]
    assert group.get('name') == group_name and group.get('checked') == 'Qt::Unchecked'
    states = group.findall('layer-tree-group')
    assert tuple(state.get('name') for state in states) == expected_states
    by_id = {layer.findtext('id'): layer for layer in layers}
    for state in states:
        name = state.get('name')
        outline = state.findall('layer-tree-layer')
        assert len(outline) == 1 and outline[0].get('checked') == 'Qt::Checked'
        boundary = f'./{reference_folder}/{name}-district-suitability.geojson'
        assert by_id[outline[0].get('id')].findtext('datasource') == boundary
        assert (folder / boundary).is_file()
        scores = state.find('layer-tree-group')
        assert scores.get('name') == REFERENCE_SCORES and scores.get('mutually-exclusive') == '1'
        nodes = scores.findall('layer-tree-layer')
        assert len(nodes) == 2 * len(years)
        assert [n.get('checked') for n in nodes] == ['Qt::Checked'] + ['Qt::Unchecked'] * (len(nodes) - 1)
        for raster_node, district_node, year in zip(nodes[::2], nodes[1::2], years):
            raster = by_id[raster_node.get('id')]
            district = by_id[district_node.get('id')]
            title = f'{name} | {year} | {method}'
            assert raster.findtext('layername') == f'{title} | suitability score, 1 km'
            assert district.findtext('layername') == f'{title} | district mean score'
            path = raster.findtext('datasource')
            assert path == f'./{reference_folder}/{name}-{year}-{suffix}.tif' and (folder / path).is_file()
            assert district.findtext('datasource') == boundary
            assert district.find('renderer-v2').get('attr') == f'{field_prefix}_{year}'
            assert f'coverage_pct_{year}' in district.findtext('mapTip')
            assert all(label in layer.findtext('abstract') for layer in (raster, district))
            renderer = raster.find('./pipe/rasterrenderer')
            assert renderer.get('type') == 'singlebandpseudocolor' and renderer.get('band') == '1'
            assert tuple(float(renderer.get(k)) for k in ('classificationMin', 'classificationMax')) == limits
            assert tuple(item.get('color') for item in renderer.findall('./rastershader/colorrampshader/item')) == OBSERVATION_COLORS


def check_v2h_group(document, layers, folder, index=5):
    years = v2h_years(folder)
    check_reference_group(document, layers, folder, index, v2h_group_name(years), V2H_STATES, V2H_FOLDER, V2H_LABEL,
                          'V2-H', 'V2H', 'v2h', V2H_LIMITS, years=years)
    manifest = json.loads((folder / V2H_FOLDER / 'manifest.json').read_text())
    assert set(manifest) >= {f'{s}-{y}-V2H.tif' for s in V2H_STATES for y in years}
    for name, record in manifest.items():
        assert hashlib.sha256((folder / V2H_FOLDER / name).read_bytes()).hexdigest() == record['sha256'], name


def check_v2h_more_group(document, layers, folder, index=6):
    """The 7 states that the area tool built with the frozen V2-H method (runs/area-shared/), not tested."""
    check_reference_group(document, layers, folder, index, V2H_MORE_GROUP, V2H_MORE_STATES, V2H_MORE_FOLDER,
                          V2H_MORE_LABEL, V2H_MORE_METHOD, 'V2H', 'v2h', V2H_LIMITS, years=V2H_MORE_YEARS)
    manifest = json.loads((folder / V2H_MORE_FOLDER / 'manifest.json').read_text())
    assert set(manifest) == ({f'{s}-{y}-V2H.tif' for s in V2H_MORE_STATES for y in V2H_MORE_YEARS}
                             | {f'{s}-district-suitability.geojson' for s in V2H_MORE_STATES})
    for name, record in manifest.items():
        assert hashlib.sha256((folder / V2H_MORE_FOLDER / name).read_bytes()).hexdigest() == record['sha256'], name


def check_outlook_group(document, layers, folder, index=6, states=OUTLOOK_STATES, group_name=OUTLOOK_GROUP,
                        vector_folder=OUTLOOK_VECTOR_FOLDER, years=None, outlook_dir=None, note=None):
    """Check a suitability outlook group: expected/spread rasters and district means for each state."""
    meta_years, meta_dir = outlook_meta(folder)
    years = meta_years if years is None else years
    outlook_dir = meta_dir if outlook_dir is None else outlook_dir
    title_text = outlook_title_text(years)
    rel_dir = Path(os.path.relpath(outlook_dir, folder)).as_posix()
    if not rel_dir.startswith('..'):
        rel_dir = f'./{rel_dir}'                     # QGIS writes a subfolder of the project folder as ./<folder>
    root = document.find('layer-tree-group')
    group = root.findall('layer-tree-group')[index]
    assert group.get('name') == group_name and group.get('checked') == 'Qt::Unchecked'
    state_groups = group.findall('layer-tree-group')
    assert tuple(s.get('name') for s in state_groups) == states
    by_id = {layer.findtext('id'): layer for layer in layers}
    required_attrs = {'expected_score', 'lowest_year', 'highest_year', 'rank_in_state', 'below_90_percent_any_year'}
    for state in state_groups:
        name = state.get('name')
        outline_nodes = state.findall('layer-tree-layer')
        assert len(outline_nodes) == 1 and outline_nodes[0].get('checked') == 'Qt::Checked'
        vector_rel = f'./{vector_folder}/{name}-outlook.geojson'
        assert by_id[outline_nodes[0].get('id')].findtext('datasource') == vector_rel
        assert (folder / vector_rel).is_file()
        props = json.loads((folder / vector_rel).read_text())['features'][0]['properties']
        assert required_attrs <= set(props), (name, set(props))

        scores = state.find('layer-tree-group')
        assert scores.get('name') == REFERENCE_SCORES and scores.get('mutually-exclusive') == '1'
        nodes = scores.findall('layer-tree-layer')
        assert len(nodes) == 3
        assert [n.get('checked') for n in nodes] == ['Qt::Checked', 'Qt::Unchecked', 'Qt::Unchecked']
        exp_raster, district, spread_raster = (by_id[n.get('id')] for n in nodes)
        for layer in (exp_raster, district, spread_raster):
            assert title_text in layer.findtext('layername')
        exp_path = f'{rel_dir}/{name}-expected-score.tif'
        spread_path = f'{rel_dir}/{name}-score-spread.tif'
        assert exp_raster.findtext('datasource') == exp_path and (folder / exp_path).is_file()
        assert spread_raster.findtext('datasource') == spread_path and (folder / spread_path).is_file()
        assert district.findtext('datasource') == vector_rel
        assert f'{years[0]}–{years[-1]} mean' in district.findtext('mapTip')
        if note:
            assert all(note in layer.findtext('abstract') for layer in (exp_raster, district, spread_raster))
        assert district.find('renderer-v2').get('attr') == 'expected_score'
        for raster, limits in ((exp_raster, V2H_LIMITS), (spread_raster, OUTLOOK_SPREAD_LIMITS)):
            renderer = raster.find('./pipe/rasterrenderer')
            assert renderer.get('type') == 'singlebandpseudocolor' and renderer.get('band') == '1'
            assert tuple(float(renderer.get(k)) for k in ('classificationMin', 'classificationMax')) == limits
            assert tuple(item.get('color') for item in renderer.findall('./rastershader/colorrampshader/item')) == OBSERVATION_COLORS


def check_forecast_group(document, layers, folder, index):
    """Check the 2026 persistence forecast group: excluded layer, forecast API, expected cases."""
    root = document.find('layer-tree-group')
    group = root.findall('layer-tree-group')[index]
    assert group.get('name') == FORECAST_GROUP and group.get('checked') == 'Qt::Unchecked'
    by_id = {layer.findtext('id'): layer for layer in layers}
    excluded_nodes = group.findall('layer-tree-layer')
    assert len(excluded_nodes) == 1 and excluded_nodes[0].get('checked') == 'Qt::Checked'
    excluded = by_id[excluded_nodes[0].get('id')]
    excluded_rel = f'./{FORECAST_FOLDER}/forecast-2026-excluded.geojson'
    assert FORECAST_TITLE_TEXT in excluded.findtext('layername')
    assert excluded.findtext('datasource') == excluded_rel and (folder / excluded_rel).is_file()
    excluded_features = json.loads((folder / excluded_rel).read_text())['features']
    assert len(excluded_features) == 64 and {'kind', 'reason'} <= set(excluded_features[0]['properties'])

    measures = group.find('layer-tree-group')
    assert measures is not None and measures.get('mutually-exclusive') == '1'
    nodes = measures.findall('layer-tree-layer')
    assert len(nodes) == 3 and [n.get('checked') for n in nodes] == ['Qt::Checked', 'Qt::Unchecked', 'Qt::Unchecked']
    forecast_rel = f'./{FORECAST_FOLDER}/forecast-2026.geojson'
    assert (folder / forecast_rel).is_file()
    forecast_features = json.loads((folder / forecast_rel).read_text())['features']
    assert len(forecast_features) == 410
    union_polys = [f['properties']['polygon_objectid'] for f in forecast_features
                   if f['properties']['boundary_objectid'] == '504;518']
    assert sorted(union_polys) == [504, 518]
    required_attrs = {
        'api_2025', 'forecast_api', 'lower_api', 'upper_api',
        'expected_cases_point', 'expected_cases_lower', 'expected_cases_upper',
        'population_000', 'population_basis', 'flags', 'method', 'api_rank_in_state',
    }
    assert required_attrs <= set(forecast_features[0]['properties'])
    for node, expected_attr in zip(nodes, ('forecast_api', 'expected_cases_point', 'api_rank_in_state')):
        layer = by_id[node.get('id')]
        assert FORECAST_TITLE_TEXT in layer.findtext('layername')
        assert layer.findtext('datasource') == forecast_rel
        renderer = layer.find('renderer-v2')
        assert renderer.get('type') == 'graduatedSymbol' and renderer.get('attr') == expected_attr
        if expected_attr == 'api_rank_in_state':
            bounds = [(float(r.get('lower')), float(r.get('upper'))) for r in renderer.findall('./ranges/range')]
            assert len(bounds) == 5
            for value in (0.0, 0.1, 0.2, 0.4, 0.6, 0.8, 0.9999, 0.19999, 0.39999):
                assert sum(lo <= value <= hi for lo, hi in bounds) == 1, value

def main():
    gdal.UseExceptions()
    os.chdir('/')                                             # relative paths must not depend on the start folder
    atlas = ROOT / 'maps' / 'interactive'
    assert (atlas / 'new-states-malaria-notes.json').is_file()
    check_observation_layers(atlas)
    project_path = atlas / 'india-mosquito-atlas.qgz'
    with zipfile.ZipFile(project_path) as archive:
        document = ET.fromstring(archive.read(next(name for name in archive.namelist() if name.endswith('.qgs'))))
    layers = document.findall('./projectlayers/maplayer')
    assert len({l.findtext('layername') for l in layers}) == len(layers), 'Layer titles must be unique'

    pilots = {key: json.loads((atlas / f'{state_registry.get(key).slug}-pilot-notes.json').read_text()) for key, *_ in PILOTS}
    pilot_layers = sum(len(pilot['layers']) + bool(pilot.get('outline')) for pilot in pilots.values()) + len(PILOT_REFERENCES)
    v2h_yrs = v2h_years(atlas)
    reference_layers = (len(REFERENCE_STATES) * (1 + 2 * len(OBSERVATION_YEARS)) + len(V2H_STATES) * (1 + 2 * len(v2h_yrs))
                        + len(V2H_MORE_STATES) * (1 + 2 * len(V2H_MORE_YEARS)))
    outlook_layers = (len(OUTLOOK_STATES) + len(V2H_MORE_STATES)) * 4
    forecast_layers = 4
    observations = sum(len(observation_years(key)) * len(OBSERVATION_LAYERS) for key in OBSERVATION_STATES)
    assert observations == 120, observations                    # release A: all 4 years for all 10 states
    national_layers = len(NATIONAL_YEARS) * len(NATIONAL_MEASURES) + 3
    india_malaria_layers = len(INDIA_MALARIA_YEARS)
    dengue_chik_layers = 4 + 6                                # 4 Kerala DHS + 6 India dengue/chikungunya
    expected_total = (national_layers + observations + pilot_layers + reference_layers
                      + outlook_layers + forecast_layers + 2 * len(STATES) + india_malaria_layers
                      + dengue_chik_layers + 1)
    assert len(layers) == expected_total, (len(layers), expected_total)

    top = document.findall('./layer-tree-group/layer-tree-group')
    assert [(g.get('name'), g.get('checked')) for g in top] == [
        (NATIONAL_GROUP, 'Qt::Checked'),
        (OBSERVATION_GROUP, 'Qt::Unchecked'),
        ('State models - Jharkhand malaria (pilot)' + PILOT_SUFFIX, 'Qt::Unchecked'),
        ('State models - Madhya Pradesh malaria (version 1: Jharkhand weights, not justified for Madhya Pradesh)', 'Qt::Unchecked'),
        (REFERENCE_GROUP, 'Qt::Unchecked'),
        (v2h_group_name(v2h_yrs), 'Qt::Unchecked'),
        (V2H_MORE_GROUP, 'Qt::Unchecked'),
        (OUTLOOK_GROUP, 'Qt::Unchecked'),
        (OUTLOOK_MORE_GROUP, 'Qt::Unchecked'),
        (FORECAST_GROUP, 'Qt::Unchecked'),
        (MODEL_GROUP, 'Qt::Unchecked'),
        (INDIA_GROUP_DEMO, 'Qt::Unchecked'),
        (DENGUE_CHIK_GROUP, 'Qt::Unchecked'),
    ], [(g.get('name'), g.get('checked')) for g in top]
    root_layers = document.findall('./layer-tree-group/layer-tree-layer')
    assert [(n.get('name'), n.get('checked')) for n in root_layers] == [
        ('India reference — grey also shows missing case values', 'Qt::Checked'),
    ]

    check_national_group(document, layers, atlas, 0)
    for key, position, districts, required_texts in PILOTS:
        check_pilot_group(document, layers, atlas, pilots[key], state_registry.get(key), position, districts, required_texts)
    check_reference_group(document, layers, atlas, 4)
    check_v2h_group(document, layers, atlas, 5)
    check_v2h_more_group(document, layers, atlas, 6)
    check_outlook_group(document, layers, atlas, 7)
    check_outlook_group(document, layers, atlas, 8, V2H_MORE_STATES, OUTLOOK_MORE_GROUP, OUTLOOK_MORE_FOLDER,
                        V2H_MORE_YEARS, atlas / OUTLOOK_MORE_FOLDER, OUTLOOK_MORE_NOTE)
    check_forecast_group(document, layers, atlas, 9)

    for layer in layers:
        path = Path(layer.findtext('datasource').split('|', 1)[0])
        assert not path.is_absolute(), path
        assert (atlas / path).is_file(), path

    # Observations: 10 states x 4 years x 3 measures (release A); no Kerala DHS here.
    obs_group = top[1]
    malaria_groups = obs_group.findall('layer-tree-group')
    assert len(malaria_groups) == len(OBSERVATION_STATES)
    for key, state_group in zip(OBSERVATION_STATES, malaria_groups):
        nodes = state_group.findall('layer-tree-layer')
        name = state_registry.get(key).name
        assert [n.get('name').split(' - WARNING:')[0] for n in nodes] == [
            f'{name} | Malaria {year} | {label}' for year in observation_years(key)
            for _, label in OBSERVATION_LAYERS]

    # India malaria group (top index 11): 2023 and 2022 only.
    india_layers = top[11].findall('layer-tree-layer')
    assert [n.get('name').split(' | ')[:2] for n in india_layers] == [
        ['Malaria', str(year)] for year in INDIA_MALARIA_YEARS]

    # Bottom Dengue and chikungunya group (top index 12): Kerala DHS 2024 + India dengue/chikungunya.
    dengue_subgroups = top[12].findall('layer-tree-group')
    assert [g.get('name') for g in dengue_subgroups] == [kerala.GROUP, INDIA_DENGUE_CHIK_GROUP]
    kerala_group, india_dc_group = dengue_subgroups
    assert kerala_group.get('checked') == 'Qt::Unchecked'
    assert kerala_group.get('mutually-exclusive') == '1'
    assert kerala_group.get('mutually-exclusive-child') == '0'
    nodes = kerala_group.findall('layer-tree-layer')
    assert len(nodes) == 4
    assert [n.get('name') for n in nodes] == [spec['title'] for spec in kerala.SPECS]
    assert [n.get('checked') for n in nodes] == ['Qt::Checked'] + ['Qt::Unchecked'] * 3
    by_id = {layer.findtext('id'): layer for layer in layers}
    qlr = ET.parse(ROOT / 'data/observations/kerala' / kerala.QLR).getroot()
    definitions = {l.findtext('layername'): l for l in qlr.findall('./maplayers/maplayer')}
    for node, spec in zip(nodes, kerala.SPECS):
        layer = by_id[node.get('id')]
        expected = definitions[spec['title']]
        assert layer.findtext('datasource') == '../../data/observations/kerala/districts_2024.json'
        assert layer.findtext('layername') == spec['title']
        assert layer.findtext('mapTip') == expected.findtext('mapTip')
        assert layer.find('userNotes').get('value') == expected.find('userNotes').get('value')
        rules = layer.findall('./renderer-v2/rules/rule')
        source_rules = expected.findall('./renderer-v2/rules/rule')
        assert len(rules) == len(source_rules) == 6
        assert [(r.get('filter'), r.get('label')) for r in rules] == [(r.get('filter'), r.get('label')) for r in source_rules]
        assert rules[0].get('filter') == f'"{spec["field"]}" IS NULL'
        assert rules[1].get('filter') == f'"{spec["field"]}" = 0'
    kerala_output = ROOT / 'data/observations/kerala'
    kerala.check_geojson(json.loads((kerala_output / kerala.GEOJSON).read_text()),
                         kerala.expected_geojson(kerala_output), obs.read(kerala_output / 'observations_2024.csv'))

    assert india_dc_group.get('checked') == 'Qt::Unchecked' and india_dc_group.get('mutually-exclusive') == '1'
    dc_nodes = india_dc_group.findall('layer-tree-layer')
    assert [n.get('name').split(' | ')[:2] for n in dc_nodes] == [
        [d, str(y)] for d in ('Dengue', 'Chikungunya') for y in (2024, 2023, 2022)]

    indigenous = next(l for l in layers if 'Karnataka | Malaria 2023 | Indigenous cases' in l.findtext('layername', ''))
    assert 'NCVBDC 2023' in indigenous.findtext('mapTip')
    assert 'Layer: indigenous cases only.' in indigenous.findtext('abstract')
    for state in STATES:
        os.environ['SOP_STATE'] = state
        os.environ['SOP_YEARS'] = '2023'
        sys.modules.pop('state_config', None)
        config = importlib.import_module('state_config')
        names = [feature['properties']['dtname'].strip()
                 for feature in json.loads(Path(config.DISTRICT_PATH).read_text())['features']]
        matched_names = [config.NAME_MAP.get(name, name) for name in names]
        assert len(set(matched_names)) == len(names), f'Duplicate district match: {state}'
        assert all(name in config.GOVT_DATA for name in matched_names), f'Incomplete government join: {state}'
        runs = sorted(path for path in (ROOT / 'runs').glob(f'{state}-2023-*')
                      if (path / 'run.json').is_file()
                      and json.loads((path / 'run.json').read_text()).get('status') == 'completed')
        run = runs[-1]
        metadata = json.loads((run / 'run.json').read_text())
        slug = ('himachal-pradesh' if state == 'HimachalPradesh' else state.lower())
        raster = gdal.Open(str(atlas / f'{slug}-malaria-2023.tif'))
        values = raster.ReadAsArray()
        nodata = raster.GetRasterBand(1).GetNoDataValue()
        valid = np.isfinite(values) & (values != nodata)
        assert valid.any() and values[valid].min() >= 0 and values[valid].max() <= 1.001
        samples = np.argwhere(valid)
        samples = samples[np.linspace(0, len(samples) - 1, 25, dtype=int)]
        matrix = config.AHP_MATRIX
        weights = dict(zip(config.CRITERIA, (matrix / matrix.sum(axis=0)).mean(axis=1)))
        expected = np.zeros(len(samples))
        templates = {**config.YEARLY_LAYERS, **config.STATIC_LAYERS}
        transform = raster.GetGeoTransform()
        height, width = values.shape
        bounds = (transform[0], transform[3] + height * transform[5],
                  transform[0] + width * transform[1], transform[3])
        input_coverage = np.ones(values.shape, dtype=bool)
        for criterion, template in templates.items():
            source = gdal.Open(str(Path(config.BASE_FOLDER) / template.format(state=state, year=2023)))
            assert source.GetProjection() == raster.GetProjection(), 'Pixel check requires matching CRS'
            aligned = gdal.Warp('', source, format='MEM', dstSRS=raster.GetProjection(),
                                outputBounds=bounds, width=width, height=height,
                                resampleAlg='near', dstNodata=-9999, outputType=gdal.GDT_Float64,
                                errorThreshold=0, overviewLevel='NONE')
            band = aligned.GetRasterBand(1)
            aligned_values = band.ReadAsArray()
            input_coverage &= ((band.GetMaskBand().ReadAsArray() != 0)
                               & np.isfinite(aligned_values) & (aligned_values != -9999))
            inverse = gdal.InvGeoTransform(source.GetGeoTransform())
            for index, (row, col) in enumerate(samples):
                x, y = gdal.ApplyGeoTransform(transform, float(col) + 0.5, float(row) + 0.5)
                sx, sy = gdal.ApplyGeoTransform(inverse, x, y)
                if abs(sx - round(sx)) < 1e-8:
                    sx = round(sx)
                if abs(sy - round(sy)) < 1e-8:
                    sy = round(sy)
                value = float(source.ReadAsArray(math.floor(sx), math.floor(sy), 1, 1)[0, 0])
                assert np.isfinite(value) and 0 <= value <= 1.001, (state, criterion, row, col, sx, sy, value)
                expected[index] += value * float(f'{weights[criterion]:.4f}')
        actual = np.array([values[row, col] for row, col in samples])
        np.testing.assert_allclose(actual, expected, rtol=1e-6, atol=1e-7, err_msg=state)
        np.testing.assert_array_equal(valid, input_coverage, err_msg=f'{state}: missing inputs must remain NoData')
        with (run / f'{state}_Suitability_ByDistrict_2023.csv').open() as stream:
            rows = list(csv.DictReader(stream))
        features = json.loads((atlas / f'{slug}-districts.geojson').read_text())['features']
        lookup = {row['district']: float(row['suit_mean']) for row in rows}
        assert len(features) == len(rows) == metadata['district_rows']
        assert len(lookup) == len(rows)
        for feature in features:
            assert feature['properties']['suit_mean'] == lookup[feature['properties']['district']]
        stats = json.loads((run / 'validation.json').read_text())
        assert stats['matched_districts'] == len(rows)
        assert stats['ir']['n'] + len(stats['excluded_ir_districts']) == len(rows)
        assert stats['api']['n'] == len(rows)
        print(f'PASS {state}: 25 native pixel calculations; {len(rows)} district joins')

    # Clean reopen in a fresh QGIS profile, relative paths, start view, and visible layers.
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    os.environ['QT_QPA_PLATFORMTHEME'] = ''
    os.environ['QT_STYLE_OVERRIDE'] = 'Fusion'
    from qgis.core import QgsApplication, QgsMapLayerType, QgsProject
    with tempfile.TemporaryDirectory() as profile:
        app = QgsApplication([], False, profile)
        app.initQgis()
        try:
            opened = QgsProject.instance()
            assert opened.read(str(project_path))
            loaded = list(opened.mapLayers().values())
            assert len(loaded) == len(layers) and all(layer.isValid() for layer in loaded)
            assert all(layer.featureCount() > 0 for layer in loaded if layer.type() == QgsMapLayerType.VectorLayer)
            assert opened.crs().authid() == 'EPSG:4326', opened.crs().authid()
            extent = opened.viewSettings().defaultViewExtent()
            assert extent.xMinimum() < 70 and extent.xMaximum() > 95 and extent.yMinimum() < 8 and extent.yMaximum() > 35
            visible = sorted(layer.name() for layer in opened.layerTreeRoot().checkedLayers())
            assert visible == sorted([
                'State borders',
                NO_REPORTING_NAME,
                'India districts | Malaria 2025 | API, total cases per 1,000 population',
                'Not covered by the district layer',
                'India reference — grey also shows missing case values',
            ]), visible
            opened.clear()
        finally:
            app.exitQgis()

    exports_dir = ROOT / 'maps' / 'demonstration'
    expected_exports = {f'{state_registry.get(key).slug}-malaria-{EXPORT_YEAR}-{measure}'
                        for key in OBSERVATION_STATES for measure in ('total-cases', 'api')}
    expected_exports.update(stem for _, stem in PILOT_EXPORTS)
    expected_exports.update(f'india-district-malaria-{y}-{w}' for y in (2023, 2025) for w in ('total-cases', 'api'))
    assert all((exports_dir / f'{stem}.png').stat().st_size > 20000 for stem in expected_exports)

    status_path = ROOT / 'docs' / 'demonstration' / 'STATUS.md'
    with tempfile.TemporaryDirectory() as scratch:
        write_status(Path(scratch) / 'STATUS.md', output=atlas)
        assert (Path(scratch) / 'STATUS.md').read_text() == status_path.read_text(), 'STATUS.md is stale; rebuild'

    print(f'PASS atlas: {len(layers)} relative data paths; clean reopen; whole-India 2025 API start view; '
          f'all six state models; {len(expected_exports)} map exports; status table current')


if __name__ == '__main__':
    main()
