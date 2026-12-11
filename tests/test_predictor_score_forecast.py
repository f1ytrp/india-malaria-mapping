"""scripts/predictor/score_forecast.py: scoring the frozen forecast against a real table (synthetic data)."""
import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import forecast as fc  # noqa: E402
import score_forecast as sf  # noqa: E402

FIELDS = ["state", "boundary_objectid", "unit", "outcome_type", "api_2025", "forecast_api", "lower_api", "upper_api",
          "expected_cases_point", "expected_cases_lower", "expected_cases_upper", "state_lower_api", "state_upper_api"]


def forecast_rows():
    # unit: (api_2025 = forecast_api, lower, upper, population_000)
    spec = {"1": (1.0, 0.5, 2.0, 10), "2": (2.0, 1.0, 4.0, 10), "3": (4.0, 2.0, 8.0, 10), "4": ("0.5", 0.2, 1.0, 10),
            "5;6": (3.0, 1.5, 6.0, 10)}
    rows = []
    for oid, (api, low, high, pop) in spec.items():
        api = float(api)
        rows.append(dict(state="S", boundary_objectid=oid, unit=f"U{oid}", outcome_type="indigenous", api_2025=api,
                         forecast_api=api, lower_api=low, upper_api=high, expected_cases_point=api * pop,
                         expected_cases_lower=low * pop, expected_cases_upper=high * pop, state_lower_api="", state_upper_api=""))
    return rows


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dir = self.tmp / "forecast_2026"
        self.dir.mkdir()
        self.write_csv(self.dir / "forecast_2026.csv", forecast_rows(), FIELDS)
        self.freeze()

    def write_csv(self, path, rows, fields):
        with open(path, "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def freeze(self):
        rel = "forecast_2026/forecast_2026.csv"
        (self.dir / "forecast_freeze.json").write_text(json.dumps(
            {"written_utc": "2026-11-29T00:00:00Z", "target_year": 2026, "files": {rel: fc.file_hash(self.tmp / rel)}}))

    def actual(self, values, cases=None, year=None):
        rows = []
        for oid, api in values.items():
            row = dict(state="S", boundary_objectid=oid, indigenous_api=api)
            if cases is not None:
                row["cases"] = cases[oid]
            if year is not None:
                row["year"] = year
            rows.append(row)
        path = self.tmp / "actual.csv"
        self.write_csv(path, rows, list(rows[0]))
        return path

    def run_score(self, actual, out="out", **kw):
        return sf.run(actual, "2026", self.tmp / out, forecast_dir=self.dir, root=self.tmp, **kw)

    def test_perfect_persistence_gives_rho_one_zero_error_full_coverage(self):
        text, per_state, pooled, missing = self.run_score(self.actual({"1": 1.0, "2": 2.0, "3": 4.0, "4": 0.5, "5;6": 3.0}))
        self.assertAlmostEqual(pooled["spearman_rho"], 1.0)
        self.assertAlmostEqual(pooled["mae_log"], 0.0)
        self.assertEqual(pooled["coverage_80_pooled"], 1.0)
        self.assertEqual(missing, [])
        self.assertTrue((self.tmp / "out/score_2026.csv").is_file())

    def test_outside_range_and_missing_unit(self):
        text, per_state, pooled, missing = self.run_score(self.actual({"1": 3.0, "2": 2.0, "3": 4.0, "5;6": 3.0}))
        self.assertEqual(pooled["n"], 4)                               # unit 4 has no actual value
        self.assertEqual(missing, [("S", "4")])
        self.assertAlmostEqual(pooled["coverage_80_pooled"], 3 / 4)    # unit 1: 3.0 is above 2.0
        self.assertIn("Forecast units without an actual value: 1", text)

    def test_cases_are_scored_when_given(self):
        values = {"1": 1.0, "2": 2.0, "3": 4.0, "4": 0.5, "5;6": 3.0}
        cases = {"1": 10, "2": 20, "3": 1000, "4": 5, "5;6": 30}
        _, per_state, _, _ = self.run_score(self.actual(values, cases))
        m = per_state[0]
        self.assertAlmostEqual(m["expected_total"], 10 + 20 + 40 + 5 + 30)
        self.assertAlmostEqual(m["actual_total"], 1065)
        self.assertAlmostEqual(m["cases_inside"], 4 / 5)               # unit 3: 1000 is above 80

    def test_changed_frozen_file_stops_the_run(self):
        with open(self.dir / "forecast_2026.csv", "a") as handle:
            handle.write("\n")
            handle.write("S,9,X,indigenous,1,1,1,1,1,1,1,,\n")
        with self.assertRaises(SystemExit) as caught:
            self.run_score(self.actual({"1": 1.0}))
        self.assertIn("frozen forecast changed", str(caught.exception))
        self.assertFalse((self.tmp / "out").exists())

    def test_wrong_year_in_the_actual_file_stops_the_run(self):
        with self.assertRaises(SystemExit):
            self.run_score(self.actual({"1": 1.0}, year=2025))

    def test_output_folder_is_not_replaced_without_force(self):
        actual = self.actual({"1": 1.0, "2": 2.0, "3": 4.0, "4": 0.5, "5;6": 3.0})
        self.run_score(actual)
        with self.assertRaises(SystemExit):
            self.run_score(actual)
        self.run_score(actual, force=True)

    def test_forecast_for_another_year_is_refused(self):
        with self.assertRaises(SystemExit):
            sf.run(self.actual({"1": 1.0}), "2027", self.tmp / "o", forecast_dir=self.dir, root=self.tmp)


if __name__ == "__main__":
    unittest.main()
