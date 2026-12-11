"""Andhra Pradesh: NCVBDC malaria 2022-2025 observation maps, the same product as the other observation states.

Runs the steps of scripts/observations/ne_states.py with this state's settings and writes NEW files only:
data/observations/ap/ and maps/interactive/ap/. The shared tables are hashed by the V2 freeze and are not touched.

Boundary: output.shp has the 13 districts of Andhra Pradesh before the April 2022 reorganisation
(docs/planning/checks/andhra_2026-12-05/polygons.txt). NCVBDC reports the 26 districts of April 2022 (2022-2024) and 28
in 2025 (Markapuram and Polavaram added). Several new districts take land from two old districts, so there is no exact
nesting. Rule (decision 5 Dec 2026, Lane B under the user's delegation): each new district is added into ONE old
district, the one that held its headquarters ("main parent", general knowledge). The parts that came from a second old
district are therefore drawn in the wrong polygon; each such rule names the other district in its note. The D5
population check (NCVBDC population against the polygon's Census 2011 population) flags polygons where this shifts the
population too far; there the Census fallback rate is used and flagged, as in the other groups.

2022-2024: the parser of scripts/observations/rest_states.py (label aliases, cut-off total labels, open block carried
across sheets), with STATES set to Andhra Pradesh only. 2025: the shared PDF parser on page index 2 (offset 2).

  python scripts/observations/andhra_pradesh.py parse | crosswalk | layers
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ne_states as group  # noqa: E402
import rest_states as rest  # noqa: E402

ROOT = group.ROOT
AP = 'Andhra Pradesh'
GK = '(general knowledge, not from a local file)'
DECIDED = 'decision 5 Dec 2026 (Lane B under the user\'s delegation)'
VIZAG, KADAPA, NELLORE = 'Visakhapatnam', 'Kadapa(YSR)', 'Sri Potti Sriramulu Nellore'


def rename(target, why='spelling variant'):
    return (target, 'rename', f'{why}; the boundary file spells it {target}')


def same(target):
    return (target, 'rename', f'district of the same name after the April 2022 reorganisation (smaller than the 2011 '
                              f'district); added into the 2011 polygon {target} with the new districts formed from it')


def child(parent, year='April 2022', also=None):
    extra = (f'; parts came from {also} as well, and those parts are drawn in {parent}' if also else '')
    return (parent, 'aggregate_up', f'district created in {year} {GK}; the boundary file has no polygon of its own; '
                                    f'headquarters in the 2011 district {parent} {GK}, so it is added into {parent}'
                                    f'{extra}; {DECIDED}')


RULES = {AP: {
    # 2011 districts that keep their name (smaller since 2022)
    **{n: same(n) for n in ('Chittoor', 'East Godavari', 'Guntur', 'Krishna', 'Kurnool', 'Prakasam', 'Srikakulam',
                            'Vizianagaram', 'West Godavari')},
    'Visakhapatnam': same(VIZAG), 'Visakhapatanam': same(VIZAG),
    'Anantapur': same('Anantapur'), 'Ananthapuramu': same('Anantapur'),
    'Y.S.R.': same(KADAPA), 'Y.S.R. Kadapa': same(KADAPA),
    'SPSR Nellore': same(NELLORE), 'Sri Potti': same(NELLORE), 'Sri Potti Sriramulu Nellore': same(NELLORE),
    # new districts of April 2022: main parent
    'Alluri Sitharama Raju': child(VIZAG, also='East Godavari'), 'Alluri Sitharama': child(VIZAG, also='East Godavari'),
    'Anakapalli': child(VIZAG),
    'Annamayya': child(KADAPA, also='Chittoor'),
    'Bapatla': child('Guntur', also='Prakasam'),
    'Eluru': child('West Godavari', also='Krishna'),
    'Kakinada': child('East Godavari'),
    'Konaseema': child('East Godavari'), 'Dr. B.R. Ambedkar': child('East Godavari'),
    'Dr. B.R. Ambedkar Konaseema': child('East Godavari'),
    'Nandyal': child('Kurnool', also='Kadapa(YSR)'),
    'NTR': child('Krishna'), 'Ntr': child('Krishna'),
    'Palnadu': child('Guntur'),
    'Parvathipuram Manyam': child('Vizianagaram', also='Srikakulam'), 'Parvathipuram': child('Vizianagaram',
                                                                                            also='Srikakulam'),
    'Sri Sathya Sai': child('Anantapur'),
    'Tirupati': child('Chittoor', also=NELLORE),
    # new districts in the 2025 report
    'Markapuram': child('Prakasam', year='2025'),
    'Polavaram': child('East Godavari', year='2025', also='West Godavari'),
}}


def parse_2022_2024():
    """rest_states parser for Andhra Pradesh only; cell line breaks in labels ('Dr. B.R.\\nAmbedkar', 2024) become one
    space, with a note (source cells unchanged)."""
    import observations as obs
    rest.STATES = (AP,)
    rest.ALIASES['Andhra Pra.'] = AP
    found = rest.parse_2022_2024()
    rows = obs.read(group.TABLE)
    fixed = 0
    for r in rows:
        name = r['source_unit_name']
        if '\n' in name:
            r['source_unit_name'] = ' '.join(name.split())
            r['notes'] = '; '.join(x for x in (r['notes'], f"source label has a line break ({name!r}); read as one "
                                                            f"line") if x)
            fixed += 1
    obs.write(group.TABLE, rows)
    print(f'  labels with a line break joined: {fixed}')
    return found


def configure():
    data = ROOT / 'data/observations/ap'
    rest.group = group
    group.NE = (AP,)
    group.DATA = data
    group.TABLE = data / 'malaria_ncvbdc_ap_2022_2024.csv'
    group.TABLE_2025 = data / 'malaria_ncvbdc_ap_2025.csv'
    group.NOTES_2025 = data / 'malaria_ncvbdc_ap_2025_notes.md'
    group.CROSSWALK = data / 'crosswalk_ap.csv'
    group.POP_CHECK = data / 'population_check_ap.csv'
    group.LAYERS = ROOT / 'maps/interactive/ap'
    group.PAGE_OFFSET = {2: 2}
    group.PAGES_2025 = (2,)
    group.NOTES_JSON = 'ap-malaria-notes.json'
    group.CHECKS_CSV = data / 'malaria_layer_checks_ap.csv'
    group.NE_RULES = RULES
    group.NE_KEYS = {'AndhraPradesh': AP}
    group.CENSUS_PAIRS = ()
    group.TEXT_FIXES = ()
    group.BOUNDARY_NAMES = {}
    group.parse_2022_2024 = parse_2022_2024


if __name__ == '__main__':
    configure()
    raise SystemExit(group.main(sys.argv[1] if len(sys.argv) > 1 else 'parse'))
