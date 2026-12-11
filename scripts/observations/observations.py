"""Observation table fields and checks (slice S02).

One row = one reporting unit / disease / period / case definition / source.
Blank cell = not reported (missing). It is never the same as 0.
"""
import csv
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation

FIELDS = [
    # Minimum observation fields (docs/planning/ROADMAP.md)
    "state", "source_unit_id", "source_unit_name", "unit_type", "disease",
    "period_start", "period_end", "case_definition", "cases",
    "observation_status", "source_id", "source_page", "boundary_unit_id",
    "mapping_status",
    # S02 additions
    "indigenous_cases", "imported_cases", "total_cases", "tests_examined",
    "population", "population_unit", "source_file", "source_sheet",
    "source_row", "notes",
]
KEY = ("source_id", "state", "source_unit_name", "unit_type", "disease",
       "period_start", "period_end", "case_definition")
COUNT_FIELDS = ("cases", "indigenous_cases", "imported_cases", "total_cases",
                "tests_examined", "population")
SUM_FIELDS = ("indigenous_cases", "imported_cases", "total_cases", "population")
STATUSES = {"reported", "missing"}
TOTAL_TYPE = "state_total"
SOURCE_MISMATCH_NOTE = ("split not reliable: district rows 450/244, "
                        "printed state total 455/239")
# User decision, 14 Nov 2026. Both components and the total must match together.
SOURCE_MISMATCH_VALUES = {"indigenous_cases": (450, 455), "imported_cases": (244, 239),
                          "total_cases": (694, 694)}


def source_mismatch_matches(printed, sums):
    """The single approved source exception. Missing values never match."""
    identity = {"source_id": "ncvbdc_malaria_2025", "state": "Karnataka", "disease": "malaria",
                "period_start": "2025-01-01", "period_end": "2025-12-31",
                "case_definition": "total (indigenous + imported)", "unit_type": TOTAL_TYPE,
                "source_page": "6", "source_file": "data/disease-reports/ncvbdc-malaria-2025.pdf"}
    if any(str(printed.get(k)) != v for k, v in identity.items()):
        return False
    try:
        return all(Decimal(str(sums[f])) == actual and Decimal(str(printed[f])) == reported
                   for f, (actual, reported) in SOURCE_MISMATCH_VALUES.items())
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return False


def state_total_status(printed, sums, field):
    actual, reported = sums.get(field), printed.get(field)
    if actual in (None, "") or reported in (None, ""):
        return "FAIL"
    try:
        if Decimal(str(actual)) == Decimal(str(reported)):
            return "PASS"
    except InvalidOperation:
        return "FAIL"
    if field in ("indigenous_cases", "imported_cases") and source_mismatch_matches(printed, sums):
        return "SOURCE_MISMATCH"
    return "FAIL"


def layer_check_accepted(row):
    """Validate a check record, including the exact listed exception's numbers."""
    fields = ("mapped_sum", "unallocated", "mapped_plus_unallocated", "printed_state_total", "no_data_polygons")
    try:
        numbers = tuple(Decimal(str(row[f])) for f in fields)
    except (KeyError, InvalidOperation, ValueError):
        return False
    if not all(v.is_finite() for v in numbers):
        return False
    if row.get("check") == "SOURCE_MISMATCH":
        return ((row.get("state"), str(row.get("year")), row.get("layer")) ==
                ("Karnataka", "2025", "indigenous") and numbers == (450, 0, 450, 455, 0))
    if row.get("check") != "PASS":
        return False
    mapped, unallocated, combined, printed, no_data = numbers
    return (mapped + unallocated == combined == printed and no_data >= 0 and
            (row.get("layer") == "api" or no_data == 0))


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: "" if r.get(k) is None else r.get(k) for k in FIELDS})


def check_duplicate_keys(rows):
    counts = Counter(tuple(r[k] for k in KEY) for r in rows)
    return [f"duplicate key {k} ({n} rows)" for k, n in counts.items() if n > 1]


