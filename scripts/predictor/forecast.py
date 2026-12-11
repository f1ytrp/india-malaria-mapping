"""Persistence forecast of 2026 district malaria API and cases from 2025 data.

Uses the frozen predictor selection result (docs/predictor/REPORT.md): last year's rate
(candidate B0) was selected in development and was not beaten on the hold-out.

This is a persistence forecast with an empirical 80% uncertainty range.
It is NOT a mechanistic model.

Exact method (chosen and documented before running calibration):
1. Point forecast for target year T: B0 persistence from T-1, using the predictor's
   primary outcome rule (scripts/predictor/evaluate.py and P4_PROTOCOL.md):
     - Maharashtra 2024: total_api (2024 indigenous split is unreliable)
     - Maharashtra 2025: indigenous_api predicted from 2024 total_api
     - Every other state-year (including all 2025 -> 2026 forecasts): indigenous_api
2. Empirical 80% interval:
   - Compute one-year log step changes over valid earlier district-year steps (t -> t+1)
     with target year t+1 < T, where both t (baseline series) and t+1 (target series)
     have api_status == "ok":
       delta = log(API_{t+1} + 0.1) - log(API_t + 0.1)
   - Take the empirical 10th and 90th percentiles (linear interpolation) of pooled deltas.
   - Clamp q_low = min(q10, 0.0) and q_high = max(q90, 0.0) so the interval brackets
     the B0 point forecast (lower <= point <= upper).
   - Transform back to API, floored at zero:
       lower = max(0.0, exp(log(API_t + 0.1) + q_low) - 0.1)
       upper = max(0.0, exp(log(API_t + 0.1) + q_high) - 0.1)
   - Also compute and report per-state empirical intervals using the same rule whenever
     a state has at least 30 earlier steps.
3. Expected cases:
   - expected_cases = forecast_api * population_000 (equivalent to API * population / 1000
     since panel population_000 is in thousands), using 2025 NCVBDC population
     ("2025 NCVBDC, not projected").
4. Units without a valid 2025 rate (unvalidated, excluded, missing, or unallocated in 2025)
   are written to forecast_2026_excluded.csv with their reason. No value is invented.
5. Backtest: applies the exact same procedure to predict 2025 from 2024 using ONLY steps
   with target year < 2025 (2022->2023 and 2023->2024) for the uncertainty interval.

Usage:
  python3 scripts/predictor/forecast.py --help
  python3 scripts/predictor/forecast.py --dry-run
  python3 scripts/predictor/forecast.py
"""
import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import metrics as mt  # noqa: E402

OFFSET = mt.LOG_OFFSET  # 0.1, fixed in P4_PROTOCOL.md
MIN_STATE_STEPS = 30
METHOD_NAME = "B0 persistence"
POPULATION_BASIS = "2025 NCVBDC, not projected"

MODEL_NOTE_FORECAST = "Persistence forecast with empirical 80% interval; not a mechanistic model."
MODEL_NOTE_BACKTEST = "Backtest predicting 2025 from 2024 using pre-2025 steps only; not a mechanistic model."
MODEL_NOTE_EXCLUDED = "Excluded from persistence forecast (no valid 2025 rate); not a mechanistic model."

DEFAULT_DEV_PANEL = ROOT / "data/predictor/panel_dev.csv"
DEFAULT_HOLDOUT_PANEL = ROOT / "data/predictor/panel_holdout.csv"
DEFAULT_EXCLUSIONS = (
    ROOT / "data/predictor/panel_exclusions.csv",
    ROOT / "data/predictor/panel_holdout_exclusions.csv",
)
DEFAULT_OUT_DIR = ROOT / "data/predictor/forecast_2026"

OVERLAP_MC = {"Pune Mc#", "Nagpur Mc#", "Thane Mc#"}


def outcome_specs(state, year):
    """Primary (label, target_series, baseline_series) matching scripts/predictor/evaluate.py."""
    year = str(year)
    if state == "Maharashtra" and year == "2024":
        return [("total", "total", "total"), ("indigenous", "indigenous", "indigenous")]
    if state == "Maharashtra" and year == "2025":
        return [("indigenous", "indigenous", "total"), ("total", "total", "total")]
    return [("indigenous", "indigenous", "indigenous"), ("total", "total", "total")]


