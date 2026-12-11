"""Regression checks for KER-DATA and KER-MAP. Reads saved outputs only.

Run: /usr/bin/python -I scripts/observations/kerala_checks.py
Source lines for the manual district fixtures are in source_evidence_2024.md.
"""
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kerala_data as data  # noqa: E402
import kerala_layers as layers  # noqa: E402


class DataAndMaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = data.build_data()
        cls.observations = data.read_csv(data.OUT / "observations_2024.csv")
        cls.wide = {r["source_district"]: r for r in data.read_csv(data.OUT / "district_counts_2024.csv")}
        cls.actual = json.loads((data.OUT / layers.GEOJSON).read_text())
        cls.expected = layers.expected_geojson(data.OUT)

    def test_fresh_extraction_equals_all_saved_data(self):
        data.save_or_check(self.outputs, data.OUT, check=True)

    def test_all_draft_values_checked_without_rewriting_original(self):
        comparisons = data.read_csv(data.OUT / "draft_comparison_2024.csv")
        self.assertEqual(len(comparisons), 84)
        self.assertTrue(all(r["check"] == "PASS" and r["draft_value"] == r["pdf_value"] for r in comparisons))
        manifest = json.loads((data.OUT / "manifest_2024.json").read_text())
        self.assertEqual(data.sha256(data.ROOT / data.DRAFT), manifest["inputs_sha256"][data.DRAFT])

    def test_manual_page_fixtures(self):
        # DHS pp. 3, 9, 14: separately read source lines in the evidence file.
        fixtures = {
            "TRIVANDRUM": (3, 2668, 18, 3714, 0, 53, 0, 15, 0),
            "ERNAKULAM": (9, 4823, 23, 8711, 0, 143, 0, 1, 0),
            "WAYANAD": (14, 72, 0, 1855, 3, 10, 0, 1, 1),
        }
        fields = ["source_pdf_page", "dengue_confirmed_cases", "dengue_confirmed_deaths",
                  "dengue_probable_cases", "dengue_probable_deaths", "malaria_cases", "malaria_deaths",
                  "chikungunya_cases", "chikungunya_deaths"]
        for name, values in fixtures.items():
            self.assertEqual(tuple(int(self.wide[name][f]) for f in fields), values)

    def test_blank_is_never_zero_and_unclear_pdf_cells_stop(self):
        self.assertIsNone(data.parse_count(""))
        self.assertIsNone(data.parse_count(None))
        self.assertEqual(data.parse_count("0"), 0)
        for line in ["4 Chikungunya        0", "4 Chikungunya  0      ", "4 Chikungunya - 0"]:
            with self.assertRaises(ValueError):
                data.category_row(line, "Chikungunya")
        self.assertIsNone(layers.rate(None, 1000))
        self.assertIsNone(layers.rate(2, None))
        self.assertIsNone(layers.rate(2, 0))
        self.assertEqual(layers.rate(0, 1000), 0)

    def test_unreported_origin_tests_and_population_stay_blank(self):
        self.assertTrue(all(r[f] == "" for r in self.observations
                            for f in ["source_unit_id", "indigenous_cases", "imported_cases", "tests_examined", "population", "population_unit"]))

    def test_confirmed_and_probable_are_separate_and_only_confirmed_is_mapped(self):
        totals = {r["case_definition"]: int(r["cases"]) for r in self.observations
                  if r["disease"] == "dengue" and r["unit_type"] == "state_total"}
        self.assertEqual(totals, {"confirmed": 20674, "probable": 53536})
        mapped = [f["properties"] for f in self.actual["features"]]
        self.assertEqual(sum(p["dengue_confirmed_cases_2024"] for p in mapped), totals["confirmed"])
        self.assertFalse(any("probable" in key for p in mapped for key in p))

    def test_all_three_malaria_source_totals_remain_distinct(self):
        comparisons = data.read_csv(data.OUT / "malaria_source_comparison_2024.csv")
        totals = {r["dhs_table"]: (int(r["dhs_cases"]), int(r["ncvbdc_cases"]))
                  for r in comparisons if r["unit_type"] == "state_total"}
        self.assertEqual(totals, {"annual_state": (952, 954), "monthly_state": (948, 954)})
        units = [r for r in comparisons if r["unit_type"] == "district"]
        self.assertEqual(sum(int(r["dhs_minus_ncvbdc"]) for r in units), -2)
        self.assertTrue(all(data.MALARIA_NOTE in r["notes"] for r in self.observations if r["disease"] == "malaria"))

    def test_rates_against_independent_arithmetic_and_all_polygon_ids(self):
        populations = {r["boundary_unit_id"]: int(r["population_persons"])
                       for r in data.read_csv(data.OUT / "population_2024.csv") if r["unit_type"] == "district"}
        self.assertEqual(sum(populations.values()), 36648000)
        self.assertEqual(len(self.actual["features"]), 14)
        self.assertEqual({f["id"] for f in self.actual["features"]}, set(populations))
        for feature in self.actual["features"]:
            p = feature["properties"]
            raw = self.wide[p["source_district"]]
            for key in ["dengue_confirmed", "chikungunya"]:
                self.assertEqual(p[f"{key}_cases_2024"], int(raw[f"{key}_cases"]))
                self.assertAlmostEqual(p[f"{key}_per_100000_2024"],
                                       100000 * int(raw[f"{key}_cases"]) / populations[feature["id"]], places=12)

    def reject(self, changed):
        with self.assertRaises(ValueError):
            layers.check_geojson(changed, self.expected, self.observations)

    def test_changed_or_null_map_value_is_rejected(self):
        for value in [None, 9999]:
            changed = copy.deepcopy(self.actual)
            changed["features"][0]["properties"]["dengue_confirmed_cases_2024"] = value
            self.reject(changed)

    def test_swapped_district_counts_fail_even_when_state_total_matches(self):
        changed = copy.deepcopy(self.actual)
        a, b = [f["properties"] for f in changed["features"][:2]]
        field = "dengue_confirmed_cases_2024"
        a[field], b[field] = b[field], a[field]
        self.reject(changed)

    def test_duplicate_district_or_altered_geometry_is_rejected(self):
        changed = copy.deepcopy(self.actual)
        changed["features"][0] = copy.deepcopy(changed["features"][1])
        self.reject(changed)
        changed = copy.deepcopy(self.actual)
        changed["features"][0]["geometry"] = copy.deepcopy(changed["features"][1]["geometry"])
        self.reject(changed)

    def test_changed_rate_is_rejected(self):
        changed = copy.deepcopy(self.actual)
        changed["features"][0]["properties"]["dengue_confirmed_per_100000_2024"] *= 1000
        self.reject(changed)

    def test_changed_source_hash_is_rejected_before_writes(self):
        with patch.object(data, "PDF_HASH", "0" * 64):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                data.build_data()

    def test_existing_different_output_is_preserved(self):
        with tempfile.TemporaryDirectory(prefix="kerala-preserve-") as folder:
            path = Path(folder) / "old.csv"
            path.write_bytes(b"original\n")
            with self.assertRaises(ValueError):
                data.save_or_check({"old.csv": b"changed\n"}, folder)
            self.assertEqual(path.read_bytes(), b"original\n")