def check_missing_vs_zero(rows):
    """Blank means missing. Status must agree with the cases cell."""
    errors = []
    for i, r in enumerate(rows, 2):
        if r["observation_status"] not in STATUSES:
            errors.append(f"line {i}: unknown observation_status {r['observation_status']!r}")
        if (r["cases"] == "") != (r["observation_status"] == "missing"):
            errors.append(f"line {i}: cases={r['cases']!r} but status={r['observation_status']!r}")
        for f in COUNT_FIELDS:
            v = r[f]
            if v != "" and not v.lstrip("-").isdigit():
                errors.append(f"line {i}: {f}={v!r} is not blank and not an integer")
    return errors


def check_components(rows):
    """Indigenous + imported must equal total when all three are present."""
    errors = []
    for i, r in enumerate(rows, 2):
        parts = [r["indigenous_cases"], r["imported_cases"], r["total_cases"]]
        if "" not in parts and int(parts[0]) + int(parts[1]) != int(parts[2]):
            errors.append(f"line {i}: {r['state']} {r['source_unit_name']}: "
                          f"{parts[0]} + {parts[1]} != {parts[2]}")
    return errors


def check_state_totals(rows, source_mismatches=None):
    """Unit rows must add up to the printed state total row of the same source.

    Returns (errors, number of state-periods checked). A blank unit cell makes
    the sum unknown; that is an error, not a zero. The optional list receives
    the exact approved SOURCE_MISMATCH diagnostics, separately from failures.
    Without that list, the discrepancy remains an error.
    """
    groups = defaultdict(lambda: {"units": [], "totals": []})
    for r in rows:
        g = (r["source_id"], r["state"], r["disease"], r["period_start"], r["case_definition"])
        groups[g]["totals" if r["unit_type"] == TOTAL_TYPE else "units"].append(r)
    errors = []
    for g, d in sorted(groups.items()):
        if len(d["totals"]) != 1:
            errors.append(f"{g}: {len(d['totals'])} printed total rows (need 1)")
            continue
        printed = d["totals"][0]
        sums = {f: None if any(u[f] == "" for u in d["units"]) else
                sum(int(u[f]) for u in d["units"]) for f in SUM_FIELDS}
        for f in SUM_FIELDS:
            if printed[f] == "":
                continue
            vals = [u[f] for u in d["units"]]
            if "" in vals:
                errors.append(f"{g} {f}: {vals.count('')} unit rows blank; sum unknown")
            elif sum(map(int, vals)) != int(printed[f]):
                message = f"{g} {f}: units sum {sums[f]} != printed {printed[f]}"
                if state_total_status(printed, sums, f) == "SOURCE_MISMATCH":
                    if source_mismatches is not None:
                        source_mismatches.append(message)
                    else:
                        errors.append(message)
                else:
                    errors.append(message)
    return errors, len(groups)


def check_join(unit_ids, boundary_ids, crosswalk):
    """Two-way join. crosswalk maps unit id -> boundary id ('' = unallocated).

    Returns units with no crosswalk entry, crosswalk targets not in the
    boundary file, and boundary units that receive no reporting unit.
    """
    no_entry = sorted(set(unit_ids) - set(crosswalk))
    bad_target = sorted({b for b in crosswalk.values() if b and b not in boundary_ids})
    used = {b for u, b in crosswalk.items() if u in unit_ids and b}
    unused_boundary = sorted(set(boundary_ids) - used)
    return no_entry, bad_target, unused_boundary


def main(paths):
    failed = False
    for path in paths:
        rows = read(path)
        source_mismatches = []
        total_errors, n_groups = check_state_totals(rows, source_mismatches)
        results = [
            ("duplicate keys", check_duplicate_keys(rows)),
            ("missing versus zero", check_missing_vs_zero(rows)),
            ("indigenous + imported = total", check_components(rows)),
            (f"unit rows sum to printed total ({n_groups} state-periods)", total_errors),
        ]
        print(f"{path}: {len(rows)} rows")
        for name, errs in results:
            status = "FAIL" if errs else "SOURCE_MISMATCH" if errs is total_errors and source_mismatches else "PASS"
            print(f"  {status}  {name}")
            for e in errs[:20]:
                print(f"        {e}")
            failed |= bool(errs)
        for message in source_mismatches:
            print("  SOURCE_MISMATCH", message)
        if source_mismatches and not total_errors:
            print("  PASS  total_cases: unit sums equal printed state totals")
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python scripts/observations/observations.py <table.csv> [...]")
    sys.exit(main(sys.argv[1:]))
