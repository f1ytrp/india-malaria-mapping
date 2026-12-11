"""Older states (Uttar Pradesh, Bihar, Haryana, Himachal Pradesh, Punjab, Uttarakhand, Rajasthan): NCVBDC malaria
2022-2025 observation maps, the same product as the other observation states.

Runs the steps of scripts/observations/ne_states.py (existing parsers, crosswalk functions and layer builder, unchanged)
with this group's settings, and writes NEW files only (the shared observation tables, crosswalk.csv and
population_check.csv are hashed by the V2 freeze):

  data/observations/older/   tables, crosswalk_older_obs.csv, population check, layer checks
  maps/interactive/older/    one GeoJSON layer per state, notes

District rules are not decided again: they are read from data/predictor/crosswalk_older.csv (user decisions of
26 Nov 2026, P1: renames, Malerkotla into Sangrur, Charkhi Dadri into Bhiwani, the new Rajasthan districts of
2024-2025 unallocated). A unit whose name differs from its polygon only by case or spacing (matched there by a
normalised name) becomes a rename here with that evidence. 2025 PDF page indices 3, 5, 9, 10, 11 and 12 hold the seven
states (found by scanning every page for the state names). Poppler pdftotext first on PATH.

  python scripts/observations/older_states.py parse | crosswalk | layers
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ne_states as group  # noqa: E402

ROOT = group.ROOT
STATES = ('Uttar Pradesh', 'Bihar', 'Haryana', 'Himachal Pradesh', 'Punjab', 'Uttarakhand', 'Rajasthan')
KEYS = {'UttarPradesh': 'Uttar Pradesh', 'Bihar': 'Bihar', 'Haryana': 'Haryana', 'HimachalPradesh': 'Himachal Pradesh',
        'Punjab': 'Punjab', 'Uttarakhand': 'Uttarakhand', 'Rajasthan': 'Rajasthan'}
APPROVED = ROOT / 'data/predictor/crosswalk_older.csv'


def approved_rules():
    """MALARIA_RULES entries from the approved predictor crosswalk (exact names need no entry)."""
    rules = {state: {} for state in STATES}
    with open(APPROVED, encoding='utf-8', newline='') as handle:
        for r in csv.DictReader(handle):
            state, name = r['source_state'], r['source_unit_name']
            if state not in rules:
                continue
            evidence = f"from data/predictor/crosswalk_older.csv ({r['source_id']}): {r['evidence']}"
            if r['rule'] == 'unallocated':
                entry = (None, 'unallocated', evidence)
            elif r['rule'] == 'exact' and name == r['boundary_distname']:
                continue
            elif r['rule'] == 'exact':
                entry = (r['boundary_distname'], 'rename', 'case or spacing variant of the polygon name; ' + evidence)
            else:
                entry = (r['boundary_distname'], r['rule'], evidence)
            if name in rules[state] and rules[state][name][:2] != entry[:2]:
                raise ValueError(f'{state} {name}: two different approved rules')
            rules[state].setdefault(name, entry)
    return rules


QUIRK_NOTES = {  # printed total rows that the shared parser does not recognise (handled by parse_older_states.py)
    ('Uttar Pradesh', 'ncvbdc_malaria_2022'): 'the Uttar Pradesh block runs over Tables 25 and 26 (Table 26 has no header); '
                                              'header and open block carried over (scripts/predictor/parse_older_states.py)',
    ('Uttar Pradesh', 'ncvbdc_malaria_2024'): "printed label 'Uttar Pradesh Tota' (cut off); read as the state total",
    ('Himachal Pradesh', 'ncvbdc_malaria_2024'): "total row carries only the state name 'Himachal Pradesh' (no SN, no "
                                                 "district); read as the state total",
}


def parse_2022_2024():
    """2022-2024 rows from the approved P1 parser (scripts/predictor/parse_older_states.py), which extends the shared
    parser for the three quirks in QUIRK_NOTES. Its output file is not written; rows are written to this group's table."""
    sys.path.insert(0, str(ROOT / 'scripts/predictor'))
    import parse_older_states as p1
    rows = [r for r in p1.rows_2022_2024() if r['state'] in STATES]
    for r in rows:
        note = QUIRK_NOTES.get((r['state'], r['source_id'])) if r['unit_type'] == 'state_total' else None
        if note:
            r['notes'] = '; '.join(n for n in (r['notes'], note) if n)
    group.DATA.mkdir(parents=True, exist_ok=True)
    p1.obs.write(group.TABLE, rows)
    found = sorted({(r['state'], r['period_start'][:4]) for r in rows})
    print(f'{group.TABLE.relative_to(ROOT)}: {len(rows)} rows, {len(found)} state-years')
    return found


