"""West Bengal: NCVBDC malaria 2022-2025 observation maps, the same product as the other observation states.

Runs the steps of scripts/observations/ne_states.py (existing parsers, crosswalk functions and layer builder, unchanged)
with this state's settings and writes NEW files only (the shared tables are hashed by the V2 freeze):

  data/observations/wb/      tables, crosswalk_wb.csv, population check, layer checks
  maps/interactive/wb/       the GeoJSON layer and notes

2025 PDF page indices 12 and 13 hold West Bengal (found by scanning every page for the state name). District rules are
in WB_RULES (filled after the unmatched names are listed). Poppler pdftotext first on PATH.

  python scripts/observations/west_bengal.py parse | crosswalk | layers
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ne_states as group  # noqa: E402

ROOT = group.ROOT
GK = '(general knowledge, not from a local file)'
DECIDED = 'decision 30 Nov 2026 (Lane B under the user\'s delegation)'


def rename(target, why='spelling variant'):
    return (target, 'rename', f'{why}; the boundary file spells it {target}')


def child(parent):
    return (parent, 'aggregate_up', f'district created after the boundary file was made; no polygon of its own; parent '
                                    f'{parent} {GK}; {DECIDED}: add cases and population into the parent')


def health_district(host, name):
    return (host, 'aggregate_up', f"health district ('HD#') {name} lies inside {host} {GK}; cases and population added "
                                  f"into {host}, as for the Gujarat MC# units (B8); {DECIDED}")


N24, S24 = 'North Twenty Four Parganas', 'South Twenty Four Parganas'
WB_RULES = {'West Bengal': {
    '24 Paraganas North': rename(N24), 'North 24': rename(N24, 'truncated label in the 2024 sheet'),
    'North 24 Parganas': rename(N24),
    '24 Paraganas South': rename(S24), 'South 24': rename(S24, 'truncated label in the 2024 sheet'),
    'South 24 Parganas': rename(S24),
    'Coochbehar': rename('Koch Bihar'), 'Cooch Behar': rename('Koch Bihar'), 'Darjeeling': rename('Darjiling'),
    'Dinajpur Dakshin': rename('Dakshin Dinajpur'), 'Dinajpur Uttar': rename('Uttar Dinajpur'),
    'Hooghly': rename('Hugli'), 'Howrah': rename('Haora'), 'Malda': rename('Maldah'), 'Purulia': rename('Puruliya'),
    'Medinipur East': rename('Purba Medinipur'), 'Medinipur West': rename('Paschim Medinipur'),
    'Alipurduar': child('Jalpaiguri'), 'Kalimpong': child('Darjiling'), 'Jhargram': child('Paschim Medinipur'),
    'Paschim Bardhaman': child('Barddhaman'), 'Purba Bardhaman': child('Barddhaman'),
    'Basirhat HD#': health_district(N24, 'Basirhat'), 'Basirhat Hd#': health_district(N24, 'Basirhat'),
    'Bishnupur HD#': health_district('Bankura', 'Bishnupur'), 'Bisnupur HD#': health_district('Bankura', 'Bishnupur'),
    'Bisnupur Hd#': health_district('Bankura', 'Bishnupur'),
    'Diamond Harbour HD#': health_district(S24, 'Diamond Harbour'),
    'Dimond Harbour': health_district(S24, 'Diamond Harbour (2024 row without #, same series as Diamond Harbour HD#)'),
    'Nandigram HD#': health_district('Purba Medinipur', 'Nandigram'),
    'Nandigram Hd#': health_district('Purba Medinipur', 'Nandigram'),
    'Rampurhat HD#': health_district('Birbhum', 'Rampurhat'), 'Rampurhat Hd#': health_district('Birbhum', 'Rampurhat'),
    'Pvt. Hospital & Others#': (None, 'unallocated', 'private hospitals and other reporting sources; population 0; no '
                                                     'location'),
    'Pvt. Hospital &': (None, 'unallocated', 'private hospitals and other reporting sources (label cut off in the 2024 '
                                             'sheet); population 0; no location'),
}}
CENSUS_PAIRS = ()

# 2024 sheet: cut-off labels. Two rows read "Paschim" (rows 833 and 834) and one "Purba" (row 835); their populations
# continue one series each (2022 and 2023 rows of the same table): row 833 3196k after Paschim Bardhaman 3090k, 3186k;
# row 834 5365k after Medinipur West 5300k, 5349k; row 835 5362k after Purba Bardhaman 5261k, 5345k (Purba Medinipur
# has its own full row 836). Relabelled as for the Gujarat Gandhinagar row (B8); source cells unchanged.
RELABEL_2024 = {833: 'Paschim Bardhaman', 834: 'Medinipur West', 835: 'Purba Bardhaman'}
SERIES = {833: '3090k, 3186k -> 3196k', 834: '5300k, 5349k -> 5365k', 835: '5261k, 5345k -> 5362k'}


def parse_2022_2024():
    import observations as obs
    found = ORIGINAL_PARSE()
    rows = obs.read(group.TABLE)
    for r in rows:
        if r['source_id'] == 'ncvbdc_malaria_2024' and r['source_row'] and int(r['source_row']) in RELABEL_2024:
            n = int(r['source_row'])
            label, new = r['source_unit_name'], RELABEL_2024[n]
            r['source_unit_name'] = new
            note = (f"source label '{label}' (cut off) in row {n}; relabelled '{new}' because its population continues "
                    f"that unit's series ({SERIES[n]}); source cells unchanged; {DECIDED}")
            r['notes'] = '; '.join(x for x in (r['notes'], note) if x)
    obs.write(group.TABLE, rows)
    print(f'  relabelled {len(RELABEL_2024)} cut-off 2024 rows: {RELABEL_2024}')
    return found


ORIGINAL_PARSE = group.parse_2022_2024


def configure():
    data = ROOT / 'data/observations/wb'
    group.NE = ('West Bengal',)
    group.DATA = data
    group.TABLE = data / 'malaria_ncvbdc_wb_2022_2024.csv'
    group.TABLE_2025 = data / 'malaria_ncvbdc_wb_2025.csv'
    group.NOTES_2025 = data / 'malaria_ncvbdc_wb_2025_notes.md'
    group.CROSSWALK = data / 'crosswalk_wb.csv'
    group.POP_CHECK = data / 'population_check_wb.csv'
    group.LAYERS = ROOT / 'maps/interactive/wb'
    group.PAGE_OFFSET = {}
    group.PAGES_2025 = (12, 13)
    group.NOTES_JSON = 'wb-malaria-notes.json'
    group.CHECKS_CSV = data / 'malaria_layer_checks_wb.csv'
    group.NE_RULES = WB_RULES
    group.NE_KEYS = {'WestBengal': 'West Bengal'}
    group.CENSUS_PAIRS = CENSUS_PAIRS
    group.parse_2022_2024 = parse_2022_2024


if __name__ == '__main__':
    configure()
    raise SystemExit(group.main(sys.argv[1] if len(sys.argv) > 1 else 'parse'))
