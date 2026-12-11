"""P1: district-year panel for the development states.

One row per state, map unit (boundary polygon or union of polygons) and year, with indigenous and total
cases, tests examined, population (thousand persons), API, and the same values for the two previous years.

Sources: data/observations/malaria_ncvbdc_2022_2024.csv and malaria_ncvbdc_2025.csv (Madhya Pradesh,
Jharkhand; crosswalk data/observations/crosswalk/crosswalk.csv) and data/predictor/malaria_older_states.csv
(older states; crosswalk data/predictor/crosswalk_older.csv). Existing files are only read.

Rules
- Cases and population of units mapped to the same polygon are added together (aggregate_up).
- Population is converted to thousand persons (2025 prints persons).
- Population flag (D5): NCVBDC population / Census 2011 population of the polygons outside 0.9 to 1.6 is
  flagged; a map unit flagged in two or more years has no API in any year (api_status unvalidated);
  cases are kept. A missing or zero population gives no API. A missing Census value gives no ratio and no flag.
- A field with a blank cell in any unit of a map unit stays empty (never a partial sum, never a zero).
- Rajasthan 2024 and 2025 are left out (user decision 26 Nov 2026, P1): new districts without a
  single evident parent. They are listed in data/predictor/panel_exclusions.csv.
- Previous-year columns come from the panel's own row of year-1 and year-2 (empty if absent or left out).

Usage: python scripts/predictor/build_panel.py
"""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[2]
OBS = ROOT / "data/observations"
OUT = ROOT / "data/predictor/panel_dev.csv"
EXCL = ROOT / "data/predictor/panel_exclusions.csv"
SHP = ROOT / "data/boundaries/india-districts/output.shp"
DEV_NEW = ("Madhya Pradesh", "Jharkhand")
OLDER = ("Uttar Pradesh", "Bihar", "Rajasthan", "Punjab", "Haryana", "Uttarakhand", "Himachal Pradesh")
EXCLUDED_STATE_YEARS = {
    ("Rajasthan", "2024"): "nine new districts without a single evident parent; user decision 26 Nov 2026 (P1)",
    ("Rajasthan", "2025"): "eight new districts without a single evident parent; user decision 26 Nov 2026 (P1)",
}
RATIO_LOW, RATIO_HIGH = 0.9, 1.6
NUM = ("indigenous_cases", "imported_cases", "total_cases", "tests_examined", "population")
LAG_FIELDS = ("indigenous_cases", "total_cases", "tests_examined", "indigenous_api", "total_api")


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def to_num(v):
    return None if v in ("", None) else float(v)


def load_rows():
    rows = []
    for name in ("malaria_ncvbdc_2022_2024.csv", "malaria_ncvbdc_2025.csv"):
        rows += [r for r in read(OBS / name) if r["state"] in DEV_NEW]
    rows += read(ROOT / "data/predictor/malaria_older_states.csv")
    return [r for r in rows if r["unit_type"] != "state_total"]


def load_crosswalk():
    cw = {}
    for path in (OBS / "crosswalk/crosswalk.csv", ROOT / "data/predictor/crosswalk_older.csv"):
        for r in read(path):
            if r["source_state"] in DEV_NEW + OLDER:
                cw[(r["source_id"], r["source_state"], r["source_unit_name"])] = r
    return cw


def aggregate(rows, cw):
    """Add the units of one map unit and year; a blank cell makes that field empty."""
    agg = {}
    unalloc, errors = [], []
    for r in rows:
        year = r["period_start"][:4]
        m = cw.get((r["source_id"], r["state"], r["source_unit_name"]))
        if m is None:
            errors.append(f"no crosswalk row for {r['source_id']} {r['state']} {r['source_unit_name']}")
            continue
        if m["rule"] == "unallocated" or m["boundary_objectid"] == "":
            unalloc.append((r["state"], year, r["source_unit_name"], m["evidence"]))
            continue
        oids = tuple(sorted(int(x) for x in m["boundary_objectid"].split(";")))
        a = agg.setdefault((r["state"], oids, year),
                           {"sum": {f: 0.0 for f in NUM}, "blank": set(), "units": [], "rules": set()})
        a["units"].append(r["source_unit_name"])
        a["rules"].add(m["rule"])
        for f in NUM:
            v = to_num(r[f])
            if v is None:
                a["blank"].add(f)
                continue
            if f == "population" and r["population_unit"] == "persons":
                v = v / 1000.0
            a["sum"][f] += v
    for a in agg.values():
        a["value"] = {f: (None if f in a["blank"] else a["sum"][f]) for f in NUM}
    return agg, unalloc, errors


