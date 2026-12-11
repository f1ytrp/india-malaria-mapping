"""
generate_maps.py
================
Run in VS Code — generates three maps per state:
  1. Suitability choropleth (model output)
  2. Govt data choropleth (actual malaria cases — API)
  3. Side-by-side comparison

Requirements:
  pip install geopandas matplotlib pandas numpy

HOW TO USE:
  1. Set BASE_DIR below to your project folder
  2. Run: python generate_maps.py
  3. Maps saved to BASE_DIR/maps/

All states are processed automatically.
"""

import os
import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.patches import Patch
import warnings
warnings.filterwarnings("ignore")

try:
    import geopandas as gpd
except ImportError:
    print("Install geopandas: pip install geopandas --break-system-packages")
    sys.exit(1)

# ── CONFIG ─────────────────────────────────────────────────────────
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
BASE_DIR = os.path.join(PROJECT_ROOT, "states")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "maps", "generated")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# State config: folder, geojson filename, district field, rho result
STATES = {
    "Uttarakhand": {
        "folder"        : "Uttarakhand",
        "geojson"       : "UTTARAKHAND_DISTRICTS.geojson",
        "dist_field"    : "dtname",
        "rho"           : "+0.597*",
        "result_color"  : "#22C55E",
    },
    "UP": {
        "folder"        : "Uttar Pradesh",
        "geojson"       : "UP_districts.shp",
        "dist_field"    : "district",
        "rho"           : "+0.289*",
        "result_color"  : "#22C55E",
    },
    "Bihar": {
        "folder"        : "Bihar",
        "geojson"       : "BIHAR_DISTRICTS.geojson",
        "dist_field"    : "dtname",
        "rho"           : "+0.228 ns",
        "result_color"  : "#F59E0B",
    },
    "Punjab": {
        "folder"        : "Punjab",
        "geojson"       : "PUNJAB_DISTRICTS.geojson",
        "dist_field"    : "dtname",
        "rho"           : "-0.243 ns",
        "result_color"  : "#EF4444",
    },
    "Haryana": {
        "folder"        : "Haryana",
        "geojson"       : "HARYANA_DISTRICTS.geojson",
        "dist_field"    : "dtname",
        "rho"           : "-0.358 ns",
        "result_color"  : "#EF4444",
    },
    "Rajasthan": {
        "folder"        : "Rajasthan",
        "geojson"       : "RAJASTHAN_DISTRICTS.geojson",
        "dist_field"    : "dtname",
        "rho"           : "-0.427* inv",
        "result_color"  : "#DC2626",
    },
    "HimachalPradesh": {
        "folder"        : "Himachal Pradesh",
        "geojson"       : "HIMACHAL PRADESH_DISTRICTS.geojson",
        "dist_field"    : "dtname",
        "rho"           : "+0.393 ns",
        "result_color"  : "#3B82F6",
    },
}

# ── COLOUR SCALES ──────────────────────────────────────────────────
SUIT_CMAP  = "YlOrRd"          # suitability: yellow → red
GOVT_CMAP  = "Blues"           # govt cases: light → dark blue
DIFF_CMAP  = "RdYlGn"         # difference map: red=overestimate, green=underestimate

# ── HELPERS ────────────────────────────────────────────────────────
def load_shapefile(state, cfg):
    path = os.path.join(BASE_DIR, cfg["folder"], cfg["geojson"])
    if not os.path.exists(path):
        print(f"  MISSING shapefile: {path}")
        return None
    gdf = gpd.read_file(path)
    gdf = gdf.to_crs("EPSG:4326")
    gdf["district_clean"] = gdf[cfg["dist_field"]].str.strip()
    return gdf

def load_suitability(state, cfg, year=2023):
    results_dir = os.path.join(BASE_DIR, cfg["folder"], "results")
    csv_path = os.path.join(results_dir, f"{state}_Suitability_ByDistrict_{year}.csv")
    if not os.path.exists(csv_path):
        print(f"  MISSING suitability CSV: {csv_path}")
        return None
    df = pd.read_csv(csv_path)
    df.columns = df.columns.str.strip()
    # normalise column names
    if "district" in df.columns:
        df = df.rename(columns={"district": "district_clean", "suit_mean": "suit_mean"})
    df["district_clean"] = df["district_clean"].str.strip()
    return df

