"""Twelve further states and union territories: NCVBDC malaria 2022-2025 observation maps, the same product as the others.

  Andaman And Nicobar Islands, Chandigarh, Delhi, Goa, Jammu And Kashmir, Ladakh, Lakshadweep, Sikkim, Tamil Nadu,
  Telangana, Puducherry, The Dadra And Nagar Haveli And Daman And Diu (names as in the 2025 PDF; twelve in all, the
  files are named "rest").
Not here: Andhra Pradesh (separate step).

Puducherry is 'Pondicherry' in output.shp. The Dadra And Nagar Haveli And Daman And Diu (one union territory since
2020) is two states in output.shp ('Dadra & Nagar Haveli', 'Daman & Diu'); load_boundary() is wrapped so that, in
memory only, those three polygons carry one state name (DNH_BOUNDARY). output.shp is not changed. The 2025 PDF prints
that state's rows broken over several lines; fix_dnh_2025() rebuilds them (see there).

Runs the steps of scripts/observations/ne_states.py with this group's settings and writes NEW files only:
data/observations/rest/ and maps/interactive/rest/. The shared tables are hashed by the V2 freeze.

2022-2024: the workbooks spell several of these states in many ways (for example "Jammu & Kashmir Tot", "J & K Total",
and in the 2024 State column "Jammu And Kashmi" or "Jammu And Kashm"; "A&N Islands Total", "Andaman And Nico"). The
shared parser matches a block by its exact state name, so this module uses the same loop as the approved P1 parser
(scripts/predictor/parse_older_states.py: header and open block carry over to the next sheet) with the shared helpers,
and maps every label variant to one canonical name (ALIASES). Each row keeps its sheet and row.
2025: the shared PDF parser on page indices 2, 3, 4, 5, 6, 10 and 11 (page 2 offset as for the north-east).

  python scripts/observations/rest_states.py parse | crosswalk | layers
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ne_states as group  # noqa: E402

ROOT = group.ROOT
AN, JK = 'Andaman And Nicobar Islands', 'Jammu And Kashmir'
DNH = 'The Dadra And Nagar Haveli And Daman And Diu'
DNH_BOUNDARY = 'Dadra & Nagar Haveli and Daman & Diu'
STATES = (AN, 'Chandigarh', 'Delhi', 'Goa', JK, 'Ladakh', 'Lakshadweep', 'Sikkim', 'Tamil Nadu', 'Telangana',
          'Puducherry', DNH)
KEYS = {'AndamanNicobar': AN, 'Chandigarh': 'Chandigarh', 'Delhi': 'Delhi', 'Goa': 'Goa', 'JammuKashmir': JK,
        'Ladakh': 'Ladakh', 'Lakshadweep': 'Lakshadweep', 'Sikkim': 'Sikkim', 'TamilNadu': 'Tamil Nadu',
        'Telangana': 'Telangana', 'Puducherry': 'Puducherry', 'DadraNagarHaveliDamanDiu': DNH}
BOUNDARY_NAMES = {AN: 'Andaman & Nicobar Islands', 'Delhi': 'NCT of Delhi', JK: 'Jammu & Kashmir',
                  'Puducherry': 'Pondicherry', DNH: DNH_BOUNDARY}
ALIASES = {  # label (after the "Total" suffix is removed) -> canonical state name
    'A&N Islands': AN, 'A & N Islands': AN, 'Andaman And Nico': AN, 'Andaman & Nicobar Islands': AN,
    'Andaman And Nicobar Islands': AN,
    'Jammu & Kashmir': JK, 'J & K': JK, 'J&K': JK, 'Jammu And Kashmi': JK, 'Jammu And Kashm': JK, 'Jammu And Kashmir': JK,
    'DNH &DD': DNH, 'DNH & DD': DNH, 'DN H & D D': DNH, 'The Dadra And Nag': DNH, DNH: DNH,
}
SUFFIXES = (' Total', ' Tota', ' Tot', ' To', ' T')


def canon(label):
    """Canonical state name of a State-column value or a total label, or None."""
    if not isinstance(label, str):
        return None
    text = ' '.join(label.split())
    for suffix in SUFFIXES:
        if text.endswith(suffix):
            text = text[: -len(suffix)].strip()
            break
    text = ALIASES.get(text, text)
    return text if text in STATES else None


def total_label(row, cols):
    """'<State> Total' row (any spelling in ALIASES, any cut-off suffix), with no SN and no district."""
    if row[0] not in (None, ''):
        return None
    if cols['name'] is not None and isinstance(row[cols['name']], str) and cols['name'] != 1:
        if canon(row[cols['name']]) is None and row[cols['name']].strip():
            return None
    # bare state row (2024: 'Andaman And Nico' row 847, 'Jammu And Kashm' row 875): State column only, no district
    if cols['state'] is not None and row[cols['name']] in (None, '') and canon(row[cols['state']]):
        return canon(row[cols['state']])
    for c in row[:3]:
        if isinstance(c, str) and any(' '.join(c.split()).endswith(s) for s in SUFFIXES):
            state = canon(c)
            if state:
                return state
    return None


def parse_2022_2024():
    import openpyxl
    import parse_ncvbdc_malaria as p
    import observations as obs
    out = []
    for year, fname, source_id in p.SOURCES:
        wb = openpyxl.load_workbook(p.REPORTS / fname, read_only=True, data_only=True)
        cols, block = None, []
        for ws in wb.worksheets:
            rows = list(ws.iter_rows(values_only=True))
            for i, r in enumerate(rows, 1):
                r = list(r) + [None] * 45
                if p.is_header(r):
                    cols = p.header_columns(r, list(rows[i]) + [None] * 45)
                    continue
                if cols is None:
                    continue
                name = r[cols['name']]
                if isinstance(r[cols['sn']], (int, float)) and isinstance(name, str):
                    block.append((ws.title, i, r))
                    continue
                state = total_label(r, cols)
                if state is None:
                    # A total row of any other state closes the open block too (as in the P1 parser); without this,
                    # rows of other states would be added to the next state of this group.
                    if p.total_label_state(r) is not None or any(
                            isinstance(c, str) and ' '.join(c.split()).endswith((' Total', ' Tota', ' Tot')) for c in r[:3]):
                        block = []
                    continue
                for sheet, i2, r2 in block:
                    if cols['state'] is None or canon(r2[cols['state']]) == state:
                        out.append(p.make_row(year, fname, source_id, sheet, i2, state, r2[cols['name']].strip(),
                                              r2[cols['sn']], 'special_unit' if '#' in r2[cols['name']] else 'district',
                                              r2, cols))
                printed = next(c for c in r[:3] if isinstance(c, str))
                row = p.make_row(year, fname, source_id, ws.title, i, state, f'{state} Total (printed)', None,
                                 obs.TOTAL_TYPE, r, cols)
                row['notes'] = '; '.join(x for x in (row['notes'], f"printed total label '{printed.strip()}'") if x)
                out.append(row)
                block = []
    group.DATA.mkdir(parents=True, exist_ok=True)
    obs.write(group.TABLE, out)
    found = sorted({(r['state'], r['period_start'][:4]) for r in out})
    print(f'{group.TABLE.relative_to(ROOT)}: {len(out)} rows, {len(found)} state-years')
    missing = [(s, y) for s in STATES for y in ('2022', '2023', '2024') if (s, y) not in found]
    print(f'  state-years not found: {missing}')
    return found


DNH_PARTS = ('Dadra & Nagar Haveli', 'Daman & Diu')
DNH_UNITS = ((650, 'Dadra And Nagar Haveli'), (651, 'Daman'), (652, 'Diu'))
DNH_NOTE = ("2025 PDF prints this state's rows broken over several lines (state and unit names split, glued and "
            "placed above or below the numbers); the row was rebuilt for parsing from the printed number line, with "
            "the unit name taken from the printed SN order 650-652 (Dadra And Nagar Haveli, Daman, Diu: the order and "
            "populations of the 2022-2024 tables); the printed cells are unchanged")
DNH_TOTAL_NOTE = ("total row: population 828000 is printed alone on the line 'Total 828000' (two lines above); the "
                  "other 35 cells are on this line")


def fix_dnh_2025(text):
    """Rebuild the broken rows of DNH on the 2025 page that holds them (page index 11). Each printed number line
    keeps its line number; only the line text is replaced by '<SN> <state>  <unit>  <the same printed numbers>'."""
    lines = text.splitlines()
    start = next((i for i, x in enumerate(lines) if x.startswith('650 The Dadra And Nagar')), None)
    if start is None:
        return text
    end = next(i for i in range(start, len(lines)) if lines[i].startswith('653 '))
    numeric = []
    for i in range(start - 1, end):
        m = re.search(r'(?<!\S)(\d[\d.]*(?:\s+\d[\d.]*)*)\s*$', lines[i])
        if m:
            numeric.append((i, m[1], len(m[1].split())))
    full = [n for n in numeric if n[2] == 36]
    single = [n for n in numeric if n[2] == 1]
    rest = [n for n in numeric if n[2] == 35]
    if len(full) != 3 or len(single) != 1 or len(rest) != 1 or len(numeric) != 5:
        raise ValueError(f'DNH 2025 rows: unexpected layout {[(i + 1, k) for i, _, k in numeric]}')
    for (i, cells, _), (sn, unit) in zip(full, DNH_UNITS):
        lines[i] = f'{sn} {DNH}    {unit}    {cells}'
    i, cells, _ = rest[0]
    lines[i] = f'     {DNH}    Total {DNH}    {single[0][1]}    {cells}'
    return '\n'.join(lines)


def parse_2025():
    import parse_ncvbdc_malaria_2025 as p
    original_text, original_parse = p.page_text, p.parse_page
    p.page_text = lambda page: fix_dnh_2025(original_text(page)) if page == 11 else original_text(page)

    def parse_page(text, page):
        rows = original_parse(text, page)
        for r in rows:
            if r['state'] == DNH:
                r['notes'] += '; ' + DNH_NOTE + ('; ' + DNH_TOTAL_NOTE if not r['source_unit_id'] else '')
        return rows
    p.parse_page = parse_page
    try:
        return ORIGINAL_PARSE_2025()
    finally:
        p.page_text, p.parse_page = original_text, original_parse


ORIGINAL_PARSE_2025 = group.parse_2025
GK = '(general knowledge, not from a local file)'
DECIDED = 'decision 1 Dec 2026 (Lane B under the user\'s delegation)'


def rename(target, why='spelling variant'):
    return (target, 'rename', f'{why}; the boundary file spells it {target}')


def child(parent, what='district created after the boundary file was made'):
    return (parent, 'aggregate_up', f'{what}; no polygon of its own; parent {parent} {GK}; {DECIDED}: add cases and '
                                    f'population into the parent')


def host(target, what):
    return (target, 'aggregate_up', f"{what} lies inside {target} {GK}; cases and population added into {target}, as "
                                    f"for the Gujarat MC# units (B8); {DECIDED}")


DELHI = ('Central', 'East', 'New Delhi', 'North', 'North East', 'North West', 'South', 'South West', 'West')
NMA = 'North  & Middle Andaman'      # the boundary file has two spaces after "North"
RULES = {
    AN: {'N& M Andaman': rename(NMA), 'North &Middle Andama': rename(NMA, 'cut-off label'),
         'North And': rename(NMA, 'cut-off label in the 2024 sheet'), 'North And Middle Andaman': rename(NMA),
         'South Andamans': rename('South Andaman')},
    'Chandigarh': {},
    'Delhi': {n: (DELHI, 'union_polygons', 'Delhi is reported as one unit (Delhi; Delhi## in 2024-2025) for the whole '
                                           'NCT; one union map unit of the nine NCT of Delhi polygons; ' + DECIDED)
              for n in ('Delhi', 'Delhi##')},
    'Goa': {},
    JK: {'Bandipora': rename('Bandipore'), 'Baramulla': rename('Baramula'), 'Budgam': rename('Badgam'),
         'Poonch': rename('Punch'), 'Shopian': rename('Shupiyan'),
         'UMCP Jammu#': host('Jammu', "urban malaria control programme unit 'UMCP Jammu#' (2022)")},
    'Ladakh': {'Leh': rename('Leh (Ladakh)'), 'Leh Ladakh': rename('Leh (Ladakh)')},
    'Lakshadweep': {'Lakshadweep District': rename('Lakshadweep', 'name with "District"')},
    'Sikkim': {'Gangtok': rename('East District', f'Sikkim renamed its districts in 2021 {GK}'),
               'Gyalshing': rename('West District', f'Sikkim renamed its districts in 2021 {GK}'),
               'Mangan': rename('North District', f'Sikkim renamed its districts in 2021 {GK}'),
               'Namchi': rename('South District', f'Sikkim renamed its districts in 2021 {GK}'),
               'Pakyong': child('East District', 'district created in 2021'),
               'Soreng': child('West District', 'district created in 2021')},
    'Tamil Nadu': {
        'Aranthangi#': host('Pudukkottai', "health unit district 'Aranthangi#'"),
        'Attur#': host('Salem', "health unit district 'Attur#'"),
        'Cheyyar#': host('Tiruvannamalai', "health unit district 'Cheyyar#'"),
        'Kovilpatti#': host('Thoothukkudi', "health unit district 'Kovilpatti#'"),
        'Palani#': host('Dindigul', "health unit district 'Palani#'"),
        'Paramakudi#': host('Ramanathapuram', "health unit district 'Paramakudi#'"),
        'Poonamallee#': host('Thiruvallur', "health unit district 'Poonamallee#'"),
        'Sivakasi#': host('Virudhunagar', "health unit district 'Sivakasi#'"),
        'Chennai Mc#': host('Chennai', "Chennai municipal corporation 'Chennai Mc#' (2025)"),
        'Chengalpattu': child('Kancheepuram'), 'Kallakurichi': child('Viluppuram'),
        'Mayiladuthurai': child('Nagapattinam'), 'Ranipet': child('Vellore'), 'Tenkasi': child('Tirunelveli'),
        'Tirupathur': child('Vellore'),
        'Kanchipuram': rename('Kancheepuram'), 'Tuticorin': rename('Thoothukkudi'), 'Villupuram': rename('Viluppuram'),
        'Ramanathapura': rename('Ramanathapuram', 'cut-off label in the 2024 sheet')},
    'Telangana': {
        'Bhadradri Kothagudem': rename('Bhadradri', 'short name in the boundary file'),
        'Hyderabad': rename('Hydrabad'), 'Jagitial': rename('Jagtial'), 'Jangoan': rename('Jangaon'),
        'Jayashankar Bhupalap': rename('Jayashankar', 'cut-off label; short name in the boundary file'),
        'Jayashankar Bhupalapally': rename('Jayashankar', 'short name in the boundary file'),
        'Jogulamba Gadwal': rename('Jogulamba', 'short name in the boundary file'),
        'Kumuram Bheem': rename('Komaram Bheem', 'cut-off label'),
        'Kumuram Bheem Asifa': rename('Komaram Bheem', 'cut-off label'),
        'Kumuram Bheem Asifabad': rename('Komaram Bheem'),
        'Medchal Malkajgiri': rename('Medchal', 'short name in the boundary file'),
        'Ranga Reddy': rename('Rangareddy'), 'Yadadri Bhuvanagiri': rename('Yadadri', 'short name in the boundary file'),
        'Hanumakonda': rename('Warangal (U)', f'Warangal Urban was renamed Hanumakonda in 2021, with some boundary '
                                              f'changes {GK}'),
        'Warangal': rename('Warangal (R)', f'Warangal Rural was renamed Warangal in 2021, with some boundary changes '
                                           f'{GK}'),
        'Mulugu': child('Jayashankar', 'district created in 2019'),
        'Narayanpet': child('Mahabubnagar', 'district created in 2019')},
    'Puducherry': {'Pondicherry': rename('Puducherry', 'old spelling (2022-2023 tables)')},
    DNH: {n: rename('Dadra & Nagar Haveli', why) for n, why in (
        ('DNH', 'abbreviation (2022 table)'), ('D & N Haveli', 'abbreviation (2023 table)'),
        ('Dadra And Nagar', 'cut-off label in the 2024 sheet'), ('Dadra And Nagar Haveli', 'spelling variant'))},
}
CENSUS_PAIRS = ()


def configure():
    import crosswalk as cw
    data = ROOT / 'data/observations/rest'
    group.NE = STATES
    group.DATA = data
    group.TABLE = data / 'malaria_ncvbdc_rest_2022_2024.csv'
    group.TABLE_2025 = data / 'malaria_ncvbdc_rest_2025.csv'
    group.NOTES_2025 = data / 'malaria_ncvbdc_rest_2025_notes.md'
    group.CROSSWALK = data / 'crosswalk_rest.csv'
    group.POP_CHECK = data / 'population_check_rest.csv'
    group.LAYERS = ROOT / 'maps/interactive/rest'
    group.PAGE_OFFSET = {2: 2}
    group.PAGES_2025 = (2, 3, 4, 5, 6, 9, 10, 11)
    group.NOTES_JSON = 'rest-states-malaria-notes.json'
    group.CHECKS_CSV = data / 'malaria_layer_checks_rest.csv'
    group.NE_RULES = RULES
    group.NE_KEYS = KEYS
    group.CENSUS_PAIRS = CENSUS_PAIRS
    group.parse_2022_2024 = parse_2022_2024
    group.parse_2025 = parse_2025
    original_boundary = cw.load_boundary

    def load_boundary():
        g = original_boundary()
        g.loc[g.statename.isin(DNH_PARTS), 'statename'] = DNH_BOUNDARY
        return g
    cw.load_boundary = load_boundary
    kashmir = ('Anantnag', 'Badgam', 'Bandipore', 'Ganderbal', 'Kulgam', 'Kupwara', 'Pulwama', 'Shupiyan', 'Srinagar')
    cw.NO_DATA_REASONS.setdefault(JK, {}).update({          # keyed by the NCVBDC state name
        **{n: 'no reporting unit in the 2022 and 2023 tables: those years list only the Jammu division districts and '
              'Baramulla (docs/planning/checks/rest_2026-12-01/jk_units_by_year.txt); all 20 districts from 2024'
           for n in kashmir},
        'DATA NOT AVAILABLE': "boundary-file polygon named 'DATA NOT AVAILABLE'; no NCVBDC reporting unit in any year"})
    cw.BOUNDARY_STATE.update(BOUNDARY_NAMES)
    cw.SOURCE_STATE.update({v: k for k, v in BOUNDARY_NAMES.items()})
    group.BOUNDARY_NAMES = BOUNDARY_NAMES
    group.TEXT_FIXES = ((r'(Andaman And Nicobar Islands) ?(?=\S)', r'\1  ',
                         'pdftotext prints one space (district rows) or none (total row) after the state name; two '
                         'spaces inserted for parsing; the printed line is unchanged', AN),)


if __name__ == '__main__':
    configure()
    raise SystemExit(group.main(sys.argv[1] if len(sys.argv) > 1 else 'parse'))
