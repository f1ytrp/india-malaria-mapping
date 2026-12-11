"""Compare re-exported Bihar 2023 raw layers with states/Bihar/*_final.tif (S04A).

For each stored fuzzy layer, apply the old-method formula to every raw
candidate band and report: grid match, NoData mask agreement and value
differences inside the stored valid area. The best candidate (lowest mean
absolute difference) is the reproduced method.

Usage:
  python -I scripts/gee/compare_bihar.py [export_dir] [stored_dir] [--csv out.csv]
  defaults: exports/gee-exports/Bihar-2023  states/Bihar
"""
import csv
import glob
import sys
from pathlib import Path

import numpy as np
from osgeo import gdal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuzzy  # noqa: E402

gdal.UseExceptions()
ROOT = Path(__file__).resolve().parents[2]

# stored layer -> (stored file, [(export file stem, band name, formula), ...])
CANDIDATES = {
    "Rain": ("Bihar_Rain_Fuzzy_2023_final.tif", [
        ("Bihar_raw_2023", b, fuzzy.rain) for b in ("rain_cal_mm", "rain_jjas_mm", "rain_3yr_mm")] + [
        ("Bihar_raw_2023", "rain_jjas_mm", fuzzy.rain_linear),                 # round 2 candidates
        ("Bihar_r2_2023", "rain_jjas_end0930_mm", fuzzy.rain_linear)]),
    "LST": ("Bihar_LST_Fuzzy_2023_final.tif", [
        ("Bihar_raw_2023", b, fuzzy.lst) for b in ("lstday_cal_C", "lstday_jjas_C", "lstday_3yr_C")]),
    "NDVI": ("Bihar_NDVI_Fuzzy_2023_final.tif", [
        ("Bihar_raw_2023", b, fuzzy.ndvi)
        for b in ("ndvi_modis_cal", "ndvi_modis_jjas", "ndvi_s2_jjas", "ndvi_modis_3yr")] + [
        ("Bihar_r2_2023", b, fuzzy.ndvi) for b in ("ndvi_s2_cal", "ndvi_s2sr_cal")]),
    "NDMI": ("Bihar_NDMI_Fuzzy_2023_final.tif", [
        ("Bihar_raw_2023", b, fuzzy.ndmi)
        for b in ("ndmi_modis_cal", "ndmi_modis_jjas", "ndmi_s2_jjas", "ndmi_modis_3yr")] + [
        ("Bihar_r2_2023", b, fuzzy.ndmi) for b in ("ndmi_s2_cal", "ndmi_s2sr_cal")]),
    "WaterDist": ("Bihar_WaterDist_Fuzzy_2023_final.tif", [
        ("Bihar_raw_2023", "dist_mndwi_jjas_m", fuzzy.distance),
        ("Bihar_raw_static", "dist_occ50_m", fuzzy.distance),
        ("Bihar_raw_static", "dist_seas7_m", fuzzy.distance)]),
    "WaterProx_JRC": ("Bihar_WaterProx_JRC_Fuzzy_final.tif", [
        ("Bihar_raw_static", "dist_occ50_m", fuzzy.distance),
        ("Bihar_raw_static", "dist_seas7_m", fuzzy.distance),
        ("Bihar_raw_static", "frac_seas7", fuzzy.identity)]),
    "SeasonalWater": ("Bihar_SeasonalWater_Fuzzy_final.tif", [
        ("Bihar_raw_static", "dist_seas1to6_m", fuzzy.distance),
        ("Bihar_raw_static", "frac_seas1to6", fuzzy.identity)]),
    "Elevation": ("Bihar_Elevation_Fuzzy_final.tif", [
        ("Bihar_raw_elevation", "elevation", fuzzy.elevation)]),
    "PopDensity": ("Bihar_PopDensity_Fuzzy_final.tif", [
        ("Bihar_raw_population", "pop2020_gp", fuzzy.population)]),
}
STRIP = 1024  # rows per read, so that the 30 m layer fits in memory


def open_export(export_dir, stem):
    """Open one export. GEE splits large exports into tiles: join them."""
    files = sorted(glob.glob(str(Path(export_dir) / f"{stem}*.tif")))
    if not files:
        return None
    return gdal.Open(files[0]) if len(files) == 1 else gdal.BuildVRT("", files)


def band_index(ds, name):
    for i in range(1, ds.RasterCount + 1):
        if ds.GetRasterBand(i).GetDescription() == name:
            return i
    if ds.RasterCount == 1 and not ds.GetRasterBand(1).GetDescription():
        return 1
    raise KeyError(f"band {name!r} not found; descriptions: "
                   f"{[ds.GetRasterBand(i).GetDescription() for i in range(1, ds.RasterCount + 1)]}")


def grid_offset(stored, export):
    """Return (col, row) offset of the stored grid inside the export grid, or a reason."""
    gs, ge = stored.GetGeoTransform(), export.GetGeoTransform()
    if not np.isclose(gs[1], ge[1], rtol=1e-9) or not np.isclose(gs[5], ge[5], rtol=1e-9):
        return None, f"pixel size differs ({gs[1]} vs {ge[1]})"
    col, row = (gs[0] - ge[0]) / gs[1], (gs[3] - ge[3]) / gs[5]
    if abs(col - round(col)) > 1e-3 or abs(row - round(row)) > 1e-3:
        return None, f"grids not aligned (offset {col:.4f}, {row:.4f} px)"
    return (int(round(col)), int(round(row))), "aligned"


def nodata_to_nan(a, band):
    a = a.astype("float64")
    nd = band.GetNoDataValue()
    if nd is not None:
        a[a == nd] = np.nan
    return a


