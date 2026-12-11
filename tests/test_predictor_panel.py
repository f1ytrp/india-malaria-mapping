"""P1 checks for the development panel (scripts/predictor/build_panel.py).

Run: python -m unittest tests.test_predictor_panel   (needs geopandas: use .venv/Scripts/python)
"""
import csv
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
sys.path.insert(0, str(ROOT / "scripts/observations"))
import build_panel as bp  # noqa: E402


def read(path):
    with open(ROOT / path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.unalloc, cls.errors = bp.build()
        cls.src = bp.load_rows()
        cls.totals = [r for name in ("data/observations/malaria_ncvbdc_2022_2024.csv",
                                     "data/observations/malaria_ncvbdc_2025.csv",
                                     "data/predictor/malaria_older_states.csv") for r in read(name)
                      if r["unit_type"] == "state_total" and r["state"] in bp.DEV_NEW + bp.OLDER]

    def test_every_source_unit_has_a_crosswalk_row(self):
        self.assertEqual(self.errors, [])

    def test_one_row_per_state_unit_year(self):
        c = Counter((r["state"], r["boundary_objectid"], r["year"]) for r in self.rows)
        self.assertEqual([k for k, n in c.items() if n > 1], [])

    def test_panel_sums_equal_printed_state_totals(self):
        """Panel + unallocated units = printed state total, for every state-year that is in the panel."""
        panel = defaultdict(float)
        for r in self.rows:
            for f in ("indigenous_cases", "total_cases"):
                self.assertNotEqual(r[f], "", f"blank {f} in {r['state']} {r['map_unit']} {r['year']}")
                panel[(r["state"], r["year"], f)] += float(r[f])
        unalloc = defaultdict(float)
        names = {(s, y, n) for s, y, n, _ in self.unalloc}
        for r in self.src:
            y = r["period_start"][:4]
            if (r["state"], y, r["source_unit_name"]) in names and (r["state"], y) not in bp.EXCLUDED_STATE_YEARS:
                for f in ("indigenous_cases", "total_cases"):
                    unalloc[(r["state"], y, f)] += float(r[f])
        checked = 0
        for t in self.totals:
            y = t["period_start"][:4]
            if (t["state"], y) in bp.EXCLUDED_STATE_YEARS:
                continue
            for f in ("indigenous_cases", "total_cases"):
                got = panel[(t["state"], y, f)] + unalloc[(t["state"], y, f)]
                self.assertEqual(got, float(t[f]), f"{t['state']} {y} {f}")
            checked += 1
        self.assertEqual(checked, 34)

    def test_excluded_state_years_are_absent(self):
        present = {(r["state"], r["year"]) for r in self.rows}
        for key in bp.EXCLUDED_STATE_YEARS:
            self.assertNotIn(key, present)

    def test_previous_year_columns_equal_the_earlier_row(self):
        by = {(r["state"], r["boundary_objectid"], r["year"]): r for r in self.rows}
        n = 0
        for r in self.rows:
            for lag in (1, 2):
                p = by.get((r["state"], r["boundary_objectid"], str(int(r["year"]) - lag)))
                for f in bp.LAG_FIELDS:
                    got = r[f"{f}_prev{lag}"]
                    want = "" if p is None or p[f] in (None, "") else p[f]
                    self.assertEqual(got, want)
                    n += 1
        self.assertGreater(n, 1000)

    def test_no_value_is_created_for_a_missing_one(self):
        for r in self.rows:
            if r["api_status"] != "ok":
                self.assertEqual(r["indigenous_api"], "")
                self.assertEqual(r["total_api"], "")
        first = [r for r in self.rows if r["year"] == "2022"]
        for r in first:
            self.assertEqual(r["indigenous_cases_prev1"], "")
            self.assertEqual(r["indigenous_api_prev2"], "")

    def test_api_equals_cases_over_population(self):
        for r in self.rows:
            if r["api_status"] == "ok" and r["indigenous_cases"] != "":
                self.assertAlmostEqual(float(r["indigenous_api"]),
                                       float(r["indigenous_cases"]) / float(r["population_000"]), places=5)

    def test_flags_reproduce_the_existing_population_check(self):
        """Madhya Pradesh and Jharkhand: same ratio as data/observations/crosswalk/population_check.csv."""
        pc = {(r["state"], r["year"], r["boundary_objectid"]): r
              for r in read("data/observations/crosswalk/population_check.csv")}
        compared = 0
        for r in self.rows:
            if r["state"] not in bp.DEV_NEW or r["census2011_ratio"] == "":
                continue
            old = pc.get((r["state"], r["year"], r["boundary_objectid"]))
            if old is None or old["ratio"] in ("", "unknown"):
                continue
            self.assertAlmostEqual(float(r["census2011_ratio"]), float(old["ratio"]), delta=0.006,  # old file rounds to 2 decimals
                                   
                                   msg=f"{r['state']} {r['map_unit']} {r['year']}")
            compared += 1
        self.assertGreater(compared, 150)


if __name__ == "__main__":
    unittest.main()
