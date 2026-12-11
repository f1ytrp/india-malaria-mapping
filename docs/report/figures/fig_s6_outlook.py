"""Supplementary Figure S6: suitability outlook across the seven modelled states on an India-extent map."""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import colormaps  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.colors import Normalize  # noqa: E402
from matplotlib.patches import Patch, Polygon  # noqa: E402
import numpy as np  # noqa: E402
from osgeo import gdal  # noqa: E402

gdal.UseExceptions()

ROOT = Path(__file__).resolve().parents[3]
TIF_DIR = ROOT / 'data/suitability_outlook'
GJ_DIR = ROOT / 'maps/interactive/suitability-outlook'
NAT_GJ = ROOT / 'maps/interactive/national/india-district-malaria.geojson'
OUT = Path(__file__).with_suffix('.png')

STATES = ['Chhattisgarh', 'Jharkhand', 'Karnataka', 'Kerala', 'MadhyaPradesh', 'Maharashtra', 'Odisha']
MEAN_LIMITS = (0.0, 0.60)
SD_LIMITS = (0.0, 0.08)

plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Helvetica']


def read_tif(path):
    ds = gdal.Open(str(path))
    b = ds.GetRasterBand(1)
    arr = b.ReadAsArray().astype('float64')
    nd = b.GetNoDataValue()
    mask = ~np.isfinite(arr)
    if nd is not None:
        mask |= (arr == nd)
    arr[mask] = np.nan
    left, step, _, top, _, down = ds.GetGeoTransform()
    extent = (left, left + ds.RasterXSize * step, top + ds.RasterYSize * down, top)
    return arr, extent


def rings(geom):
    polys = [geom['coordinates']] if geom['type'] == 'Polygon' else geom['coordinates']
    for poly in polys:
        yield poly[0]


nat = json.loads(NAT_GJ.read_text(encoding='utf-8'))
bg_patches = []
xs_all, ys_all = [], []
for f in nat['features']:
    for r in rings(f['geometry']):
        bg_patches.append(Polygon(r, closed=True))
        xs_all.extend([pt[0] for pt in r])
        ys_all.extend([pt[1] for pt in r])

xmin, xmax = min(xs_all), max(xs_all)
ymin, ymax = min(ys_all), max(ys_all)
dx, dy = 0.02 * (xmax - xmin), 0.02 * (ymax - ymin)
aspect = 1 / math.cos(math.radians(23))

state_outlines = []
for s in STATES:
    gj = json.loads((GJ_DIR / f'{s}-outlook.geojson').read_text(encoding='utf-8'))
    for f in gj['features']:
        for r in rings(f['geometry']):
            state_outlines.append(Polygon(r, closed=True))

fig, axes = plt.subplots(1, 2, figsize=(6.69, 4.45), dpi=200)
fig.patch.set_facecolor('white')

mean_norm = Normalize(*MEAN_LIMITS)
mean_cmap = colormaps['viridis'].copy()
mean_cmap.set_bad('white', alpha=0.0)

sd_norm = Normalize(*SD_LIMITS)
sd_cmap = colormaps['magma'].copy()
sd_cmap.set_bad('white', alpha=0.0)

mean_mins, mean_maxs = [], []
sd_mins, sd_maxs = [], []

for ax, letter, title, suffix, cmap, norm in [
    (axes[0], 'a', 'Mean V2-H (2022 to 2025)', 'expected-score.tif', mean_cmap, mean_norm),
    (axes[1], 'b', 'Standard deviation (2022 to 2025)', 'score-spread.tif', sd_cmap, sd_norm),
]:
    ax.add_collection(PatchCollection(bg_patches, facecolor='#eeeeee', edgecolor='#c8c8c8', linewidth=0.12, zorder=1))
    for s in STATES:
        arr, extent = read_tif(TIF_DIR / f'{s}-{suffix}')
        valid = arr[np.isfinite(arr)]
        if 'expected' in suffix:
            mean_mins.append(float(valid.min()))
            mean_maxs.append(float(valid.max()))
        else:
            sd_mins.append(float(valid.min()))
            sd_maxs.append(float(valid.max()))
        ax.imshow(arr, extent=extent, cmap=cmap, norm=norm, interpolation='nearest', aspect=aspect, zorder=2)

    ax.add_collection(PatchCollection(state_outlines, facecolor='none', edgecolor='#555555', linewidth=0.18, zorder=3))
    ax.set_xlim(xmin - dx, xmax + dx)
    ax.set_ylim(ymin - dy, ymax + dy)
    ax.set_aspect(aspect)
    ax.axis('off')
    ax.text(0.02, 0.97, f'({letter})', transform=ax.transAxes, fontsize=9,
            fontweight='bold', va='top', ha='left', color='#191919')
    ax.set_title(title, fontsize=9.2, color='#191919', pad=4)

cax1 = fig.add_axes([0.05, 0.13, 0.39, 0.032])
cb1 = fig.colorbar(ScalarMappable(norm=mean_norm, cmap=mean_cmap), cax=cax1, orientation='horizontal', extend='max')
cb1.ax.tick_params(labelsize=7)
cb1.set_label('Mean V2-H score (0 to 0.60, clipped)', fontsize=7.2, color='#191919')

cax2 = fig.add_axes([0.55, 0.13, 0.39, 0.032])
cb2 = fig.colorbar(ScalarMappable(norm=sd_norm, cmap=sd_cmap), cax=cax2, orientation='horizontal')
cb2.ax.tick_params(labelsize=7)
cb2.set_label('Inter-annual SD (0 to 0.08)', fontsize=7.2, color='#191919')

fig.legend(
    handles=[Patch(facecolor='#eeeeee', edgecolor='#c8c8c8', linewidth=0.5, label='Other states and UTs (not modelled)')],
    loc='lower center', bbox_to_anchor=(0.5, 0.005), frameon=False, fontsize=7
)

fig.subplots_adjust(left=0.015, right=0.985, top=0.92, bottom=0.20, wspace=0.04)
fig.savefig(OUT, dpi=200, facecolor='white')
print(f'states={len(STATES)}; mean_range=({min(mean_mins):.4f}, {max(mean_maxs):.4f}) scale={MEAN_LIMITS}; '
      f'sd_range=({min(sd_mins):.4f}, {max(sd_maxs):.4f}) scale={SD_LIMITS}; wrote {OUT.relative_to(ROOT).as_posix()}')
