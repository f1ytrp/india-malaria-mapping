"""S04A comparison logic on small synthetic rasters (no GEE, no data files).

Run: python -m unittest tests/test_gee_compare.py
"""
from pathlib import Path
import sys
import unittest

import numpy as np
from osgeo import gdal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/gee"))
import compare_bihar as cb  # noqa: E402
import fuzzy  # noqa: E402

S = 0.008983152841195215


def mem(array, col0, row0, step=S, name=""):
    ds = gdal.GetDriverByName("MEM").Create("", array.shape[1], array.shape[0], 1, gdal.GDT_Float64)
    ds.SetGeoTransform([col0 * step, step, 0, row0 * step, 0, -step])
    ds.GetRasterBand(1).WriteArray(array)
    ds.GetRasterBand(1).SetDescription(name)
    return ds


class Compare(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.raw = rng.uniform(0, 4000, (20, 30))          # export: 30 x 20 pixels
        self.export = mem(self.raw, 100, 300, name="rain_cal_mm")

    def stored(self, values):
        return mem(values, 105, 297)                        # 5 cols right, 3 rows down

    def test_exact_reproduction(self):
        s = fuzzy.rain(self.raw[3:13, 5:25])
        s[0, 0] = np.nan                                    # outside the state
        r = cb.compare(self.stored(s), self.export, 1, fuzzy.rain)
        self.assertEqual(r["grid"], "aligned")
        self.assertEqual((r["mae"], r["max_abs"], r["share_within_0_01"]), (0.0, 0.0, 1.0))
        self.assertEqual(r["n_valid"], 199)

    def test_wrong_candidate_is_detected(self):
        s = fuzzy.rain(self.raw[3:13, 5:25] * 0.5)
        self.assertGreater(cb.compare(self.stored(s), self.export, 1, fuzzy.rain)["mae"], 0.05)

    def test_misaligned_grid(self):
        s = mem(np.zeros((10, 20)), 105.5, 297)
        self.assertIn("not aligned", cb.compare(s, self.export, 1, fuzzy.rain)["grid"])

    def test_fitted_distance_cap(self):
        s = fuzzy.distance(self.raw[3:13, 5:25], cap=3000)
        r = cb.compare(self.stored(s), self.export, 1, fuzzy.distance)
        self.assertAlmostEqual(r["fitted_cap_m"], 3000, delta=1)

    def test_band_by_description(self):
        self.assertEqual(cb.band_index(self.export, "rain_cal_mm"), 1)

    def test_trapezoid_edges(self):
        np.testing.assert_allclose(fuzzy.lst([17, 18, 20, 22, 30, 32.5, 35, 36]),
                                   [0, 0, 0.5, 1, 1, 0.5, 0, 0])


if __name__ == "__main__":
    unittest.main()
