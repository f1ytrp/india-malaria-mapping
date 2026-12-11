"""Figure 2: rank correlation (Spearman rho, 95% interval) of version 1, V2-H and last year's API with the district API,
per test state and year (2024, 2025).

Numbers are read from the per-year tables of
  docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md (Maharashtra, Karnataka; primary hold-out)
  docs/planning/checks/b9_2026-11-30/RUN_NOTES.md   (Odisha, Chhattisgarh; transfer checks)
Each row looks like "| Odisha 2024 | 29 | -0.683 (-0.86 to -0.40) | +0.508 (...) | +0.960 (...) | ... |".
Label (DECISIONS.md, 26 November 2026): descriptive, not blind.
  .venv/Scripts/python.exe docs/report/figures/fig2_holdout_rho.py
"""
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_suffix('.png')
FILES = {'Maharashtra': 'docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md',
         'Karnataka': 'docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md',
         'Odisha': 'docs/planning/checks/b9_2026-11-30/RUN_NOTES.md',
         'Chhattisgarh': 'docs/planning/checks/b9_2026-11-30/RUN_NOTES.md'}
ROLE = {'Maharashtra': 'primary hold-out', 'Karnataka': 'primary hold-out',
        'Odisha': 'transfer check', 'Chhattisgarh': 'transfer check'}
SERIES = [('Version 1 (fuzzy AHP)', '#f47230'), ('V2-H (habitat)', '#257de0'), ("Last year's API", '#00b894')]
NUM = r'([+\-−]\d\.\d+)'
CELL = re.compile(NUM + r' \(' + NUM + r' to ' + NUM + r'\)')
LABEL = ("Descriptive, not blind: these states' 2024-2025 values were opened in the "
         "predictor hold-out of 25 November 2026")


def f(x):
    return float(x.replace('−', '-'))


rows = {}
for state, rel in FILES.items():
    for line_no, line in enumerate((ROOT / rel).read_text(encoding='utf-8').splitlines(), 1):
        m = re.match(r'^\| ' + state + r' (2024|2025)\b[^|]*\| `?(\d+)`? \|', line)
        if not m:
            continue
        cells = CELL.findall(line)[:3]                    # V1, V2-H, baseline (the 4th is the partial rho)
        rows[(state, int(m.group(1)))] = (int(m.group(2)), [tuple(f(x) for x in c) for c in cells], f'{rel}:{line_no}')
for k in sorted(rows):
    n, vals, where = rows[k]
    print(f'{k[0]} {k[1]} n={n} | ' + ' | '.join(f'{s[0]} {v[0]:+.3f} ({v[1]:+.2f} to {v[2]:+.2f})'
                                                    for s, v in zip(SERIES, vals)) + f' | {where}')
assert len(rows) == 8, rows.keys()

fig, axes = plt.subplots(1, 4, figsize=(11, 4.4), sharey=True)
for ax, state in zip(axes, ['Maharashtra', 'Karnataka', 'Odisha', 'Chhattisgarh']):
    for j, year in enumerate((2024, 2025)):
        n, vals, _ = rows[(state, year)]
        for k, ((name, colour), (r, lo, hi)) in enumerate(zip(SERIES, vals)):
            x = j + (k - 1) * 0.22
            ax.plot([x, x], [lo, hi], color=colour, linewidth=2, solid_capstyle='round')
            ax.plot(x, r, 'o', color=colour, markersize=7, markeredgecolor='white', markeredgewidth=1.5,
                    label=name if j == 0 else None)
    ax.axhline(0, color='#c2c2c2', linewidth=1)
    ax.set_xticks([0, 1])
    ax.set_xticklabels([f'2024\nn = {rows[(state, 2024)][0]}', f'2025\nn = {rows[(state, 2025)][0]}'], fontsize=8,
                       color='#666666')
    ax.set_xlim(-0.6, 1.6)
    ax.set_title(f'{state}\n({ROLE[state]})', fontsize=9.5, color='#191919')
    ax.grid(axis='y', color='#e7e7e7', linewidth=0.6)
    ax.tick_params(length=0, labelsize=8, colors='#666666')
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color('#c2c2c2')
axes[0].set_ylim(-1, 1.05)
axes[0].set_ylabel('Spearman rho with the district API\n(dot; line = 95% interval)', fontsize=8.5, color='#666666')
axes[0].legend(loc='lower left', fontsize=7.5, frameon=False)
fig.suptitle('Ranking districts in the four test states: suitability scores against last year\'s rate',
             fontsize=11.5, x=0.01, ha='left', color='#191919')
fig.text(0.01, 0.885, LABEL, fontsize=8.5, color='#b23c17', ha='left')
fig.text(0.01, 0.015, 'Outcome: indigenous API (Maharashtra 2024 total-case API; Maharashtra 2025 baseline is 2024 total-case API). '
         'Sources: docs/planning/checks/mhka_2026-11-29/RUN_NOTES.md, docs/planning/checks/b9_2026-11-30/RUN_NOTES.md.\n'
         'Script: docs/report/figures/fig2_holdout_rho.py', fontsize=6.3, color='#666666')
fig.subplots_adjust(left=0.08, right=0.99, top=0.76, bottom=0.2, wspace=0.08)
fig.savefig(OUT, dpi=300)
print(f'wrote {OUT.relative_to(ROOT).as_posix()}')
