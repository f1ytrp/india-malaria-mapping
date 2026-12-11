"""Figure 5: old suitability model, V2-H and last year's API against the district API 2023 in the seven states that
have an old model (Spearman rho, 95% bootstrap interval).

Numbers are read from docs/planning/checks/b16_six_2026-12-09/summary.txt (made by summarize.py from each state's
compare_output.txt). Each row looks like
  "| Bihar | 38 | indigenous API 2023 | 34 | -0.281 (-0.594 to +0.097) | -0.308 (...) | +0.718 (...) | ... |".
Outcome: indigenous API 2023, except Himachal Pradesh (total API 2023: only 1 of 12 districts has an indigenous case,
so its indigenous intervals are not valid; RESULT.md). Rows marked "too few districts with cases" (fewer than 5
districts above 0) are drawn with open markers.
Label: descriptive, not blind (these states' case data were used in the predictor development).
  .venv/Scripts/python.exe docs/report/figures/fig5_old_vs_new_rho.py
"""
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_suffix('.png')
SRC = 'docs/planning/checks/b16_six_2026-12-09/summary.txt'
SERIES = [('Old model (2023 suitability)', '#f47230'), ('V2-H (habitat)', '#257de0'), ("Last year's API (2022)", '#00b894')]
OUTCOME = {'Himachal Pradesh': 'total'}           # all other states: indigenous
NUM = r'([+-]\d\.\d+)'
CELL = re.compile(NUM + r' \(' + NUM + r' to ' + NUM + r'\)')
LABEL = ("Descriptive, not blind: these states' case data were used in the predictor development "
         "(docs/predictor/REPORT.md)")

rows = {}
for line_no, line in enumerate((ROOT / SRC).read_text(encoding='utf-8').splitlines(), 1):
    m = re.match(r'^\| ([A-Za-z ]+) \| (\d+) \| (indigenous|total) API 2023( \(too few districts with cases\))? \| '
                 r'(\d+) \|', line)
    if not m or m.group(3) != OUTCOME.get(m.group(1), 'indigenous'):
        continue
    cells = [tuple(float(x) for x in c) for c in CELL.findall(line)[:3]]
    rows[m.group(1)] = dict(n=int(m.group(2)), outcome=m.group(3), few=bool(m.group(4)), nz=int(m.group(5)),
                            vals=cells, where=f'{SRC}:{line_no}')
for s, r in rows.items():
    print(f'{s} n={r["n"]} outcome={r["outcome"]} districts>0={r["nz"]} few={r["few"]} | ' +
          ' | '.join(f'{name} {v[0]:+.3f} ({v[1]:+.3f} to {v[2]:+.3f})' for (name, _), v in zip(SERIES, r['vals'])) +
          f' | {r["where"]}')
assert len(rows) == 7, rows.keys()
order = sorted(rows, key=lambda s: -rows[s]['n'])      # most districts at the top

fig, ax = plt.subplots(figsize=(8.6, 5.6))
for i, state in enumerate(order):
    r = rows[state]
    y = len(order) - 1 - i
    for k, ((name, colour), (rho, lo, hi)) in enumerate(zip(SERIES, r['vals'])):
        yy = y + (1 - k) * 0.22
        ax.plot([lo, hi], [yy, yy], color=colour, linewidth=2, solid_capstyle='round', alpha=0.55 if r['few'] else 1)
        ax.plot(rho, yy, 'o', markersize=8, markeredgewidth=1.6,
                color='white' if r['few'] else colour, markeredgecolor=colour,
                label=name if i == 0 else None)
ax.axvline(0, color='#c2c2c2', linewidth=1)
labels = []
for s in order:
    r = rows[s]
    few = ' (too few)' if r['few'] else ''
    labels.append(f'{s}\n{r["n"]} districts, {r["nz"]} with cases{few}\n{r["outcome"]} API')
ax.set_yticks(range(len(order) - 1, -1, -1))
ax.set_yticklabels(labels, fontsize=7.8, color='#191919')
ax.set_xlim(-1, 1)
ax.set_ylim(-0.6, len(order) - 0.4)
ax.set_xlabel('Spearman rho with the district API 2023 (dot; line = 95% bootstrap interval)', fontsize=8.5,
              color='#666666')
ax.grid(axis='x', color='#e7e7e7', linewidth=0.6)
ax.tick_params(length=0, labelsize=8, colors='#666666')
for side in ('top', 'right', 'left'):
    ax.spines[side].set_visible(False)
ax.spines['bottom'].set_color('#c2c2c2')
ax.legend(loc='upper left', bbox_to_anchor=(0.0, -0.11), ncol=3, fontsize=7.8, frameon=False)
fig.suptitle('Old model against V2-H in seven states, 2023: neither ranks districts as well as last year\'s rate',
             fontsize=11, x=0.01, ha='left', color='#191919')
fig.text(0.01, 0.915, LABEL, fontsize=8.2, color='#b23c17', ha='left')
fig.text(0.01, 0.015, 'Open markers: fewer than 5 districts with cases; read as anecdotes. Uttar Pradesh old values are '
         'stored district means (no raster).\nIndigenous = total in Haryana, Rajasthan, Uttar Pradesh and Uttarakhand '
         '(0 imported cases).\nSource: ' + SRC + ' (docs/planning/checks/b16_*/RESULT.md). '
         'Script: docs/report/figures/fig5_old_vs_new_rho.py', fontsize=6.2, color='#666666')
fig.subplots_adjust(left=0.28, right=0.98, top=0.86, bottom=0.24)
fig.savefig(OUT, dpi=300)
print(f'wrote {OUT.relative_to(ROOT).as_posix()}')
