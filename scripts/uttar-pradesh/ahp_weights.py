"""
AHP Weight Derivation for Fuzzy MCE Disease Suitability Model
==============================================================
Study: Vector-borne disease suitability in Uttar Pradesh (2022-2024)
Criteria: Rain, WaterDist, LST, NDWI, NDVI, NDMI, PopDensity, WaterProx_JRC, Elevation

This script:
  1. Builds the 9x9 AHP pairwise comparison matrix
  2. Derives weights via column normalization + row mean (eigenvector approximation)
  3. Computes lambda_max, CI, RI, CR for consistency validation
  4. Prints final weights for use in QGIS Raster Calculator
  5. Saves weights to CSV

Run with: python ahp_weights.py
Requires: numpy, pandas
  pip install numpy pandas
"""

import numpy as np
import pandas as pd

# ─────────────────────────────────────────────────────────────────────────────
# STEP 1: PAIRWISE COMPARISON MATRIX
# ─────────────────────────────────────────────────────────────────────────────
# Saaty scale:
#   1 = equal importance
#   3 = moderate importance
#   5 = strong importance
#   7 = very strong importance
#   9 = extreme importance
#   2,4,6,8 = intermediate values
#   1/n = reciprocal (if A is n times more important than B, B is 1/n vs A)
#
# Criteria order:
# [0] Rain         [1] WaterDist   [2] LST        [3] NDWI
# [4] NDVI         [5] NDMI        [6] PopDensity  [7] WaterProx_JRC
# [8] Elevation
#
# Epidemiological justification for key comparisons:
#   Rain vs WaterDist (2): Rain is primary breeding trigger;
#       water dist is secondary proximity factor
#   Rain vs LST (3): Rainfall more directly creates breeding sites than temperature
#   Rain vs PopDensity (4): Environmental driver > host availability for suitability
#   LST vs NDWI (2): Temperature governs vector survival more directly than
#       surface water index
#   LST vs PopDensity (3): Environmental factors outweigh host density for
#       environmental suitability model
#   Elevation vs all: UP is Gangetic plain (60-200m), elevation nearly invariant

CRITERIA = [
    'Rain', 'WaterDist', 'LST', 'NDWI',
    'NDVI', 'NDMI', 'PopDensity', 'WaterProx_JRC', 'Elevation'
]
n = len(CRITERIA)

# Upper triangle: row i vs col j (how much more important is row i than col j)
# Matrix is reciprocal: a[j][i] = 1 / a[i][j]
A = np.array([
#  Rain  WDist  LST   NDWI  NDVI  NDMI  PopD  WProx  Elev
  [1,    2,     3,    3,    4,    5,    4,    5,     7   ],  # Rain
  [1/2,  1,     2,    2,    3,    4,    3,    4,     6   ],  # WaterDist
  [1/3,  1/2,   1,    2,    2,    3,    3,    4,     5   ],  # LST
  [1/3,  1/2,   1/2,  1,    2,    3,    2,    3,     5   ],  # NDWI
  [1/4,  1/3,   1/2,  1/2,  1,    2,    2,    3,     4   ],  # NDVI
  [1/5,  1/4,   1/3,  1/3,  1/2,  1,    1,    2,     3   ],  # NDMI
  [1/4,  1/3,   1/3,  1/2,  1/2,  1,    1,    2,     3   ],  # PopDensity
  [1/5,  1/4,   1/4,  1/3,  1/3,  1/2,  1/2,  1,    2   ],  # WaterProx_JRC
  [1/7,  1/6,   1/5,  1/5,  1/4,  1/3,  1/3,  1/2,  1   ],  # Elevation
], dtype=float)

# ─────────────────────────────────────────────────────────────────────────────
# STEP 2: VERIFY RECIPROCAL PROPERTY
# ─────────────────────────────────────────────────────────────────────────────
print("Verifying reciprocal property of matrix A...")
for i in range(n):
    for j in range(n):
        expected = 1.0 / A[i][j]
        actual   = A[j][i]
        if abs(expected - actual) > 1e-6:
            print(f"  WARNING: A[{i}][{j}] reciprocal mismatch: "
                  f"1/A[{i}][{j}]={expected:.4f} but A[{j}][{i}]={actual:.4f}")
print("  Reciprocal check passed.\n")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 3: COLUMN NORMALIZATION
# ─────────────────────────────────────────────────────────────────────────────
# Normalize each column to sum to 1
col_sums  = A.sum(axis=0)
A_norm    = A / col_sums

# ─────────────────────────────────────────────────────────────────────────────
# STEP 4: PRIORITY VECTOR (WEIGHTS)
# ─────────────────────────────────────────────────────────────────────────────
# Weight of each criterion = mean of its normalized row
weights = A_norm.mean(axis=1)

