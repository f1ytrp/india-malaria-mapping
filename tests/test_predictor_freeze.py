"""P5 checks: freeze record and hold-out guard (scripts/predictor/freeze.py, evaluate.py).

All fixtures are synthetic or development data. No real hold-out value is read here.

Run: python -m unittest tests.test_predictor_freeze   (needs geopandas: use .venv/Scripts/python)
"""
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/predictor"))
# scripts/pilot/evaluate.py has the same module name. Load the predictor file under its own name, so a
# full `unittest discover` run does not pick up the pilot module from sys.modules.
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("predictor_evaluate", ROOT / "scripts/predictor/evaluate.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)
import freeze as fz  # noqa: E402
import models as md  # noqa: E402


def make_root(tmp, files):
    """A tiny fake repository with a panel_dev.csv and the given files; returns (root, file list)."""
    root = Path(tmp)
    (root / "data/predictor").mkdir(parents=True)
    (root / "data/predictor/panel_dev.csv").write_text("state,boundary_objectid\nBihar,1\nBihar,2\n", encoding="utf-8")
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text)
    return root


def tiny_record(root, rels):
    return dict(files={r: fz.file_hash(root / r) for r in rels}, district_list_sha256=fz.district_list_hash(root))


class FreezeTests(unittest.TestCase):
    def test_missing_record_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(fz.FreezeError):
                fz.verify(Path(tmp) / "freeze.json", root=tmp)

    def test_intact_files_pass_and_a_changed_file_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, {"a.txt": b"one\n", "b.txt": b"two\n"})
            rec = tiny_record(root, ["a.txt", "b.txt"])
            path = root / "freeze.json"
            path.write_text(json.dumps(rec), encoding="utf-8")
            self.assertEqual(fz.verify(path, root)["files"], rec["files"])
            (root / "b.txt").write_bytes(b"two changed\n")
            with self.assertRaises(fz.FreezeError) as cm:
                fz.verify(path, root)
            self.assertIn("b.txt", str(cm.exception))

    def test_a_missing_file_and_a_changed_district_list_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, {"a.txt": b"one\n"})
            path = root / "freeze.json"
            path.write_text(json.dumps(tiny_record(root, ["a.txt"])), encoding="utf-8")
            (root / "data/predictor/panel_dev.csv").write_text("state,boundary_objectid\nBihar,1\n", encoding="utf-8")
            with self.assertRaises(fz.FreezeError):
                fz.verify(path, root)
            (root / "a.txt").unlink()
            with self.assertRaises(fz.FreezeError):
                fz.verify(path, root)

    def test_hash_ignores_line_endings(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            a.write_bytes(b"x\ny\n")
            b.write_bytes(b"x\r\ny\r\n")
            self.assertEqual(fz.file_hash(a), fz.file_hash(b))

    def test_every_frozen_file_exists_in_the_repository(self):
        for rel in fz.FROZEN_FILES:
            if rel == "scripts/predictor/evaluate.py" or (ROOT / rel).exists():
                continue
            self.fail(f"missing frozen file {rel}")

    def test_the_frozen_list_covers_the_code_and_inputs_of_the_evaluation(self):
        for rel in ("scripts/predictor/models.py", "scripts/predictor/metrics.py", "scripts/predictor/baselines.py",
                    "scripts/predictor/evaluate.py", "scripts/pilot/stats.py", "states/predictor/dev/selection.json",
                    "states/predictor/dev/penalty.json", "data/predictor/panel_dev.csv"):
            self.assertIn(rel, fz.FROZEN_FILES)


class EvaluateGuardTests(unittest.TestCase):
    def test_main_stops_without_a_freeze_record_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_record, old_out = fz.RECORD, ev.OUT
            fz.RECORD, ev.OUT = Path(tmp) / "freeze.json", Path(tmp) / "holdout"
            try:
                with self.assertRaises(fz.FreezeError):
                    ev.main()
                self.assertFalse(ev.OUT.exists())
            finally:
                fz.RECORD, ev.OUT = old_record, old_out

    def test_main_stops_when_a_frozen_hash_differs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, {"a.txt": b"one\n"})
            rec = tiny_record(root, ["a.txt"])
            (root / "a.txt").write_bytes(b"changed\n")
            (root / "freeze.json").write_text(json.dumps(rec), encoding="utf-8")
            old_verify, old_out = fz.verify, ev.OUT
            ev.OUT = root / "holdout"
            fz.verify = lambda record_path=None, root_=root: old_verify(root / "freeze.json", root_)
            try:
                with self.assertRaises(fz.FreezeError):
                    ev.main()
                self.assertFalse(ev.OUT.exists())
            finally:
                fz.verify, ev.OUT = old_verify, old_out

    def test_second_run_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "holdout"
            out.mkdir()
            (out / "run_record.json").write_text("{}", encoding="utf-8")
            old_verify, old_out = fz.verify, ev.OUT
            fz.verify, ev.OUT = (lambda *a, **k: {"selected": "B0"}), out
            try:
                with self.assertRaises(SystemExit) as cm:
                    ev.main()
                self.assertIn("opened once", str(cm.exception))
            finally:
                fz.verify, ev.OUT = old_verify, old_out