def build():
    g = gpd.read_file(SHP)
    census = {int(r.objectid): (None if r.totalpopul != r.totalpopul else float(r.totalpopul)) for r in g.itertuples()}
    names = {int(r.objectid): r.distname for r in g.itertuples()}
    agg, unalloc, errors = aggregate(load_rows(), load_crosswalk())
    info, flagged_years = {}, defaultdict(int)
    for (st, oids, y), a in agg.items():
        pop = a["value"]["population"]
        cen = [census[o] for o in oids]
        ratio = None if any(c is None for c in cen) or pop in (None, 0) else pop * 1000.0 / sum(cen)
        flag = ratio is not None and not (RATIO_LOW <= ratio <= RATIO_HIGH)
        info[(st, oids, y)] = (ratio, flag)
        if flag and (st, y) not in EXCLUDED_STATE_YEARS:
            flagged_years[(st, oids)] += 1
    rows = []
    for (st, oids, y), a in sorted(agg.items()):
        if (st, y) in EXCLUDED_STATE_YEARS:
            continue
        ratio, flag = info[(st, oids, y)]
        v = a["value"]
        pop = v["population"]
        if pop in (None, 0):
            status = "no_population"
        elif flagged_years[(st, oids)] >= 2:
            status = "unvalidated"
        else:
            status = "ok"

        def api(cases):
            return "" if status != "ok" or cases is None else cases / pop

        rows.append(dict(
            state=st, year=y, boundary_objectid=";".join(map(str, oids)),
            map_unit=";".join(names[o] for o in oids), source_units=";".join(a["units"]),
            rules=";".join(sorted(a["rules"])),
            indigenous_cases=v["indigenous_cases"], imported_cases=v["imported_cases"],
            total_cases=v["total_cases"], tests_examined=v["tests_examined"], population_000=pop,
            census2011_ratio="" if ratio is None else round(ratio, 4), pop_flag="yes" if flag else "no",
            api_status=status, indigenous_api=api(v["indigenous_cases"]), total_api=api(v["total_cases"])))
    by = {(r["state"], r["boundary_objectid"], r["year"]): r for r in rows}
    for r in rows:
        for lag in (1, 2):
            p = by.get((r["state"], r["boundary_objectid"], str(int(r["year"]) - lag)))
            for f in LAG_FIELDS:
                r[f"{f}_prev{lag}"] = "" if p is None or p[f] in (None, "") else p[f]
    return rows, unalloc, errors


def fmt(v):
    if isinstance(v, float):
        return repr(int(v)) if v == int(v) else repr(round(v, 6))
    return "" if v is None else v


def main():
    rows, unalloc, errors = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: fmt(v) for k, v in r.items()})
    with open(EXCL, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["state", "year", "kind", "unit", "reason"])
        for (st, y), why in sorted(EXCLUDED_STATE_YEARS.items()):
            w.writerow([st, y, "state_year_left_out", "", why])
        for st, y, name, why in sorted(unalloc):
            w.writerow([st, y, "unallocated_unit", name, why])
    c = Counter((r["state"], r["year"]) for r in rows)
    print(f"panel rows: {len(rows)}; state-years: {len(c)}; unallocated units listed: {len(unalloc)}")
    print("api_status:", dict(Counter(r["api_status"] for r in rows)))
    for e in errors:
        print("ERROR", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