def _num(val):
    if val in ("", None):
        return None
    return float(val)


def read_csv(path):
    """Read a CSV file into a list of dicts (returns [] if missing)."""
    p = Path(path)
    if not p.exists():
        return []
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_panels(dev_panel=DEFAULT_DEV_PANEL, holdout_panel=DEFAULT_HOLDOUT_PANEL):
    """Read development and hold-out panel CSVs without modifying them."""
    return read_csv(dev_panel) + read_csv(holdout_panel)


def load_exclusions(paths=DEFAULT_EXCLUSIONS):
    """Read exclusion CSVs and return (state_year_reasons, unallocated_rows)."""
    state_year_reasons = {}
    unallocated = []
    for p in paths:
        for r in read_csv(p):
            kind = r.get("kind", "")
            key = (r["state"], str(r["year"]))
            if kind == "state_year_left_out":
                state_year_reasons[key] = r["reason"]
            elif kind == "unallocated_unit":
                unallocated.append(r)
    return state_year_reasons, unallocated


def utc_now():
    """Return current UTC timestamp from `date -u` matching freeze.py."""
    return subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip()


def file_hash(path):
    """SHA-256 after replacing CRLF with LF, matching scripts/predictor/freeze.py."""
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def index_panel(rows):
    """Index rows by (state, boundary_objectid, year) and collect unit metadata."""
    by_key = {}
    unit_names = {}
    flagged_years = defaultdict(list)
    all_units = set()
    for r in rows:
        st = r["state"]
        oid = r["boundary_objectid"]
        yr = str(r["year"])
        by_key[(st, oid, yr)] = r
        all_units.add((st, oid))
        if r.get("map_unit"):
            unit_names[(st, oid)] = r["map_unit"]
        if r.get("pop_flag") == "yes":
            flagged_years[(st, oid)].append(yr)
    for k in flagged_years:
        flagged_years[k] = sorted(set(flagged_years[k]))
    return by_key, sorted(all_units), unit_names, flagged_years


def collect_steps(rows, before_year):
    """Collect valid one-year-step changes delta = log(API_{t+1}+0.1) - log(API_t+0.1).

    Only steps whose target year t+1 is strictly less than before_year are included.
    """
    by_key, _, _, _ = index_panel(rows)
    cutoff = int(before_year)
    steps = []
    keys = sorted(by_key.keys(), key=lambda x: (x[0], x[1], int(x[2])))
    for st, oid, yr_str in keys:
        yr = int(yr_str)
        if yr >= cutoff:
            continue
        prev = by_key.get((st, oid, str(yr - 1)))
        curr = by_key[(st, oid, yr_str)]
        if prev is None:
            continue
        if prev.get("api_status") != "ok" or curr.get("api_status") != "ok":
            continue
        label, target_series, base_series = outcome_specs(st, yr_str)[0]
        base_api = _num(prev.get(f"{base_series}_api"))
        target_api = _num(curr.get(f"{target_series}_api"))
        if base_api is None or target_api is None:
            continue
        delta = float(math.log(target_api + OFFSET) - math.log(base_api + OFFSET))
        steps.append(dict(
            state=st,
            boundary_objectid=oid,
            base_year=str(yr - 1),
            target_year=yr_str,
            outcome=label,
            delta=delta,
        ))
    return steps


def empirical_interval(deltas):
    """Compute empirical 80% log-change interval (10th and 90th percentiles, bracketed at 0)."""
    if not deltas:
        raise ValueError("No earlier district-year steps available to compute uncertainty interval.")
    arr = np.asarray(deltas, dtype="float64")
    q10, q90 = np.quantile(arr, [0.10, 0.90])
    q_low = min(float(q10), 0.0)
    q_high = max(float(q90), 0.0)
    return dict(
        n_steps=int(len(arr)),
        q10_raw=float(q10),
        q90_raw=float(q90),
        q_low=q_low,
        q_high=q_high,
    )


