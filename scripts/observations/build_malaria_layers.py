"""MAL-MAP / MAL-2025: district layers of NCVBDC malaria 2022-2025.

Inputs (all checked by earlier slices):
  data/observations/malaria_ncvbdc_2022_2024.csv        MAL-01 table
  data/observations/malaria_ncvbdc_2025.csv             MAL-2025 PDF table
  data/observations/crosswalk/crosswalk.csv             GEO-01 unit -> polygon rule
  data/observations/crosswalk/population_check.csv      GEO-01 population flags
  data/boundaries/india-districts/output.shp            district polygons

Outputs:
  maps/interactive/<state>-malaria-observations.geojson   one file per state
  maps/interactive/new-states-malaria-notes.json           notes and class breaks per layer
  data/observations/malaria_layer_checks.csv               the sum checks below

Each GeoJSON has, per year (2022, 2023, 2024, 2025): total_cases, indigenous_cases,
api (total cases per 1,000 population), population_000 (used) and
population_000_source (as printed, added up like the cases).
The 2025 source is in persons. population_000() is the single conversion.
The 2025 Pune, Nagpur and Thane denominators exclude Mc# populations.
Their raw source populations remain in population_000_source and the sum check.
Historical imputation uses its original 2022-2024 window. New 2025 imputation
uses the four-year window and still requires a PDF_VERIFIED entry.

Rules:
  * A missing value is JSON null. It is never written as 0.
  * Unallocated units (no evidenced host polygon) are not mapped. They are
    listed in the notes. Their cases and population stay in the check.
  * Population flags follow DECISIONS.md D5 and the user decisions of
    12 Nov 2026. The population_check.csv flag "census_unavailable" records
    an unavailable Census comparison and does not suppress the rate.
    The flag "review" marks a flagged
    unit-year. Flagged in one year: the PDF page was read first; where the PDF
    prints the same value, the population is replaced by the mean of the other
    two years and marked "imputed denominator". Flagged in two or more years:
    the rate is "unvalidated" (null); cases are still mapped.

Check, per state, year and layer (run on the written files):
  total cases / indigenous cases: sum of mapped values + unallocated = printed state total.
  api: every polygon of the state is on the map once; population (source) mapped +
       unallocated = printed state population; api = total cases / population used;
       api is null exactly where the rate is unvalidated.

Run:  python -I scripts/observations/build_malaria_layers.py   (exit code 1 if a check fails)
"""
import csv
import json
import os
import sys
from collections import defaultdict
from decimal import Decimal

import shapely
from shapely.geometry import mapping
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import crosswalk as cw_mod  # noqa: E402  (load_boundary, map_units)
import observations as obs  # noqa: E402
import state_registry as registry  # noqa: E402
from parse_ncvbdc_malaria_2025 import OVERLAP_FLAG  # noqa: E402
import parse_ncvbdc_malaria_2025 as pdf_2025  # noqa: E402

TABLE = "data/observations/malaria_ncvbdc_2022_2024.csv"
TABLE_2025 = "data/observations/malaria_ncvbdc_2025.csv"
CROSSWALK = "data/observations/crosswalk/crosswalk.csv"
POP_CHECK = "data/observations/crosswalk/population_check.csv"
OUT_DIR = "maps/interactive"
NOTES_JSON = "new-states-malaria-notes.json"
CHECKS_CSV = "data/observations/malaria_layer_checks.csv"
HISTORICAL_YEARS = (2022, 2023, 2024)
YEARS = (*HISTORICAL_YEARS, 2025)
MEASURES = ("total", "indigenous", "api")
FIELD = {"total": "total_cases", "indigenous": "indigenous_cases", "api": "api"}