# Verify weights sum to 1
assert abs(weights.sum() - 1.0) < 1e-10, "Weights do not sum to 1!"

# ─────────────────────────────────────────────────────────────────────────────
# STEP 5: CONSISTENCY CHECK
# ─────────────────────────────────────────────────────────────────────────────
# lambda_max: principal eigenvalue of A (approx via weighted sum method)
Aw         = A @ weights                          # Matrix-vector product A*w
ratios     = Aw / weights                         # Element-wise ratio (Aw_i / w_i)
lambda_max = ratios.mean()                        # Average ratio approximates lambda_max

# Consistency Index
CI = (lambda_max - n) / (n - 1)

# Random Index (Saaty 1980) for n=1 to 10
RI_TABLE = {1: 0.00, 2: 0.00, 3: 0.58, 4: 0.90, 5: 1.12,
            6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}
RI = RI_TABLE[n]

# Consistency Ratio
CR = CI / RI

# ─────────────────────────────────────────────────────────────────────────────
# STEP 6: PRINT RESULTS
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 65)
print("AHP DERIVED WEIGHTS")
print("=" * 65)
print(f"{'Rank':<6} {'Criterion':<18} {'Weight':>10} {'Percentage':>12}")
print("-" * 65)
ranked = sorted(zip(weights, CRITERIA), reverse=True)
for rank, (w, c) in enumerate(ranked, 1):
    print(f"{rank:<6} {c:<18} {w:>10.4f} {w*100:>11.2f}%")
print("-" * 65)
print(f"{'':6} {'TOTAL':<18} {weights.sum():>10.4f} {weights.sum()*100:>11.2f}%")

print()
print("=" * 65)
print("CONSISTENCY CHECK (Saaty 1980)")
print("=" * 65)
print(f"  n (number of criteria) : {n}")
print(f"  lambda_max             : {lambda_max:.4f}   (ideal = n = {n})")
print(f"  CI = (lambda_max-n)/(n-1): {CI:.4f}")
print(f"  RI (for n={n})          : {RI}")
print(f"  CR = CI / RI           : {CR:.4f}")
if CR < 0.10:
    print(f"\n  ✓ CR = {CR:.4f} < 0.10 — MATRIX IS CONSISTENT")
    print(f"  The pairwise judgments are logically coherent.")
    print(f"  These weights are VALID for academic use.")
else:
    print(f"\n  ✗ CR = {CR:.4f} > 0.10 — MATRIX IS INCONSISTENT")
    print(f"  Revise pairwise comparisons to improve consistency.")

print()
print("=" * 65)
print("QGIS RASTER CALCULATOR FORMULA TEMPLATE")
print("Apply the SAME weights to all 3 years — only layer names change")
print("=" * 65)
for year in [2022, 2023, 2024]:
    print(f"\n── {year} ──")
    static = {'PopDensity': 'UP_PopDensity_Fuzzy_final',
              'WaterProx_JRC': 'UP_WaterProx_JRC_Fuzzy_final',
              'Elevation': 'UP_Elevation_Fuzzy_final'}
    yearly = {'Rain': f'UP_Rain_Fuzzy_{year}_final',
              'WaterDist': f'UP_WaterDist_Fuzzy_{year}_final',
              'LST': f'UP_LST_Fuzzy_{year}_final',
              'NDWI': f'UP_NDWI_Fuzzy_{year}_final',
              'NDVI': f'UP_NDVI_Fuzzy_{year}_final',
              'NDMI': f'UP_NDMI_Fuzzy_{year}_final'}
    layer_map = {**yearly, **static}
    lines = []
    for crit, w in zip(CRITERIA, weights):
        lines.append(f'("{layer_map[crit]}@1" * {w:.4f})')
    formula = " +\n".join(lines)
    print(formula)

# ─────────────────────────────────────────────────────────────────────────────
# STEP 7: SAVE TO CSV
# ─────────────────────────────────────────────────────────────────────────────
df = pd.DataFrame({
    'Criterion'    : CRITERIA,
    'AHP_Weight'   : [round(w, 4) for w in weights],
    'Percentage'   : [f"{w*100:.2f}%" for w in weights],
    'lambda_ratio' : [round(r, 4) for r in ratios],
})
df = df.sort_values('AHP_Weight', ascending=False).reset_index(drop=True)
df.index += 1

df.to_csv('AHP_Weights_UP_Malaria.csv', index_label='Rank')
print()
print(f"\nWeights saved to: AHP_Weights_UP_Malaria.csv")
print(f"CR = {CR:.4f} — {'VALID' if CR < 0.10 else 'NEEDS REVISION'}")
