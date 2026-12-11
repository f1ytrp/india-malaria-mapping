"""Figures for the work-completed section: map coverage before and after, and two website screenshots."""
from pathlib import Path

import matplotlib.pyplot as plt
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
CHECKS = ROOT / 'docs/planning/checks'

cov = Image.open(CHECKS / 'b11_2026-12-07/coverage_before_after.png')
cov = cov.crop((0, 0, cov.width, cov.height - 40))  # drop the file-path footer
cov.save(OUT / 'fig_s9_coverage.png')
print('fig_s9_coverage.png', cov.size)

shots = [CHECKS / 'present_2026-12-11/site_2.png', CHECKS / 'present_2026-12-11/site_v2h_odisha.png']
fig, axes = plt.subplots(2, 1, figsize=(6.7, 8.2), dpi=200)
for ax, path, letter in zip(axes, shots, 'ab'):
    img = Image.open(path)
    img = img.crop((0, 60, img.width, img.height - 100))  # header and footer bars
    ax.imshow(img)
    ax.set_axis_off()
    ax.text(0, -12, f'({letter})', fontsize=9, fontweight='bold')
fig.tight_layout()
fig.savefig(OUT / 'fig_s9_website.png', facecolor='white')
print('fig_s9_website.png written')
