"""Unit tests for scripts/predictor/forecast.py on synthetic panels."""
import contextlib
import csv
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import forecast as fc  # noqa: E402

_ev_spec = importlib.util.spec_from_file_location("predictor_evaluate", ROOT / "scripts/predictor/evaluate.py")
ev = importlib.util.module_from_spec(_ev_spec)
_ev_spec.loader.exec_module(ev)


def _row(state, oid, unit, year, ind_api, tot_api=None, pop=1000.0, status="ok", pop_flag="no", ratio="1.1"):
    tot_api = ind_api if tot_api is None else tot_api
    return {
        "state": state,
        "year": str(year),
        "boundary_objectid": str(oid),
        "map_unit": unit,
        "source_units": unit,
        "rules": "exact",
        "indigenous_cases": "" if ind_api == "" else str(float(ind_api) * float(pop)),
        "imported_cases": "0",
        "total_cases": "" if tot_api == "" else str(float(tot_api) * float(pop)),
        "tests_examined": "1000",
        "population_000": "" if pop == "" else str(pop),
        "census2011_ratio": ratio,
        "pop_flag": pop_flag,
        "api_status": status,
        "indigenous_api": "" if ind_api == "" else str(ind_api),
        "total_api": "" if tot_api == "" else str(tot_api),
    }


def _synthetic_panel():
    """Small synthetic panel with mixed step signs, zero rates, and invalid/missing 2025 units."""
    rows = []
    # 6 valid districts over 2022-2025 with both positive and negative steps + a zero-rate district
    series = {
        "D1": [1.0, 1.4, 0.9, 1.2],
        "D2": [2.0, 1.6, 2.2, 1.8],
        "D3": [0.5, 0.8, 0.4, 0.6],
        "D4": [0.0, 0.0, 0.1, 0.05],
        "D5": [3.0, 3.5, 2.5, 2.9],
        "D6": [0.0, 0.0, 0.0, 0.0],
    }
    pops = {"D1": 500.0, "D2": 1200.0, "D3": 800.0, "D4": 400.0, "D5": 1500.0, "D6": 600.0}
    for i, (unit, vals) in enumerate(series.items(), start=1):
        for yr, val in zip((2022, 2023, 2024, 2025), vals):
            rows.append(_row("Alpha", i, unit, yr, val, pop=pops[unit]))

    # Unvalidated unit in 2025 (flagged across years)
    for yr in (2022, 2023, 2024, 2025):
        rows.append(_row("Alpha", 90, "BadPop", yr, "", "", pop=1000.0, status="unvalidated", pop_flag="yes", ratio="0.5"))

    # No-population unit in 2025
    rows.append(_row("Alpha", 91, "NoPop", 2025, "", "", pop="", status="no_population", ratio=""))

    # Missing 2025 row (present in 2022-2024 only)
    for yr in (2022, 2023, 2024):
        rows.append(_row("Beta", 92, "Missing2025", yr, 0.2, pop=300.0))

    return rows