def compare(stored_ds, export_ds, band, formula):
    """Strip-wise statistics inside the overlap of the two rasters."""
    off, status = grid_offset(stored_ds, export_ds)
    res = {"grid": status, "stored_size": f"{stored_ds.RasterXSize}x{stored_ds.RasterYSize}",
           "export_size": f"{export_ds.RasterXSize}x{export_ds.RasterYSize}"}
    if off is None:
        return res
    sb, eb = stored_ds.GetRasterBand(1), export_ds.GetRasterBand(band)
    c0, r0 = max(0, -off[0]), max(0, -off[1])                        # in stored pixels
    c1 = min(stored_ds.RasterXSize, export_ds.RasterXSize - off[0])
    r1 = min(stored_ds.RasterYSize, export_ds.RasterYSize - off[1])
    res["overlap"] = f"cols {c0}-{c1}, rows {r0}-{r1}"
    n = n_exp_nan = n_extra = within = 0
    s_abs = s_x = s_y = s_xx = s_yy = s_xy = 0.0
    max_abs = 0.0
    dists, stored_vals = [], []
    for r in range(r0, r1, STRIP):
        h = min(STRIP, r1 - r)
        s = nodata_to_nan(sb.ReadAsArray(c0, r, c1 - c0, h), sb)
        raw = nodata_to_nan(eb.ReadAsArray(c0 + off[0], r + off[1], c1 - c0, h), eb)
        e = formula(raw)
        valid_s, valid_e = ~np.isnan(s), ~np.isnan(e)
        n_exp_nan += int((valid_s & ~valid_e).sum())
        n_extra += int((~valid_s & valid_e).sum())
        both = valid_s & valid_e
        x, y = s[both], e[both]
        d = np.abs(x - y)
        n += x.size
        s_abs += d.sum()
        within += int((d <= 0.01).sum())
        max_abs = max(max_abs, float(d.max()) if d.size else 0.0)
        s_x += x.sum(); s_y += y.sum(); s_xx += (x * x).sum(); s_yy += (y * y).sum(); s_xy += (x * y).sum()
        if formula is fuzzy.distance:
            part = (x > 0.01) & (x < 0.99)
            dists.append(raw[both][part]); stored_vals.append(x[part])
    if n == 0:
        res["note"] = "no overlapping valid pixels"
        return res
    cov = s_xy / n - (s_x / n) * (s_y / n)
    var_x, var_y = s_xx / n - (s_x / n) ** 2, s_yy / n - (s_y / n) ** 2
    res.update(n_valid=n, export_nan_in_stored_mask=n_exp_nan, export_value_outside_stored_mask=n_extra,
               mae=round(s_abs / n, 4), max_abs=round(max_abs, 4), share_within_0_01=round(within / n, 4),
               pearson_r=round(cov / np.sqrt(var_x * var_y), 4) if var_x > 0 and var_y > 0 else "")
    if dists and sum(map(len, dists)):
        dd, ss = np.concatenate(dists), np.concatenate(stored_vals)
        res["fitted_cap_m"] = round(float(np.median(dd / (1 - ss))), 1)  # stored = 1 - d / cap
    return res


def main(argv):
    out_csv = None
    if "--csv" in argv:
        i = argv.index("--csv"); out_csv = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    export_dir = Path(argv[0]) if argv else ROOT / "exports/gee-exports/Bihar-2023"
    stored_dir = Path(argv[1]) if len(argv) > 1 else ROOT / "states/Bihar"
    rows = []
    for layer, (stored_file, cands) in CANDIDATES.items():
        stored = gdal.Open(str(stored_dir / stored_file))
        for stem, band_name, formula in cands:
            row = {"layer": layer, "candidate": f"{band_name} [{formula.__name__}]", "export": stem}
            ds = open_export(export_dir, stem)
            if ds is None:
                row["note"] = f"export {stem}*.tif not found"
            else:
                try:
                    row.update(compare(stored, ds, band_index(ds, band_name), formula))
                except KeyError as err:
                    row["note"] = str(err)
            rows.append(row)
            cap = row.get("fitted_cap_m")
            if cap and cap > 0:  # the cap is not documented: also score the fitted cap
                capped = dict(layer=layer, candidate=f"{band_name} [distance, cap {cap} m]", export=stem)
                capped.update(compare(stored, ds, band_index(ds, band_name),
                                      lambda d, c=cap: fuzzy.distance(d, c)))
                rows.append(capped)
    best = {}
    for r in rows:  # a candidate may not lose more than 1% of the stored valid pixels
        ok = "mae" in r and r["export_nan_in_stored_mask"] <= 0.01 * r["n_valid"]
        if ok and (r["layer"] not in best or r["mae"] < best[r["layer"]]["mae"]):
            best[r["layer"]] = r
    keys = ["layer", "candidate", "grid", "n_valid", "export_nan_in_stored_mask", "mae", "max_abs",
            "share_within_0_01", "pearson_r", "fitted_cap_m", "note"]
    print("| " + " | ".join(keys + ["best"]) + " |")
    print("|" + " --- |" * (len(keys) + 1))
    for r in rows:
        mark = "BEST" if best.get(r["layer"]) is r else ""
        print("| " + " | ".join(str(r.get(k, "")) for k in keys) + f" | {mark} |")
    if out_csv:
        with open(out_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=sorted({k for r in rows for k in r}))
            w.writeheader(); w.writerows(rows)
    return rows


if __name__ == "__main__":
    main(sys.argv[1:])