def compute_state_intervals(steps, min_steps=MIN_STATE_STEPS):
    """Per-state empirical intervals for states with at least min_steps steps."""
    by_state = defaultdict(list)
    for s in steps:
        by_state[s["state"]].append(s["delta"])
    out = {}
    for st in sorted(by_state):
        if len(by_state[st]) >= min_steps:
            out[st] = empirical_interval(by_state[st])
    return out


def apply_interval(api_base, interval):
    """Return (point_api, lower_api, upper_api) from baseline API and log-change interval."""
    log_point = math.log(api_base + OFFSET)
    lower = max(0.0, math.exp(log_point + interval["q_low"]) - OFFSET)
    upper = max(0.0, math.exp(log_point + interval["q_high"]) - OFFSET)
    return float(api_base), float(lower), float(upper)


def build_unit_flags(row, prior_flagged_years):
    """Build documented quality/exception flags for a valid 2025 forecast unit."""
    flags = []
    if row.get("pop_flag") == "yes":
        flags.append("pop_flag=yes")
    if row.get("census2011_ratio") in ("", None):
        flags.append("census_unavailable")
    earlier_flags = [y for y in prior_flagged_years if y != str(row["year"])]
    if earlier_flags:
        flags.append(f"prior_pop_flag:{','.join(earlier_flags)}")
    st = row["state"]
    src_units = set(row.get("source_units", "").split(";"))
    if st == "Maharashtra" and str(row["year"]) == "2025" and (src_units & OVERLAP_MC):
        flags.append("denominator: district row only; Mc# population overlaps")
    if st == "Karnataka" and str(row["year"]) == "2025":
        flags.append("Karnataka 2025 indigenous split mismatch (district rows 450 vs state 455)")
    if st == "Kerala":
        flags.append("almost all cases imported")
    if st == "Jharkhand":
        flags.append("no imported cases reported (indigenous = total)")
    return "; ".join(flags)


