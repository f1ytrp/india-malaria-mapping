import os
import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import differential_evolution

# ─────────────────────────────────────────────
# LOAD DATA
# ─────────────────────────────────────────────
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
LAYER_CSV = os.path.join(ROOT, "states/Uttar Pradesh/gis-data/processed/results/per_layer_district_means.csv")
# UP-01 (30 Nov 2026): the original UP_Malaria_Consolidated.csv has the 2022 and 2024 columns swapped (audit of
# 7 Nov 2026). Its corrected copy is used. weight_comparison_final.csv was made from the swapped table before this.
INCIDENCE_CSV = os.path.join(ROOT, "states/Uttar Pradesh/tables/UP_Malaria_Consolidated_years_corrected.csv")

layer_df = pd.read_csv(LAYER_CSV)
mal_df   = pd.read_csv(INCIDENCE_CSV)

layer_df['District'] = layer_df['District'].astype(str).str.strip().replace('Kushi Nagar', 'Kushinagar')
mal_df['District']   = mal_df['District'].astype(str).str.strip()

df = pd.merge(layer_df, mal_df, on='District', how='inner')
print(f"Merged: {len(df)} districts\n")

# ─────────────────────────────────────────────
# CRITERIA + COLUMNS
# ─────────────────────────────────────────────
CRITERIA = [
    'Rain', 'WaterDist', 'LST', 'NDWI', 'NDVI',
    'NDMI', 'PopDensity', 'WaterProx_JRC', 'Elevation'
]

LAYER_COLS = {
    2022: ['Rain_2022', 'WaterDist_2022', 'LST_2022', 'NDWI_2022',
           'NDVI_2022', 'NDMI_2022', 'PopDensity', 'WaterProx_JRC', 'Elevation'],
    2023: ['Rain_2023', 'WaterDist_2023', 'LST_2023', 'NDWI_2023',
           'NDVI_2023', 'NDMI_2023', 'PopDensity', 'WaterProx_JRC', 'Elevation'],
    2024: ['Rain_2024', 'WaterDist_2024', 'LST_2024', 'NDWI_2024',
           'NDVI_2024', 'NDMI_2024', 'PopDensity', 'WaterProx_JRC', 'Elevation'],
}

YEARS    = [2022, 2023, 2024]
IR_COLS  = {year: f'IR_{year}' for year in YEARS}
API_COLS = {year: f'API_{year}' for year in YEARS}

layer_arrays = {year: df[LAYER_COLS[year]].values for year in YEARS}
ir_arrays    = {year: df[IR_COLS[year]].values for year in YEARS}
api_arrays   = {year: df[API_COLS[year]].values for year in YEARS}

# ─────────────────────────────────────────────
# FUNCTIONS
# ─────────────────────────────────────────────
def compute_suitability(w, year):
    w = np.array(w, dtype=float)
    w = w / w.sum()
    return layer_arrays[year] @ w

def avg_spearman_ir(w):
    rhos = []
    for year in YEARS:
        suit = compute_suitability(w, year)
        rho, _ = stats.spearmanr(suit, ir_arrays[year])
        rhos.append(rho)
    return -np.mean(rhos)

def avg_spearman_api(w):
    rhos = []
    for year in YEARS:
        suit = compute_suitability(w, year)
        rho, _ = stats.spearmanr(suit, api_arrays[year])
        rhos.append(rho)
    return -np.mean(rhos)

# ─────────────────────────────────────────────
# AHP BASELINE
# ─────────────────────────────────────────────
AHP_WEIGHTS = np.array([0.2826, 0.1915, 0.1447, 0.1155, 0.0866,
                        0.0551, 0.0604, 0.0388, 0.0249], dtype=float)
AHP_WEIGHTS = AHP_WEIGHTS / AHP_WEIGHTS.sum()

print("Baseline (AHP weights)")
print(f"{'Year':<8} {'vs IR':>10} {'vs API':>10}")
for year in YEARS:
    suit = compute_suitability(AHP_WEIGHTS, year)
    r_ir, p_ir   = stats.spearmanr(suit, ir_arrays[year])
    r_api, p_api = stats.spearmanr(suit, api_arrays[year])
    print(f"{year:<8} {r_ir:>10.4f} {'*' if p_ir < 0.05 else ' '} {r_api:>10.4f} {'*' if p_api < 0.05 else ' '}")

ahp_avg_ir  = -avg_spearman_ir(AHP_WEIGHTS)
ahp_avg_api = -avg_spearman_api(AHP_WEIGHTS)

print(f"\nAHP avg rho vs IR :  {ahp_avg_ir:.4f}")
print(f"AHP avg rho vs API:  {ahp_avg_api:.4f}")

# ─────────────────────────────────────────────
# OPTIMIZE VS IR
# ─────────────────────────────────────────────
bounds = [(0.01, 0.60)] * 9

print("\n" + "="*60)
print("OPTIMIZING AGAINST IR")
print("="*60)

result_ir = differential_evolution(
    avg_spearman_ir,
    bounds,
    seed=42,
    maxiter=5000,
    tol=1e-10,
    popsize=20,
    mutation=(0.5, 1.5),
    recombination=0.9
)

opt_w_ir   = result_ir.x / result_ir.x.sum()
opt_rho_ir = -result_ir.fun

print(f"Optimized avg rho vs IR: {opt_rho_ir:.4f}")

print("\nOptimized weights (vs IR):")
for c, w in zip(CRITERIA, opt_w_ir):
    print(f"{c:<18} {w:.4f}")

# ─────────────────────────────────────────────
# OPTIMIZE VS API
# ─────────────────────────────────────────────
print("\n" + "="*60)
print("OPTIMIZING AGAINST API")
print("="*60)

result_api = differential_evolution(
    avg_spearman_api,
    bounds,
    seed=42,
    maxiter=5000,
    tol=1e-10,
    popsize=20,
    mutation=(0.5, 1.5),
    recombination=0.9
)

opt_w_api   = result_api.x / result_api.x.sum()
opt_rho_api = -result_api.fun

print(f"Optimized avg rho vs API: {opt_rho_api:.4f}")

print("\nOptimized weights (vs API):")
for c, w in zip(CRITERIA, opt_w_api):
    print(f"{c:<18} {w:.4f}")

# ─────────────────────────────────────────────
# CHOOSE FINAL OPTIMIZED COLUMN
# recommended = API-optimized
# ─────────────────────────────────────────────
final_opt_w = opt_w_api

# ─────────────────────────────────────────────
# SAVE CSV
# ─────────────────────────────────────────────
original = [0.20, 0.18, 0.15, 0.12, 0.10, 0.08, 0.08, 0.05, 0.04]

out = pd.DataFrame({
    'Criterion'            : CRITERIA,
    'Original_Weight'      : original,
    'AHP_Weight'           : [round(w, 4) for w in AHP_WEIGHTS],
    'Optimized_vs_IR'      : [round(w, 4) for w in opt_w_ir],
    'Optimized_vs_API'     : [round(w, 4) for w in opt_w_api],
    'Final_OptimizedWeight': [round(w, 4) for w in final_opt_w]
})

out_csv = os.path.join(os.path.dirname(LAYER_CSV), 'weight_comparison_final.csv')
out.to_csv(out_csv, index=False)

print("\nSaved to:", out_csv)