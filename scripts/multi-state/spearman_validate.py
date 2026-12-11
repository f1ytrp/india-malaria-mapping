"""
spearman_validate.py
====================
Run in VS Code / terminal (NOT QGIS).
Requires: pip install pandas scipy openpyxl numpy

Validates AHP suitability scores against govt malaria data.
Reads everything from state_config.py — no editing needed here.

Computes:
  - Spearman rho vs IR (Indigenous Rate per 1000 tested)
  - Spearman rho vs API (Annual Parasite Index per 1000 pop)
  - ABER-adjusted partial rank correlation
  - Mann-Whitney U test: Q4 (top 25% suitability) vs Q1 (bottom 25%)
  - Top/bottom 10 districts

Usage:
  1. Set STATE and BASE_FOLDER in state_config.py
  2. python spearman_validate.py [year]   (default: most recent year)
"""

import sys
import os
import json
import pandas as pd
import numpy as np
from scipy import stats
from scipy.stats import rankdata

# ── Import config ──────────────────────────────────────────────────
CONFIG_PATH = os.path.dirname(os.path.abspath(__file__))
if CONFIG_PATH not in sys.path:
    sys.path.insert(0, CONFIG_PATH)

from state_config import (
    STATE, BASE_FOLDER, YEARS, GOVT_DATA, NAME_MAP, V1_BASELINE_RHO, OUTPUT_FOLDER
)

# ── Year selection ─────────────────────────────────────────────────
if len(sys.argv) > 1:
    YEAR = int(sys.argv[1])
else:
    YEAR = max(YEARS)

if YEAR != 2023:
    raise ValueError("This multi-state government-data configuration is for 2023. Supply matching-year records before validation.")
SUIT_CSV = os.path.join(
    OUTPUT_FOLDER, f"{STATE}_Suitability_ByDistrict_{YEAR}.csv"
)

print("=" * 65)
print(f"SPEARMAN VALIDATION — {STATE}  |  Year: {YEAR}")
print("=" * 65)

# ── Guard: no govt data yet ────────────────────────────────────────
if not GOVT_DATA:
    print(
        f"\nNO GOVT DATA for {STATE}.\n"
        f"Fill in _ALL_GOVT_DATA['{STATE}'] in state_config.py\n"
        f"with NVBDCP district-level records and re-run."
    )
    sys.exit(0)

if not os.path.exists(SUIT_CSV):
    print(
        f"\nSuitability CSV not found:\n  {SUIT_CSV}\n"
        f"Run extract_per_layer_stats.py in QGIS first."
    )
    sys.exit(1)

# ── 1. Load suitability scores ─────────────────────────────────────
suit_df = pd.read_csv(SUIT_CSV)
suit_df = suit_df[["district", "suit_mean"]].copy()
suit_df["district"] = suit_df["district"].str.strip()

# Apply name map (shapefile → govt names)
suit_df["govt_name"] = suit_df["district"].map(
    lambda x: NAME_MAP.get(x, x)
)

# ── 2. Build govt dataframe ────────────────────────────────────────
govt_df = pd.DataFrame.from_dict(GOVT_DATA, orient="index")
govt_df.index.name = "govt_district"
govt_df = govt_df.reset_index()
govt_df["total_tested"] = govt_df["bsc"] + govt_df["rdt"]
govt_df["IR"]   = (govt_df["indigenous_total"] / govt_df["total_tested"].where(govt_df["total_tested"] > 0)) * 1000
govt_df["API"]  = govt_df["indigenous_total"] / govt_df["pop"].where(govt_df["pop"] > 0)
govt_df["ABER"] = govt_df["total_tested"] / (govt_df["pop"].where(govt_df["pop"] > 0) * 1000) * 100

# ── 3. Merge ───────────────────────────────────────────────────────
merged = suit_df.merge(
    govt_df, left_on="govt_name", right_on="govt_district", how="left"
)