def build_forecast_2026(rows, state_year_exclusions=None, unallocated_rows=None, target_year="2026"):
    """Build 2026 forecasts from 2025 rows and list all units without a valid 2025 rate."""
    state_year_exclusions = state_year_exclusions or {}
    unallocated_rows = unallocated_rows or []
    base_year = str(int(target_year) - 1)  # "2025"

    steps = collect_steps(rows, before_year=int(target_year))
    pooled_interval = empirical_interval([s["delta"] for s in steps])
    state_intervals = compute_state_intervals(steps)

    by_key, all_units, unit_names, flagged_years = index_panel(rows)
    forecast_rows = []
    excluded_rows = []

    for st, oid in all_units:
        row = by_key.get((st, oid, base_year))
        unit_label = unit_names.get((st, oid), "")
        if row is None:
            why = state_year_exclusions.get((st, base_year))
            reason = (
                f"missing {base_year} row: {st} {base_year} excluded ({why})"
                if why
                else f"missing {base_year} row in panel"
            )
            excluded_rows.append(dict(
                state=st,
                boundary_objectid=oid,
                unit=unit_label,
                kind="excluded_missing_2025" if why else "missing_2025_row",
                reason=reason,
                model_note=MODEL_NOTE_EXCLUDED,
            ))
            continue

        status = row.get("api_status", "")
        outcome_label, target_series, _ = outcome_specs(st, base_year)[0]
        api_val = _num(row.get(f"{target_series}_api"))
        pop_val = _num(row.get("population_000"))

        if status != "ok":
            fy = flagged_years.get((st, oid), [])
            detail = f" (population ratio outside 0.9-1.6 in years: {','.join(fy)})" if fy else ""
            excluded_rows.append(dict(
                state=st,
                boundary_objectid=oid,
                unit=unit_label,
                kind=status,
                reason=f"{base_year} api_status={status}{detail}",
                model_note=MODEL_NOTE_EXCLUDED,
            ))
            continue

        if api_val is None:
            excluded_rows.append(dict(
                state=st,
                boundary_objectid=oid,
                unit=unit_label,
                kind="missing_2025_api",
                reason=f"missing {base_year} {target_series}_api",
                model_note=MODEL_NOTE_EXCLUDED,
            ))
            continue

        if pop_val is None or pop_val <= 0:
            excluded_rows.append(dict(
                state=st,
                boundary_objectid=oid,
                unit=unit_label,
                kind="no_population",
                reason=f"missing or non-positive {base_year} population_000",
                model_note=MODEL_NOTE_EXCLUDED,
            ))
            continue

        point_api, lower_api, upper_api = apply_interval(api_val, pooled_interval)
        api_2025_r = round(api_val, 6)
        point_r = round(point_api, 6)
        lower_r = round(lower_api, 6)
        upper_r = round(upper_api, 6)
        pop_r = round(pop_val, 3)
        cases_point = point_r * pop_r
        cases_lower = lower_r * pop_r
        cases_upper = upper_r * pop_r

        st_int = state_intervals.get(st)
        if st_int is not None:
            _, st_low_api, st_high_api = apply_interval(api_val, st_int)
        else:
            st_low_api = st_high_api = None

        forecast_rows.append(dict(
            state=st,
            boundary_objectid=oid,
            unit=unit_label,
            outcome_type=outcome_label,
            api_2025=api_2025_r,
            forecast_api=point_r,
            lower_api=lower_r,
            upper_api=upper_r,
            expected_cases_point=round(cases_point, 3),
            expected_cases_lower=round(cases_lower, 3),
            expected_cases_upper=round(cases_upper, 3),
            population_000=pop_r,
            population_basis=POPULATION_BASIS,
            flags=build_unit_flags(row, flagged_years.get((st, oid), [])),
            state_lower_api="" if st_low_api is None else round(st_low_api, 6),
            state_upper_api="" if st_high_api is None else round(st_high_api, 6),
            method=METHOD_NAME,
            model_note=MODEL_NOTE_FORECAST,
        ))

    for u in sorted(unallocated_rows, key=lambda r: (r["state"], str(r["year"]), r["unit"])):
        if str(u["year"]) != base_year:
            continue
        excluded_rows.append(dict(
            state=u["state"],
            boundary_objectid="",
            unit=u["unit"],
            kind="unallocated_unit",
            reason=f"unallocated {base_year} reporting unit: {u['reason']}",
            model_note=MODEL_NOTE_EXCLUDED,
        ))

    return dict(
        forecast_rows=forecast_rows,
        excluded_rows=excluded_rows,
        pooled_interval=pooled_interval,
        state_intervals=state_intervals,
    )


def _compute_metrics(rows):
    """Compute Spearman rho, MAE(log API), and 80% coverage on a sequence of backtest rows."""
    fc = np.array([r["_forecast_raw"] for r in rows], dtype="float64")
    act = np.array([r["_actual_raw"] for r in rows], dtype="float64")
    inside = [r["_inside_raw"] for r in rows]
    rho = mt.spearman(fc, act) if len(rows) >= 2 else float("nan")
    mae = mt.mae_log(fc, act)
    cov = float(np.mean(inside))
    return dict(n=len(rows), spearman_rho=rho, mae_log=mae, coverage_80_pooled=cov)