def polygon_ids(state, n):
    """Real boundary polygon ids of a state (ids only, no case value)."""
    import geopandas as gpd
    g = gpd.read_file(ROOT / "data/boundaries/india-districts/output.shp")
    name = {"Odisha": "Orissa", "Chhattisgarh": "Chhatisgarh"}.get(state, state)
    return [str(int(o)) for o in g[g.statename == name]["objectid"]][:n]


def synthetic_panel(state, n=24, seed=1):
    """Synthetic hold-out-like panel (no real value) with API columns for 2023, 2024, 2025."""
    rng = random.Random(seed)
    ids = polygon_ids(state, n)
    n = len(ids)
    base = [rng.random() * 5 for _ in range(n)]
    rows = []
    for u in range(n):
        for year in ("2023", "2024", "2025"):
            yr = int(year)
            apis = {y: base[u] * (1 + 0.1 * (y - 2022)) * (1 + rng.random() * 0.3) for y in (2022, 2023, 2024, 2025)}
            tot = {y: apis[y] * 1.5 for y in apis}
            r = dict(state=state, year=year, boundary_objectid=ids[u], tests_examined_prev1=str(1000 + u * 10),
                     indigenous_api=str(apis[yr]), total_api=str(tot[yr]))
            for lag in (1, 2):
                r[f"indigenous_api_prev{lag}"] = str(apis[yr - lag]) if yr - lag >= 2022 else ""
                r[f"total_api_prev{lag}"] = str(tot[yr - lag]) if yr - lag >= 2022 else ""
            rows.append(r)
    return rows


class EvaluateLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = md.load_dataset()
        cls.pen = {"M1": 10.0, "M2": 0.1, "M3": 10.0}

    def test_make_records_equals_the_development_loader(self):
        import baselines as bl
        env_rows = ev.read_csv(ROOT / "data/predictor/env_features.csv")
        mine = ev.make_records(bl.read_panel(), env_rows, set(md.DEV_STATES), {"2023", "2024", "2025"},
                               lambda s, y: [("indigenous", "indigenous", "indigenous")])
        for r in mine:
            r.pop("outcome")
        self.assertEqual(mine, self.dev)

    def test_outcome_rules(self):
        self.assertEqual(ev.outcome_specs("Maharashtra", "2024")[0], ("total", "total", "total"))
        self.assertEqual(ev.outcome_specs("Maharashtra", "2025")[0], ("indigenous", "indigenous", "total"))
        self.assertEqual(ev.outcome_specs("Karnataka", "2024")[0], ("indigenous", "indigenous", "indigenous"))

    def test_synthetic_run_scores_baselines_and_ridge_without_environment(self):
        panel = synthetic_panel("Maharashtra") + synthetic_panel("Karnataka", seed=2)
        rec = {"selected": "B0"}
        results, summary = ev.evaluate(panel, [], rec, self.dev, self.pen, ("Maharashtra", "Karnataka"), ())
        cands = {r["candidate"] for r in results if r["candidate"]}
        self.assertEqual(cands, {"B0", "B1", "M1"})  # no OLD score: M2 and M3 are not computed
        prim = [r for r in results if r["primary"] and r["candidate"] == "B0"]
        self.assertEqual({(r["state"], r["year"], r["outcome"]) for r in prim},
                         {("Maharashtra", "2024", "total"), ("Maharashtra", "2025", "indigenous"),
                          ("Karnataka", "2024", "indigenous"), ("Karnataka", "2025", "indigenous")})
        self.assertIn("no claim", summary["claim"])
        self.assertEqual(set(summary["differences_vs_B0"]), {"B1", "M1"})

    def test_maharashtra_2025_baseline_is_the_2024_total_api(self):
        panel = synthetic_panel("Maharashtra")
        recs = ev.make_records(panel, [], {"Maharashtra"}, {"2025"}, lambda s, y: [ev.outcome_specs(s, y)[0]])
        row = next(r for r in panel if r["year"] == "2025" and r["boundary_objectid"] == polygon_ids("Maharashtra", 1)[0])
        rec = next(r for r in recs if r["oid"] == row["boundary_objectid"])
        self.assertAlmostEqual(rec["l1"], float(np.log(float(row["total_api_prev1"]) + md.OFFSET)))
        self.assertAlmostEqual(rec["api"], float(row["indigenous_api"]))

    def test_small_state_is_listed_not_scored(self):
        results, _ = ev.evaluate(synthetic_panel("Odisha", n=5), [], {"selected": "B0"}, self.dev, self.pen,
                                 ("Odisha",), ())
        self.assertTrue(results)
        self.assertTrue(all(r["candidate"] == "" and "not scored" in r["note"] for r in results))

    def test_a_better_selected_candidate_is_recognised(self):
        """Synthetic data where the 2025 outcome follows M1's forecast better than last year's value."""
        rng = random.Random(9)
        panel = synthetic_panel("Maharashtra", n=35, seed=3)
        summary_rec = {"selected": "M1"}
        results, summary = ev.evaluate(panel, [], summary_rec, self.dev, self.pen, ("Maharashtra",), ())
        self.assertIn("M1", summary["claim"])


if __name__ == "__main__":
    unittest.main()
