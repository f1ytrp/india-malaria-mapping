"""
spearman_corrected.py
Run this INSTEAD of spearman_final.py
Uses corrected IR formula: Cases / Total(BSC+RDT) * 1000
"""
from pathlib import Path
import pandas as pd
import numpy as np
from scipy import stats

# ── Load data ──────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]
SUIT_CSV = ROOT / "states/Uttar Pradesh/gis-data/processed/results/UP_Suitability_ByDistrict.csv"
MAL_XLSX = ROOT / "data/disease-reports/up_malaria_govt data USE THIS.xlsx"

suit = pd.read_csv(SUIT_CSV)
suit["District"] = suit["District"].str.strip()

def parse_malaria_year(sheets, yr):
    df = sheets[yr].copy()
    mask = df["SN"].apply(lambda x: isinstance(x,(int,float)) and not (isinstance(x,float) and np.isnan(x)))
    df = df[mask].copy()
    pop_col = [c for c in df.columns if "POP" in str(c).upper()][0]
    api_col = [c for c in df.columns if c in ("API","A.P.I.")][0]
    total_cases_idx = 30 if yr == "2024" else 26
    out = pd.DataFrame()
    out["District"]   = df["DISTRICT"].astype(str).str.strip()
    out["Pop_000s"]   = pd.to_numeric(df[pop_col], errors="coerce")
    out["TotalTests"] = pd.to_numeric(df.iloc[:, 8], errors="coerce")  # col 8 = Total(BSC+RDT)
    out["TotalCases"] = pd.to_numeric(df.iloc[:, total_cases_idx], errors="coerce")
    out["API_govt"]   = pd.to_numeric(df[api_col], errors="coerce")
    # CORRECT formulas:
    out["IR"]  = (out["TotalCases"] / out["TotalTests"] * 1000).round(6)  # per 1000 tested
    out["API"] = (out["TotalCases"] / out["Pop_000s"]).round(6)            # per 1000 population
    out["ABER"]= (out["TotalTests"] / (out["Pop_000s"] * 1000)).round(6)  # testing intensity
    return out.reset_index(drop=True)

sheets = pd.read_excel(MAL_XLSX, sheet_name=None, header=0)
name_fixes = {
    "Kushi Nagar":"Kushinagar","Bara Banki":"Barabanki","Mahrajganj":"Maharajganj",
    "Siddharthnagar":"Siddharth Nagar","Sant Kabir Nagar":"Sant Kabeer Nagar",
    "Shrawasti":"Shravasti","Gautam Buddha":"Gautam Buddha Nagar"
}

dfs = {}
for yr in ["2022","2023","2024"]:
    mal = parse_malaria_year(sheets, yr)
    mal["District"] = mal["District"].replace(name_fixes)
    merged = suit.merge(mal, on="District", how="inner")
    dfs[int(yr)] = merged
    print(f"{yr}: {len(merged)} districts matched")

# ── Spearman correlations ──────────────────────────────────
print("\n" + "="*70)
print("SPEARMAN CORRELATION — CORRECTED MALARIA METRICS")
print("="*70)
print(f"{'Year':<6} {'rho_IR':>8} {'p_IR':>8} {'sig':>5} | {'rho_API':>8} {'p_API':>8} {'sig':>5}")
print("-"*55)

for yr, scol in [(2022,"Mean_Suitability_2022"),(2023,"Mean_Suitability_2023"),(2024,"Mean_Suitability_2024")]:
    df = dfs[yr]
    r1,p1 = stats.spearmanr(df[scol], df["IR"])
    r2,p2 = stats.spearmanr(df[scol], df["API"])
    s1 = "**" if p1<0.01 else ("*" if p1<0.05 else "ns")
    s2 = "**" if p2<0.01 else ("*" if p2<0.05 else "ns")
    print(f"{yr:<6} {r1:>+8.4f} {p1:>8.4f} {s1:>5} | {r2:>+8.4f} {p2:>8.4f} {s2:>5}")

# ── Partial correlation controlling for ABER ──────────────
print("\n" + "="*70)
print("PARTIAL CORRELATION (controlling for testing intensity — ABER)")
print("="*70)
def resid(y, x):
    b = np.polyfit(x, y, 1)
    return y - np.polyval(b, x)

for yr, scol in [(2022,"Mean_Suitability_2022"),(2023,"Mean_Suitability_2023")]:
    df = dfs[yr]
    s = df[scol].values.astype(float)
    ir = df["IR"].values.astype(float)
    api = df["API"].values.astype(float)
    aber = df["ABER"].values.astype(float)
    r1,p1 = stats.spearmanr(resid(s,aber), resid(ir,aber))
    r2,p2 = stats.spearmanr(resid(s,aber), resid(api,aber))
    print(f"{yr}: partial rho_IR={r1:+.4f} p={p1:.4f}  partial rho_API={r2:+.4f} p={p2:.4f}")

# ── Burden concentration ──────────────────────────────────
print("\n" + "="*70)
print("CASE BURDEN CONCENTRATION BY SUITABILITY QUARTILE")
print("="*70)
for yr, scol in [(2022,"Mean_Suitability_2022"),(2023,"Mean_Suitability_2023"),(2024,"Mean_Suitability_2024")]:
    df = dfs[yr]
    q75 = df[scol].quantile(0.75)
    hi = df[df[scol] >= q75]["TotalCases"].sum()
    tot = df["TotalCases"].sum()
    print(f"  {yr}: Q4 districts ({(df[scol]>=q75).sum()} dists) → {hi/tot*100:.1f}% of all cases")

# ── Mann-Whitney Q4 vs Q1 ─────────────────────────────────
print("\n" + "="*70)
print("MANN-WHITNEY: HIGH (Q4) vs LOW (Q1) SUITABILITY DISTRICTS")
print("="*70)
for yr, scol in [(2022,"Mean_Suitability_2022"),(2023,"Mean_Suitability_2023"),(2024,"Mean_Suitability_2024")]:
    df = dfs[yr]
    q4 = df[df[scol] >= df[scol].quantile(0.75)]["API"]
    q1 = df[df[scol] <= df[scol].quantile(0.25)]["API"]
    stat,p = stats.mannwhitneyu(q4, q1, alternative="greater")
    print(f"  {yr}: Q4 median API={q4.median():.4f}  Q1 median API={q1.median():.4f}  p={p:.4f} {'*' if p<0.05 else 'ns'}")