def build_backtest_2025(rows, target_year="2025"):
    """Backtest predicting 2025 from 2024 using ONLY steps strictly before 2025."""
    base_year = str(int(target_year) - 1)
    steps = collect_steps(rows, before_year=int(target_year))
    pooled_interval = empirical_interval([s["delta"] for s in steps])
    state_intervals = compute_state_intervals(steps)

    by_key, all_units, unit_names, _ = index_panel(rows)
    backtest_rows = []

    for st, oid in all_units:
        prev = by_key.get((st, oid, base_year))
        curr = by_key.get((st, oid, str(target_year)))
        if prev is None or curr is None:
            continue
        if prev.get("api_status") != "ok" or curr.get("api_status") != "ok":
            continue
        outcome_label, target_series, base_series = outcome_specs(st, target_year)[0]
        base_api = _num(prev.get(f"{base_series}_api"))
        actual_api = _num(curr.get(f"{target_series}_api"))
        if base_api is None or actual_api is None:
            continue

        point_api, lower_api, upper_api = apply_interval(base_api, pooled_interval)
        inside = lower_api <= actual_api <= upper_api
        abs_log_err = abs(math.log(point_api + OFFSET) - math.log(actual_api + OFFSET))

        st_int = state_intervals.get(st)
        if st_int is not None:
            _, st_low, st_high = apply_interval(base_api, st_int)
            st_inside = st_low <= actual_api <= st_high
        else:
            st_low = st_high = st_inside = None

        backtest_rows.append(dict(
            state=st,
            boundary_objectid=oid,
            unit=unit_names.get((st, oid), ""),
            outcome_type=outcome_label,
            baseline_type=base_series,
            api_2024=round(base_api, 6),
            forecast_api=round(point_api, 6),
            lower_api=round(lower_api, 6),
            upper_api=round(upper_api, 6),
            actual_2025_api=round(actual_api, 6),
            inside_80="yes" if inside else "no",
            abs_log_error=round(abs_log_err, 6),
            state_lower_api="" if st_low is None else round(st_low, 6),
            state_upper_api="" if st_high is None else round(st_high, 6),
            state_inside_80="" if st_inside is None else ("yes" if st_inside else "no"),
            method=METHOD_NAME,
            model_note=MODEL_NOTE_BACKTEST,
            _forecast_raw=point_api,
            _actual_raw=actual_api,
            _inside_raw=inside,
            _state_inside_raw=st_inside,
        ))

    if not backtest_rows:
        raise ValueError(f"No valid {base_year}->{target_year} units available for backtest.")

    by_state = defaultdict(list)
    for r in backtest_rows:
        by_state[r["state"]].append(r)

    per_state = []
    for st in sorted(by_state):
        sub = by_state[st]
        m = _compute_metrics(sub)
        st_int = state_intervals.get(st)
        if st_int is not None:
            st_cov = float(np.mean([r["_state_inside_raw"] for r in sub]))
            m.update(
                state_steps=st_int["n_steps"],
                state_q_low=st_int["q_low"],
                state_q_high=st_int["q_high"],
                coverage_80_state=st_cov,
            )
        else:
            m.update(state_steps=None, state_q_low=None, state_q_high=None, coverage_80_state=None)
        m["state"] = st
        per_state.append(m)

    pooled = _compute_metrics(backtest_rows)
    finite_rhos = [m["spearman_rho"] for m in per_state if math.isfinite(m["spearman_rho"])]
    pooled["mean_state_rho"] = float(np.mean(finite_rhos)) if finite_rhos else float("nan")
    pooled["n_states"] = len(per_state)

    clean_rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in backtest_rows]
    return dict(
        backtest_rows=clean_rows,
        pooled_interval=pooled_interval,
        state_intervals=state_intervals,
        per_state=per_state,
        pooled=pooled,
    )


def _fmt_float(v, digits=4):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "NaN"
    return f"{v:.{digits}f}"


def _fmt_signed(v, digits=4):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "NaN"
    return f"{v:+.{digits}f}"


