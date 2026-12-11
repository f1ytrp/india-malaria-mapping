"""P2: district environment features for the development states, from tables already in the repository.

No raster is read and no case value is read. Sources (all committed):
- Jharkhand and Madhya Pradesh: states/<State>/results/malaria-pilot/per_layer_district_means.csv and
  district_scores.csv, candidate OLD, years 2022-2025.
- Bihar, Haryana, Punjab, Rajasthan, Uttarakhand, Himachal Pradesh: states/<State>/results/
  per_layer_district_means.csv and <State>_Suitability_ByDistrict_2023.csv (2023 only).
- Uttar Pradesh: no environment table in the repository; no rows.

Output data/predictor/env_features.csv, one row per state, boundary polygon and year, columns:
  rain, water_dist, temperature, ndvi, ndmi   = yearly layers; the year is yearly_layers_year
  pop_density, water_prox_jrc, elevation, seasonal_water = static layers (valid for every year)
  old_score_mean = district mean of the version 1 OLD score (older states: the printed suit_mean)
Temperature is the daytime land-surface-temperature layer of the OLD method.

Haryana: the environment table has Charki Dadri as its own district; the panel adds it into Bhiwani
(user decision 26 Nov 2026). The Bhiwani row is the mean of the two, weighted by NCVBDC 2023 population
(thousand persons, panel_dev.csv); no area is available, so the row is marked approximate.

Usage: python scripts/predictor/env_features.py
"""
import csv
import re
import sys
from pathlib import Path

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import crosswalk_older as cw  # noqa: E402

OUT = ROOT / "data/predictor/env_features.csv"
SHP = ROOT / "data/boundaries/india-districts/output.shp"
LAYERS = ("rain", "water_dist", "temperature", "ndvi", "ndmi", "pop_density", "water_prox_jrc", "elevation",
          "seasonal_water")
CRITERION = {"Rain": "rain", "WaterDist": "water_dist", "Temperature": "temperature", "NDVI": "ndvi",
             "NDMI": "ndmi", "PopDensity": "pop_density", "WaterProx_JRC": "water_prox_jrc",
             "Elevation": "elevation", "SeasonalWater": "seasonal_water"}
OLDER_TABLE = {"Rain_2023": "rain", "WaterDist_2023": "water_dist", "LST_2023": "temperature", "NDVI_2023": "ndvi",
               "NDMI_2023": "ndmi", "PopDensity": "pop_density", "WaterProx_JRC": "water_prox_jrc",
               "Elevation": "elevation", "SeasonalWater": "seasonal_water"}
# State folder name, NCVBDC / boundary state name, file stem of the 2023 suitability table
OLDER_STATES = (("Bihar", "Bihar", "Bihar"), ("Haryana", "Haryana", "Haryana"), ("Punjab", "Punjab", "Punjab"),
                ("Rajasthan", "Rajasthan", "Rajasthan"), ("Uttarakhand", "Uttarakhand", "Uttarakhand"),
                ("Himachal Pradesh", "Himachal Pradesh", "HimachalPradesh"))


def read(path):
    with open(ROOT / path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def norm(x):
    return re.sub(r"[^a-z]", "", str(x).lower())


def pilot_rows():
    out = []
    for state in ("Jharkhand", "Madhya Pradesh"):
        base = f"states/{state}/results/malaria-pilot/"
        scores = {(r["year"], r["objectid"]): r for r in read(base + "district_scores.csv") if r["candidate"] == "OLD"}
        by = {}
        for r in read(base + "per_layer_district_means.csv"):
            if r["candidate"] != "OLD":
                continue
            by.setdefault((r["year"], r["objectid"], r["district"]), {})[CRITERION[r["criterion"]]] = r["layer_mean_on_scored_cells"]
        for (year, oid, name), layers in sorted(by.items()):
            s = scores[(year, oid)]
            out.append(dict(state=state, year=year, boundary_objectid=oid, map_unit=name,
                            source="pilot OLD, per_layer_district_means.csv", yearly_layers_year=year,
                            old_score_mean=s["score_mean"], coverage=s["coverage"], note=s["flag"], **layers))
    return out


def older_rows(g, panel_pop):
    objectid = {}
    for r in g.itertuples():
        objectid[(r.statename, norm(r.distname))] = (int(r.objectid), r.distname)
    out = []
    for folder, state, stem in OLDER_STATES:
        suit = {r["district"]: r["suit_mean"] for r in read(f"states/{folder}/results/{stem}_Suitability_ByDistrict_2023.csv")}
        rows = read(f"states/{folder}/results/per_layer_district_means.csv")
        pending = {}
        for r in rows:
            name = r["District"]
            target = cw.RENAMES.get((state, name), name)
            if (state, name) in cw.AGGREGATE_UP:
                target = cw.AGGREGATE_UP[(state, name)][0]
            oid, pname = objectid[(state, norm(target))]
            vals = {col: float(r[src]) for src, col in OLDER_TABLE.items()}
            vals["old_score_mean"] = float(suit[name])
            pending.setdefault(oid, []).append((name, pname, vals))
        for oid, items in sorted(pending.items()):
            if len(items) == 1:
                name, pname, vals = items[0]
                note = ""
            else:  # Haryana: Bhiwani + Charki Dadri, weighted by NCVBDC 2023 population
                w = [panel_pop[(state, n)] for n, _, _ in items]
                vals = {k: sum(wi * v[k] for wi, (_, _, v) in zip(w, items)) / sum(w) for k in items[0][2]}
                pname = items[0][1]
                note = "approximate: " + " + ".join(n for n, _, _ in items) + " weighted by NCVBDC 2023 population"
            out.append(dict(state=state, year="2023", boundary_objectid=oid, map_unit=pname,
                            source=f"states/{folder}/results (2023 only)", yearly_layers_year="2023",
                            coverage="", note=note, **{k: v for k, v in vals.items()}))
    return out


def population_2023():
    pops = {}
    for r in read("data/predictor/malaria_older_states.csv"):
        if r["period_start"].startswith("2023") and r["unit_type"] != "state_total":
            pops[(r["state"], r["source_unit_name"])] = float(r["population"])
    return pops


def build():
    g = gpd.read_file(SHP)
    rows = pilot_rows() + older_rows(g, population_2023())
    return rows


def main():
    rows = build()
    cols = ["state", "year", "boundary_objectid", "map_unit", "source", "yearly_layers_year", "old_score_mean",
            "coverage"] + list(LAYERS) + ["note"]
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: (round(r[c], 6) if isinstance(r.get(c), float) else r.get(c, "")) for c in cols})
    from collections import Counter
    c = Counter((r["state"], r["year"]) for r in rows)
    for k in sorted(c):
        print(k, c[k])
    print("rows", len(rows))


if __name__ == "__main__":
    main()
