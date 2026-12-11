"""Observation table checks (S02) and NCVBDC malaria parser (MAL-01).

Run: python -m unittest tests/test_observations.py
"""
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/observations"))
import observations as obs  # noqa: E402


def row(**kw):
    base = {f: "" for f in obs.FIELDS}
    base.update(state="S", source_unit_name="A", unit_type="district", disease="malaria",
                period_start="2024-01-01", period_end="2024-12-31",
                case_definition="total (indigenous + imported)", source_id="src",
                cases="5", observation_status="reported",
                indigenous_cases="3", imported_cases="2", total_cases="5", population="10")
    base.update(kw)
    return base


class Checks(unittest.TestCase):
    def test_duplicate_key(self):
        self.assertTrue(obs.check_duplicate_keys([row(), row()]))
        self.assertFalse(obs.check_duplicate_keys([row(), row(source_unit_name="B")]))

    def test_blank_is_missing_not_zero(self):
        self.assertFalse(obs.check_missing_vs_zero([row(cases="", observation_status="missing")]))
        self.assertTrue(obs.check_missing_vs_zero([row(cases="0", observation_status="missing")]))
        self.assertTrue(obs.check_missing_vs_zero([row(cases="", observation_status="reported")]))

    def test_components(self):
        self.assertTrue(obs.check_components([row(total_cases="6")]))

    def test_state_total(self):
        total = row(source_unit_name="S Total", unit_type=obs.TOTAL_TYPE,
                    indigenous_cases="6", imported_cases="4", total_cases="10", population="20")
        good = [row(), row(source_unit_name="B"), total]
        self.assertEqual(obs.check_state_totals(good)[0], [])
        self.assertTrue(obs.check_state_totals([row(), total])[0])
        # a blank unit cell makes the sum unknown; it must not count as 0
        blank = [row(), row(source_unit_name="B", population=""), total]
        self.assertTrue(obs.check_state_totals(blank)[0])

    def test_two_way_join(self):
        no_entry, bad, unused = obs.check_join({"a", "b"}, {"X", "Y"}, {"a": "X", "c": "Z"})
        self.assertEqual((no_entry, bad, unused), (["b"], ["Z"], ["Y"]))


DATA = ROOT / "data/disease-reports/Malaria-Annual-Report-2024 (1).xlsx"
FIVE_STATES = {"Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra"}


@unittest.skipUnless(DATA.exists(), "NCVBDC workbooks are local only (git-ignored)")
class RealMalaria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "parse", ROOT / "scripts/observations/parse_ncvbdc_malaria.py")
        parse = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(parse)
        cls.rows = []
        for year, fname, source_id in parse.SOURCES:
            cls.rows += parse.parse_file(year, fname, source_id)
        cls.rows = [{k: "" if v is None else str(v) for k, v in r.items()} for r in cls.rows]

    def test_twentyone_state_years_pass_all_checks(self):
        # 10 states x 3 years (NEW-OBS added Chhattisgarh and Odisha; NEW-STRETCH added Gujarat, Mizoram and Tripura).
        # The method name keeps its old number.
        found = {(r["state"], r["period_start"][:4]) for r in self.rows}
        self.assertEqual(len(found), 30)
        self.assertEqual(obs.check_duplicate_keys(self.rows), [])
        self.assertEqual(obs.check_missing_vs_zero(self.rows), [])
        self.assertEqual(obs.check_components(self.rows), [])
        self.assertEqual(obs.check_state_totals(self.rows), ([], 30))

    def test_known_2024_totals(self):
        # Five MAL-01 states only: Chhattisgarh and Odisha 2024 are hold-out values (TEAM_PLAN rule 4).
        printed = {r["state"]: int(r["total_cases"]) for r in self.rows
                   if r["unit_type"] == obs.TOTAL_TYPE and r["period_start"] == "2024-01-01"
                   and r["state"] in FIVE_STATES}
        self.assertEqual(printed, {"Maharashtra": 21078, "Madhya Pradesh": 3247,
                                   "Jharkhand": 42352, "Kerala": 954, "Karnataka": 740})

    def test_every_row_has_provenance(self):
        self.assertTrue(all(r["source_sheet"] and r["source_row"] for r in self.rows))


if __name__ == "__main__":
    unittest.main()
