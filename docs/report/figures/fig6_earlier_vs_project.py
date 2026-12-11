"""Figure 6: the earlier (Tarun and Samarth) method against this project, eleven state comparisons.
Data: docs/planning/checks/final_report_2026-12-11/headline.json (made by headline_numbers.py in that folder).
  .venv/Scripts/python.exe docs/report/figures/fig6_earlier_vs_project.py
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[3]
d = json.loads((ROOT / 'docs/planning/checks/final_report_2026-12-11/headline.json').read_text())
EARLIER, V2H, FC = '#f47230', '#257de0', '#00b894'

rows = []  # (label, earlier, v2h, forecast, few)
rows.append(('A. Seven states, 2023 (earlier model as built)', None, None, None, False))
for s, r in d['seven_states'].items():
    rows.append((f"{s} (n={r['n']}{', too few cases' if r['too_few'] else ''})", r['old'], r['v2h'], r['last'], r['too_few']))
rows.append(('B. Four test states, mean of 2024 and 2025 (earlier pipeline = version 1)', None, None, None, False))
for s, r in d['test_states'].items():
    rows.append((s, r['v1'], r['v2h'], r['last'], False))
vals = [r for r in rows if r[1] is not None]
mean = lambda i: sum(r[i] for r in vals) / len(vals)
rows.append(('Mean of all eleven', mean(1), mean(2), mean(3), False))

fig, ax = plt.subplots(figsize=(8.6, 6.4), dpi=300)
y = len(rows)
yt, yl = [], []
for lab, e, v, f, few in rows:
    y -= 1
    if e is None:
        ax.text(-1.0, y, lab, fontsize=8.6, fontweight='bold', va='center', color='#191919', zorder=5, bbox=dict(facecolor='white', edgecolor='none', pad=1.5))
        continue
    ax.plot([e, f], [y, y], color='#c2c2c2', linewidth=2, zorder=1, solid_capstyle='round')
    for x, c in ((e, EARLIER), (v, V2H), (f, FC)):
        ax.plot(x, y, 'o', ms=8, color='white' if few else c, markeredgecolor=c, markeredgewidth=2, zorder=3)
    bold = lab.startswith('Mean')
    yt.append(y); yl.append(lab)
    if bold:
        ax.axhline(y + 0.5, color='#c2c2c2', linewidth=0.8)
        for x, c in ((e, EARLIER), (v, V2H), (f, FC)):
            ax.annotate(f'{x:+.2f}', (x, y), xytext=(0, -13), textcoords='offset points', ha='center', fontsize=7.5, color='#191919')
ax.set_yticks(yt)
ax.set_yticklabels(yl, fontsize=7.8, color='#191919')
for t in ax.get_yticklabels():
    if t.get_text().startswith('Mean'):
        t.set_fontweight('bold')
ax.set_xlim(-1.0, 1.05)
ax.set_ylim(-1.0, len(rows) - 0.4)
ax.axvline(0, color='#999999', linewidth=1)
ax.set_xlabel('Spearman rho with the reported district API (rank agreement; +1 = same order, 0 = none)', fontsize=8, color='#666666')
ax.grid(axis='x', color='#e7e7e7', linewidth=0.6)
ax.tick_params(length=0, labelsize=8, colors='#666666')
for sp in ('top', 'right', 'left'):
    ax.spines[sp].set_visible(False)
ax.spines['bottom'].set_color('#c2c2c2')
h = [plt.Line2D([], [], marker='o', ls='', ms=8, color=c, markeredgecolor=c) for c in (EARLIER, V2H, FC)]
ax.legend(h, ['Earlier method (Tarun and Samarth, nine-layer fuzzy AHP)', 'This project: V2-H habitat score', "This project: forecast method (last year's rate)"],
          loc='upper center', bbox_to_anchor=(0.42, -0.09), ncol=1, frameon=False, fontsize=8)
fig.suptitle('Ranking districts by reported malaria: earlier method against this project', fontsize=11, x=0.01, ha='left', color='#191919')
fig.text(0.01, 0.005, 'Open markers: fewer than 5 districts with cases. Descriptive comparison on published data, not a blind test.\n'
         'Sources: docs/planning/checks/b16_six_2026-12-09/summary.txt; b9_2026-11-30 and mhka_2026-11-29 RUN_NOTES.md.',
         fontsize=6.6, color='#666666')
fig.tight_layout(rect=(0, 0.04, 1, 0.97))
out = Path(__file__).with_suffix('.png')
fig.savefig(out)
print('wrote', out.relative_to(ROOT).as_posix(), 'rows', len(vals), 'mean earlier %+.3f V2-H %+.3f forecast %+.3f' % (mean(1), mean(2), mean(3)))
