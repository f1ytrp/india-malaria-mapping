"""P3: metrics for the predictor (section 4.2 and 4.3 of docs/planning/predictor/PREDICTOR_PLAN.md).

Reuses scripts/pilot/stats.py (Spearman, partial Spearman, percentile interval) by import; that file is not
changed. All functions take plain sequences with one value per district.

Constant: LOG_OFFSET = 0.1, fixed in the plan (log(API + 0.1)); no other value is tried.
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/pilot"))
import stats  # noqa: E402

LOG_OFFSET = 0.1
spearman = stats.spearman
partial_spearman = stats.partial_spearman


def log_api(x):
    return np.log(np.asarray(x, dtype="float64") + LOG_OFFSET)


def spearman_ci(x, y, resamples=stats.RESAMPLES, seed=stats.SEED):
    """(rho, low, high, resamples used) with the district bootstrap of the pilot."""
    idx = stats.resample_indices(len(x), resamples, seed)
    low, high, used = stats.interval(stats.spearman, [x, y], idx)
    return spearman(x, y), low, high, used


def mae_log(forecast, actual):
    """Mean absolute error on log(API + 0.1)."""
    return float(np.mean(np.abs(log_api(forecast) - log_api(actual))))


def top_quarter_overlap(forecast, actual):
    """Share of the actual top-quarter districts that are in the forecast top quarter (quarter size n // 4)."""
    forecast, actual = np.asarray(forecast, dtype="float64"), np.asarray(actual, dtype="float64")
    k = len(forecast) // 4
    top_f = set(np.argsort(forecast, kind="stable")[-k:])
    top_a = set(np.argsort(actual, kind="stable")[-k:])
    return len(top_f & top_a) / k


def change_rho(forecast, last_year, actual):
    """Spearman of the forecast change with the actual change, both on log(API + 0.1)."""
    return spearman(log_api(forecast) - log_api(last_year), log_api(actual) - log_api(last_year))


def paired_block_bootstrap(steps, resamples=2000, seed=20261126):
    """Paired block bootstrap of the mean over state-steps of rho(A, actual) - rho(B, actual).

    steps: list of dicts with state, blocks (block id per district), a, b (two forecasts), y (actual).
    Blocks are resampled inside each state; the same block draw is used for all steps of one state
    (a district keeps its years together) and for A and B (paired). Resamples with an undefined rho are
    left out and counted. Returns (mean difference, low, high, resamples used).
    """
    rng = np.random.default_rng(seed)
    states = sorted({s["state"] for s in steps})
    members = {}
    for s in steps:
        s["blocks"] = np.asarray(s["blocks"])
        for st in (s["state"],):
            members.setdefault(st, set()).update(np.unique(s["blocks"]).tolist())
    members = {k: np.array(sorted(v)) for k, v in members.items()}

    def stat(draws):
        diffs = []
        for s in steps:
            drawn = draws[s["state"]]
            idx = np.concatenate([np.flatnonzero(s["blocks"] == b) for b in drawn])
            if len(idx) < 3:
                return float("nan")
            a, b, y = (np.asarray(s[k], dtype="float64")[idx] for k in ("a", "b", "y"))
            diffs.append(spearman(a, y) - spearman(b, y))
        return float(np.mean(diffs))

    base = stat({st: members[st] for st in states})
    values = []
    for _ in range(resamples):
        draws = {st: rng.choice(members[st], size=len(members[st]), replace=True) for st in states}
        values.append(stat(draws))
    values = np.array(values)
    values = values[np.isfinite(values)]
    if len(values) == 0:
        return base, float("nan"), float("nan"), 0
    low, high = np.percentile(values, [2.5, 97.5])
    return base, float(low), float(high), int(len(values))


def block_ids(objectids):
    """1 degree x 1 degree block of each boundary polygon (floor of the centroid longitude and latitude).

    objectids: sequence of strings; 'a;b' (a union) uses the first polygon. Returns a list of 'lon_lat' ids.
    """
    import warnings

    import geopandas as gpd

    g = gpd.read_file(ROOT / "data/boundaries/india-districts/output.shp")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        c = g.geometry.centroid
    pos = {int(o): (int(np.floor(x)), int(np.floor(y))) for o, x, y in zip(g["objectid"], c.x, c.y)}
    return ["%d_%d" % pos[int(str(o).split(";")[0])] for o in objectids]
