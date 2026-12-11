"""P5: freeze record of the predictor (plan section 4, P5).

Writes states/predictor/freeze.json with the SHA-256 of the plan, the protocol, the frozen code, the penalty and
selection records, the development inputs, the crosswalk, the district list and the observation tables (hashed,
not read). evaluate.py refuses to touch a hold-out state if the record is missing or a hash differs.

Hashes are taken after replacing CRLF by LF, so a clone with another line-ending setting gives the same value.

Usage: python scripts/predictor/freeze.py            (writes the record; refuses to overwrite one)
"""
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / "states/predictor/freeze.json"
FROZEN_FILES = (
    "docs/planning/predictor/PREDICTOR_PLAN.md",
    "docs/planning/predictor/P4_PROTOCOL.md",
    "docs/planning/predictor/DECISION_REQUEST.md",
    "scripts/predictor/parse_older_states.py",
    "scripts/predictor/crosswalk_older.py",
    "scripts/predictor/build_panel.py",
    "scripts/predictor/env_features.py",
    "scripts/predictor/metrics.py",
    "scripts/predictor/baselines.py",
    "scripts/predictor/models.py",
    "scripts/predictor/evaluate.py",
    "scripts/predictor/freeze.py",
    "scripts/pilot/stats.py",
    "states/predictor/dev/penalty.json",
    "states/predictor/dev/selection.json",
    "states/predictor/dev/results.csv",
    "data/predictor/malaria_older_states.csv",
    "data/predictor/crosswalk_older.csv",
    "data/predictor/panel_dev.csv",
    "data/predictor/panel_exclusions.csv",
    "data/predictor/env_features.csv",
    "data/boundaries/india-districts/output.shp",
    "data/boundaries/india-districts/output.dbf",
    "data/observations/malaria_ncvbdc_2022_2024.csv",
    "data/observations/malaria_ncvbdc_2025.csv",
    "data/observations/crosswalk/crosswalk.csv",
    "data/observations/crosswalk/population_check.csv",
)
BOOTSTRAP_SEED = 20261126
RESAMPLES = 2000
HOLDOUT_PRIMARY = ("Maharashtra", "Karnataka", "Odisha", "Chhattisgarh")
HOLDOUT_DESCRIPTIVE = ("Kerala", "Gujarat", "Mizoram", "Tripura")


def file_hash(path):
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def district_list_hash(root=ROOT):
    """Hash of the sorted (state, boundary_objectid) pairs of the development panel."""
    with open(Path(root) / "data/predictor/panel_dev.csv", encoding="utf-8", newline="") as f:
        pairs = sorted({(r["state"], r["boundary_objectid"]) for r in csv.DictReader(f)})
    return hashlib.sha256(json.dumps(pairs).encode("utf-8")).hexdigest()


def utc():
    return subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip()


def build_record(root=ROOT, files=FROZEN_FILES):
    sel = json.loads((Path(root) / "states/predictor/dev/selection.json").read_text(encoding="utf-8"))
    return dict(
        written_utc=utc(),
        selected=sel["chosen"],
        selection_written_utc=sel["written_utc"],
        bootstrap=dict(seed=BOOTSTRAP_SEED, resamples=RESAMPLES, blocks="1 degree x 1 degree, resampled inside each state"),
        holdout=dict(primary_states=list(HOLDOUT_PRIMARY), descriptive_states=list(HOLDOUT_DESCRIPTIVE),
                     steps=["2023->2024", "2024->2025"]),
        success_rule=("Selected candidate beats B0: mean over the primary state-steps of rho(selected) - rho(B0) is above 0 "
                      "and its 95% paired block-bootstrap interval is fully above 0. If B0 is selected, no claim is made. "
                      "All candidates and all negative results are reported."),
        hash_rule="SHA-256 after replacing CRLF by LF",
        district_list_sha256=district_list_hash(root),
        files={p: file_hash(Path(root) / p) for p in files},
        notes=["M2 and M3 need OLD scores of a hold-out state; where none exist they are not computed and the report says so.",
               "The hold-out panel is built by a new script (not in this list) whose hash is written in the P6 run record."],
    )


def verify(record_path=None, root=ROOT):
    """Raise FreezeError if the record is missing or any hash differs. Returns the record."""
    record_path = Path(record_path or RECORD)
    if not record_path.exists():
        raise FreezeError(f"freeze record missing: {record_path}")
    rec = json.loads(record_path.read_text(encoding="utf-8"))
    bad = []
    for rel, want in rec["files"].items():
        p = Path(root) / rel
        if not p.exists() or file_hash(p) != want:
            bad.append(rel)
    if rec.get("district_list_sha256") != district_list_hash(root):
        bad.append("district list (panel_dev.csv units)")
    if bad:
        raise FreezeError("frozen files changed or missing: " + "; ".join(bad))
    return rec


class FreezeError(RuntimeError):
    pass


def main():
    if RECORD.exists():
        raise SystemExit(f"{RECORD} exists; a frozen record is never overwritten")
    rec = build_record()
    RECORD.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("freeze record written", rec["written_utc"], "selected:", rec["selected"], "files:", len(rec["files"]))


if __name__ == "__main__":
    sys.exit(main())