# Population values read in the NCVBDC PDFs (12 Nov 2026, one page at a time with
# pdftotext -layout). The PDF value equals the sheet value in every case, so the
# D5 rule for "PDF equals sheet" applies.
PDF_CHECKS = {
    "Karnataka": [
        "2022 PDF p. 13 prints Bagalkote 2115, BBMP# 3846, Bengaluru Urban 1672 (the sheet has the same values)",
        "2023 PDF p. 11 prints Bagalkote 89, BBMP# 1634, Belagavi 7859, Bengaluru Rural 5227, Bengaluru Urban 1172 (same as the sheet)",
        "2024 PDF p. 5 prints Bagalkote 2092, Belagavi 5165, Bengaluru Rural 1162 (same as the sheet)",
    ],
    "Maharashtra": [
        "2024 PDF p. 6 prints Sindhudurg 634 (same as the sheet)",
    ],
}
# Warnings on the indigenous layer (D4). The reasons are hypotheses, not facts.
SPLIT_WARNING = {
    ("Karnataka", 2025): (obs.SOURCE_MISMATCH_NOTE,
                          "SOURCE_MISMATCH approved by the user on 14 Nov 2026. "
                          "District cases stay as printed. The PDF does not identify the district. No case is moved."),
    ("Maharashtra", 2024): ("split not reliable",
                            "Gadchiroli shows 0 indigenous and 6,698 imported cases (2023: 5,866 and 0), and the state "
                            "indigenous count falls from 15,206 (2023) to 1,724 (2024). A reclassification is one possible "
                            "reason; it is not established. Use total cases."),
    ("Jharkhand", None): ("no imported cases reported",
                          "every row reports 0 imported cases, so indigenous = total. This is probably a "
                          "reporting convention, not a measured zero (hypothesis)."),
    ("Kerala", None): ("almost all imported",
                       "almost all cases are imported (indigenous: {indigenous} of {total} in the state). "
                       "No malaria model is planned for Kerala."),
}
# Unit-years whose flagged population was read in the PDF and found equal to the sheet.
# D5: only these may get an imputed denominator. Any other flagged unit-year is "unvalidated".
PDF_VERIFIED = {("Karnataka", "Bagalkot", 2023), ("Karnataka", "Bangalore Rural", 2023),
                ("Karnataka", "Belgaum", 2023), ("Maharashtra", "Sindhudurg", 2024)}
LABELS = {("Maharashtra", "Raigarh", 2022): "population may exclude Panvel corporation (2023-24 cases include Panvel)"}
RULE_NOTES = {"Nashik MC#": "label probably wrong; this row is treated as the Nagpur corporation (user decision, 12 Nov 2026)"}
RULE_NAMES = {"aggregate_up": "aggregated up", "union_polygons": "union of polygons"}
COLORS = ("#ffffcc", "#fed976", "#fd8d3c", "#e31a1c", "#800026")
DISTRICT_ONLY_2025 = {"Pune Mc#": "Pune", "Nagpur Mc#": "Nagpur", "Thane Mc#": "Thane"}


def population_000(value, unit):
    """The only persons -> thousands conversion. Crosswalk ratios reuse it.

    Raw observation cells stay unchanged. Missing stays None; NaN is rejected.
    """
    if value in (None, ""):
        return None
    from math import isfinite
    value = float(value)
    if not isfinite(value):
        raise ValueError("population is not finite")
    if unit == "persons":
        value /= 1000
    elif unit != "thousand persons":
        raise ValueError(f"unknown population unit {unit!r}")
    return number(value)


def denominator_units(units, state, year):
    """User option 2, 13 Nov 2026: exclude only the three 2025 Mc# populations."""
    if state != "Maharashtra" or int(year) != 2025:
        return units
    for unit in units:
        host = DISTRICT_ONLY_2025.get(unit["source_unit_name"])
        if host and not any(u["source_unit_name"] == host and u["unit_type"] == "district" for u in units):
            raise ValueError(f"{state} {year}: {unit['source_unit_name']} has no district population row")
    return [u for u in units if u["source_unit_name"] not in DISTRICT_ONLY_2025]