class QgisRoundtrip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["QT_QPA_PLATFORMTHEME"] = ""
        os.environ["QT_STYLE_OVERRIDE"] = "Fusion"
        from qgis.core import QgsApplication
        cls.app = QgsApplication([], False)
        cls.app.initQgis()

    @classmethod
    def tearDownClass(cls):
        from qgis.core import QgsProject
        QgsProject.instance().clear()
        cls.app.exitQgis()

    def test_saved_qlr_is_portable_with_only_its_sibling_geojson(self):
        with tempfile.TemporaryDirectory(prefix="kerala-portable-") as folder:
            folder = Path(folder)
            for name in [layers.GEOJSON, layers.QLR]:
                shutil.copy2(data.OUT / name, folder / name)
            layers.check_qlr(folder)

    def test_actual_expression_rules_give_distinct_null_zero_positive_symbols(self):
        from qgis.core import QgsExpression, QgsExpressionContext, QgsFeature, QgsVectorLayer
        layer = QgsVectorLayer("Polygon?crs=EPSG:4326&field=value:double", "fixture", "memory")
        # Keep the owning renderer alive while evaluating its rules.
        style = layers.renderer("value", [1, 3, 5, 15])
        rules = style.rootRule().children()
        for value, color in [(None, "#bdbdbd"), (0, "#ffffff"), (1, "#ffffb2"), (15, "#bd0026")]:
            feature = QgsFeature(layer.fields())
            feature["value"] = value
            context = QgsExpressionContext()
            context.setFeature(feature)
            context.setFields(layer.fields())
            matching = [rule for rule in rules if QgsExpression(rule.filterExpression()).evaluate(context)]
            self.assertEqual(len(matching), 1, value)
            self.assertEqual(matching[0].symbol().color().name(), color)


if __name__ == "__main__":
    unittest.main(verbosity=2)
