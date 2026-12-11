"""Score the frozen 2026 forecast against the real 2026 table (a forward test).

The forecast (data/predictor/forecast_2026/, written before the 2026 NCVBDC table existed) is last year's
rate plus an 80% range. When the 2026 table is built, this script compares the two. It changes nothing in the
forecast folder and refuses to run if a frozen file changed.

Input (--actual): a CSV with one row per map unit and the columns
  state, boundary_objectid, indigenous_api         required (the outcome the forecast used: indigenous API)
  cases                                            optional (indigenous cases; scores the expected cases)
  year                                             optional (every value must equal --year)
Union units use the same boundary_objectid text as forecast_2026.csv (for example "504;518").

Reported (per state and pooled; same definitions as the backtest in forecast.py):
  Spearman rho of the forecast with the actual API; mean absolute error of log(API + 0.1);
  share of units inside the pooled 80% range and inside the state's own range (states with at least 30 steps);
  with `cases`: per state, total expected cases against total actual cases, and the share of units whose actual
  cases are inside the expected-cases range.
The forecast point is last year's API, so rho and the error also describe "same as last year".
The script cannot check when the actual table was published. Say in the report that the table appeared after the
freeze time printed in the summary.

  python3 scripts/predictor/score_forecast.py --help
  python3 scripts/predictor/score_forecast.py --actual <csv> --year 2026 [--out-dir <new folder>]
"""
import argparse
import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import forecast as fc  # noqa: E402

FORECAST_DIR = ROOT / "data/predictor/forecast_2026"
FREEZE = "forecast_freeze.json"
FORECAST_FILE = "forecast_2026.csv"


def check_frozen_files(forecast_dir, root=ROOT):
    """Every file in the freeze record must still hash to its recorded value."""
    record = json.loads((Path(forecast_dir) / FREEZE).read_text())
    problems = []
    for name, expected in record["files"].items():
        path = Path(root) / name
        if not path.is_file():
            problems.append(f"missing: {name}")
        elif fc.file_hash(path) != expected:
            problems.append(f"hash differs: {name}")
    if problems:
        raise SystemExit("The frozen forecast changed; nothing was scored:\n  " + "\n  ".join(problems))
    return record


