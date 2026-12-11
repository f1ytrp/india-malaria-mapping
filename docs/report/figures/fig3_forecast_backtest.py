"""Figure 3: the 2025 backtest of the persistence forecast (2025 predicted from 2024), by state.
Left: Spearman rho of predicted and reported 2025 API. Right: share of units inside the pooled 80% range.
States are sorted by rho (highest first); the same order is used in both panels.

Input: data/predictor/forecast_2026/backtest_summary.txt, table "Per-state 2025 backtest metrics"
(columns state | n | rho | MAE_log | cov80_pooled | ...), and the pooled lines above it.
  .venv/Scripts/python.exe docs/report/figures/fig3_forecast_backtest.py
"""
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / 'data/predictor/forecast_2026/backtest_summary.txt'
OUT = Path(__file__).with_suffix('.png')
LABEL = ("Descriptive, not blind: these states' 2024-2025 values were opened in the "
         "predictor hold-out of 25 November 2026")

text = SRC.read_text(encoding='utf-8')
block = text.split('Per-state 2025 backtest metrics:')[1].split('===')[0]
rows = []
for line in block.splitlines():
    m = re.match(r'^([A-Z][A-Za-z ]+?)\s+\|\s+(\d+) \|\s+([+\-]\d\.\d+) \|\s+(\d\.\d+) \|\s+(\d\.\d+) \|', line)
    if m:
        rows.append((m.group(1), int(m.group(2)), float(m.group(3)), float(m.group(5))))
pooled_rho = re.search(r'Spearman rho \(pooled units\): ([+\-]\d\.\d+)', text).group(1)
pooled_cov = re.search(r'share inside 80% interval \(pooled interval\): (\d\.\d+)', text).group(1)
units = re.search(r'scored units: (\d+) across (\d+) states', text)
print(f'states {len(rows)}; scored units {units.group(1)} in {units.group(2)} states; '
      f'pooled rho {pooled_rho}; pooled share inside 80% range {pooled_cov}')
rows.sort(key=lambda r: -r[2])
for r in rows:
    print(f'  {r[0]}: n {r[1]}, rho {r[2]:+.3f}, inside 80% range {r[3]:.4f}')

names = [f'{s} (n = {n})' for s, n, _, _ in rows]
y = range(len(rows))
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 6.2), sharey=True)
a1.barh(y, [r[2] for r in rows], color='#257de0', height=0.62)
a1.axvline(0, color='#c2c2c2', linewidth=1)
a1.set_xlim(-0.2, 1.05)
a1.set_title('Rank skill: Spearman rho, 2025', fontsize=10, color='#191919', loc='left')
a2.barh(y, [r[3] for r in rows], color='#257de0', height=0.62)
a2.axvline(0.8, color='#191919', linewidth=1, linestyle=(0, (4, 3)))
a2.text(0.805, -0.9, 'target 0.80', fontsize=7.5, color='#191919', va='center')
a2.set_xlim(0, 1.05)
a2.set_title('Calibration: share of units inside the 80% range', fontsize=10, color='#191919', loc='left')
for ax, col in ((a1, 2), (a2, 3)):
    for i, r in enumerate(rows):
        v = r[col]
        ax.text(max(v, 0) + 0.015, i, f'{v:+.3f}' if col == 2 else f'{v:.2f}', va='center', fontsize=7, zorder=5,
                bbox=dict(facecolor='white', edgecolor='none', pad=0.6),
                color='#191919')
    ax.grid(axis='x', color='#e7e7e7', linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=8, colors='#666666')
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color('#c2c2c2')
a1.set_yticks(list(y))
a1.set_yticklabels(names, fontsize=8, color='#191919')
a1.invert_yaxis()
fig.suptitle('Persistence forecast: 2025 predicted from 2024, by state', fontsize=11.5, x=0.01, ha='left',
             color='#191919')
fig.text(0.01, 0.905, LABEL, fontsize=8.5, color='#b23c17', ha='left')
fig.text(0.01, 0.875, f'All {units.group(1)} units in {units.group(2)} states: rho {pooled_rho}; '
         f'share inside the 80% range {pooled_cov}. The range comes from 2022-2024 changes only.',
         fontsize=8.5, color='#666666', ha='left')
fig.text(0.01, 0.015, 'Source: data/predictor/forecast_2026/backtest_summary.txt (persistence forecast B0 with an '
         'empirical 80% range; not a mechanistic model). Script: docs/report/figures/fig3_forecast_backtest.py',
         fontsize=6.3, color='#666666')
fig.subplots_adjust(left=0.2, right=0.98, top=0.8, bottom=0.08, wspace=0.08)
fig.savefig(OUT, dpi=300)
print(f'wrote {OUT.relative_to(ROOT).as_posix()}')