unmatched = merged[merged["govt_district"].isna()]
if len(unmatched) > 0:
    print("\nWARNING — Unmatched districts (add to NAME_MAP in state_config.py):")
    for _, r in unmatched.iterrows():
        print(f"  Shapefile: '{r['district']}' → tried '{r['govt_name']}' — NOT FOUND")

matched = merged[merged["govt_district"].notna()].copy()
n_match = len(matched)
n_total = len(suit_df)
print(f"\nMatched: {n_match} / {n_total} districts")

if n_match < 5:
    print("Not enough matched districts to compute meaningful statistics.")
    sys.exit(1)
if n_match < 20:
    print(f"NOTE: n={n_match} is small — interpret Spearman results cautiously.")

# ── 4. Spearman correlations ───────────────────────────────────────
def sig_stars(p):
    if not np.isfinite(p): return "N/A"
    if p < 0.001: return "***"
    if p < 0.01:  return "**"
    if p < 0.05:  return "*"
    return "ns"

def usable(columns):
    return matched.loc[np.isfinite(matched[columns]).all(axis=1)]

def correlation(frame, column):
    if len(frame) < 3 or frame['suit_mean'].nunique() < 2 or frame[column].nunique() < 2:
        return np.nan, np.nan
    return stats.spearmanr(frame['suit_mean'], frame[column])

ir_data = usable(['suit_mean', 'IR'])
api_data = usable(['suit_mean', 'API'])
rho_ir, p_ir = correlation(ir_data, 'IR')
rho_api, p_api = correlation(api_data, 'API')
print(f'Usable districts: IR={len(ir_data)}, API={len(api_data)}')
excluded_ir = matched.loc[~matched.index.isin(ir_data.index), 'district'].tolist()
if excluded_ir:
    print(f'IR unavailable for these districts (missing or non-positive testing denominator): {excluded_ir}')

# ABER-adjusted partial rank correlation
adjusted_data = usable(['suit_mean', 'IR', 'ABER'])
suit_rank = rankdata(adjusted_data["suit_mean"])
ir_rank   = rankdata(adjusted_data["IR"])
aber_rank = rankdata(adjusted_data["ABER"])

def rank_residuals(y_rank, x_rank):
    slope, intercept, *_ = stats.linregress(x_rank, y_rank)
    return y_rank - (slope * x_rank + intercept)

rho_adj, p_adj = np.nan, np.nan
if len(adjusted_data) >= 4 and len(np.unique(aber_rank)) > 1:
    resid_suit = rank_residuals(suit_rank, aber_rank)
    resid_ir = rank_residuals(ir_rank, aber_rank)
    rho_adj, p_adj = stats.spearmanr(resid_suit, resid_ir)

def finite_or_none(value):
    return float(value) if np.isfinite(value) else None

validation = {
    'state': STATE, 'year': YEAR, 'matched_districts': n_match,
    'ir': {'n': len(ir_data), 'rho': finite_or_none(rho_ir), 'p': finite_or_none(p_ir)},
    'api': {'n': len(api_data), 'rho': finite_or_none(rho_api), 'p': finite_or_none(p_api)},
    'aber_adjusted': {'n': len(adjusted_data), 'rho': finite_or_none(rho_adj), 'p': finite_or_none(p_adj)},
    'excluded_ir_districts': excluded_ir,
    'limitation': 'Associations with the supplied records; not independent predictive validation.',
}
with open(os.path.join(OUTPUT_FOLDER, 'validation.json'), 'w') as stream:
    json.dump(validation, stream, indent=2, allow_nan=False)
    stream.write('\n')

print(f"\n{'─'*65}")
print(f"SPEARMAN RESULTS  (n={n_match})")
print(f"{'─'*65}")
print(f"  {'Metric':<30s}  {'rho':>7s}  {'p-value':>9s}  Sig")
print(f"  {'-'*30}  {'-'*7}  {'-'*9}  ---")
print(f"  {'vs IR (cases/1000 tested)':<30s}  {rho_ir:+7.4f}  {p_ir:9.4f}  {sig_stars(p_ir)}")
print(f"  {'vs API (cases/1000 pop)':<30s}  {rho_api:+7.4f}  {p_api:9.4f}  {sig_stars(p_api)}")
print(f"  {'vs IR (ABER-adjusted)':<30s}  {rho_adj:+7.4f}  {p_adj:9.4f}  {sig_stars(p_adj)}")

