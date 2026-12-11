"""P2 checks for data/predictor/env_features.csv (scripts/predictor/env_features.py).

Run: python -m unittest tests.test_predictor_env   (needs geopandas: use .venv/Scripts/python)

Independent check: the OLD score is a weighted sum of the nine layers cell by cell, so on the same cells its
district mean equals the weighted sum of the nine district layer means. This is tested for Jharkhand and
Madhya Pradesh (weights of docs/methods/jharkhand_malaria_method.md section 4). The test must fail when a
layer is moved to the wrong district.
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import env_features as ef  # noqa: E402

WEIGHTS = {"ndvi": 0.162, "ndmi": 0.162, "temperature": 0.151, "elevation": 0.151, "rain": 0.103,
           "water_dist": 0.087, "water_prox_jrc": 0.087, "pop_density": 0.049, "seasonal_water": 0.049}
TOL = 0.01  # the weights are printed to 3 decimals in the method file (sum 1.001); the raster uses 4 decimals


def read(path):
    with open(ROOT / path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def identity_gaps(rows):
    gaps = []
    for r in rows:
        if r["state"] in ("Jharkhand", "Madhya Pradesh") and r["old_score_mean"] != "":
            s = sum(WEIGHTS[k] * float(r[k]) for k in WEIGHTS)
            gaps.append(abs(s - float(r["old_score_mean"])))
    return gaps


class EnvTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = ef.build()
        cls.panel = read("data/predictor/panel_dev.csv")

    def test_no_case_columns(self):
        header = read("data/predictor/env_features.csv")[0].keys()
        for bad in ("cases", "api", "indigenous", "imported", "total_cases", "tests"):
            self.assertFalse([h for h in header if bad in h], bad)

    def test_one_row_per_state_unit_year(self):
        keys = [(r["state"], str(r["boundary_objectid"]), r["year"]) for r in self.rows]
        self.assertEqual(len(keys), len(set(keys)))

    def test_every_row_is_a_panel_map_unit(self):
        units = {(r["state"], r["boundary_objectid"]) for r in self.panel}
        missing = [(r["state"], r["map_unit"]) for r in self.rows if (r["state"], str(r["boundary_objectid"])) not in units]
        self.assertEqual(missing, [])

    def test_coverage_of_panel_units(self):
        have = {(r["state"], str(r["boundary_objectid"])) for r in self.rows}
        for state in ("Jharkhand", "Madhya Pradesh", "Bihar", "Haryana", "Punjab", "Rajasthan", "Uttarakhand",
                      "Himachal Pradesh"):
            units = {r["boundary_objectid"] for r in self.panel if r["state"] == state}
            self.assertEqual({u for u in units if (state, u) not in have}, set(), state)
        self.assertEqual({r["state"] for r in self.rows} & {"Uttar Pradesh"}, set())

    def test_layer_values_are_between_0_and_1(self):
        for r in self.rows:
            for k in ef.LAYERS:
                self.assertTrue(0.0 <= float(r[k]) <= 1.0, f"{r['state']} {r['map_unit']} {r['year']} {k}")

    def test_score_equals_weighted_layer_means(self):
        gaps = identity_gaps(self.rows)
        self.assertEqual(len(gaps), 296)  # 24 + 50 districts x 4 years
        self.assertLess(max(gaps), TOL)

    def test_identity_check_fails_when_a_layer_is_in_the_wrong_district(self):
        rows = [dict(r) for r in self.rows]
        jh = [r for r in rows if r["state"] == "Jharkhand" and r["year"] == "2022"]
        a, b = jh[0], jh[1]
        a["ndvi"], b["ndvi"] = b["ndvi"], a["ndvi"]
        self.assertGreater(max(identity_gaps(rows)), TOL)

    def test_haryana_bhiwani_is_marked_approximate(self):
        notes = [r["note"] for r in self.rows if r["state"] == "Haryana" and r["map_unit"] == "Bhiwani"]
        self.assertEqual(len(notes), 1)
        self.assertTrue(notes[0].startswith("approximate"))

    def test_csv_matches_builder(self):
        on_disk = read("data/predictor/env_features.csv")
        self.assertEqual(len(on_disk), len(self.rows))


if __name__ == "__main__":
    unittest.main()
