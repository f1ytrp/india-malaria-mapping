"""HOT-01 statistics (scripts/hotspots/hot01.py) on synthetic data."""
import unittest

import numpy as np

try:
    from scripts.hotspots import hot01
except ImportError as error:          # GDAL is not installed in every Python
    raise unittest.SkipTest(f'hot01 needs GDAL: {error}')


def grid(rows, cols):
    """Queen neighbours on a rows x cols grid."""
    out = []
    for r in range(rows):
        for c in range(cols):
            out.append([rr * cols + cc for rr in range(r - 1, r + 2) for cc in range(c - 1, c + 2)
                        if (rr, cc) != (r, c) and 0 <= rr < rows and 0 <= cc < cols])
    return out


def moran_by_loops(x, neighbours):
    """Textbook formula with explicit sums: I = n / S0 * sum_ij w_ij z_i z_j / sum_i z_i^2 (row-standardised w)."""
    n = len(x)
    mean = sum(x) / n
    z = [v - mean for v in x]
    s0 = top = 0.0
    for i in range(n):
        for j in neighbours[i]:
            w = 1.0 / len(neighbours[i])
            s0 += w
            top += w * z[i] * z[j]
    return n / s0 * top / sum(v * v for v in z)


class Global(unittest.TestCase):
    def test_matches_the_textbook_formula(self):
        rng = np.random.default_rng(1)
        neighbours = grid(5, 6)
        x = rng.random(30)
        w = hot01.row_standardised(neighbours, 30)
        observed, _ = hot01.global_moran(x, w, np.random.default_rng(0), permutations=99)
        self.assertAlmostEqual(observed, moran_by_loops(list(x), neighbours), places=12)

    def test_clustered_pattern_is_positive_and_significant(self):
        neighbours = grid(6, 6)
        x = np.array([1.0 if c < 3 else 0.0 for r in range(6) for c in range(6)])
        w = hot01.row_standardised(neighbours, 36)
        observed, p = hot01.global_moran(x, w, np.random.default_rng(0), permutations=999)
        self.assertGreater(observed, 0.5)
        self.assertLess(p, 0.01)

    def test_random_values_average_near_expected_I(self):
        neighbours = grid(5, 5)
        w = hot01.row_standardised(neighbours, 25)
        rng = np.random.default_rng(3)
        values = [hot01.global_moran(rng.random(25), w, rng, permutations=9)[0] for _ in range(400)]
        self.assertAlmostEqual(np.mean(values), -1 / 24, delta=0.03)


class Local(unittest.TestCase):
    def test_quadrants_of_a_hot_block(self):
        neighbours = grid(6, 6)
        x = np.zeros(36)
        x[[0, 1, 6, 7]] = 10.0
        w = hot01.row_standardised(neighbours, 36)
        local, lag, p = hot01.local_moran(x, w, np.random.default_rng(0), permutations=999)
        z = hot01.standardise(x)
        self.assertEqual(hot01.quadrant(z[0], lag[0]), 'HH')
        self.assertEqual(hot01.quadrant(z[35], lag[35]), 'LL')
        self.assertLess(p[0], 0.05)
        self.assertTrue(np.allclose(local, z * (w @ z)))

    def test_folded_p(self):
        sims = np.arange(1, 100, dtype=float)          # 1..99
        self.assertAlmostEqual(hot01.folded_p(100.0, sims), 1 / 100)
        self.assertAlmostEqual(hot01.folded_p(0.0, sims), 1 / 100)
        self.assertAlmostEqual(hot01.folded_p(50.0, sims), 51 / 100)


class FalseDiscovery(unittest.TestCase):
    def test_benjamini_hochberg_known_values(self):
        p = [0.01, 0.04, 0.03, 0.005]
        q = hot01.benjamini_hochberg(p)
        # sorted p 0.005 0.01 0.03 0.04 -> p*n/rank 0.02 0.02 0.04 0.04 (already monotone)
        self.assertTrue(np.allclose(q, [0.02, 0.04, 0.04, 0.02]))
        self.assertTrue(np.all(q >= np.array(p)))


if __name__ == '__main__':
    unittest.main()
