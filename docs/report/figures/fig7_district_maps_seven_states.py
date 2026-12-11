"""Figure 7a/7b: district maps of the seven states that had an earlier (Tarun and Samarth) model, 2023.
Columns: earlier model score, V2-H score, reported API 2022 (this project's forecast for 2023), reported API 2023.
Every panel is coloured by rank within the state in five equal-count classes, because Spearman rho compares ranks.
A reported 0 is white, a missing value grey. Rho in each title is the rank agreement with the 2023 column.
Data: docs/planning/checks/b16_*/district_table.csv; polygons: data/boundaries/india-districts/output.shp (objectid).
  .venv/Scripts/python.exe docs/report/figures/fig7_district_maps_seven_states.py
"""
from pathlib import Path
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[3]
B = ROOT / 'docs/planning/checks'
TABLES = {'Bihar': B / 'b16_bihar_2026-12-09/district_table.csv'}
for s in ('Uttar_Pradesh', 'Rajasthan', 'Haryana', 'Punjab', 'Himachal_Pradesh', 'Uttarakhand'):
    TABLES[s.replace('_', ' ')] = B / f'b16_six_2026-12-09/{s}/district_table.csv'
CLASSES = ['#ffffb2', '#fecc5c', '#fd8d3c', '#f03b20', '#bd0026']
shp = gpd.read_file(ROOT / 'data/boundaries/india-districts/output.shp')[['objectid', 'geometry']]


def classes(v, zero_white):
    out = pd.Series(-2, index=v.index)               # -2 grey (missing)
    ok = v.notna()
    if zero_white:
        out[ok & (v == 0)] = -1                       # -1 white (reported 0)
        ok = ok & (v > 0)
    r = v[ok].rank(pct=True, method='average')
    out[ok] = (r * 5).clip(upper=4.999).astype(int)
    return out


def draw(states, name):
    fig, axes = plt.subplots(len(states), 4, figsize=(8.3, 2.55 * len(states)), dpi=250)
    log = []
    for i, st in enumerate(states):
        t = pd.read_csv(TABLES[st])
        api23 = 'total_api_2023' if st == 'Himachal Pradesh' else 'indigenous_api_2023'
        api22 = 'total_api_2022' if st == 'Himachal Pradesh' else 'indigenous_api_2022'
        g = shp.merge(t, on='objectid', how='inner')
        cols = [('old_score_2023', 'Earlier model (T&S)', False), ('v2h_2023', 'V2-H (this project)', False),
                (api22, 'API 2022 = forecast\n(this project)', True), (api23, 'Reported API 2023\n(outcome)', True)]
        for j, (c, title, zw) in enumerate(cols):
            ax = axes[i, j]
            k = classes(g[c], zw)
            colour = k.map(lambda x: '#bdbdbd' if x == -2 else '#ffffff' if x == -1 else CLASSES[x])
            g.plot(ax=ax, color=colour, edgecolor='#6e6e6e', linewidth=0.25)
            if j < 3:
                both = g[[c, api23]].dropna()
                rho = both[c].rank().corr(both[api23].rank())
                ttl = f'{title}\nrho {rho:+.2f}'
                log.append(f'{st} | {c} | n {len(both)} | rho with {api23} {rho:+.3f}')
            else:
                ttl = title
            ax.set_title(ttl, fontsize=6.6, color='#191919', pad=2)
            ax.set_axis_off()
        axes[i, 0].text(-0.06, 0.5, st + (' (total API)' if st == 'Himachal Pradesh' else ''), transform=axes[i, 0].transAxes,
                        rotation=90, va='center', ha='right', fontsize=8, fontweight='bold', color='#191919')
    handles = [Patch(facecolor=c, edgecolor='#6e6e6e', linewidth=0.4) for c in CLASSES] + \
              [Patch(facecolor='#ffffff', edgecolor='#6e6e6e', linewidth=0.4), Patch(facecolor='#bdbdbd', edgecolor='#6e6e6e', linewidth=0.4)]
    fig.legend(handles, ['lowest 20%', '', 'middle', '', 'highest 20% (rank in state)', 'reported 0', 'no value'],
               loc='lower center', ncol=7, frameon=False, fontsize=6.6, handlelength=1.4, columnspacing=0.9)
    fig.tight_layout(rect=(0.02, 0.03, 1, 1), h_pad=0.6, w_pad=0.3)
    out = Path(__file__).with_name(f'{name}.png')
    fig.savefig(out)
    plt.close(fig)
    return log


log = draw(['Bihar', 'Uttar Pradesh', 'Rajasthan', 'Haryana'], 'fig7a_district_maps')
log += draw(['Punjab', 'Himachal Pradesh', 'Uttarakhand'], 'fig7b_district_maps')
print('\n'.join(log))