RAJASTHAN_DROPS = 'docs/planning/checks/fill_2026-11-30/rajasthan_population_drops.txt'
RAJASTHAN_PARENTS = {  # new district (2024 and 2025 spellings) -> (parent, child 2024 population, parent drop 2023 -> 2024)
    'Didwana': ('Nagaur', 1931, 2070), 'Didwana-Kuchaman': ('Nagaur', 1931, 2070),
    'Deeg': ('Bharatpur', 1318, 1494),
    'Balotra': ('Barmer', 1238, 1764),
    'Khairthal': ('Alwar', 1262, 2203), 'Khairthal-Tijara': ('Alwar', 1262, 2203),
    'Jaipur Gramin': ('Jaipur', 2987, 4450),
    'Phalodi': ('Jodhpur', 886, 1394),
    'Salumber': ('Udaipur', 678, 974), 'Salumbar': ('Udaipur', 678, 974),
}


def rajasthan_rules(rules):
    """Replace 'unallocated' for the new Rajasthan districts that have one evident parent (decision 30 Nov 2026, Lane B
    under the user's delegation; replaces the P1 rule of 26 Nov 2026 for these seven districts). Evidence: the child's
    2024 population roughly equals the 2023 -> 2024 drop of one old district (RAJASTHAN_DROPS); the parent is also the
    general-knowledge parent. Beawar (Ajmer and Pali both drop) and Kotputli-Behror (Jaipur and Alwar) have several
    parents and stay unallocated, so that no Rajasthan polygon has to be merged in every year."""
    for name, (parent, child, drop) in RAJASTHAN_PARENTS.items():
        rules['Rajasthan'][name] = (parent, 'aggregate_up',
                                    f'district created after the boundary file was made; one evident parent: its 2024 '
                                    f'population {child}k is close to the 2023 -> 2024 drop of {parent} ({drop}k) '
                                    f'({RAJASTHAN_DROPS}); parent also from general knowledge (not checked against a '
                                    f'gazette); decision 30 Nov 2026 (Lane B under the user\'s delegation) replaces the '
                                    f'unallocated rule of 26 Nov 2026 for this district')
    return rules


def configure():
    data = ROOT / 'data/observations/older'
    group.NE = STATES
    group.DATA = data
    group.TABLE = data / 'malaria_ncvbdc_older_2022_2024.csv'
    group.TABLE_2025 = data / 'malaria_ncvbdc_older_2025.csv'
    group.NOTES_2025 = data / 'malaria_ncvbdc_older_2025_notes.md'
    group.CROSSWALK = data / 'crosswalk_older_obs.csv'
    group.POP_CHECK = data / 'population_check_older.csv'
    group.LAYERS = ROOT / 'maps/interactive/older'
    group.PAGE_OFFSET = {}
    group.PAGES_2025 = (3, 5, 9, 10, 11, 12)
    group.NOTES_JSON = 'older-states-malaria-notes.json'
    group.CHECKS_CSV = data / 'malaria_layer_checks_older.csv'
    group.NE_RULES = rajasthan_rules(approved_rules())
    group.NE_KEYS = KEYS
    group.parse_2022_2024 = parse_2022_2024
    # Districts created around 2011 have a polygon but no Census 2011 value in output.shp, and the parent polygon
    # carries the pre-split Census total; compared together (the six census_unavailable units of these states).
    group.CENSUS_PAIRS = (('Uttar Pradesh', 'Ghaziabad', 'Hapur'), ('Uttar Pradesh', 'Moradabad', 'Sambhal'),
                          ('Uttar Pradesh', 'Muzaffarnagar', 'Samli'), ('Uttar Pradesh', 'Sultanpur', 'Amethi'),
                          ('Punjab', 'Firozpur', 'Fazilka'), ('Punjab', 'Gurdaspur', 'Pathankot'))


if __name__ == '__main__':
    configure()
    raise SystemExit(group.main(sys.argv[1] if len(sys.argv) > 1 else 'parse'))
