"""Rule N1 (DECISIONS.md, 26 November 2026): scripts/v2/habitat.py fill_climate."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.v2 import habitat  # noqa: E402


def grid(rows, cols, value=1.0):
    return np.full((rows, cols), value, dtype='float64')


class FillClimateTests(unittest.TestCase):
    def test_donor_must_be_inside_the_state(self):
        raw, inside = grid(5, 9), np.zeros((5, 9), bool)
        inside[2, 4:9] = True                      # state: row 2, columns 4 to 8
        raw[2, 4] = np.nan                         # missing cell inside
        raw[2, 3] = 99.0                           # nearest valid cell, but outside the state
        raw[2, 6] = 7.0                            # nearest donor inside the state, 2 cells away
        raw[2, 5] = np.nan
        values, filled = habitat.fill_climate(raw, inside)
        self.assertTrue(filled[2, 4] and filled[2, 5])
        self.assertEqual(values[2, 5], 7.0)
        self.assertEqual(values[2, 4], 7.0)        # 99.0 is outside the state and is never used

    def test_tie_goes_to_smaller_row_then_smaller_column(self):
        raw, inside = grid(5, 5, np.nan), np.ones((5, 5), bool)
        raw[1, 2], raw[2, 1], raw[2, 3], raw[3, 2] = 1.0, 2.0, 3.0, 4.0   # all at distance 1 from (2, 2)
        values, filled = habitat.fill_climate(raw, inside)
        self.assertTrue(filled[2, 2])
        self.assertEqual(values[2, 2], 1.0)         # row 1 comes first
        raw[1, 2] = np.nan
        values, _ = habitat.fill_climate(raw, inside)
        self.assertEqual(values[2, 2], 2.0)         # same row 2: column 1 comes before column 3

    def test_cap_is_twenty_cells(self):
        raw, inside = grid(1, 60, np.nan), np.ones((1, 60), bool)
        raw[0, 21] = 5.0                            # the only donor
        values, filled = habitat.fill_climate(raw, inside)
        self.assertTrue(filled[0, 1] and values[0, 1] == 5.0)      # 20 cells away: filled
        self.assertFalse(filled[0, 0])                             # 21 cells away: stays missing
        self.assertEqual(habitat.CLIMATE_CAP, 20)
        raw2, inside2 = grid(1, 60, np.nan), np.ones((1, 60), bool)
        raw2[0, 22] = 5.0                           # 21 cells from column 1: stays missing
        values2, filled2 = habitat.fill_climate(raw2, inside2)
        self.assertFalse(filled2[0, 1])
        self.assertTrue(np.isnan(values2[0, 1]))

    def test_cell_without_donor_stays_missing_and_valid_cells_are_unchanged(self):
        raw, inside = grid(3, 3, np.nan), np.ones((3, 3), bool)
        values, filled = habitat.fill_climate(raw, inside)
        self.assertFalse(filled.any())
        self.assertTrue(np.isnan(values).all())
        raw[1, 1] = 4.0
        values, filled = habitat.fill_climate(raw, inside)
        self.assertEqual(values[1, 1], 4.0)
        self.assertFalse(filled[1, 1])

    def test_array_corner_uses_a_window_clamped_at_the_edge(self):
        raw, inside = grid(6, 6, np.nan), np.ones((6, 6), bool)
        raw[0, 3] = 8.0                             # 3 cells from the corner (0, 0)
        raw[3, 0] = 9.0                             # also 3 cells away: the smaller row (0, 3) wins
        values, filled = habitat.fill_climate(raw, inside)
        self.assertTrue(filled[0, 0])
        self.assertEqual(values[0, 0], 8.0)

    def test_cells_outside_the_state_are_never_filled(self):
        raw, inside = grid(3, 3), np.zeros((3, 3), bool)
        inside[1, 1] = True
        raw[0, 0] = np.nan
        _, filled = habitat.fill_climate(raw, inside)
        self.assertFalse(filled.any())


if __name__ == '__main__':
    unittest.main()