def format_summary_text(backtest_res, forecast_res):
    """Format human-readable backtest and 2026 forecast interval summary."""
    bi = backtest_res["pooled_interval"]
    bp = backtest_res["pooled"]
    fi = forecast_res["pooled_interval"]
    lines = [
        "Persistence forecast (B0) backtest and 2026 uncertainty intervals",
        "NOTE: This is a B0 persistence forecast with an empirical 80% range. It is NOT a mechanistic model.",
        "",
        "=== 1. Backtest: 2025 predicted from 2024 (interval from steps strictly before 2025: 2022->2023, 2023->2024) ===",
        f"Pooled pre-2025 steps: {bi['n_steps']}",
        f"Pooled empirical log-change quantiles: q10_raw={bi['q10_raw']:+.6f}, q90_raw={bi['q90_raw']:+.6f}",
        f"Pooled applied log-change bounds (bracketed at 0): q_low={bi['q_low']:+.6f}, q_high={bi['q_high']:+.6f}",
        "",
        "Pooled 2025 backtest metrics (all valid units combined):",
        f"  scored units: {bp['n']} across {bp['n_states']} states",
        f"  Spearman rho (pooled units): {_fmt_signed(bp['spearman_rho'], 4)}",
        f"  mean per-state Spearman rho: {_fmt_signed(bp['mean_state_rho'], 4)}",
        f"  MAE(log API): {_fmt_float(bp['mae_log'], 4)}",
        f"  share inside 80% interval (pooled interval): {_fmt_float(bp['coverage_80_pooled'], 4)} ({bp['coverage_80_pooled'] * 100:.1f}%)",
        "",
        "Per-state 2025 backtest metrics:",
        "state                |  n |   rho | MAE_log | cov80_pooled | steps_pre25 | state_q_low | state_q_high | cov80_state",
        "---------------------+----+-------+---------+--------------+-------------+-------------+--------------+------------",
    ]
    for m in backtest_res["per_state"]:
        st_steps = "-" if m["state_steps"] is None else f"{m['state_steps']:d}"
        st_ql = "-" if m["state_q_low"] is None else f"{m['state_q_low']:+.4f}"
        st_qh = "-" if m["state_q_high"] is None else f"{m['state_q_high']:+.4f}"
        st_cov = "-" if m["coverage_80_state"] is None else f"{m['coverage_80_state']:.4f}"
        lines.append(
            f"{m['state']:<20} | {m['n']:2d} | {_fmt_signed(m['spearman_rho'], 3):>5} | "
            f"{_fmt_float(m['mae_log'], 4):>7} | {_fmt_float(m['coverage_80_pooled'], 4):>12} | "
            f"{st_steps:>11} | {st_ql:>11} | {st_qh:>12} | {st_cov:>11}"
        )

    n_fc = len(forecast_res["forecast_rows"])
    n_ex_map = sum(1 for r in forecast_res["excluded_rows"] if r["kind"] != "unallocated_unit")
    n_ex_unalloc = sum(1 for r in forecast_res["excluded_rows"] if r["kind"] == "unallocated_unit")
    n_ex = len(forecast_res["excluded_rows"])
    tot_pop = sum(r["population_000"] for r in forecast_res["forecast_rows"])
    tot_pt = sum(r["expected_cases_point"] for r in forecast_res["forecast_rows"])
    tot_lo = sum(r["expected_cases_lower"] for r in forecast_res["forecast_rows"])
    tot_hi = sum(r["expected_cases_upper"] for r in forecast_res["forecast_rows"])
    lines += [
        "",
        "=== 2. 2026 forecast parameters (steps before 2026: 2022->2023, 2023->2024, 2024->2025) ===",
        f"Forecast units written: {n_fc}",
        f"Excluded/missing map units: {n_ex_map}; unallocated 2025 reporting units: {n_ex_unalloc}; total excluded rows: {n_ex}",
        f"Pooled steps before 2026: {fi['n_steps']}",
        f"Pooled empirical log-change quantiles: q10_raw={fi['q10_raw']:+.6f}, q90_raw={fi['q90_raw']:+.6f}",
        f"Pooled applied log-change bounds (bracketed at 0): q_low={fi['q_low']:+.6f}, q_high={fi['q_high']:+.6f}",
        f"Total 2025 population covered (000s): {tot_pop:.1f}",
        f"Total 2026 expected indigenous cases ({n_fc} forecast units): point={tot_pt:.1f}, lower={tot_lo:.1f}, upper={tot_hi:.1f}",
        "",
        "Per-state 2026 empirical log-change quantiles (reported where steps >= 30):",
        "state                | steps |   q10_raw |   q90_raw |     q_low |    q_high",
        "---------------------+-------+-----------+-----------+-----------+----------",
    ]
    for st, iv in sorted(forecast_res["state_intervals"].items()):
        lines.append(
            f"{st:<20} | {iv['n_steps']:5d} | {iv['q10_raw']:+9.6f} | {iv['q90_raw']:+9.6f} | "
            f"{iv['q_low']:+9.6f} | {iv['q_high']:+9.6f}"
        )
    all_states = sorted(
        {r["state"] for r in forecast_res["forecast_rows"]}
        | {r["state"] for r in forecast_res["excluded_rows"]}
    )
    lines += [
        "",
        "Per-state 2026 forecast summary (expected cases; population_basis='2025 NCVBDC, not projected'):",
        "state                | fc_units | excl_map | unalloc | pop_000   | cases_pt | cases_low | cases_high",
        "---------------------+----------+----------+---------+-----------+----------+-----------+-----------",
    ]
    for st in all_states:
        fc_st = [r for r in forecast_res["forecast_rows"] if r["state"] == st]
        ex_map_st = [r for r in forecast_res["excluded_rows"] if r["state"] == st and r["kind"] != "unallocated_unit"]
        ex_una_st = [r for r in forecast_res["excluded_rows"] if r["state"] == st and r["kind"] == "unallocated_unit"]
        pop_st = sum(r["population_000"] for r in fc_st)
        pt_st = sum(r["expected_cases_point"] for r in fc_st)
        lo_st = sum(r["expected_cases_lower"] for r in fc_st)
        hi_st = sum(r["expected_cases_upper"] for r in fc_st)
        lines.append(
            f"{st:<20} | {len(fc_st):8d} | {len(ex_map_st):8d} | {len(ex_una_st):7d} | "
            f"{pop_st:9.1f} | {pt_st:8.1f} | {lo_st:9.1f} | {hi_st:10.1f}"
        )
    lines.append(
        f"{'TOTAL':<20} | {n_fc:8d} | {n_ex_map:8d} | {n_ex_unalloc:7d} | "
        f"{tot_pop:9.1f} | {tot_pt:8.1f} | {tot_lo:9.1f} | {tot_hi:10.1f}"
    )
    lines.append("")
    return "\n".join(lines)