# ── 5. Comparison vs baseline ──────────────────────────────────────
print(f"\n{'─'*65}")
print("COMPARISON vs BASELINE")
print(f"{'─'*65}")
if V1_BASELINE_RHO is not None:
    delta = rho_ir - V1_BASELINE_RHO
    direction = "IMPROVEMENT ↑" if delta > 0 else "REGRESSION ↓"
    print(f"  v1 baseline : rho = {V1_BASELINE_RHO:+.4f}")
    print(f"  This model  : rho = {rho_ir:+.4f}  (Δ = {delta:+.4f}  {direction})")
else:
    print(f"  No baseline set for {STATE}.")
    print(f"  This model  : rho (IR) = {rho_ir:+.4f}  {sig_stars(p_ir)}")

# ── 6. Mann-Whitney Q4 vs Q1 ───────────────────────────────────────
q75 = matched["suit_mean"].quantile(0.75)
q25 = matched["suit_mean"].quantile(0.25)
q4  = matched[matched["suit_mean"] >= q75]
q1  = matched[matched["suit_mean"] <= q25]

if len(q4) >= 3 and len(q1) >= 3:
    stat_mw, p_mw = stats.mannwhitneyu(
        q4["API"], q1["API"], alternative="greater"
    )
    q1_med = q1["API"].median()
    ratio = q4["API"].median() / q1_med if q1_med > 0 else np.nan

    print(f"\n{'─'*65}")
    print("MANN-WHITNEY U TEST  (Q4 top-25% vs Q1 bottom-25% suitability)")
    print(f"{'─'*65}")
    print(f"  Q4 districts (n={len(q4)}): median API = {q4['API'].median():.4f}")
    print(f"  Q1 districts (n={len(q1)}): median API = {q1_med:.4f}")
    print(f"  Q4/Q1 ratio  : {f'{ratio:.1f}x' if np.isfinite(ratio) else 'N/A (Q1 median is zero)'}")
    print(f"  p-value      : {p_mw:.4f}  {sig_stars(p_mw)}")
    pct_cases = q4["indigenous_total"].sum() / max(matched["indigenous_total"].sum(), 1) * 100
    print(f"  Cases in Q4  : {q4['indigenous_total'].sum():.0f} / "
          f"{matched['indigenous_total'].sum():.0f} = {pct_cases:.1f}%")

# ── 7. Top / bottom districts ──────────────────────────────────────
print(f"\n{'─'*65}")
print("TOP 10 HIGHEST SUITABILITY vs ACTUAL CASES")
print(f"{'─'*65}")
print(f"  {'District':<28s} {'Suit':>6s} {'Cases':>6s} {'API':>7s} {'IR':>7s}")
for _, r in matched.nlargest(10, "suit_mean").iterrows():
    print(f"  {r['district']:<28s} {r['suit_mean']:6.3f} "
          f"{r['indigenous_total']:6.0f} {r['API']:7.3f} {r['IR']:7.2f}")

print(f"\n{'─'*65}")
print("BOTTOM 10 LOWEST SUITABILITY")
print(f"{'─'*65}")
print(f"  {'District':<28s} {'Suit':>6s} {'Cases':>6s} {'API':>7s} {'IR':>7s}")
for _, r in matched.nsmallest(10, "suit_mean").iterrows():
    print(f"  {r['district']:<28s} {r['suit_mean']:6.3f} "
          f"{r['indigenous_total']:6.0f} {r['API']:7.3f} {r['IR']:7.2f}")

print(f"\n{'='*65}")
print(f"DONE — {STATE} validation complete.")
print(f"NEXT STEP: Run optimize_weights.py for sensitivity analysis.")
print(f"{'='*65}")
