"""P5: hold-out evaluation of the predictor, with the freeze guard (plan sections 3 and 4.3).

The evaluation of a hold-out state stops if states/predictor/freeze.json is missing or a frozen hash differs
(freeze.verify). It runs once: a second run is refused while states/predictor/holdout/run_record.json exists.
Models are trained on the development states only, with the penalties of states/predictor/dev/penalty.json.

Outcomes per state-year (target series, baseline series); the first entry of each list is the primary one:
  Maharashtra 2024: total, total (the 2024 indigenous split is not reliable) ; also indigenous
  Maharashtra 2025: indigenous with the 2024 TOTAL API as last year's value ; also total
  every other state-year: indigenous ; also total (description)

Inputs are written by a separate script in P6 (not in this file): data/predictor/panel_holdout.csv in the same
columns as panel_dev.csv, and optionally data/predictor/env_holdout.csv in the columns of env_features.csv.

Usage (P6 only): python scripts/predictor/evaluate.py
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
import freeze  # noqa: E402
import metrics as mt  # noqa: E402
import models as md  # noqa: E402

OUT = ROOT / "states/predictor/holdout"
PANEL_HOLDOUT = ROOT / "data/predictor/panel_holdout.csv"
ENV_HOLDOUT = ROOT / "data/predictor/env_holdout.csv"
YEARS = ("2024", "2025")
OFFSET = md.OFFSET


def outcome_specs(state, year):
    """List of (label, target series, baseline series); the first is the primary outcome."""
    if state == "Maharashtra" and year == "2024":
        return [("total", "total", "total"), ("indigenous", "indigenous", "indigenous")]
    if state == "Maharashtra" and year == "2025":
        return [("indigenous", "indigenous", "total"), ("total", "total", "total")]
    return [("indigenous", "indigenous", "indigenous"), ("total", "total", "total")]


def _num(v):
    return None if v in ("", None) else float(v)


def make_records(panel_rows, env_rows, states, years, spec_fn):
    """Records with the layout of models.load_dataset. Features come from years before the target year only."""
    env = {(r["state"], r["boundary_objectid"], r["year"]): float(r["old_score_mean"]) for r in env_rows}
    out = []
    for r in panel_rows:
        if r["state"] not in states or r["year"] not in years:
            continue
        label, target, base = spec_fn(r["state"], r["year"])[0]
        y = _num(r[f"{target}_api"])
        if y is None:
            continue
        a1, a2 = _num(r[f"{base}_api_prev1"]), _num(r[f"{base}_api_prev2"])
        t1 = _num(r["tests_examined_prev1"])
        rec = dict(state=r["state"], year=r["year"], oid=r["boundary_objectid"], y=float(np.log(y + OFFSET)),
                   l1=None if a1 is None else float(np.log(a1 + OFFSET)),
                   l2=None if a2 is None else float(np.log(a2 + OFFSET)),
                   lt=None if t1 is None else float(np.log(t1 + 1.0)),
                   old=env.get((r["state"], r["boundary_objectid"], str(int(r["year"]) - 1))),
                   api=y, api_last=a1, outcome=label)
        rec["d"] = None if rec["l1"] is None or rec["l2"] is None else rec["l1"] - rec["l2"]
        out.append(rec)
    return out


def read_csv(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def score_step(train, test, lams, candidates):
    """Metrics of every candidate on the test records (same units for all)."""
    rows, fcs = [], {}
    actual = np.array([r["api"] for r in test])
    last = np.array([r["api_last"] for r in test])
    for c in candidates:
        fc = md.forecast(c, train, test, lams.get(c))
        fcs[c] = fc
        f_api = np.exp(fc) - OFFSET
        rows.append(dict(candidate=c, n=len(test), rho=mt.spearman(fc, actual),
                         rho_partial_after_last_year=mt.partial_spearman(fc, actual, last) if c != "B0" else float("nan"),
                         mae_log=mt.mae_log(f_api, actual),
                         top_quarter=mt.top_quarter_overlap(fc, actual), change_rho=mt.change_rho(f_api, last, actual)))
    return rows, fcs, actual


def evaluate(panel_rows, env_rows, record, dev_records, lams, states_primary, states_desc, root=ROOT):
    """All hold-out state-steps. Returns (result rows, summary dict)."""
    results, primary_steps = [], {c: [] for c in md.CANDIDATES}
    for state in tuple(states_primary) + tuple(states_desc):
        for year in YEARS:
            for k, (label, target, base) in enumerate(outcome_specs(state, year)):
                recs = make_records(panel_rows, env_rows, {state}, {year}, lambda s, y, k=k: [outcome_specs(s, y)[k]])
                have_old = any(r["old"] is not None for r in recs)
                cands = [c for c in md.CANDIDATES if c in ("B0", "B1", "M1") or have_old]
                test = [r for r in recs if all(md.eligible(r, c) for c in cands)]
                is_primary = state in states_primary and k == 0
                if len(test) < md.MIN_UNITS:
                    results.append(dict(state=state, year=year, outcome=label, primary=is_primary, candidate="",
                                        n=len(test), note=f"not scored: fewer than {md.MIN_UNITS} units"))
                    continue
                rows, fcs, actual = score_step(dev_records, test, lams, cands)
                for r in rows:
                    results.append(dict(state=state, year=year, outcome=label, primary=is_primary, note="", **r))
                if is_primary:
                    blocks = mt.block_ids([r["oid"] for r in test])
                    for c in cands:
                        primary_steps[c].append(dict(state=state, blocks=blocks, a=fcs[c], b=fcs["B0"], y=actual))
    diffs = {}
    for c in md.CANDIDATES:
        if c == "B0" or not primary_steps[c]:
            continue
        mean, low, high, used = mt.paired_block_bootstrap(primary_steps[c], freeze.RESAMPLES, freeze.BOOTSTRAP_SEED)
        diffs[c] = dict(mean_rho_minus_B0=mean, ci95=[low, high], resamples_used=used, state_steps=len(primary_steps[c]))
    sel = record["selected"]
    if sel == "B0":
        claim = "B0 was selected in development: the predictor makes no claim over last year's rate."
    else:
        d = diffs.get(sel)
        ok = d is not None and d["ci95"][0] > 0 and d["mean_rho_minus_B0"] > 0
        claim = (f"{sel} beats B0 on the primary state-steps (interval fully above 0)." if ok else
                 f"{sel} is not shown to be better than B0 (success rule not met).")
    return results, dict(selected=sel, differences_vs_B0=diffs, claim=claim)


def main():
    record = freeze.verify()  # stops here if the record is missing or a hash differs
    marker = OUT / "run_record.json"
    if marker.exists():
        raise SystemExit(f"{marker} exists: the hold-out is opened once and has been run")
    pen = json.loads((md.DEV / "penalty.json").read_text(encoding="utf-8"))["chosen"]
    panel, env = read_csv(PANEL_HOLDOUT), read_csv(ENV_HOLDOUT)
    if not panel:
        raise SystemExit(f"{PANEL_HOLDOUT} is missing: build the hold-out panel first (P6)")
    dev = md.load_dataset()
    results, summary = evaluate(panel, env, record, dev, pen, freeze.HOLDOUT_PRIMARY, freeze.HOLDOUT_DESCRIPTIVE)
    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["state", "year", "outcome", "primary", "candidate", "n", "rho", "rho_partial_after_last_year",
            "mae_log", "top_quarter", "change_rho", "note"]
    with open(OUT / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for r in results:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items() if k in cols})
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    run = dict(written_utc=freeze.utc(), freeze_written_utc=record["written_utc"],
               panel_sha256=hashlib.sha256(PANEL_HOLDOUT.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
               evaluate_sha256=freeze.file_hash(Path(__file__)))
    marker.write_text(json.dumps(run, indent=2), encoding="utf-8")
    print("hold-out evaluated once:", summary["claim"])


if __name__ == "__main__":
    main()