def load_govt(state, cfg):
    """Load govt data directly from Excel — no state_config reload needed."""
    folder = os.path.join(BASE_DIR, cfg["folder"])
    try:
        sys.path.insert(0, os.path.join(PROJECT_ROOT, "scripts", "multi-state"))
        from state_config import _load_govt_from_excel
        return _load_govt_from_excel(state, folder)
    except Exception as e:
        print(f"  Could not load govt data for {state}: {e}")
        return {}

def add_map_style(ax, title, cmap, vmin, vmax, label, unit=""):
    ax.set_axis_off()
    ax.set_title(title, fontsize=11, fontweight="bold", pad=8, color="#1E293B")
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=mcolors.Normalize(vmin=vmin, vmax=vmax))
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax, fraction=0.03, pad=0.02, shrink=0.8)
    cbar.set_label(label + (" " + unit if unit else ""), fontsize=9, color="#475569")
    cbar.ax.tick_params(labelsize=8, colors="#475569")

# ── MAIN MAP GENERATOR ─────────────────────────────────────────────
def make_maps(state, cfg):
    print(f"\n── {state} ──")

    gdf = load_shapefile(state, cfg)
    if gdf is None:
        return

    suit_df = load_suitability(state, cfg)
    govt_data = load_govt(state, cfg)

    # ── 1. SUITABILITY MAP ────────────────────────────────────────
    if suit_df is not None:
        gdf_suit = gdf.merge(suit_df, on="district_clean", how="left")
        fig, ax = plt.subplots(1, 1, figsize=(7, 6))
        fig.patch.set_facecolor("white")

        vmin = gdf_suit["suit_mean"].min()
        vmax = gdf_suit["suit_mean"].max()

        gdf_suit.plot(
            column="suit_mean", ax=ax, cmap=SUIT_CMAP,
            vmin=vmin, vmax=vmax,
            edgecolor="#CBD5E1", linewidth=0.4, missing_kwds={"color": "#F1F5F9"}
        )

        # District labels for top 3 and bottom 3
        top3 = gdf_suit.nlargest(3, "suit_mean")
        bot3 = gdf_suit.nsmallest(3, "suit_mean")
        for _, row in pd.concat([top3, bot3]).iterrows():
            if row.geometry is not None:
                cx, cy = row.geometry.centroid.x, row.geometry.centroid.y
                ax.annotate(
                    row["district_clean"][:10],
                    xy=(cx, cy), fontsize=6, ha="center", va="center",
                    color="#1E293B", fontweight="500"
                )

        add_map_style(ax,
            f"{state} — Ecological Suitability Mapping (2023)",
            SUIT_CMAP, vmin, vmax, "Suitability score"
        )

        # Rho badge
        ax.text(
            0.02, 0.02, f"Spearman ρ = {cfg['rho']}",
            transform=ax.transAxes, fontsize=9,
            bbox=dict(boxstyle="round,pad=0.3", facecolor=cfg["result_color"], alpha=0.15, edgecolor=cfg["result_color"]),
            color="#1E293B"
        )

        out = os.path.join(OUTPUT_DIR, f"{state}_suitability_map.png")
        plt.tight_layout()
        plt.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
        plt.close()
        print(f"  Saved: {os.path.basename(out)}")

    # ── 2. GOVT DATA MAP ──────────────────────────────────────────
    if govt_data:
        govt_df = pd.DataFrame.from_dict(govt_data, orient="index").reset_index()
        govt_df.columns = ["district_clean"] + list(govt_df.columns[1:])
        govt_df["total_tested"] = govt_df["bsc"] + govt_df["rdt"]
        govt_df["API"] = govt_df["indigenous_total"] / govt_df["pop"]
        govt_df["district_clean"] = govt_df["district_clean"].str.strip()

        gdf_govt = gdf.merge(govt_df, on="district_clean", how="left")

        fig, ax = plt.subplots(1, 1, figsize=(7, 6))
        fig.patch.set_facecolor("white")

        vmax_api = govt_df["API"].quantile(0.95) if len(govt_df) > 5 else govt_df["API"].max()
        vmax_api = max(vmax_api, 0.001)

        gdf_govt.plot(
            column="API", ax=ax, cmap=GOVT_CMAP,
            vmin=0, vmax=vmax_api,
            edgecolor="#CBD5E1", linewidth=0.4, missing_kwds={"color": "#F1F5F9"}
        )

        # Label top 3 case districts
        top3 = gdf_govt.nlargest(3, "indigenous_total")
        for _, row in top3.iterrows():
            if row.geometry is not None and row["indigenous_total"] > 0:
                cx, cy = row.geometry.centroid.x, row.geometry.centroid.y
                ax.annotate(
                    f"{row['district_clean'][:10]}\n({int(row['indigenous_total'])})",
                    xy=(cx, cy), fontsize=6, ha="center", va="center",
                    color="#1E293B", fontweight="500"
                )

        add_map_style(ax,
            f"{state} — Actual Malaria Cases (API, 2023)",
            GOVT_CMAP, 0, vmax_api, "Annual Parasite Index"
        )

        total_cases = int(govt_df["indigenous_total"].sum())
        ax.text(
            0.02, 0.02, f"Total cases: {total_cases:,}",
            transform=ax.transAxes, fontsize=9,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#3B82F6", alpha=0.12, edgecolor="#3B82F6"),
            color="#1E293B"
        )

        out = os.path.join(OUTPUT_DIR, f"{state}_govt_cases_map.png")
        plt.tight_layout()
        plt.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
        plt.close()
        print(f"  Saved: {os.path.basename(out)}")

    # ── 3. SIDE-BY-SIDE COMPARISON ────────────────────────────────
    if suit_df is not None and govt_data:
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        fig.patch.set_facecolor("white")
        fig.suptitle(
            f"{state} — Suitability vs Actual Malaria Burden (2023)  |  Spearman ρ = {cfg['rho']}",
            fontsize=12, fontweight="bold", color="#1E293B", y=1.01
        )

        # Left: suitability
        gdf_suit.plot(
            column="suit_mean", ax=axes[0], cmap=SUIT_CMAP,
            vmin=vmin, vmax=vmax,
            edgecolor="#CBD5E1", linewidth=0.4, missing_kwds={"color": "#F1F5F9"}
        )
        axes[0].set_axis_off()
        axes[0].set_title("Ecological Suitability Score", fontsize=10, fontweight="bold", color="#1E293B")

        # Right: govt
        gdf_govt.plot(
            column="API", ax=axes[1], cmap=GOVT_CMAP,
            vmin=0, vmax=vmax_api,
            edgecolor="#CBD5E1", linewidth=0.4, missing_kwds={"color": "#F1F5F9"}
        )
        axes[1].set_axis_off()
        axes[1].set_title("Actual Cases (API)", fontsize=10, fontweight="bold", color="#1E293B")

        out = os.path.join(OUTPUT_DIR, f"{state}_comparison_map.png")
        plt.tight_layout()
        plt.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
        plt.close()
        print(f"  Saved: {os.path.basename(out)}")

# ── RUN ────────────────────────────────────────────────────────────
print("=" * 55)
print("MAP GENERATOR — Mosquito Ecological Suitability")
print(f"Output directory: {OUTPUT_DIR}")
print("=" * 55)

for state, cfg in STATES.items():
    make_maps(state, cfg)

print(f"\nDone. All maps saved to:\n  {OUTPUT_DIR}")
print("\nFor each state you get:")
print("  {state}_suitability_map.png    — model output choropleth")
print("  {state}_govt_cases_map.png     — actual malaria burden choropleth")
print("  {state}_comparison_map.png     — side-by-side for presentation")
