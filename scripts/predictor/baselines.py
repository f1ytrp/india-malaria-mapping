"""P3: baselines and the aligned state-step tables (plan section 4.1, candidates B0 and B1).

A state-step is one state and one target year Y (forecast made from the data of years before Y).
Forecasts read only the previous-year columns of the panel (indigenous_api_prev1, indigenous_api_prev2);
they never read a column of the target year.

B0: last year's API.  B1: mean of the last two years' API (only where both exist).
"""
import csv
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "data/predictor/panel_dev.csv"
PREV = {"indigenous": ("indigenous_api_prev1", "indigenous_api_prev2", "indigenous_api"),
        "total": ("total_api_prev1", "total_api_prev2", "total_api")}


def read_panel(path=PANEL):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _num(v):
    return None if v in ("", None) else float(v)


def b0(row, outcome="indigenous"):
    """Last year's API of this unit, or None."""
    return _num(row[PREV[outcome][0]])


def b1(row, outcome="indigenous"):
    """Mean of the two previous years' API, or None if either is missing."""
    p1, p2 = _num(row[PREV[outcome][0]]), _num(row[PREV[outcome][1]])
    return None if p1 is None or p2 is None else (p1 + p2) / 2.0


def step_table(rows, state, year, outcome="indigenous", forecast=b0):
    """Aligned arrays for one state-step: units with an actual API and a forecast.

    Returns dict(units, forecast, last_year, actual, n). 'last_year' is last year's API.
    """
    cols = PREV[outcome]
    units, f, last, y = [], [], [], []
    for r in rows:
        if r["state"] != state or r["year"] != str(year):
            continue
        actual, prev, fc = _num(r[cols[2]]), _num(r[cols[0]]), forecast(r, outcome)
        if actual is None or prev is None or fc is None:
            continue
        units.append(r["boundary_objectid"])
        f.append(fc)
        last.append(prev)
        y.append(actual)
    return dict(units=units, forecast=np.array(f), last_year=np.array(last), actual=np.array(y), n=len(units))