class ForecastUnitTests(unittest.TestCase):
    def test_point_forecast_equals_last_rate(self):
        rows = _synthetic_panel()
        res = fc.build_forecast_2026(rows)
        by_unit = {r["unit"]: r for r in res["forecast_rows"]}
        self.assertEqual(set(by_unit), {"D1", "D2", "D3", "D4", "D5", "D6"})
        self.assertAlmostEqual(by_unit["D1"]["forecast_api"], 1.2)
        self.assertAlmostEqual(by_unit["D1"]["api_2025"], 1.2)
        self.assertAlmostEqual(by_unit["D6"]["forecast_api"], 0.0)
        for r in res["forecast_rows"]:
            self.assertEqual(r["forecast_api"], r["api_2025"])
            self.assertEqual(r["method"], "B0 persistence")
            self.assertEqual(r["population_basis"], "2025 NCVBDC, not projected")
            self.assertIn("not a mechanistic model", r["model_note"].lower())

    def test_interval_ordering_holds_including_monotonic_steps_and_zero_rate(self):
        # Mixed synthetic panel
        res = fc.build_forecast_2026(_synthetic_panel())
        for r in res["forecast_rows"]:
            self.assertGreaterEqual(r["lower_api"], 0.0)
            self.assertLessEqual(r["lower_api"], r["forecast_api"])
            self.assertLessEqual(r["forecast_api"], r["upper_api"])
            self.assertLessEqual(r["expected_cases_lower"], r["expected_cases_point"])
            self.assertLessEqual(r["expected_cases_point"], r["expected_cases_upper"])

        # Strictly upward drift where raw q10 > 0: clamping q_low <= 0 must still preserve lower <= point <= upper
        up_rows = [
            _row("UpState", 1, "U1", 2024, 1.0),
            _row("UpState", 1, "U1", 2025, 2.0),
            _row("UpState", 2, "U2", 2024, 1.0),
            _row("UpState", 2, "U2", 2025, 3.0),
        ]
        res_up = fc.build_forecast_2026(up_rows)
        for r in res_up["forecast_rows"]:
            self.assertLessEqual(r["lower_api"], r["forecast_api"])
            self.assertLessEqual(r["forecast_api"], r["upper_api"])

        # Strictly downward drift where raw q90 < 0
        down_rows = [
            _row("DownState", 1, "D1", 2024, 3.0),
            _row("DownState", 1, "D1", 2025, 1.0),
            _row("DownState", 2, "D2", 2024, 4.0),
            _row("DownState", 2, "D2", 2025, 1.0),
        ]
        res_down = fc.build_forecast_2026(down_rows)
        for r in res_down["forecast_rows"]:
            self.assertLessEqual(r["lower_api"], r["forecast_api"])
            self.assertLessEqual(r["forecast_api"], r["upper_api"])

    def test_units_without_valid_rate_go_to_excluded_file(self):
        res = fc.build_forecast_2026(_synthetic_panel())
        excl = {r["unit"]: r for r in res["excluded_rows"]}
        self.assertEqual(set(excl), {"BadPop", "NoPop", "Missing2025"})
        self.assertEqual(excl["BadPop"]["kind"], "unvalidated")
        self.assertIn("unvalidated", excl["BadPop"]["reason"])
        self.assertEqual(excl["NoPop"]["kind"], "no_population")
        self.assertEqual(excl["Missing2025"]["kind"], "missing_2025_row")
        for r in excl.values():
            self.assertIn("not a mechanistic model", r["model_note"].lower())

    def test_cases_arithmetic(self):
        res = fc.build_forecast_2026(_synthetic_panel())
        for r in res["forecast_rows"]:
            pop = r["population_000"]
            self.assertAlmostEqual(r["expected_cases_point"], round(r["forecast_api"] * pop, 3), places=3)
            self.assertAlmostEqual(r["expected_cases_lower"], round(r["lower_api"] * pop, 3), places=3)
            self.assertAlmostEqual(r["expected_cases_upper"], round(r["upper_api"] * pop, 3), places=3)

    def test_backtest_uses_no_2025_value_when_building_interval(self):
        base_rows = _synthetic_panel()
        bt_before = fc.build_backtest_2025(base_rows)

        # Wildly alter every 2025 API value in a copy of the panel
        perturbed_rows = []
        for r in base_rows:
            cp = dict(r)
            if cp["year"] == "2025" and cp["indigenous_api"] != "":
                val = float(cp["indigenous_api"]) * 500.0 + 25.0
                cp["indigenous_api"] = str(val)
                cp["total_api"] = str(val)
            perturbed_rows.append(cp)

        bt_after = fc.build_backtest_2025(perturbed_rows)
        self.assertEqual(bt_before["pooled_interval"], bt_after["pooled_interval"])
        self.assertEqual(bt_before["state_intervals"], bt_after["state_intervals"])
        for a, b in zip(bt_before["backtest_rows"], bt_after["backtest_rows"]):
            self.assertEqual(a["forecast_api"], b["forecast_api"])
            self.assertEqual(a["lower_api"], b["lower_api"])
            self.assertEqual(a["upper_api"], b["upper_api"])
            self.assertEqual(a["state_lower_api"], b["state_lower_api"])
            self.assertEqual(a["state_upper_api"], b["state_upper_api"])

        # Negative control: changing a 2023 value DOES change the pre-2025 interval
        changed_2023 = []
        for r in base_rows:
            cp = dict(r)
            if cp["year"] == "2023" and cp["indigenous_api"] != "":
                cp["indigenous_api"] = str(float(cp["indigenous_api"]) * 20.0 + 10.0)
                cp["total_api"] = cp["indigenous_api"]
            changed_2023.append(cp)
        bt_2023 = fc.build_backtest_2025(changed_2023)
        self.assertNotEqual(bt_before["pooled_interval"], bt_2023["pooled_interval"])

    def test_outcome_rules_match_evaluate_and_maharashtra_exception(self):
        for state in ("Maharashtra", "Karnataka", "Odisha", "Jharkhand"):
            for year in ("2024", "2025"):
                self.assertEqual(fc.outcome_specs(state, year), ev.outcome_specs(state, year))

        # Synthetic Maharashtra panel where 2024 indigenous_api is broken (~0.01) while total_api is ~1.5
        mh_rows = []
        for oid in range(1, 5):
            mh_rows.append(_row("Maharashtra", oid, f"MH{oid}", 2022, 1.0 + 0.2 * oid, tot_api=1.1 + 0.2 * oid))
            mh_rows.append(_row("Maharashtra", oid, f"MH{oid}", 2023, 1.2 + 0.2 * oid, tot_api=1.3 + 0.2 * oid))
            mh_rows.append(_row("Maharashtra", oid, f"MH{oid}", 2024, 0.01, tot_api=1.4 + 0.2 * oid))
            mh_rows.append(_row("Maharashtra", oid, f"MH{oid}", 2025, 1.5 + 0.2 * oid, tot_api=1.6 + 0.2 * oid))

        bt = fc.build_backtest_2025(mh_rows)
        # Backtest 2024->2025 uses 2024 total_api as baseline and 2025 indigenous_api as actual
        self.assertEqual(bt["backtest_rows"][0]["baseline_type"], "total")
        self.assertEqual(bt["backtest_rows"][0]["outcome_type"], "indigenous")
        self.assertAlmostEqual(bt["backtest_rows"][0]["api_2024"], 1.6)
        self.assertAlmostEqual(bt["backtest_rows"][0]["actual_2025_api"], 1.7)

        # 2026 forecast uses 2025 indigenous_api
        f26 = fc.build_forecast_2026(mh_rows)
        self.assertEqual(f26["forecast_rows"][0]["outcome_type"], "indigenous")
        self.assertAlmostEqual(f26["forecast_rows"][0]["api_2025"], 1.7)

    def test_per_state_interval_threshold_thirty_steps(self):
        rows = []
        # StateA: 15 units * 2 pre-2025 steps = 30 steps; StateB: 14 units * 2 pre-2025 steps = 28 steps
        for st, n_units in (("StateA", 15), ("StateB", 14)):
            for i in range(1, n_units + 1):
                base = 0.2 * i
                for yr, mult in ((2022, 1.0), (2023, 1.1), (2024, 0.9), (2025, 1.05)):
                    rows.append(_row(st, i, f"{st}_{i}", yr, base * mult))

        bt = fc.build_backtest_2025(rows)
        self.assertIn("StateA", bt["state_intervals"])
        self.assertNotIn("StateB", bt["state_intervals"])
        f26 = fc.build_forecast_2026(rows)
        # With 2024->2025 included: StateA has 45 steps, StateB has 42 steps (>= 30)
        self.assertIn("StateA", f26["state_intervals"])
        self.assertIn("StateB", f26["state_intervals"])

    def test_cli_dry_run_and_write_outputs_and_freeze_hashes(self):
        rows = _synthetic_panel()
        dev_rows = [r for r in rows if r["state"] == "Alpha"]
        hold_rows = [r for r in rows if r["state"] == "Beta"]
        cols = list(rows[0].keys())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dev_csv = root / "panel_dev.csv"
            hold_csv = root / "panel_holdout.csv"
            out_dir = root / "out"
            for p, sub in ((dev_csv, dev_rows), (hold_csv, hold_rows)):
                with open(p, "w", encoding="utf-8", newline="") as f:
                    w = csv.DictWriter(f, cols)
                    w.writeheader()
                    w.writerows(sub)

            with contextlib.redirect_stdout(io.StringIO()):
                fc.main(["--dev-panel", str(dev_csv), "--holdout-panel", str(hold_csv), "--out-dir", str(out_dir), "--dry-run"])
            self.assertFalse(out_dir.exists())

            with contextlib.redirect_stdout(io.StringIO()):
                fc.main(["--dev-panel", str(dev_csv), "--holdout-panel", str(hold_csv), "--out-dir", str(out_dir)])
            expected_files = [
                "forecast_2026.csv",
                "forecast_2026_excluded.csv",
                "backtest_2025.csv",
                "backtest_summary.txt",
                "forecast_freeze.json",
            ]
            for name in expected_files:
                self.assertTrue((out_dir / name).exists(), f"missing {name}")

            freeze = json.loads((out_dir / "forecast_freeze.json").read_text(encoding="utf-8"))
            self.assertTrue(freeze["written_utc"].endswith("Z"))
            self.assertEqual(freeze["counts"]["forecast_units"], 6)
            self.assertEqual(freeze["counts"]["excluded_rows"], 3)
            self.assertEqual(freeze["counts"]["backtest_units"], 6)
            self.assertIn("not a mechanistic model", freeze["note"].lower())

            # Check every recorded hash matches the file on disk
            for rel_or_abs, digest in freeze["files"].items():
                p = Path(rel_or_abs)
                if not p.is_absolute():
                    p = ROOT / p
                self.assertEqual(fc.file_hash(p), digest, rel_or_abs)

    def test_existing_freeze_record_is_not_replaced_without_force(self):
        rows = _synthetic_panel()
        cols = list(rows[0].keys())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dev_csv, hold_csv, out_dir = root / "panel_dev.csv", root / "panel_holdout.csv", root / "out"
            for p, sub in ((dev_csv, [r for r in rows if r["state"] == "Alpha"]),
                           (hold_csv, [r for r in rows if r["state"] == "Beta"])):
                with open(p, "w", encoding="utf-8", newline="") as f:
                    w = csv.DictWriter(f, cols)
                    w.writeheader()
                    w.writerows(sub)
            args = ["--dev-panel", str(dev_csv), "--holdout-panel", str(hold_csv), "--out-dir", str(out_dir)]
            with contextlib.redirect_stdout(io.StringIO()):
                fc.main(args)
            before = (out_dir / "forecast_freeze.json").read_bytes()
            with self.assertRaises(SystemExit):
                fc.main(args)                                   # second run: refused
            self.assertEqual((out_dir / "forecast_freeze.json").read_bytes(), before)
            with contextlib.redirect_stdout(io.StringIO()):
                fc.main(args + ["--force"])                     # explicit override works
            self.assertTrue((out_dir / "forecast_freeze.json").exists())


if __name__ == "__main__":
    unittest.main()
