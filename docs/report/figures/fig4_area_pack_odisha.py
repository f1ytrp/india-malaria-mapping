"""Figure 4: one area-tool map sheet (Odisha), at 300 dpi, with the hold-out label added above it.

Steps (the area tool needs GDAL, so it runs with the QGIS Python on the Lane B machine):
  1. <QGIS python> -m scripts.area --state Odisha --out <tmp>/odisha
  2. pdftoppm -r 300 -png -singlefile <tmp>/odisha/map.pdf <tmp>/odisha_map300      (Poppler)
  3. .venv/Scripts/python.exe docs/report/figures/fig4_area_pack_odisha.py <tmp>/odisha_map300.png <tmp>/odisha
The sheet itself is unchanged; this script adds a title strip with the label and the source line.
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.image as mpimg  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_suffix('.png')
LABEL = ("Descriptive, not blind: these states' 2024-2025 values were opened in the "
         "predictor hold-out of 25 November 2026")
sheet, pack = Path(sys.argv[1]), Path(sys.argv[2])
img = mpimg.imread(sheet)
manifest = json.loads((pack / 'manifest.json').read_text(encoding='utf-8'))
if not manifest.get('git_commit'):            # git is not on the QGIS launcher PATH; record this checkout instead
    import subprocess
    manifest['git_commit'] = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True,
                                            cwd=ROOT).stdout.strip() + ' (checkout)'
h, w = img.shape[:2]
strip = 0.09
fig = plt.figure(figsize=(w / 300, h / 300 / (1 - strip)), dpi=300)
ax = fig.add_axes((0, 0, 1, 1 - strip))
ax.imshow(img, interpolation='none')
ax.axis('off')
fig.text(0.012, 1 - strip * 0.28, 'Area map tool sheet: Odisha (V2-H suitability 2022-2025, outlook and 2026 forecast)',
         fontsize=13, color='#191919', va='center')
fig.text(0.012, 1 - strip * 0.58, LABEL, fontsize=10, color='#b23c17', va='center')
fig.text(0.012, 1 - strip * 0.84, f'Made by: python -m scripts.area --state Odisha (git commit '
         f'{manifest["git_commit"][:7]}, written {manifest["written_utc"]}); map.pdf rasterised at 300 dpi. '
         'Script: docs/report/figures/fig4_area_pack_odisha.py', fontsize=7.5, color='#666666', va='center')
fig.savefig(OUT, dpi=300)
print(f'sheet {w} x {h} px; manifest written_utc {manifest["written_utc"]}; git_commit {manifest.get("git_commit")}; '
      f'wrote {OUT.relative_to(ROOT).as_posix()}')
