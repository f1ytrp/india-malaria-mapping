"""P6: panel for the hold-out states, built with the frozen panel code (scripts/predictor/build_panel.py).

This script is not part of the freeze list; its SHA-256 goes into the P6 run record. It changes only the
state lists of build_panel (by assignment at run time) and the source of the rows. build_panel.py is not edited.

States: Maharashtra, Karnataka, Odisha, Chhattisgarh, Kerala, Gujarat, Mizoram, Tripura. Years 2022-2025.
Sources: data/observations/malaria_ncvbdc_2022_2024.csv and malaria_ncvbdc_2025.csv, crosswalk
data/observations/crosswalk/crosswalk.csv (all read only).

Rules that differ from the shared layer builder, stated here so the report can name them:
- Population flag: a map unit with no Census 2011 value has no flag (ratio unknown, not flagged); the shared
  builder treats it as unvalidated. Open question D5 (DECISIONS.md): not decided by this script.
- No imputed denominators (the shared builder imputes some Karnataka and Maharashtra years); raw NCVBDC
  population is used, flagged units with two or more flagged years get no API.
- Maharashtra 2025: the population of Pune Mc#, Nagpur Mc# and Thane Mc# is not added to the district
  denominator (user decision 13 Nov 2026); their cases and tests are added.

Output: data/predictor/panel_holdout.csv (same columns as panel_dev.csv) and panel_holdout_exclusions.csv.
Usage: python scripts/predictor/build_panel_holdout.py   (prints counts only)
"""
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import build_panel as bp  # noqa: E402

HOLDOUT = ("Maharashtra", "Karnataka", "Odisha", "Chhattisgarh", "Kerala", "Gujarat", "Mizoram", "Tripura")
OVERLAP_MC = {"Pune Mc#", "Nagpur Mc#", "Thane Mc#"}
OUT = ROOT / "data/predictor/panel_holdout.csv"
EXCL = ROOT / "data/predictor/panel_holdout_exclusions.csv"


def load_rows():
    rows = []
    for name in ("malaria_ncvbdc_2022_2024.csv", "malaria_ncvbdc_2025.csv"):
        rows += [r for r in bp.read(bp.OBS / name) if r["state"] in HOLDOUT and r["unit_type"] != "state_total"]
    for r in rows:
        if r["state"] == "Maharashtra" and r["period_start"].startswith("2025") and r["source_unit_name"] in OVERLAP_MC:
            r["population"] = "0"  # overlap: district row population only
    return rows


def load_crosswalk():
    cw = {}
    for r in bp.read(bp.OBS / "crosswalk/crosswalk.csv"):
        if r["source_state"] in HOLDOUT:
            cw[(r["source_id"], r["source_state"], r["source_unit_name"])] = r
    return cw


def main():
    bp.DEV_NEW, bp.OLDER, bp.EXCLUDED_STATE_YEARS = HOLDOUT, (), {}
    bp.load_rows, bp.load_crosswalk = load_rows, load_crosswalk
    rows, unalloc, errors = bp.build()
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: bp.fmt(v) for k, v in r.items()})
    with open(EXCL, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["state", "year", "kind", "unit", "reason"])
        for st, y, name, why in sorted(unalloc):
            w.writerow([st, y, "unallocated_unit", name, why])
    c = Counter((r["state"], r["year"]) for r in rows)
    print(f"hold-out panel rows: {len(rows)}; state-years: {len(c)}; unallocated units: {len(unalloc)}; errors: {len(errors)}")
    print("api_status:", dict(Counter(r["api_status"] for r in rows)))
    for e in errors[:10]:
        print("ERROR", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