def _write_csv(path, rows, fieldnames):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _rel_or_str(path, root):
    p = Path(path).resolve()
    r = Path(root).resolve()
    try:
        return str(p.relative_to(r))
    except ValueError:
        return str(p)


def write_outputs(out_dir, dev_panel, holdout_panel, forecast_res, backtest_res, summary_text, root=ROOT,
                  force=False):
    """Write all forecast outputs and forecast_freeze.json. Refuses to replace an existing freeze record."""
    out = Path(out_dir)
    if (out / "forecast_freeze.json").exists() and not force:
        raise SystemExit(
            f"{out / 'forecast_freeze.json'} already exists. It is a frozen record; nothing was written. "
            "Pass --force to replace it (this changes written_utc and the hashes)."
        )
    out.mkdir(parents=True, exist_ok=True)

    fc_cols = [
        "state", "boundary_objectid", "unit", "outcome_type",
        "api_2025", "forecast_api", "lower_api", "upper_api",
        "expected_cases_point", "expected_cases_lower", "expected_cases_upper",
        "population_000", "population_basis", "flags",
        "state_lower_api", "state_upper_api", "method", "model_note",
    ]
    ex_cols = ["state", "boundary_objectid", "unit", "kind", "reason", "model_note"]
    bt_cols = [
        "state", "boundary_objectid", "unit", "outcome_type", "baseline_type",
        "api_2024", "forecast_api", "lower_api", "upper_api", "actual_2025_api",
        "inside_80", "abs_log_error", "state_lower_api", "state_upper_api",
        "state_inside_80", "method", "model_note",
    ]

    fc_path = out / "forecast_2026.csv"
    ex_path = out / "forecast_2026_excluded.csv"
    bt_path = out / "backtest_2025.csv"
    sum_path = out / "backtest_summary.txt"
    freeze_path = out / "forecast_freeze.json"

    _write_csv(fc_path, forecast_res["forecast_rows"], fc_cols)
    _write_csv(ex_path, forecast_res["excluded_rows"], ex_cols)
    _write_csv(bt_path, backtest_res["backtest_rows"], bt_cols)
    sum_path.write_text(summary_text, encoding="utf-8")

    hashed_paths = [
        Path(__file__).resolve(),
        Path(dev_panel).resolve(),
        Path(holdout_panel).resolve(),
        fc_path.resolve(),
        ex_path.resolve(),
        bt_path.resolve(),
        sum_path.resolve(),
    ]
    freeze_record = dict(
        written_utc=utc_now(),
        target_year="2026",
        base_year="2025",
        method=METHOD_NAME,
        note=MODEL_NOTE_FORECAST,
        population_basis=POPULATION_BASIS,
        hash_rule="SHA-256 after replacing CRLF by LF",
        interval_method=dict(
            definition="empirical 10th and 90th percentiles of log(API_{t+1}+0.1) - log(API_t+0.1), clamped to bracket 0",
            offset=OFFSET,
            min_state_steps=MIN_STATE_STEPS,
            forecast_2026_pooled_interval=forecast_res["pooled_interval"],
            backtest_2025_pooled_interval=backtest_res["pooled_interval"],
        ),
        counts=dict(
            forecast_units=len(forecast_res["forecast_rows"]),
            excluded_rows=len(forecast_res["excluded_rows"]),
            backtest_units=len(backtest_res["backtest_rows"]),
        ),
        files={_rel_or_str(p, root): file_hash(p) for p in hashed_paths},
    )
    freeze_path.write_text(json.dumps(freeze_record, indent=2) + "\n", encoding="utf-8")
    return dict(
        forecast_csv=fc_path,
        excluded_csv=ex_path,
        backtest_csv=bt_path,
        summary_txt=sum_path,
        freeze_json=freeze_path,
    )


