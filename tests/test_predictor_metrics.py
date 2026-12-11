"""P3 checks: metrics and baselines (scripts/predictor/metrics.py, baselines.py).

Run: python -m unittest tests.test_predictor_metrics   (needs geopandas: use .venv/Scripts/python)
"""
import json
import random
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import baselines as bl  # noqa: E402
import metrics as m  # noqa: E402


class MetricTests(unittest.TestCase):
    def test_log_and_mae(self):
        self.assertAlmostEqual(float(m.log_api(0.0)), float(np.log(0.1)))
        self.assertAlmostEqual(m.mae_log([1.0, 2.0], [1.0, 2.0]), 0.0)
        self.assertAlmostEqual(m.mae_log([0.9], [1.9]), float(np.log(2.0 / 1.0)), places=9)

    def test_top_quarter_overlap(self):
        actual = list(range(8))
        self.assertEqual(m.top_quarter_overlap(actual, actual), 1.0)
        self.assertEqual(m.top_quarter_overlap(actual[::-1], actual), 0.0)

    def test_change_rho_is_one_for_a_perfect_forecast(self):
        last = [1.0, 2.0, 0.5, 4.0, 3.0]
        actual = [2.0, 1.5, 1.0, 3.0, 5.0]
        self.assertAlmostEqual(m.change_rho(actual, last, actual), 1.0)

    def test_constant_side_gives_nan_not_zero(self):
        self.assertTrue(np.isnan(m.spearman([1, 1, 1, 1], [1, 2, 3, 4])))

    def test_block_bootstrap_finds_a_real_gain(self):
        rng = random.Random(1)
        steps = []
        for state in ("A", "B"):
            n = 40
            y = np.array([rng.random() for _ in range(n)])
            good = y + np.array([rng.gauss(0, 0.05) for _ in range(n)])
            bad = np.array([rng.random() for _ in range(n)])
            blocks = [str(i // 4) for i in range(n)]
            steps.append(dict(state=state, blocks=blocks, a=good, b=bad, y=y))
        mean, low, high, used = m.paired_block_bootstrap(steps, resamples=300, seed=5)
        self.assertGreater(mean, 0.5)
        self.assertGreater(low, 0.0)
        self.assertGreater(used, 250)

    def test_block_bootstrap_interval_covers_zero_for_equal_forecasts(self):
        rng = random.Random(2)
        n = 40
        y = np.array([rng.random() for _ in range(n)])
        f = np.array([rng.random() for _ in range(n)])
        steps = [dict(state="A", blocks=[str(i // 4) for i in range(n)], a=f, b=f, y=y)]
        mean, low, high, used = m.paired_block_bootstrap(steps, resamples=200, seed=3)
        self.assertEqual((mean, low, high), (0.0, 0.0, 0.0))

    def test_block_ids_are_one_degree_squares(self):
        rows = bl.read_panel()
        oids = sorted({r["boundary_objectid"] for r in rows if r["state"] == "Jharkhand"})
        ids = m.block_ids(oids)
        self.assertEqual(len(ids), 24)
        self.assertGreater(len(set(ids)), 3)
        lon, lat = ids[0].split("_")
        self.assertTrue(80 <= int(lon) <= 88 and 21 <= int(lat) <= 25)


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = bl.read_panel()

    def test_reproduces_the_pilot_last_year_baseline(self):
        """Jharkhand and Madhya Pradesh 2024 and 2025: rho and 95% interval equal states/<State>/results holdout.json."""
        for state in ("Jharkhand", "Madhya Pradesh"):
            with open(ROOT / f"states/{state}/results/malaria-pilot/holdout.json", encoding="utf-8") as f:
                h = json.load(f)
            for year in (2024, 2025):
                t = bl.step_table(self.rows, state, year)
                ref = h["years"][str(year)]["baseline_previous_year_api"]["api"]
                rho, low, high, used = m.spearman_ci(t["forecast"], t["actual"])
                self.assertEqual(t["n"], ref["n"], (state, year))
                self.assertAlmostEqual(rho, ref["rho"], places=9, msg=(state, year))
                self.assertAlmostEqual(low, ref["ci95"][0], places=9, msg=(state, year))
                self.assertAlmostEqual(high, ref["ci95"][1], places=9, msg=(state, year))
                self.assertEqual(used, ref["resamples_used"])

    def test_forecasts_do_not_read_the_target_year(self):
        """Shuffle every target-year column of the rows of one year: B0 and B1 forecasts stay the same."""
        year = "2024"
        target_cols = ["indigenous_cases", "imported_cases", "total_cases", "tests_examined", "population_000",
                       "indigenous_api", "total_api", "api_status", "census2011_ratio", "pop_flag"]
        before = {(r["state"], r["boundary_objectid"]): (bl.b0(r), bl.b1(r)) for r in self.rows if r["year"] == year}
        rng = random.Random(7)
        shuffled = [dict(r) for r in self.rows]
        idx = [i for i, r in enumerate(shuffled) if r["year"] == year]
        for col in target_cols:
            vals = [shuffled[i][col] for i in idx]
            rng.shuffle(vals)
            for i, v in zip(idx, vals):
                shuffled[i][col] = v
        after = {(r["state"], r["boundary_objectid"]): (bl.b0(r), bl.b1(r)) for r in shuffled if r["year"] == year}
        self.assertEqual(before, after)

    def test_a_forecast_that_reads_the_target_would_be_caught(self):
        """The guard above is not empty: a forecast reading indigenous_api changes when it is shuffled."""
        year = "2024"
        leaky = lambda r, outcome="indigenous": float(r["indigenous_api"]) if r["indigenous_api"] != "" else None
        rows = [dict(r) for r in self.rows if r["year"] == year and r["state"] == "Madhya Pradesh"]
        before = [leaky(r) for r in rows]
        vals = [r["indigenous_api"] for r in rows]
        random.Random(1).shuffle(vals)
        for r, v in zip(rows, vals):
            r["indigenous_api"] = v
        self.assertNotEqual(before, [leaky(r) for r in rows])

    def test_b1_needs_two_previous_years(self):
        for r in self.rows:
            if r["year"] == "2022":
                self.assertIsNone(bl.b0(r))
                self.assertIsNone(bl.b1(r))
            if r["year"] == "2023":
                self.assertIsNone(bl.b1(r))


if __name__ == "__main__":
    unittest.main()
