"""North-east states (Arunachal Pradesh, Assam, Manipur, Meghalaya, Nagaland): NCVBDC malaria 2022-2025 observation maps.

Mizoram and Tripura were done in B8. The shared observation tables, crosswalk.csv and population_check.csv are hashed
by the V2 freeze record and must not change, so this wrapper runs the existing scripts unchanged on the five states
and writes NEW files only:

  data/observations/ne/malaria_ncvbdc_ne_2022_2024.csv     parse_ncvbdc_malaria.py, STATES = the five
  data/observations/ne/malaria_ncvbdc_ne_2025.csv (+ notes) parse_ncvbdc_malaria_2025.py, pages 2, 3 and 8
  data/observations/ne/crosswalk_ne.csv, population_check_ne.csv   crosswalk.py functions, NE_RULES below
  maps/interactive/ne/<state>-malaria-observations.geojson (+ notes, layer checks)   build_malaria_layers.py

Source quirks handled here (each is written into the notes of the affected row):
- 2023 workbook: the Arunachal block ends with "Arunachal Pra. Total" (abbreviated).
- 2024 workbook: the Arunachal block ends with a row labelled "Arunachal Pradesh" and no "Total".
- 2025 PDF page index 2 starts with a title line ("National") and a blank line before the table header; the two
  lines are skipped for parsing, and every "table 1, line N" note is given the true line of
  `pdftotext -layout -f 2 -l 2` (N + 2).
Poppler pdftotext must be first on PATH for the 2025 step (Xpdf 4.00 gives another layout).

  python scripts/observations/ne_states.py parse
  python scripts/observations/ne_states.py crosswalk
  python scripts/observations/ne_states.py layers
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'scripts'))

NE = ("Arunachal Pradesh", "Assam", "Manipur", "Meghalaya", "Nagaland")
DATA = ROOT / 'data/observations/ne'
TABLE = DATA / 'malaria_ncvbdc_ne_2022_2024.csv'
TABLE_2025 = DATA / 'malaria_ncvbdc_ne_2025.csv'
NOTES_2025 = DATA / 'malaria_ncvbdc_ne_2025_notes.md'
CROSSWALK = DATA / 'crosswalk_ne.csv'
POP_CHECK = DATA / 'population_check_ne.csv'
LAYERS = ROOT / 'maps/interactive/ne'
PAGE_OFFSET = {2: 2}
# Meghalaya: four post-2011 polygons have no Census 2011 value in output.shp, and their 2011 parent polygon carries
# the pre-split Census total (East Garo Hills 317,917 includes North Garo Hills). West + East Jaintia Hills both lack a
# Census value and stay census_unavailable.
CENSUS_PAIRS = (('Meghalaya', 'East Garo Hills', 'North Garo Hills'), ('Meghalaya', 'West Garo Hills', 'South West Garo Hills'),
                ('Meghalaya', 'West Khasi Hills', 'South West Khasi Hills'))
PAGES_2025 = (2, 3, 8)
# 2025 PDF print quirks fixed before parsing: (regex, replacement, row note, state). Only spaces are inserted, so line
# numbers and cell values do not change; the layer builder still quotes the original printed line.
TEXT_FIXES = ()
BOUNDARY_NAMES = {}   # NCVBDC state name -> output.shp statename where they differ (set by a group's settings)
NOTES_JSON = 'ne-states-malaria-notes.json'
CHECKS_CSV = DATA / 'malaria_layer_checks_ne.csv'
AP_TOTAL_NOTES = {
    'ncvbdc_malaria_2023': "printed label 'Arunachal Pra. Total' (abbreviated); read as the Arunachal Pradesh total",
    'ncvbdc_malaria_2024': "printed label 'Arunachal Pradesh' with no 'Total'; the row closes the Arunachal block",
}


def parse_2022_2024():
    import parse_ncvbdc_malaria as p
    p.STATES = NE
    original = p.total_label_state

    def total_label_state(row):
        state = original(row)
        if state == 'Arunachal Pra.':
            return 'Arunachal Pradesh'
        if state is None and row[0] in (None, '') and isinstance(row[1], str) and row[1].strip() == 'Arunachal Pradesh' \
                and row[2] in (None, ''):
            return 'Arunachal Pradesh'
        return state
    p.total_label_state = total_label_state
    rows = []
    for year, fname, source_id in p.SOURCES:
        rows += p.parse_file(year, fname, source_id)
    for r in rows:
        if r['state'] == 'Arunachal Pradesh' and r['unit_type'] == p.observations.TOTAL_TYPE and r['source_id'] in AP_TOTAL_NOTES:
            r['notes'] = '; '.join(n for n in (r['notes'], AP_TOTAL_NOTES[r['source_id']]) if n)
    DATA.mkdir(parents=True, exist_ok=True)
    p.observations.write(TABLE, rows)
    found = sorted({(r['state'], r['period_start'][:4]) for r in rows})
    print(f'{TABLE.relative_to(ROOT)}: {len(rows)} rows, {len(found)} state-years')
    return found


def parse_2025():
    import parse_ncvbdc_malaria_2025 as p
    p.STATES = NE
    p.ROW = re.compile(r"^\s*(?:(\d+)\s+)?(" + "|".join(NE) + r")\s{2,}(.*?)\s{2,}(\d.*)$")
    p.PAGES = PAGES_2025
    p.OUT, p.NOTES = TABLE_2025, NOTES_2025
    original_text, original_parse = p.page_text, p.parse_page
    def page_text(page):
        text = '\n'.join(original_text(page).splitlines()[PAGE_OFFSET.get(page, 0):])
        for pattern, replacement, _, _ in TEXT_FIXES:
            text = re.sub(pattern, replacement, text)
        return text
    p.page_text = page_text

    def parse_page(text, page):
        rows = original_parse(text, page)
        for r in rows:
            r['notes'] = re.sub(r'table 1, line (\d+)',
                                lambda m: f'table 1, line {int(m[1]) + PAGE_OFFSET.get(page, 0)}', r['notes'])
            for _, _, note, state in TEXT_FIXES:
                if r['state'] == state:
                    r['notes'] += '; ' + note
            if page in PAGE_OFFSET:
                r['notes'] += (f"; page {page} begins with a title line and a blank line; line number is that of "
                               f"pdftotext -layout -f {page} -l {page}")
        return rows
    p.parse_page = parse_page
    DATA.mkdir(parents=True, exist_ok=True)
    return p.main()


# ------------------------------------------------------------------ crosswalk
GK = '(general knowledge, not from a local file)'
DECIDED = ('decision 30 Nov 2026 (Lane B under the user\'s delegation): add cases and population into the parent; '
           'population footprint against Census 2011 in population_check_ne.csv')


def child(parent, created=''):
    return (parent, 'aggregate_up', f'district created after the boundary file was made{created}; no polygon of its own; '
                                     f'parent {parent} {GK}; {DECIDED}')


def rename(target, why='spelling variant'):
    return (target, 'rename', f'{why}; the boundary file spells it {target}')


SIANG = ('West Siang', 'East Siang')
SIANG_NOTE = ('one union map unit West Siang + East Siang in all years: Siang (2015) and Lower Siang (2017) were each formed '
              f'from parts of both West Siang and East Siang, and Leparada and Shi Yomi lie inside that area {GK}; same '
              'approach as Raigarh + Baloda Bazar (Chhattisgarh); keeps population conserved across years; decision 30 Nov 2026 '
              '(Lane B under the user\'s delegation)')
NE_RULES = {
    'Arunachal Pradesh': {
        'Kamle': child('Lower Subansiri'), 'Kra Daadi': child('Kurung Kumey'), 'Longding': child('Tirap'),
        'Namsai': child('Lohit'), 'Pakke Kessang': child('East Kameng'),
        'Lower Dibang': rename('Lower Dibang Valley', 'truncated label in the 2024 sheet; no other 2024 unit has this prefix'),
        **{name: (SIANG, 'union_polygons', SIANG_NOTE)
           for name in ('West Siang', 'East Siang', 'Siang', 'Lower Siang', 'Leparada', 'Shi Yomi')},
    },
    'Assam': {
        'Bajali': child('Barpeta'), 'Biswanath': child('Sonitpur'), 'Charaideo': child('Sivasagar'),
        'Hojai': child('Nagaon'), 'Majuli': child('Jorhat'), 'Tamulpur': child('Baksa'),
        'South Salmara Mancachar': child('Dhubri'),
        'South Salmara': child('Dhubri', '; truncated label in the 2024 sheet (South Salmara Mancachar)'),
        'West Karbi Anglong': child('Karbi Anglong'),
        'West Karbi': child('Karbi Anglong', '; truncated label in the 2024 sheet (West Karbi Anglong)'),
        'Kamrup Metro': rename('Kamrup Metropolitan', 'short name'),
        'Marigaon': rename('Morigaon'),
        'Sribhumi': rename('Karimganj', f'Karimganj district was renamed Sribhumi in 2024 {GK}; no Karimganj row in 2025'),
    },
    'Manipur': {
        'Jiribam': child('Imphal East'), 'Kakching': child('Thoubal'), 'Kamjong': child('Ukhrul'),
        'Kangpokpi': child('Senapati'), 'Noney': child('Tamenglong'), 'Pherzawl': child('Churachandpur'),
        'Tengnoupal': child('Chandel'),
        'Imphal Urban#': (None, 'unallocated', "urban reporting unit ('#': non-civil unit, inferred); Imphal city lies in "
                                               f"both Imphal West and Imphal East {GK}; no footnote names a host"),
    },
    'Meghalaya': {
        'Eastern West Khasi Hills': child('West Khasi Hills'),
        'Eastern West Khasi Hil': child('West Khasi Hills', '; label cut off in the 2022 sheet'),
        'Eastern West': child('West Khasi Hills', '; truncated label in the 2024 sheet'),
        'Ri Bhoi': rename('Ribhoi'),
        'South West Garo': rename('South West Garo Hills', 'truncated label in the 2024 sheet'),
        'South West Khasi': rename('South West Khasi Hills', 'truncated label in the 2024 sheet'),
    },
    'Nagaland': {
        'Noklak': child('Tuensang'),
        'UVBDS Dimapur#': ('Dimapur', 'aggregate_up', "urban vector-borne disease society of Dimapur city ('#': non-civil "
                                                      f"unit, inferred); host Dimapur from the name {GK}; cases and population "
                                                      "added into Dimapur as for the Gujarat MC# units (B8); "
                                                      "population footprint in population_check_ne.csv"),
    },
}


def crosswalk_step():
    import csv
    import os
    import crosswalk as cw
    import observations as obs
    cw.MALARIA_RULES = {**cw.MALARIA_RULES, **NE_RULES}
    # Post-2011 polygons with no Census 2011 value whose 2011 parent polygon carries the pre-split Census total are
    # compared together with that parent, as for Thane + Palghar (CENSUS_PAIRS).
    cw.CENSUS_GROUPS = {**cw.CENSUS_GROUPS, **{(state, name): f'{parent}+{child}' for state, parent, child in CENSUS_PAIRS
                                               for name in (parent, child)}}
    os.chdir(ROOT)
    g = cw.load_boundary()
    table = obs.read(TABLE) + obs.read(TABLE_2025)
    units = {(r['source_id'], r['state'], r['unit_type'], r['source_unit_name'], r['period_start'][:4])
             for r in table if r['unit_type'] != obs.TOTAL_TYPE}
    mal = cw.malaria_rows(g, units)
    xw = [r for r in mal if r['year'] != '2025'] + [r for r in mal if r['year'] == '2025']
    keys = [(r['source_id'], r['source_state'], r['unit_type'], r['source_unit_name'], r['year']) for r in xw]
    mismatches = []
    errors, warnings, ratio_rows = cw.check_malaria(g, table, mal, mismatches)
    cw.write_csv(str(CROSSWALK), cw.FIELDS, xw)
    cw.write_csv(str(POP_CHECK), ['state', 'year', 'map_unit', 'boundary_objectid', 'source_units',
                                  'ncvbdc_population_000', 'census2011_population', 'ratio', 'flag'], ratio_rows)
    rules = {}
    for r in xw:
        rules[r['rule']] = rules.get(r['rule'], 0) + 1
    print(f'{CROSSWALK.relative_to(ROOT)}: {len(xw)} rows; rules {dict(sorted(rules.items()))}')
    print(f'  {"PASS" if len(keys) == len(set(keys)) else "FAIL"}  crosswalk key unique')
    print(f'  {"FAIL" if errors else "PASS"}  two-way join, no-data reasons, totals kept after aggregation')
    for e in errors:
        print('        ' + e)
    for m in mismatches:
        print('  SOURCE_MISMATCH ' + m)
    print(f'  WARN  {len(warnings)} items to review (population ratio outside {cw.RATIO_RANGE}, unallocated units):')
    for w in warnings:
        print('        ' + w)
    return 1 if errors else 0


# ------------------------------------------------------------------ layers
NE_KEYS = {'ArunachalPradesh': 'Arunachal Pradesh', 'Assam': 'Assam', 'Manipur': 'Manipur', 'Meghalaya': 'Meghalaya',
           'Nagaland': 'Nagaland'}


def layers_step():
    import os
    import state_registry as registry
    import build_malaria_layers as b
    # Register the five states for this run only; scripts/state_registry.py is not changed, so the atlas checks of
    # Lane A keep their expected layer counts until the owner adds these states.
    for key, name in NE_KEYS.items():
        registry.REGISTRY[key] = registry._observed_state(key, name, boundary_name=BOUNDARY_NAMES.get(name))
    registry.OBSERVATION_STATES = tuple(NE_KEYS)
    b.TABLE, b.TABLE_2025 = str(TABLE), str(TABLE_2025)
    b.CROSSWALK, b.POP_CHECK = str(CROSSWALK), str(POP_CHECK)
    b.OUT_DIR = str(LAYERS)
    b.NOTES_JSON = NOTES_JSON
    b.CHECKS_CSV = str(CHECKS_CSV)
    b.pdf_2025.PAGES = PAGES_2025   # full pages; the row notes hold true line numbers (page offsets already added)
    import crosswalk as cw
    cw.MALARIA_RULES = {**cw.MALARIA_RULES, **NE_RULES}
    os.chdir(ROOT)
    result = b.main()
    # The builder's note text names the shared files; point it at the north-east files instead.
    notes = LAYERS / b.NOTES_JSON
    text = notes.read_text(encoding='utf-8')
    for old, new in (('data/observations/crosswalk/', CROSSWALK.relative_to(ROOT).as_posix()),
                     ('data/observations/malaria_ncvbdc_2025_notes.md', NOTES_2025.relative_to(ROOT).as_posix())):
        text = text.replace(old, new)
    notes.write_text(text, encoding='utf-8')
    if CENSUS_FALLBACK:
        census_fallback(b)
    return result


CENSUS_FALLBACK = True


def census_fallback(b):
    """Fill a rate that D5 left empty with the Census 2011 population of the same map unit (decision 30 Nov 2026, Lane B
    under the user's delegation). Only where the unit has cases, the NCVBDC population failed the check (or is missing),
    and population_check has a Census 2011 value for exactly this map unit (not a pair). The rate is flagged; Census 2011
    is older than the report year, so the rate is probably a little too high. api_basis_<year> = NCVBDC | Census 2011."""
    import csv
    import json
    census = {}
    with open(POP_CHECK, encoding='utf-8', newline='') as handle:
        for r in csv.DictReader(handle):
            ids = r['boundary_objectid'].split('|')
            if len(ids) == 1 and r['census2011_population']:
                census[(r['state'], int(r['year']), ids[0])] = int(r['census2011_population'])
    notes_path = LAYERS / b.NOTES_JSON
    notes = json.loads(notes_path.read_text(encoding='utf-8'))
    filled = []
    for key, info in notes.items():
        path = LAYERS / info['file']
        data = json.loads(path.read_text(encoding='utf-8'))
        for f in data['features']:
            p = f['properties']
            for y in b.YEARS:
                p[f'api_basis_{y}'] = 'NCVBDC' if p[f'api_{y}'] is not None else None
                c = census.get((p['state'], y, p['boundary_objectid']))
                if p[f'api_{y}'] is None and p[f'total_cases_{y}'] is not None and c:
                    p[f'api_{y}'] = float(f"{p[f'total_cases_{y}'] / (c / 1000):.4g}")
                    p[f'api_basis_{y}'] = 'Census 2011'
                    text = (f'rate uses Census 2011 population {c} because the NCVBDC population failed the check; '
                            f'Census 2011 is older than {y}, so this rate is probably a little too high')
                    p[f'flags_{y}'] = ' | '.join(t for t in (p[f'flags_{y}'], text) if t)
                    filled.append((p['state'], y, p['district']))
        path.write_text(json.dumps(data, ensure_ascii=False) + '\n', encoding='utf-8')
        props = [f['properties'] for f in data['features']]
        for y in b.YEARS:
            spec = info['layers'][str(y)]['api']
            pool_years = b.HISTORICAL_YEARS if y in b.HISTORICAL_YEARS else b.YEARS
            spec['breaks'] = b.breaks([p[f'api_{yy}'] for p in props for yy in pool_years], 2)
            spec['no_data'] = sum(p[f'api_{y}'] is None for p in props)
            n = sum(p[f'api_basis_{y}'] == 'Census 2011' for p in props)
            if n:
                spec['notes'].append(f'{n} map units use the Census 2011 population as the rate denominator because their '
                                     f'NCVBDC population failed the check (field api_basis_{y}; flags_{y}).')
    notes_path.write_text(json.dumps(notes, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Census 2011 fallback: {len(filled)} map-unit years filled')
    for state, y, district in filled:
        print(f'  {state} {y} {district}')
    return filled


def main(step):
    if step == 'parse':
        parse_2022_2024()
        return parse_2025()
    if step == 'crosswalk':
        return crosswalk_step()
    if step == 'layers':
        return layers_step()
    raise SystemExit(f'unknown step {step}')


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else 'parse'))
