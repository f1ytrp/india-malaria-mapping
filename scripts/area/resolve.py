"""Resolve a state or district name in the national district boundary file, and find its Earth Engine pixel box."""
import difflib
import functools
import math
import re

from osgeo import ogr

from scripts.v2 import inputs

ogr.UseExceptions()

# Modern or common names that differ from the boundary file. Keys are normalised (see normal()).
ALIASES = {'odisha': 'Orissa', 'chhattisgarh': 'Chhatisgarh', 'puducherry': 'Pondicherry',
           'delhi': 'NCT of Delhi', 'uttaranchal': 'Uttarakhand'}
# Current official names for titles. Joins keep the boundary-file name.
DISPLAY = {'Orissa': 'Odisha', 'Chhatisgarh': 'Chhattisgarh', 'Pondicherry': 'Puducherry'}


def display_name(statename):
    """The current official name of a boundary-file state name, for titles only."""
    return DISPLAY.get(statename, statename)


def area_title(statename, district=None, note_boundary=False):
    """'<district> district, <state>' or '<state>', with the current state name.

    note_boundary adds the boundary-file name when it differs, for text that a reader may match to the data."""
    shown = display_name(statename)
    if note_boundary and shown != statename:
        shown = f'{shown} (boundary file: {statename})'
    return f'{district} district, {shown}' if district else shown


class ResolveError(ValueError):
    """A name has no match. The message lists the closest names."""


def normal(name):
    """Lower case, '&' read as 'and', everything but letters and digits removed."""
    return re.sub(r'[^a-z0-9]', '', str(name).lower().replace('&', 'and'))


@functools.lru_cache(maxsize=1)
def districts():
    """All polygons of the boundary file: tuple of dicts (objectid, state, district, envelope)."""
    source = ogr.Open(str(inputs.BOUNDARY))
    rows = []
    for feature in source.GetLayer():
        minx, maxx, miny, maxy = feature.GetGeometryRef().GetEnvelope()
        rows.append({'objectid': int(feature['objectid']), 'state': feature['statename'].strip(),
                     'district': feature['distname'].strip(), 'envelope': (minx, miny, maxx, maxy)})
    return tuple(rows)


def state_names():
    return sorted({row['state'] for row in districts()})


def state_key(statename):
    """The key of inputs.STATES when the boundary name is there, else the name without non-alphanumerics."""
    for key, (name, _, _) in inputs.STATES.items():
        if name == statename:
            return key
    return re.sub(r'[^A-Za-z0-9]', '', statename)


def _lookup(query, names, aliases, what):
    """Return the name in names whose normal form equals the query (directly, as an alias or as a key)."""
    wanted = normal(query)
    by_normal = {normal(name): name for name in names}
    if what == 'state':         # the 7 keys, for example MadhyaPradesh
        by_normal.update({normal(key): name for key, (name, _, _) in inputs.STATES.items()})
    for alias, target in aliases.items():
        if target in names:
            by_normal.setdefault(alias, target)
    if wanted and wanted in by_normal:
        return by_normal[wanted]
    shown_by_normal = {}
    for candidate in (*names, *(a.capitalize() for a, t in aliases.items() if t in names), *(inputs.STATES if what == 'state' else ())):
        shown_by_normal.setdefault(normal(candidate), candidate)
    close = difflib.get_close_matches(wanted, list(shown_by_normal), n=5, cutoff=0.5)
    shown = [shown_by_normal[c] for c in close]
    hint = f' Closest {what} names: {", ".join(shown)}.' if shown else f' No close {what} name found.'
    raise ResolveError(f'No {what} matches "{query}".{hint}')


def resolve_state(query):
    """Boundary state name for a query. Raises ResolveError with suggestions."""
    return _lookup(query, state_names(), ALIASES, 'state')


def state_rows(statename):
    return [row for row in districts() if row['state'] == statename]


def resolve_district(statename, query):
    """The polygon row of a district inside a state. Raises ResolveError with suggestions."""
    rows = state_rows(statename)
    name = _lookup(query, [row['district'] for row in rows], {}, f'district of {statename}')
    matches = [row for row in rows if row['district'] == name]
    if len(matches) != 1:
        raise ResolveError(f'{len(matches)} polygons are named {name} in {statename}')
    return matches[0]


def box_from_bounds(minx, miny, maxx, maxy):
    """Pixel box [xmin, ymin, xmax, ymax] of the Earth Engine export (rule in scripts/gee/export_raw_layers.js)."""
    step = inputs.STEP
    return (math.floor(minx / step) - 5, math.floor(miny / step) - 5,
            math.ceil(maxx / step) + 6, math.ceil(maxy / step) + 6)


def state_box(statename):
    rows = state_rows(statename)
    if not rows:
        raise ResolveError(f'No polygons for state {statename}')
    envelopes = [row['envelope'] for row in rows]
    return box_from_bounds(min(e[0] for e in envelopes), min(e[1] for e in envelopes),
                           max(e[2] for e in envelopes), max(e[3] for e in envelopes))