def run_pipeline(
    dev_panel=DEFAULT_DEV_PANEL,
    holdout_panel=DEFAULT_HOLDOUT_PANEL,
    exclusions=DEFAULT_EXCLUSIONS,
    out_dir=DEFAULT_OUT_DIR,
    dry_run=False,
    root=ROOT,
    force=False,
):
    """Run forecast + backtest pipeline; optionally write files."""
    rows = load_panels(dev_panel, holdout_panel)
    if not rows:
        raise SystemExit("No panel rows found; check input panel paths.")
    sy_excl, unalloc = load_exclusions(exclusions) if exclusions else ({}, [])
    forecast_res = build_forecast_2026(rows, state_year_exclusions=sy_excl, unallocated_rows=unalloc)
    backtest_res = build_backtest_2025(rows)
    summary_text = format_summary_text(backtest_res, forecast_res)

    if dry_run:
        return dict(forecast=forecast_res, backtest=backtest_res, summary_text=summary_text, written=None)

    written = write_outputs(out_dir, dev_panel, holdout_panel, forecast_res, backtest_res, summary_text, root=root,
                            force=force)
    return dict(forecast=forecast_res, backtest=backtest_res, summary_text=summary_text, written=written)


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Build 2026 district malaria persistence forecast (B0) with 80% empirical interval and 2025 backtest. Not a mechanistic model."
    )
    p.add_argument("--dev-panel", type=Path, default=DEFAULT_DEV_PANEL, help="Path to development panel CSV.")
    p.add_argument("--holdout-panel", type=Path, default=DEFAULT_HOLDOUT_PANEL, help="Path to hold-out panel CSV.")
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output directory for forecast CSVs and freeze JSON.")
    p.add_argument("--dry-run", action="store_true", help="Compute and print summary without writing any files.")
    p.add_argument("--force", action="store_true", help="Replace an existing forecast_freeze.json (a frozen record).")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    use_default_excl = (
        args.dev_panel.resolve() == DEFAULT_DEV_PANEL.resolve()
        and args.holdout_panel.resolve() == DEFAULT_HOLDOUT_PANEL.resolve()
    )
    exclusions = DEFAULT_EXCLUSIONS if use_default_excl else ()
    res = run_pipeline(
        dev_panel=args.dev_panel,
        holdout_panel=args.holdout_panel,
        exclusions=exclusions,
        out_dir=args.out_dir,
        dry_run=args.dry_run,
        force=args.force,
    )
    print(res["summary_text"])
    if args.dry_run:
        print("DRY RUN: no files written.")
    else:
        print("Wrote:", ", ".join(str(p) for p in res["written"].values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
