"""
ahp_derive_weights.py
=====================
Run in VS Code / terminal (NOT QGIS).
Requires: numpy

Reads the AHP pairwise matrix for the active STATE from state_config.py,
computes eigenvector weights, checks consistency (CR < 0.10),
and prints a full report + weight table ready to copy into QGIS script.

Usage:
  1. Set STATE in state_config.py
  2. python ahp_derive_weights.py
"""

import sys
import os
import numpy as np

# ── Import config ──────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from state_config import STATE, CRITERIA, AHP_MATRIX, _ALL_MATRICES

# ── Saaty Random Index table ───────────────────────────────────────
RI_TABLE = {1:0, 2:0, 3:0.58, 4:0.90, 5:1.12,
            6:1.24, 7:1.32, 8:1.41, 9:1.45}

def compute_ahp(M, criteria):
    n = len(M)
    col_sums = M.sum(axis=0)
    M_norm   = M / col_sums
    weights  = M_norm.mean(axis=1)
    lmax     = np.mean((M @ weights) / weights)
    CI       = (lmax - n) / (n - 1)
    CR       = CI / RI_TABLE[n]
    return weights, lmax, CI, CR

# ── Sarkar et al. 2019 national weights for comparison ─────────────
SARKAR_2019 = {
    "Rain"          : 0.15,
    "WaterDist"     : 0.10,
    "LST"           : 0.15,
    "NDWI"          : 0.05,
    "NDVI"          : 0.10,
    "NDMI"          : 0.05,
    "PopDensity"    : 0.10,
    "WaterProx_JRC" : 0.05,
    "Elevation"     : 0.05,
}

# ══════════════════════════════════════════════════════════════════════
print("=" * 70)
print(f"AHP WEIGHT DERIVATION — MALARIA SUITABILITY")
print(f"State: {STATE}")
print("=" * 70)

M = AHP_MATRIX
n = len(M)
weights, lmax, CI, CR = compute_ahp(M, CRITERIA)

# ── Print matrix ───────────────────────────────────────────────────
print("\nPAIRWISE COMPARISON MATRIX:")
header = f"{'':14s}" + "".join(f"{c[:7]:>8s}" for c in CRITERIA)
print(header)
for i, c in enumerate(CRITERIA):
    row = f"{c:<14s}" + "".join(f"{M[i,j]:8.3f}" for j in range(n))
    print(row)

# ── Print weights ──────────────────────────────────────────────────
print("\nDERIVED WEIGHTS:")
print("-" * 55)
sorted_idx = np.argsort(weights)[::-1]
for i in sorted_idx:
    bar = "█" * int(weights[i] * 60)
    print(f"  {CRITERIA[i]:<16s}  {weights[i]:.4f}  ({weights[i]*100:5.1f}%)  {bar}")
print(f"  {'SUM':<16s}  {weights.sum():.4f}")

# ── Consistency ───────────────────────────────────────────────────
print("\nCONSISTENCY CHECK:")
print(f"  lambda_max         = {lmax:.4f}")
print(f"  Consistency Index  = {CI:.4f}")
print(f"  Random Index (n=9) = {RI_TABLE[n]}")
print(f"  Consistency Ratio  = {CR:.4f}  ", end="")
if CR < 0.05:
    print("✓ EXCELLENT (< 0.05)")
elif CR < 0.10:
    print("✓ VALID (< 0.10)")
else:
    print("✗ INVALID (>= 0.10) — REVISE MATRIX BEFORE PROCEEDING")
    sys.exit(1)

# ── Comparison with Sarkar 2019 national ──────────────────────────
print("\nCOMPARISON vs SARKAR et al. (2019) NATIONAL WEIGHTS:")
print(f"  {'Criterion':<16s}  {'Sarkar':>8s}  {'This State':>10s}  Direction")
print("  " + "-" * 52)
for i, c in enumerate(CRITERIA):
    sarkar_w = SARKAR_2019.get(c, 0)
    delta = weights[i] - sarkar_w
    if delta > 0.03:
        direction = "↑↑ elevated"
    elif delta > 0.01:
        direction = "↑  slightly up"
    elif delta < -0.03:
        direction = "↓↓ reduced"
    elif delta < -0.01:
        direction = "↓  slightly down"
    else:
        direction = "~  similar"
    print(f"  {c:<16s}  {sarkar_w:8.4f}  {weights[i]:10.4f}  {direction}")

# ── Cross-state comparison ─────────────────────────────────────────
print("\nCROSS-STATE WEIGHT COMPARISON (all states):")
print(f"  {'Criterion':<16s}", end="")
all_states = list(_ALL_MATRICES.keys())
for s in all_states:
    print(f"  {s[:6]:>7s}", end="")
print()
print("  " + "-" * (16 + 9 * len(all_states)))
for i, c in enumerate(CRITERIA):
    print(f"  {c:<16s}", end="")
    for s in all_states:
        w_s, _, _, _ = compute_ahp(_ALL_MATRICES[s], CRITERIA)
        marker = " *" if s == STATE else "  "
        print(f"{marker}{w_s[i]*100:5.1f}%", end="")
    print()

# ── Ready-to-paste weights for QGIS script ────────────────────────
print("\n" + "=" * 70)
print(f"COPY THESE WEIGHTS INTO qgis_apply_weights.py (reference only —")
print(f"the script imports them automatically from state_config.py):")
print("=" * 70)
print(f"\nAHP_WEIGHTS_{STATE.upper()} = {{")
for i, c in enumerate(CRITERIA):
    print(f'    "{c}"{" " * (14-len(c))}: {weights[i]:.4f},')
print("}")

print(f"\n[DONE] {STATE} weights ready.")
