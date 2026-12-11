"""P4 checks: development models (scripts/predictor/models.py).

Run: python -m unittest tests.test_predictor_models   (needs geopandas: use .venv/Scripts/python)
"""
import random
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import models as md  # noqa: E402

HOLDOUT = {"Maharashtra", "Karnataka", "Kerala", "Odisha", "Chhattisgarh", "Gujarat", "Mizoram", "Tripura"}


class RidgeTests(unittest.TestCase):
    def test_ridge_matches_least_squares_for_a_tiny_penalty(self):
        rng = np.random.default_rng(0)
        X = rng.normal(size=(60, 3))
        y = 2.0 * X[:, 0] - 1.0 * X[:, 1] + 0.5 + rng.normal(scale=0.01, size=60)
        model = md.ridge_fit(X, y, 1e-9)
        pred = md.ridge_predict(model, X)
        A = np.c_[X, np.ones(60)]
        ols = A @ np.linalg.lstsq(A, y, rcond=None)[0]
        self.assertLess(float(np.max(np.abs(pred - ols))), 1e-6)

    def test_large_penalty_shrinks_to_the_mean(self):
        rng = np.random.default_rng(1)
        X = rng.normal(size=(50, 2))
        y = X[:, 0] + 3.0
        pred = md.ridge_predict(md.ridge_fit(X, y, 1e9), X)
        self.assertLess(float(np.ptp(pred)), 1e-3)
        self.assertAlmostEqual(float(pred.mean()), float(y.mean()), places=6)


class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recs = md.load_dataset()

    def test_only_development_states(self):
        self.assertEqual({r["state"] for r in self.recs} & HOLDOUT, set())
        self.assertTrue({r["state"] for r in self.recs} <= set(md.DEV_STATES))

    def test_target_years_and_lag_features(self):
        for r in self.recs:
            self.assertIn(r["year"], ("2023", "2024", "2025"))
            if r["year"] == "2023":
                self.assertIsNone(r["l2"])
                self.assertIsNone(r["d"])

    def test_b0_is_the_log_of_last_years_api(self):
        r = next(x for x in self.recs if x["l1"] is not None)
        fc = md.forecast("B0", [], [r])
        self.assertAlmostEqual(float(fc[0]), float(np.log(r["api_last"] + md.OFFSET)))

    def test_common_units_have_every_feature(self):
        n = 0
        for state, year in md.steps(self.recs):
            for r in md.common_units(self.recs, state, year):
                n += 1
                for k in ("l1", "l2", "lt", "old", "d"):
                    self.assertIsNotNone(r[k])
        self.assertGreater(n, 100)

    def test_forecast_does_not_read_the_test_outcome(self):
        train = [r for r in self.recs if r["year"] != "2024"]
        test = [dict(r) for r in self.recs if r["year"] == "2024" and r["state"] == "Madhya Pradesh"
                and all(md.eligible(r, c) for c in md.CANDIDATES)]
        self.assertGreater(len(test), 20)
        for cand in md.CANDIDATES:
            before = md.forecast(cand, train, test, 1.0)
            shuffled = [dict(r) for r in test]
            ys, apis = [r["y"] for r in shuffled], [r["api"] for r in shuffled]
            random.Random(3).shuffle(ys)
            random.Random(4).shuffle(apis)
            for r, y, a in zip(shuffled, ys, apis):
                r["y"], r["api"] = y, a
            after = md.forecast(cand, train, shuffled, 1.0)
            np.testing.assert_array_equal(before, after)

    def test_fitting_does_read_the_training_outcome(self):
        """The guard above is not empty: shuffling the training outcomes changes a ridge forecast."""
        train = [dict(r) for r in self.recs if r["year"] != "2024" and md.eligible(r, "M1")]
        test = [r for r in self.recs if r["year"] == "2024" and r["state"] == "Bihar" and md.eligible(r, "M1")]
        before = md.forecast("M1", train, test, 1.0)
        ys = [r["y"] for r in train]
        random.Random(5).shuffle(ys)
        for r, y in zip(train, ys):
            r["y"] = y
        self.assertFalse(np.allclose(before, md.forecast("M1", train, test, 1.0)))


class RunGuardTests(unittest.TestCase):
    def test_run_step_refuses_without_penalty_file(self):
        old = md.DEV
        with tempfile.TemporaryDirectory() as tmp:
            md.DEV = Path(tmp)
            try:
                with self.assertRaises(SystemExit):
                    md.run_step()
            finally:
                md.DEV = old


if __name__ == "__main__":
    unittest.main()
