"""
optimize_weights.py
===================
Run in VS Code / terminal (NOT QGIS).
Requires: pip install pandas scipy numpy

Finds statistically optimal layer weights via differential evolution
that maximise Spearman rho vs IR. Compares against the AHP weights
from state_config.py.

If optimised weights converge to a similar pattern as AHP weights →
  your literature-backed judgments are validated by the data.
If they diverge sharply →
  investigate which criterion the data is weighting differently.

Always report AHP weights as PRIMARY and optimised as SENSITIVITY CHECK.

Usage:
  1. Set STATE and BASE_FOLDER in state_config.py
  2. python optimize_weights.py [year]   (default: most recent year)
"""

import sys
import os
import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import differential_evolution

# ── Import config ──────────────────────────────────────────────────
CONFIG_PATH = os.path.dirname(os.path.abspath(__file__))
if CONFIG_PATH not in sys.path:
    sys.path.insert(0, CONFIG_PATH)

from state_config import (
    STATE, BASE_FOLDER, YEARS, CRITERIA,
    AHP_MATRIX, GOVT_DATA, NAME_MAP, OUTPUT_FOLDER
)

# ── Year selection ─────────────────────────────────────────────────
if len(sys.argv) > 1:
    YEAR = int(sys.argv[1])
else:
    YEAR = max(YEARS)

if YEAR != 2023:
    raise ValueError("This multi-state government-data configuration is for 2023. Supply matching-year records before optimization.")
LAYER_CSV = os.path.join(OUTPUT_FOLDER, "per_layer_district_means.csv")

print("=" * 65)
print(f"WEIGHT OPTIMISATION — {STATE}  |  Year: {YEAR}")
print("=" * 65)

# ── Guard checks ───────────────────────────────────────────────────
if not GOVT_DATA:
    print(
        f"\nNO GOVT DATA for {STATE}.\n"
        f"Fill in _ALL_GOVT_DATA['{STATE}'] in state_config.py first."
    )
    sys.exit(0)

if not os.path.exists(LAYER_CSV):
    print(
        f"\nper_layer_district_means.csv not found:\n  {LAYER_CSV}\n"
        f"Run extract_per_layer_stats.py in QGIS first."
    )
    sys.exit(1)

# ── 1. Load per-layer CSV ──────────────────────────────────────────
layer_df = pd.read_csv(LAYER_CSV)

# Auto-detect district column
district_col = None
for c in layer_df.columns:
    if c.lower() in ("district", "name", "shapename", "dist_name"):
        district_col = c
        break
if district_col is None:
    for c in layer_df.columns:
        if layer_df[c].dtype == object:
            district_col = c
            break
if district_col is None:
    raise ValueError("Cannot find district name column in per_layer_district_means.csv")

print(f"District column: '{district_col}'")

# Map criterion → CSV column name (handles _2023 suffix etc.)
LAYER_COLS = {}
for key in CRITERIA:
    for c in layer_df.columns:
        # Match key exactly or key_YEAR pattern
        if c == key or c.startswith(key + "_"):
            if str(YEAR) in c or c == key:
                LAYER_COLS[key] = c
                break
    if key not in LAYER_COLS:
        # Fallback: any column containing the key name
        for c in layer_df.columns:
            if key.lower() in c.lower() and c != district_col:
                LAYER_COLS[key] = c
                break

print(f"Mapped columns: {LAYER_COLS}")
missing_keys = [k for k in CRITERIA if k not in LAYER_COLS]
if missing_keys:
    print(f"WARNING: Could not map: {missing_keys}")

# ── 2. Build govt dataframe ────────────────────────────────────────
govt_df = pd.DataFrame.from_dict(GOVT_DATA, orient="index")
govt_df.index.name = "govt_district"
govt_df = govt_df.reset_index()
govt_df["total_tested"] = govt_df["bsc"] + govt_df["rdt"]
govt_df["IR"]  = (govt_df["indigenous_total"] / govt_df["total_tested"]) * 1000
govt_df["API"] = govt_df["indigenous_total"] / govt_df["pop"]

# ── 3. Merge ───────────────────────────────────────────────────────
layer_df[district_col] = layer_df[district_col].str.strip()
layer_df["govt_name"]  = layer_df[district_col].map(lambda x: NAME_MAP.get(x, x))
merged = layer_df.merge(
    govt_df, left_on="govt_name", right_on="govt_district", how="inner"
)
print(f"Matched: {len(merged)} districts\n")

if len(merged) < 5:
    print("Not enough matched districts for optimisation.")
    sys.exit(1)

# Build matrices
ordered_keys = [k for k in CRITERIA if k in LAYER_COLS]
layer_matrix = merged[[LAYER_COLS[k] for k in ordered_keys]].values
ir_values    = merged["IR"].values
api_values   = merged["API"].values

