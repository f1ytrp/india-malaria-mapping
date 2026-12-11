"""P4: development models and selection, as fixed in docs/planning/predictor/P4_PROTOCOL.md.

Candidates B0, B1 (baselines) and M1, M2, M3 (ridge). Development states only.

Two steps, in this order:
  python scripts/predictor/models.py penalty   -> states/predictor/dev/penalty.json
  python scripts/predictor/models.py run       -> results.csv and selection.json (refuses without penalty.json)
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import baselines as bl  # noqa: E402
import metrics as mt  # noqa: E402

DEV = ROOT / "states/predictor/dev"
ENV = ROOT / "data/predictor/env_features.csv"
GRID = (0.01, 0.1, 1.0, 10.0, 100.0)
MIN_UNITS = 8
CANDIDATES = ("B0", "B1", "M1", "M2", "M3")
ORDER = {c: i for i, c in enumerate(CANDIDATES)}  # simpler first
DEV_STATES = ("Madhya Pradesh", "Jharkhand", "Uttar Pradesh", "Bihar", "Rajasthan", "Punjab", "Haryana",
              "Uttarakhand", "Himachal Pradesh")
OFFSET = mt.LOG_OFFSET


def num(v):
    return None if v in ("", None) else float(v)


def load_dataset():
    """One record per development row with a target (API of Y). Features come from years before Y only."""
    env = {}
    with open(ENV, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            env[(r["state"], r["boundary_objectid"], r["year"])] = float(r["old_score_mean"])
    out = []
    for r in bl.read_panel():
        if r["state"] not in DEV_STATES or r["year"] == "2022":
            continue
        y = num(r["indigenous_api"])
        if y is None:
            continue
        a1, a2 = num(r["indigenous_api_prev1"]), num(r["indigenous_api_prev2"])
        t1 = num(r["tests_examined_prev1"])
        rec = dict(state=r["state"], year=r["year"], oid=r["boundary_objectid"], y=float(np.log(y + OFFSET)),
                   l1=None if a1 is None else float(np.log(a1 + OFFSET)),
                   l2=None if a2 is None else float(np.log(a2 + OFFSET)),
                   lt=None if t1 is None else float(np.log(t1 + 1.0)),
                   old=env.get((r["state"], r["boundary_objectid"], str(int(r["year"]) - 1))),
                   api=y, api_last=a1)
        rec["d"] = None if rec["l1"] is None or rec["l2"] is None else rec["l1"] - rec["l2"]
        out.append(rec)
    return out


FEATURES = {"M1": ("l1", "lt"), "M2": ("l1", "lt", "old"), "M3": ("l1", "lt", "old", "d")}


def eligible(rec, cand):
    if cand == "B0":
        return rec["l1"] is not None
    if cand == "B1":
        return rec["l1"] is not None and rec["l2"] is not None
    return all(rec[k] is not None for k in FEATURES[cand])


def design(recs, cand, states):
    cols = [[rec[k] for k in FEATURES[cand]] + [1.0 if rec["state"] == s else 0.0 for s in states] for rec in recs]
    return np.array(cols, dtype="float64")


def ridge_fit(X, y, lam):
    mean, std = X.mean(axis=0), X.std(axis=0)
    std[std == 0] = 1.0
    Z = (X - mean) / std
    yc = y.mean()
    w = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - yc))
    return mean, std, w, yc


def ridge_predict(model, X):
    mean, std, w, yc = model
    return ((X - mean) / std) @ w + yc


def forecast(cand, train, test, lam=None, states=DEV_STATES):
    """Forecast of y (log scale) for the test records. Uses only the features of the test records."""
    if cand == "B0":
        return np.array([r["l1"] for r in test], dtype="float64")
    if cand == "B1":
        return np.array([(r["l1"] + r["l2"]) / 2.0 for r in test], dtype="float64")
    tr = [r for r in train if eligible(r, cand)]
    model = ridge_fit(design(tr, cand, states), np.array([r["y"] for r in tr], dtype="float64"), lam)
    return ridge_predict(model, design(test, cand, states))


def steps(recs):
    keys = sorted({(r["state"], r["year"]) for r in recs})
    return keys


def common_units(recs, state, year):
    return [r for r in recs if r["state"] == state and r["year"] == year
            and all(eligible(r, c) for c in CANDIDATES)]


def fold_pairs(recs, kind):
    """(train, test_state, test_year) for every state-step, by fold kind."""
    for state, year in steps(recs):
        if kind == "year":
            train = [r for r in recs if r["year"] != year]
        else:
            train = [r for r in recs if r["state"] != state]
        yield train, state, year


def score(cand, fc, test):
    actual = np.array([r["api"] for r in test])
    last = np.array([r["api_last"] for r in test])
    f_api = np.exp(fc) - OFFSET
    return dict(n=len(test), rho=mt.spearman(fc, actual), mae_log=mt.mae_log(f_api, actual),
                top_quarter=mt.top_quarter_overlap(fc, actual) if len(test) >= 4 else float("nan"),
                change_rho=mt.change_rho(f_api, last, actual))


def evaluate(recs, kind, lams, units="common"):
    """Rows of results: one per fold kind, candidate, state-step."""
    rows = []
    for train, state, year in fold_pairs(recs, kind):
        if units == "common":
            test = common_units(recs, state, year)
        else:
            test = None
        for cand in CANDIDATES:
            tst = test if units == "common" else [r for r in recs if r["state"] == state and r["year"] == year
                                                  and eligible(r, cand)]
            if len(tst) < MIN_UNITS:
                continue
            lam = lams.get(cand)
            fc = forecast(cand, train, tst, lam)
            rows.append(dict(fold=kind, units=units, candidate=cand, state=state, year=year, **score(cand, fc, tst)))
    return rows


def mean_rho(rows, cand):
    v = [r["rho"] for r in rows if r["candidate"] == cand and np.isfinite(r["rho"])]
    return float(np.mean(v)) if v else float("nan")


def utc():
    return subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip()


def penalty_step():
    recs = load_dataset()
    out = {"written_utc": utc(), "grid": list(GRID), "criterion": "mean rho over common state-steps, "
           "leave-one-year-step-out (protocol section 3)", "curves": {}, "chosen": {}}
    for cand in ("M1", "M2", "M3"):
        curve = {}
        for lam in GRID:
            rows = evaluate(recs, "year", {c: lam for c in ("M1", "M2", "M3")}, units="common")
            curve[str(lam)] = mean_rho(rows, cand)
        best = max(curve.values())
        out["chosen"][cand] = max(float(k) for k, v in curve.items() if v == best)  # tie: larger penalty
        out["curves"][cand] = curve
    DEV.mkdir(parents=True, exist_ok=True)
    (DEV / "penalty.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("penalty chosen:", out["chosen"], "written", out["written_utc"])


def run_step():
    pen = DEV / "penalty.json"
    if not pen.exists():
        raise SystemExit("states/predictor/dev/penalty.json is missing: run the penalty step first")
    lams = json.loads(pen.read_text(encoding="utf-8"))["chosen"]
    recs = load_dataset()
    rows = []
    for kind in ("year", "state"):
        for units in ("common", "own"):
            rows += evaluate(recs, kind, lams, units)
    cols = ["fold", "units", "candidate", "state", "year", "n", "rho", "mae_log", "top_quarter", "change_rho"]
    with open(DEV / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})
    yr = [r for r in rows if r["fold"] == "year" and r["units"] == "common"]
    means = {c: mean_rho(yr, c) for c in CANDIDATES}
    top = sorted(CANDIDATES, key=lambda c: (-means[c], ORDER[c]))
    first, second = top[0], top[1]
    chosen = first
    if abs(means[first] - means[second]) <= 0.05:
        chosen = min((first, second), key=lambda c: ORDER[c])
    n_steps = len({(r["state"], r["year"]) for r in yr})
    sel = dict(written_utc=utc(), protocol="docs/planning/predictor/P4_PROTOCOL.md", penalty=lams,
               common_state_steps=n_steps, mean_rho_common_leave_one_year_step_out=means, chosen=chosen,
               rule="highest mean rho; if the two best are within 0.05 the simpler wins (B0, B1, M1, M2, M3)")
    (DEV / "selection.json").write_text(json.dumps(sel, indent=2), encoding="utf-8")
    print("common state-steps:", n_steps)
    for c in CANDIDATES:
        print(f"  {c}: mean rho {means[c]:+.4f}")
    print("chosen:", chosen)


if __name__ == "__main__":
    {"penalty": penalty_step, "run": run_step}[sys.argv[1]]()
