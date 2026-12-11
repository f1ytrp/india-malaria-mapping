"""P1: crosswalk of the older development states' NCVBDC units to data/boundaries/india-districts/output.shp.

Same columns as data/observations/crosswalk/crosswalk.csv. Written to data/predictor/crosswalk_older.csv;
the shared crosswalk.csv is not touched. Rules: exact, rename, aggregate_up, unallocated.
User decisions of 26 Nov 2026 (P1): all renames below approved; Malerkotla and Charkhi Dadri are added into
their parent (cases and population together); the nine new Rajasthan districts of 2024-2025 stay unallocated
and Rajasthan 2024-2025 is left out of the panel (see build_panel.EXCLUDED_STATE_YEARS).

Usage: python scripts/predictor/crosswalk_older.py
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[2]
SHP = ROOT / "data/boundaries/india-districts/output.shp"
SRC = ROOT / "data/predictor/malaria_older_states.csv"
OUT = ROOT / "data/predictor/crosswalk_older.csv"
OLDER = ("Uttar Pradesh", "Bihar", "Rajasthan", "Punjab", "Haryana", "Uttarakhand", "Himachal Pradesh")
DATE = "user decision 26 Nov 2026 (P1)"

RENAMES = {  # (state, source unit name) -> polygon name. Spelling or cut-off name only; one polygon each.
    ("Uttar Pradesh", "Amroha"): "Jyotiba Phule Nagar", ("Uttar Pradesh", "Ayodhya"): "Faizabad",
    ("Uttar Pradesh", "Bhadohi"): "Sant Ravidas Nagar (Bhadohi)", ("Uttar Pradesh", "Hathras"): "Mahamaya Nagar",
    ("Uttar Pradesh", "Kasganj"): "Kanshiram Nagar", ("Uttar Pradesh", "Prayagraj"): "Allahabad",
    ("Uttar Pradesh", "Shamli"): "Samli", ("Uttar Pradesh", "Maharajganj"): "Mahrajganj",
    ("Uttar Pradesh", "Sant Kabeer Nagar"): "Sant Kabir Nagar", ("Uttar Pradesh", "Shravasti"): "Shrawasti",
    ("Uttar Pradesh", "Gautam Buddha"): "Gautam Buddha Nagar",
    ("Bihar", "Purbi Champaran"): "Purba Champaran", ("Bihar", "Pashchim"): "Pashchim Champaran",
    ("Punjab", "Ferozepur"): "Firozpur", ("Punjab", "S.A.S Nagar"): "Sahibzada Ajit Singh Nagar",
    ("Punjab", "Sri Muktsar Sahib"): "Muktsar", ("Punjab", "Shahid Bhagat"): "Shahid Bhagat Singh Nagar",
    ("Punjab", "Shahid Bhagat Singh N"): "Shahid Bhagat Singh Nagar",
    ("Haryana", "Gurugram"): "Gurgaon", ("Haryana", "Nuh"): "Mewat",
    ("Uttarakhand", "Haridwar"): "Hardwar", ("Uttarakhand", "Pauri Garhwal"): "Garhwal",
    ("Uttarakhand", "Udam Singh"): "Udham Singh Nagar", ("Uttarakhand", "Udam Singh Nagar"): "Udham Singh Nagar",
    ("Himachal Pradesh", "Lahul And Spiti"): "Lahul & Spiti", ("Himachal Pradesh", "Lahaul And Spiti"): "Lahul & Spiti",
    ("Rajasthan", "Chittorgarh"): "Chittaurgarh", ("Rajasthan", "Dholpur"): "Dhaulpur",
    ("Rajasthan", "Jalore"): "Jalor", ("Rajasthan", "Jhunjhunu"): "Jhunjhunun",
}
AGGREGATE_UP = {  # (state, source unit name) -> parent polygon; evidence in docs/planning/predictor/checks/p1_2026-11-26
    ("Punjab", "Malerkotla"): ("Sangrur", "parent alone 0.74 of Census 2011, parent + Malerkotla 1.04 (1,721k / 1,655k, 2022)"),
    ("Haryana", "Charkhi Dadri"): ("Bhiwani", "parent alone 0.75 of Census 2011, parent + Charkhi Dadri 1.09 (1,787k / 1,634k, 2022)"),
    ("Haryana", "Charki Dadri"): ("Bhiwani", "parent alone 0.75 of Census 2011, parent + Charkhi Dadri 1.09 (1,787k / 1,634k, 2022)"),
}
RAJASTHAN_NEW = {"Balotra", "Beawar", "Deeg", "Didwana", "Didwana-Kuchaman", "Jaipur Gramin", "Khairthal",
                 "Khairthal-Tijara", "Kotputli", "Kotputli-Behror", "Phalodi", "Salumber", "Salumbar"}


def norm(x):
    return re.sub(r"[^a-z]", "", str(x).lower())


def build():
    g = gpd.read_file(SHP)
    polys = defaultdict(dict)  # state -> norm(name) -> (objectid, distcode, name)
    for r in g.itertuples():
        polys[r.statename][norm(r.distname)] = (int(r.objectid), r.distcode, r.distname)
    rows = list(csv.DictReader(open(SRC, encoding="utf-8")))
    seen, out, errors = set(), [], []
    for r in rows:
        if r["unit_type"] == "state_total":
            continue
        key = (r["source_id"], r["state"], r["source_unit_name"])
        if key in seen:
            errors.append(f"duplicate unit {key}")
        seen.add(key)
        st, name = r["state"], r["source_unit_name"]
        year = r["period_start"][:4]
        p = polys[st]
        base = dict(source_id=r["source_id"], source_state=st, unit_type=r["unit_type"], source_unit_name=name, year=year)
        src = f"NCVBDC malaria {year}"
        if st == "Rajasthan" and name in RAJASTHAN_NEW:
            out.append(dict(base, boundary_objectid="", boundary_distcode="", boundary_distname="", rule="unallocated",
                            evidence=f"{src}; district created after the boundary file; no single parent evident "
                                     f"(parent populations drop by about half); {DATE}"))
        elif (st, name) in AGGREGATE_UP:
            parent, why = AGGREGATE_UP[(st, name)]
            o, c, n = p[norm(parent)]
            out.append(dict(base, boundary_objectid=o, boundary_distcode=c, boundary_distname=n, rule="aggregate_up",
                            evidence=f"{src}; added into {n}, cases and population together; {why}; {DATE}"))
        elif (st, name) in RENAMES:
            o, c, n = p[norm(RENAMES[(st, name)])]
            out.append(dict(base, boundary_objectid=o, boundary_distcode=c, boundary_distname=n, rule="rename",
                            evidence=f"{src}; spelling or cut-off name; {DATE}"))
        elif norm(name) in p:
            o, c, n = p[norm(name)]
            out.append(dict(base, boundary_objectid=o, boundary_distcode=c, boundary_distname=n, rule="exact",
                            evidence=f"{src} sheet; exact name"))
        else:
            errors.append(f"no rule for {st} / {name} ({year})")
    return out, errors, polys


def main():
    out, errors, polys = build()
    cols = ["source_id", "source_state", "unit_type", "source_unit_name", "year", "boundary_objectid",
            "boundary_distcode", "boundary_distname", "rule", "evidence"]
    out.sort(key=lambda r: (r["source_state"], r["year"], r["source_unit_name"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(out)
    from collections import Counter
    print("rows:", len(out), dict(Counter(r["rule"] for r in out)))
    # polygons with no source unit, per state and year (names only)
    used = defaultdict(set)
    for r in out:
        if r["boundary_objectid"] != "":
            used[(r["source_state"], r["year"])].add(int(r["boundary_objectid"]))
    for st in OLDER:
        for y in ("2022", "2023", "2024", "2025"):
            allp = {v[0]: v[2] for v in polys[st].values()}
            empty = [allp[k] for k in allp if k not in used[(st, y)]]
            if empty:
                print(f"polygons with no unit, {st} {y}: {empty}")
    for e in errors:
        print("ERROR", e)
    print("crosswalk check:", "FAIL" if errors else "PASS (every unit has exactly one rule)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