# ── 4. AHP v2 baseline ────────────────────────────────────────────
col_sums  = AHP_MATRIX.sum(axis=0)
ahp_w_arr = (AHP_MATRIX / col_sums).mean(axis=1)
ahp_w_ord = np.array([ahp_w_arr[CRITERIA.index(k)] for k in ordered_keys])

suit_ahp      = layer_matrix @ ahp_w_ord
rho_ir_ahp,  p_ir_ahp  = stats.spearmanr(suit_ahp, ir_values)
rho_api_ahp, p_api_ahp = stats.spearmanr(suit_ahp, api_values)

# ── 5. Differential Evolution ─────────────────────────────────────
def neg_spearman_ir(weights_raw):
    w    = weights_raw / weights_raw.sum()
    suit = layer_matrix @ w
    rho, _ = stats.spearmanr(suit, ir_values)
    return -rho if not np.isnan(rho) else 0

bounds = [(0.01, 0.50)] * len(ordered_keys)

print("Running differential evolution optimisation (~30–60 seconds)...")
result = differential_evolution(
    neg_spearman_ir, bounds,
    seed=42, maxiter=1000, tol=1e-8,
    popsize=30, mutation=(0.5, 1.5), recombination=0.9,
)

opt_raw     = result.x
opt_weights = opt_raw / opt_raw.sum()
opt_rho     = -result.fun

suit_opt         = layer_matrix @ opt_weights
rho_api_opt, _   = stats.spearmanr(suit_opt, api_values)
_, p_ir_opt      = stats.spearmanr(suit_opt, ir_values)

print(f"Converged: {result.success}   Best rho (IR): {opt_rho:+.4f}\n")

# ── 6. Results ────────────────────────────────────────────────────
def sig_stars(p):
    if p < 0.001: return "***"
    if p < 0.01:  return "**"
    if p < 0.05:  return "*"
    return "ns"

print("=" * 65)
print("WEIGHT COMPARISON: AHP vs OPTIMISED")
print("=" * 65)
print(f"  {'Layer':<16s}  {'AHP':>8s}  {'Optimised':>10s}  {'Δ':>7s}  Dir")
print(f"  {'-'*16}  {'-'*8}  {'-'*10}  {'-'*7}  ---")
for i, key in enumerate(ordered_keys):
    ahp_w = ahp_w_ord[i]
    opt_w = opt_weights[i]
    delta = opt_w - ahp_w
    arrow = "↑↑" if delta > 0.05 else "↑" if delta > 0.02 else \
            "↓↓" if delta < -0.05 else "↓" if delta < -0.02 else "~"
    print(f"  {key:<16s}  {ahp_w:8.4f}  {opt_w:10.4f}  {delta:+7.4f}  {arrow}")

print()
print("=" * 65)
print("CORRELATION RESULTS")
print("=" * 65)
print(f"  {'Metric':<22s}  {'AHP':>10s}  {'Optimised':>10s}")
print(f"  {'-'*22}  {'-'*10}  {'-'*10}")
print(f"  {'rho vs IR':<22s}  {rho_ir_ahp:+10.4f}  {opt_rho:+10.4f}")
print(f"  {'p-value (IR)':<22s}  {p_ir_ahp:10.4f}  {p_ir_opt:10.4f}")
print(f"  {'sig (IR)':<22s}  {sig_stars(p_ir_ahp):>10s}  {sig_stars(p_ir_opt):>10s}")
print(f"  {'rho vs API':<22s}  {rho_api_ahp:+10.4f}  {rho_api_opt:+10.4f}")
print()

if opt_rho > rho_ir_ahp + 0.02:
    print(f"  Optimisation improved rho by {opt_rho - rho_ir_ahp:+.4f}")
    print(f"  → Report AHP as primary; optimised as sensitivity analysis.")
elif abs(opt_rho - rho_ir_ahp) <= 0.02:
    print(f"  AHP weights are near-optimal (Δ = {opt_rho - rho_ir_ahp:+.4f})")
    print(f"  → Literature-backed AHP weights validated by data.")
else:
    print(f"  AHP slightly outperforms optimised (check for convergence issue).")

print()
print("=" * 65)
print("INTERPRETATION GUIDE")
print("=" * 65)
print("""
  Converging direction (AHP ≈ Optimised):
    → Literature judgments confirmed. Use AHP weights in paper.

  Diverging on specific criterion:
    → That layer may have been over/under-estimated in literature review.
    → Investigate that district-level pattern before changing weights.

  Optimised weight hits bound (0.01 or 0.50):
    → Optimiser is at constraint limit; treat result with caution.
    → n may be too small for reliable convergence.

  ALWAYS report AHP v2 as PRIMARY weights.
  ALWAYS report optimised as ROBUSTNESS / SENSITIVITY CHECK only.
""")
print(f"DONE — {STATE} optimisation complete.")