def read_csv(path):
    with open(os.path.join(ROOT, path), newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def add(values):
    """Sum of integer strings. Any blank makes the sum unknown (None), not 0."""
    if any(v == "" for v in values):
        return None
    return sum(int(v) for v in values)


def number(value):
    if value is None:
        return None
    return int(value) if float(value).is_integer() else value


def sum_population(units):
    """Add raw populations before conversion. A blank stays unknown."""
    if not units:
        return None
    scales = {u["population_unit"] for u in units}
    if len(scales) != 1:
        raise ValueError(f"mixed population units: {scales}")
    return population_000(add([u["population"] for u in units]), scales.pop())


def aggregate(table, xw, state, year):
    """Group the unit rows of one state-year by map unit. Returns (groups, unallocated, printed)."""
    sid = f"ncvbdc_malaria_{year}"
    rows = [r for r in table if r["state"] == state and r["source_id"] == sid]
    printed = [r for r in rows if r["unit_type"] == obs.TOTAL_TYPE]
    assert len(printed) == 1, f"{state} {year}: {len(printed)} printed totals"
    groups, unallocated = defaultdict(list), []
    for unit in (r for r in rows if r["unit_type"] != obs.TOTAL_TYPE):
        rule = xw[(sid, state, unit["unit_type"], unit["source_unit_name"], str(year))]
        if rule["boundary_objectid"] == "":
            unallocated.append(unit)
        else:
            groups[rule["boundary_objectid"]].append((unit, rule))
    return groups, unallocated, printed[0]


def population_rule(flagged_years, source, verified_years):
    """D5. flagged_years: set of flagged years of one map unit. source: {year: population or None}.
    verified_years: flagged years whose PDF value was read and equals the sheet.
    Returns {year: (population used or None, status)}; status '' / 'imputed denominator' / 'unvalidated'."""
    out = {}
    for year in sorted(source):
        # Freeze historical results. Adding a later year must not revise them.
        window = HISTORICAL_YEARS if year in HISTORICAL_YEARS else YEARS
        flagged = flagged_years & set(window)
        if year not in flagged_years:
            out[year] = (source[year], "")
            continue
        others = [source[y] for y in window if y != year and y not in flagged and source.get(y) is not None]
        if len(flagged) == 1 and year in verified_years and len(others) == len(window) - 1:
            out[year] = (sum(others) / len(others), "imputed denominator")
        else:
            out[year] = (None, "unvalidated")
    return out


def breaks(values, digits=2):
    """Upper class limits for the positive values (zero and no data have their own classes)."""
    positive = sorted(v for v in values if v is not None and v > 0)
    if not positive:
        return []

    def rounded(x):
        if x == 0:
            return 0
        from math import floor, log10
        shift = digits - 1 - floor(log10(abs(x)))
        return round(x, shift) if shift > 0 else int(round(x, shift))

    edges = []
    for q in (0.2, 0.4, 0.6, 0.8):
        edge = rounded(positive[min(len(positive) - 1, int(q * len(positive)))])
        if (not edges or edge > edges[-1]) and edge < positive[-1]:
            edges.append(edge)
    return edges + [rounded(positive[-1]) if rounded(positive[-1]) >= positive[-1] else positive[-1]]


def source_state(entry):
    """NCVBDC state name of a registry entry (output.shp spells Odisha Orissa, Chhattisgarh Chhatisgarh)."""
    return cw_mod.SOURCE_STATE.get(entry.boundary.state_value, entry.boundary.state_value)


def build_state(g, table, xw, flags, state_key):
    entry = registry.get(state_key)
    state = source_state(entry)
    per_year = {y: aggregate(table, xw, state, y) for y in YEARS}
    targets = {oid for y in YEARS for oid in per_year[y][0]}
    ids = sorted(cw_mod.map_units(g, state, targets))
    names = {r.objectid: r.distname for r in g.itertuples()}
    geom = {r.objectid: r.geometry for r in g.itertuples()}
    features, label_of = [], {}
    for mu in ids:
        parts = mu.split(";")
        label = " + ".join(names[p] for p in parts)
        label_of[mu] = label
        source, denominator = {}, {}
        for y in YEARS:
            members = per_year[y][0].get(mu)
            units = [u for u, _ in members] if members else []
            source[y] = sum_population(units)
            denominator[y] = sum_population(denominator_units(units, state, y))
        population_checks = {int(f["year"]): f["flag"] for f in flags
                             if f["state"] == state and mu in f["boundary_objectid"].split("|")}
        flagged = {y for y, flag in population_checks.items() if flag == "review"}
        used = population_rule(flagged, denominator,
                               {y for y in flagged if (state, label_of[mu], y) in PDF_VERIFIED})
        props = {"district": label, "state": state, "boundary_objectid": mu}
        for y in YEARS:
            members = per_year[y][0].get(mu)
            total = add([u["total_cases"] for u, _ in members]) if members else None
            indigenous = add([u["indigenous_cases"] for u, _ in members]) if members else None
            pop_used, status = used[y] if members else (None, "")
            # 4 significant digits, so a small non-zero rate never becomes 0
            api = float(f"{total / pop_used:.4g}") if total is not None and pop_used else None
            notes = []
            if not members:
                notes.append("no reporting unit for this polygon: no data")
            if status == "imputed denominator":
                notes.append(f"imputed denominator: population {source[y]}k replaced by {pop_used:g}k "
                             + ("(mean of the other two years)" if y in HISTORICAL_YEARS else
                                "(mean of the other three unflagged years)"))
            elif status == "unvalidated":
                n_flags = len(flagged & set(HISTORICAL_YEARS if y in HISTORICAL_YEARS else YEARS))
                notes.append(f"rate unvalidated: population {source[y]}k is flagged in {n_flags} years")
            if population_checks.get(y) == cw_mod.CENSUS_UNAVAILABLE:
                notes.append("Census 2011 comparison unavailable: incomplete boundary population")
            if y == 2025 and state == "Maharashtra" and label in DISTRICT_ONLY_2025.values():
                notes.append(OVERLAP_FLAG)
            if y == 2025 and any("same-source state component check failed" in u["notes"] for u, _ in members or []):
                notes.append("source split unreconciled: district indigenous/imported sums differ from printed state components")
            if y == 2025 and any("SOURCE_MISMATCH" in u["notes"] for u, _ in members or []):
                notes.append("SOURCE_MISMATCH: " + obs.SOURCE_MISMATCH_NOTE)
            if (state, label, y) in LABELS:
                notes.append(LABELS[(state, label, y)])
            props.update({
                f"source_units_{y}": "; ".join(u["source_unit_name"] for u, _ in members) if members else None,
                f"total_cases_{y}": total,
                f"indigenous_cases_{y}": indigenous,
                f"api_{y}": api,
                f"population_000_{y}": number(pop_used),
                f"population_000_source_{y}": source[y],
                f"flags_{y}": " | ".join(notes) or None,
            })
        geometry = unary_union([geom[p] for p in parts]) if len(parts) > 1 else geom[parts[0]]
        features.append({"type": "Feature", "properties": props,
                         "geometry": mapping(shapely.set_precision(geometry, 1e-6))})
    return entry, features, per_year


def layer_notes(entry, state, year, measure, per_year, features, flags):
    groups, unallocated, printed = per_year[year]
    props = [f["properties"] for f in features]
    lines = [f"{state}, NCVBDC annual malaria report {year} (1 January to 31 December {year}). Reporting units are "
             "added to district polygons using the GEO-01 crosswalk (data/observations/crosswalk/). "
             "Cases are total = indigenous + imported."]
    if year == 2025:
        lines[0] += (" Source population is in persons; displayed populations are thousands; API is total cases per 1,000. "
                     "Exact source lines and SHA-256: data/observations/malaria_ncvbdc_2025_notes.md.")
    if measure == "total":
        lines.append("Layer: total cases (indigenous + imported).")
    elif measure == "indigenous":
        lines.append("Layer: indigenous cases only. Imported cases are not shown.")
        warning = SPLIT_WARNING.get((state, year)) or SPLIT_WARNING.get((state, None))
        if warning:
            lines.append(f"WARNING ({warning[0]}): " + warning[1].format(
                indigenous=printed["indigenous_cases"], total=printed["total_cases"]))
    else:
        if year == 2025:
            lines.append("Layer: API = Total Cases / Total divided by the same-year NCVBDC population in thousands. "
                         "Source persons are converted once by population_000(). It is not Census population.")
            if state == "Maharashtra":
                lines.append(OVERLAP_FLAG + ". User-approved overlap hypothesis; 2025 only. "
                             "Cases are added; the raw Mc# populations remain in the source sum check.")
        else:
            lines.append("Layer: API = total cases per 1,000 population. Population (thousands) comes from the same NCVBDC "
                         "row and is added up in the same way as the cases. It is not the Census 2011 population.")
        for p in props:
            if p[f"flags_{year}"]:
                lines.append(f"Population flag, {p['district']}: {p[f'flags_{year}']}.")
        if any("imputed" in (p[f"flags_{year}"] or "") or "unvalidated" in (p[f"flags_{year}"] or "") for p in props):
            lines.append("Population flags follow DECISIONS.md D5. " +
                         ("Historical imputation is frozen; 2025 uses all four years." if year == 2025 else
                          "; ".join(PDF_CHECKS.get(state, [])) + "."))
    lines.append("Grey = no data (missing, or the rate is not validated). The palest class = reported 0. "
                 "A missing value is never drawn as 0.")
    rules = []
    for members in groups.values():
        for unit, rule in members:
            if rule["rule"] in RULE_NAMES:
                text = f"{unit['source_unit_name']} -> {rule['boundary_distname'].replace(';', ' + ')} ({RULE_NAMES[rule['rule']]})"
                if unit["source_unit_name"] in RULE_NOTES:
                    text += f"; {RULE_NOTES[unit['source_unit_name']]}"
                rules.append(text)
    lines.append("Source units added into a polygon: " + ("; ".join(sorted(rules)) if rules else "none") + ".")
    if any(u["source_unit_name"].endswith("#") for members in groups.values() for u, _ in members) or unallocated:
        lines.append("'#' marks a non-civil reporting unit (inferred; the PDFs have no legend). "
                     "'##' (Mumbai##, 2024) has an unknown meaning.")
    if unallocated:
        listing = "; ".join(f"{u['source_unit_name']} ({u['total_cases']} total, {u['indigenous_cases']} indigenous cases, "
                            f"population {sum_population([u])}k)" for u in unallocated)
        lines.append(f"Unallocated reporting units, NOT on the map (no host district is evidenced): {listing}.")
    else:
        lines.append("Unallocated reporting units: none.")
    unalloc_cases = add([u["total_cases"] for u in unallocated]) if unallocated else 0
    unalloc_ind = add([u["indigenous_cases"] for u in unallocated]) if unallocated else 0
    mapped_total = sum(p[f"total_cases_{year}"] for p in props if p[f"total_cases_{year}"] is not None)
    mapped_ind = sum(p[f"indigenous_cases_{year}"] for p in props if p[f"indigenous_cases_{year}"] is not None)
    if measure == "total":
        lines.append(f"Check: mapped {mapped_total} + unallocated {unalloc_cases} = printed state total {printed['total_cases']}.")
    elif measure == "api":
        pop_mapped = number(float(sum(Decimal(str(p[f"population_000_source_{year}"])) for p in props
                                      if p[f"population_000_source_{year}"] is not None)))   # skip polygons with no unit
        pop_unalloc = sum_population(unallocated) if unallocated else 0
        printed_pop = printed["population"] if year in HISTORICAL_YEARS else sum_population([printed])
        lines.append(f"Check: population mapped {pop_mapped}k + unallocated {pop_unalloc}k = printed state population "
                     f"{printed_pop}k (before any imputed denominator).")
    elif measure == "indigenous":
        sign = "=" if mapped_ind + unalloc_ind == int(printed["indigenous_cases"]) else "!="
        lines.append(f"Check: mapped {mapped_ind} + unallocated {unalloc_ind} {sign} printed state total {printed['indigenous_cases']}.")
        sums = {f: add([u[f] for members in groups.values() for u, _ in members] + [u[f] for u in unallocated])
                for f in ("indigenous_cases", "imported_cases", "total_cases")}
        if obs.source_mismatch_matches(printed, sums):
            lines.append("SOURCE_MISMATCH: the exact listed source exception; total cases still PASS.")
    if year == 2025:
        lines.append(f"PDF page index {printed['source_page']}; report prints no page numbers. "
                     "Printed state row (exact pdftotext -layout line): " + printed["_source_line"])
        for members in groups.values():
            for unit, rule in members:
                if any(p["boundary_objectid"] == rule["boundary_objectid"] and
                       ("rate unvalidated" in (p[f"flags_{year}"] or "") or
                        "imputed denominator" in (p[f"flags_{year}"] or "")) for p in props):
                    lines.append(f"PDF page index {unit['source_page']}, exact population source line: " + unit["_source_line"])
    return lines


def check_state(entry, written, g, table, xw):
    """Re-read the written file and compare with the printed state totals. Returns (rows, errors)."""
    state = source_state(entry)
    features = json.load(open(written, encoding="utf-8"))["features"]
    props = [f["properties"] for f in features]
    rows, errors = [], []
    polygons = set(g[g.statename == entry.boundary.state_value].objectid)
    covered = [p for f in props for p in f["boundary_objectid"].split(";")]
    if len(covered) != len(set(covered)) or set(covered) != polygons:
        errors.append(f"{state}: map units do not cover the state's {len(polygons)} polygons exactly once")
    for y in YEARS:
        groups, unallocated, printed = aggregate(table, xw, state, y)
        units = [u for members in groups.values() for u, _ in members] + unallocated
        sums = {f: add([u[f] for u in units]) for f in ("indigenous_cases", "imported_cases", "total_cases")}
        for measure, field, printed_field in (("total", f"total_cases_{y}", "total_cases"),
                                              ("indigenous", f"indigenous_cases_{y}", "indigenous_cases")):
            # polygons with no reporting unit (stated no-data reason) carry no value and are left out of the sum
            values = [p[field] for p in props if p[f"source_units_{y}"] is not None]
            mapped = sum(v for v in values if v is not None)
            unalloc = add([u[printed_field] for u in unallocated]) if unallocated else 0
            status = obs.state_total_status(printed, sums, printed_field)
            if None in values or unalloc is None or mapped + unalloc != sums[printed_field]:
                status = "FAIL"
            rows.append([state, y, measure, mapped, unalloc, mapped + unalloc, printed[printed_field],
                         values.count(None), status])
            if status == "FAIL":
                errors.append(f"{state} {y} {measure}: mapped {mapped} + unallocated {unalloc} != printed {printed[printed_field]}")
        pop_mapped = number(float(sum(Decimal(str(p[f"population_000_source_{y}"])) for p in props
                                      if p[f"population_000_source_{y}"] is not None)))
        pop_unalloc = sum_population(unallocated) if unallocated else 0
        printed_pop = printed["population"] if y in HISTORICAL_YEARS else sum_population([printed])
        wrong = []
        for p in props:
            api, total, used = p[f"api_{y}"], p[f"total_cases_{y}"], p[f"population_000_{y}"]
            unvalidated = "unvalidated" in (p[f"flags_{y}"] or "")
            if (api is None) != (used is None or total is None):
                wrong.append(p["district"])
            elif api is not None and abs(api - total / used) > 5.1e-4 * abs(total / used):
                wrong.append(p["district"])
            if unvalidated and api is not None:
                wrong.append(p["district"])
            if y == 2025 and state == "Maharashtra" and p["district"] in DISTRICT_ONLY_2025.values():
                units = [u for u, _ in groups[p["boundary_objectid"]]]
                expected = sum_population(denominator_units(units, state, y))
                if used != expected or OVERLAP_FLAG not in (p[f"flags_{y}"] or ""):
                    wrong.append(p["district"])
        # A polygon with no reporting unit (a stated no-data reason, e.g. Jammu & Kashmir 2022-2023) has no population.
        ok = (None not in [p[f"population_000_source_{y}"] for p in props if p[f"source_units_{y}"] is not None]
              # 1e-6 thousand persons: float sums such as 80103.683 + 2634.823 differ from 82738.506 in the last bit
              and abs(pop_mapped + pop_unalloc - float(printed_pop)) < 1e-6 and not wrong)
        rows.append([state, y, "api", pop_mapped, pop_unalloc, pop_mapped + pop_unalloc, printed_pop,
                     sum(p[f"api_{y}"] is None for p in props), "PASS" if ok else "FAIL"])
        if not ok:
            errors.append(f"{state} {y} api: population mapped {pop_mapped} + unallocated {pop_unalloc} "
                          f"vs printed {printed['population']}; bad rows {sorted(set(wrong))}")
    return rows, errors


def load_inputs():
    """Boundary, observation table, crosswalk (keyed by unit and year) and population flags."""
    g = cw_mod.load_boundary()
    table = read_csv(TABLE) + read_csv(TABLE_2025)
    pages = {p: pdf_2025.page_text(p).splitlines() for p in pdf_2025.PAGES}
    import re
    for row in table:
        if row["source_id"] == "ncvbdc_malaria_2025":
            line = int(re.search(r"table 1, line (\d+)", row["notes"])[1])
            row["_source_line"] = pages[int(row["source_page"])][line - 1]
    xw = {(r["source_id"], r["source_state"], r["unit_type"], r["source_unit_name"], r["year"]): r
          for r in read_csv(CROSSWALK)}
    flags = [r for r in read_csv(POP_CHECK) if r["flag"]]
    return g, table, xw, flags


def main():
    g, table, xw, flags = load_inputs()
    out = os.path.join(ROOT, OUT_DIR)
    os.makedirs(out, exist_ok=True)
    notes, check_rows, errors = {}, [], []
    for key in registry.OBSERVATION_STATES:
        entry, features, per_year = build_state(g, table, xw, flags, key)
        state = source_state(entry)
        path = os.path.join(out, f"{entry.slug}-malaria-observations.geojson")
        with open(path, "w", encoding="utf-8") as stream:
            json.dump({"type": "FeatureCollection", "features": features}, stream, ensure_ascii=False)
            stream.write("\n")
        rows, errs = check_state(entry, path, g, table, xw)
        check_rows += rows
        errors += errs
        props = [f["properties"] for f in features]
        layers = {}
        for y in YEARS:
            layers[str(y)] = {}
            for measure in MEASURES:
                values = [p[f"{FIELD[measure]}_{y}"] for p in props]
                pool_years = HISTORICAL_YEARS if y in HISTORICAL_YEARS else YEARS
                pooled = [p[f"{FIELD[measure]}_{yy}"] for p in props for yy in pool_years]
                layers[str(y)][measure] = {
                    "field": f"{FIELD[measure]}_{y}",
                    "breaks": breaks(pooled, 2),
                    "no_data": sum(v is None for v in values),
                    "warning": ((SPLIT_WARNING.get((state, y)) or SPLIT_WARNING.get((state, None)) or ("",))[0]
                                if measure == "indigenous" else ""),
                    "notes": layer_notes(entry, state, y, measure, per_year, features, flags),
                }
        notes[key] = {"name": entry.name, "slug": entry.slug, "file": os.path.basename(path),
                      "features": len(features), "layers": layers}
        print(f"{os.path.relpath(path, ROOT)}: {len(features)} map units")
    with open(os.path.join(out, NOTES_JSON), "w", encoding="utf-8") as stream:
        json.dump(notes, stream, indent=1, ensure_ascii=False)
        stream.write("\n")
    with open(os.path.join(ROOT, CHECKS_CSV), "w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["state", "year", "layer", "mapped_sum", "unallocated", "mapped_plus_unallocated",
                         "printed_state_total", "no_data_polygons", "check"])
        writer.writerows([r for r in check_rows if r[1] != 2025] + [r for r in check_rows if r[1] == 2025])
    failed = sum(r[-1] == "FAIL" for r in check_rows)
    mismatches = [r for r in check_rows if r[-1] == "SOURCE_MISMATCH"]
    print(f"checks: {len(check_rows)} layer checks, {failed} failed, {len(mismatches)} SOURCE_MISMATCH ({CHECKS_CSV})")
    print("  layer 'api' check = population (source) mapped + unallocated = printed population; "
          "api = cases / population used; null where unvalidated")
    for e in errors:
        print("  FAIL", e)
    for row in mismatches:
        print(f"  SOURCE_MISMATCH {row[0]} {row[1]} {row[2]}: mapped {row[3]} + unallocated {row[4]} != printed {row[6]}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