def read_actual(path, year):
    actual, sha = {}, hashlib.sha256(Path(path).read_bytes()).hexdigest()
    with open(path, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    need = {"state", "boundary_objectid", "indigenous_api"}
    if not rows or not need <= set(rows[0]):
        raise SystemExit(f"{path}: needs the columns {sorted(need)}")
    for row in rows:
        if row.get("year") not in (None, "") and str(row["year"]) != str(year):
            raise SystemExit(f"{path}: a row has year {row['year']}, not {year}")
        key = (row["state"], row["boundary_objectid"])
        if key in actual:
            raise SystemExit(f"{path}: duplicate unit {key}")
        actual[key] = dict(api=fc._num(row["indigenous_api"]), cases=fc._num(row.get("cases")))
    return actual, sha


def score(forecast_rows, actual):
    scored, missing = [], []
    for row in forecast_rows:
        key = (row["state"], row["boundary_objectid"])
        got = actual.get(key)
        if got is None or got["api"] is None:
            missing.append(key)
            continue
        point, low, high = (float(row[c]) for c in ("forecast_api", "lower_api", "upper_api"))
        s_low, s_high = fc._num(row.get("state_lower_api")), fc._num(row.get("state_upper_api"))
        out = dict(state=row["state"], boundary_objectid=row["boundary_objectid"], unit=row["unit"],
                   forecast_api=point, lower_api=low, upper_api=high, actual_api=got["api"],
                   inside_80="yes" if low <= got["api"] <= high else "no",
                   abs_log_error=round(abs(math.log(point + fc.OFFSET) - math.log(got["api"] + fc.OFFSET)), 6),
                   state_inside_80="" if s_low is None or s_high is None else ("yes" if s_low <= got["api"] <= s_high else "no"),
                   expected_cases_point=fc._num(row.get("expected_cases_point")),
                   expected_cases_lower=fc._num(row.get("expected_cases_lower")),
                   expected_cases_upper=fc._num(row.get("expected_cases_upper")),
                   actual_cases=got["cases"], cases_inside_80="")
        if got["cases"] is not None and out["expected_cases_lower"] is not None:
            out["cases_inside_80"] = "yes" if out["expected_cases_lower"] <= got["cases"] <= out["expected_cases_upper"] else "no"
        out.update(_forecast_raw=point, _actual_raw=got["api"], _inside_raw=out["inside_80"] == "yes")
        scored.append(out)
    return scored, missing


def summarise(scored):
    by_state = defaultdict(list)
    for r in scored:
        by_state[r["state"]].append(r)
    per_state = []
    for state in sorted(by_state):
        rows = by_state[state]
        m = fc._compute_metrics(rows)
        st = [r["state_inside_80"] for r in rows if r["state_inside_80"]]
        m.update(state=state, coverage_80_state=(sum(v == "yes" for v in st) / len(st)) if st else None)
        with_cases = [r for r in rows if r["actual_cases"] is not None and r["expected_cases_point"] is not None]
        if with_cases:
            m.update(expected_total=sum(r["expected_cases_point"] for r in with_cases),
                     actual_total=sum(r["actual_cases"] for r in with_cases),
                     cases_inside=sum(r["cases_inside_80"] == "yes" for r in with_cases) / len(with_cases),
                     cases_n=len(with_cases))
        per_state.append(m)
    pooled = fc._compute_metrics(scored)
    rhos = [m["spearman_rho"] for m in per_state if math.isfinite(m["spearman_rho"])]
    pooled["mean_state_rho"] = float(np.mean(rhos)) if rhos else float("nan")
    return per_state, pooled


def summary_text(record, actual_path, actual_sha, per_state, pooled, missing, extra, year):
    f = fc._fmt_float
    lines = [f"Forward test of the frozen {year} forecast (B0 persistence: last year's rate plus an 80% range)",
             f"Forecast frozen: {record['written_utc']} (data/predictor/forecast_2026/{FREEZE}). All frozen files still match.",
             f"Actual table: {actual_path} (SHA-256 {actual_sha}). This script cannot check when it was published: "
             "state in the report that it appeared after the freeze time above.",
             "The forecast point is last year's API, so rho and the error also describe 'same as last year'.", "",
             "state                   units   rho      MAE(log)  inside_pooled_80  inside_state_80"]
    for m in per_state:
        lines.append(f"{m['state']:22s} {m['n']:>5d}  {f(m['spearman_rho']):>7s}  {f(m['mae_log']):>8s}  "
                     f"{f(m['coverage_80_pooled']):>16s}  {f(m['coverage_80_state']):>15s}")
    lines.append(f"{'pooled':22s} {pooled['n']:>5d}  {f(pooled['spearman_rho']):>7s}  {f(pooled['mae_log']):>8s}  "
                 f"{f(pooled['coverage_80_pooled']):>16s}  (mean of state rho {f(pooled['mean_state_rho'])})")
    cased = [m for m in per_state if "actual_total" in m]
    if cased:
        lines += ["", "Cases (units with an actual case count)", "state                   units  expected_total  actual_total  units_inside_80"]
        for m in cased:
            lines.append(f"{m['state']:22s} {m['cases_n']:>5d}  {m['expected_total']:>14.1f}  {m['actual_total']:>12.1f}  {f(m['cases_inside']):>15s}")
    lines += ["", f"Forecast units without an actual value: {len(missing)}", f"Actual units not in the forecast: {extra}"]
    return "\n".join(lines) + "\n"


def run(actual_path, year, out_dir, forecast_dir=FORECAST_DIR, root=ROOT, force=False):
    out_dir = Path(out_dir)
    if out_dir.exists() and any(out_dir.iterdir()) and not force:
        raise SystemExit(f"{out_dir} is not empty; nothing was written. Use a new folder or --force.")
    record = check_frozen_files(forecast_dir, root)
    if str(record["target_year"]) != str(year):
        raise SystemExit(f"The frozen forecast is for {record['target_year']}, not {year}.")
    actual, sha = read_actual(actual_path, year)
    forecast_rows = fc.read_csv(Path(forecast_dir) / FORECAST_FILE)
    scored, missing = score(forecast_rows, actual)
    if not scored:
        raise SystemExit("No forecast unit has an actual value; check the ids.")
    per_state, pooled = summarise(scored)
    keys = {(r["state"], r["boundary_objectid"]) for r in forecast_rows}
    text = summary_text(record, actual_path, sha, per_state, pooled, missing, sum(k not in keys for k in actual), year)
    out_dir.mkdir(parents=True, exist_ok=True)
    clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in scored]
    with open(out_dir / f"score_{year}.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(clean[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(clean)
    (out_dir / f"score_{year}_summary.txt").write_text(text)
    return text, per_state, pooled, missing


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--actual", type=Path, required=True)
    parser.add_argument("--year", default="2026")
    parser.add_argument("--out-dir", type=Path, default=None, help="default: data/predictor/forecast_2026/score_<year>")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    text, *_ = run(args.actual, args.year, args.out_dir or FORECAST_DIR / f"score_{args.year}", force=args.force)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
