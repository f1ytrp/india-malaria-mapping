"""KER-MAP: build/check standalone Kerala 2024 observation layers.

The four-layer QLR uses relative paths. It does not edit the shared atlas.
Run --check to reopen the saved QLR and compare every mapped value.
"""
import argparse
from html import escape
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kerala_data as data  # noqa: E402

GEOJSON = "districts_2024.json"  # GeoJSON content; .json is not globally ignored.
QLR = "kerala_2024.qlr"
NOTES = "layer_notes_2024.json"
CHECKS = "layer_checks_2024.csv"
GROUP = "Kerala - DHS observations 2024 (choose one layer)"
SPECS = (
    {"field": "dengue_confirmed_cases_2024", "key": "dengue_confirmed", "measure": "cases",
     "title": "Kerala | Dengue confirmed | 2024 | reported cases (DHS)", "breaks": [500, 1000, 2500, 5000]},
    {"field": "chikungunya_cases_2024", "key": "chikungunya", "measure": "cases",
     "title": "Kerala | Chikungunya | 2024 | reported cases (DHS)", "breaks": [1, 3, 5, 15]},
    {"field": "dengue_confirmed_per_100000_2024", "key": "dengue_confirmed", "measure": "rate",
     "title": "Kerala | Dengue confirmed | 2024 | cases per 100,000 (NCVBDC population)", "breaks": [20, 40, 80, 160]},
    {"field": "chikungunya_per_100000_2024", "key": "chikungunya", "measure": "rate",
     "title": "Kerala | Chikungunya | 2024 | cases per 100,000 (NCVBDC population)", "breaks": [0.05, 0.1, 0.2, 0.5]},
)


def rate(cases, population):
    """Missing numerator/denominator remains null; a reported zero remains 0."""
    if cases is None or population is None or population <= 0:
        return None
    return cases / population * 100000


def expected_geojson(out_dir):
    rows = data.read_csv(out_dir / "district_counts_2024.csv")
    populations = {r["boundary_unit_id"]: r for r in data.read_csv(out_dir / "population_2024.csv")
                   if r["unit_type"] == "district"}
    boundary = data.load_boundary()
    by_id = {r["boundary_unit_id"]: r for r in rows}
    if len(rows) != 14 or len(by_id) != 14 or set(by_id) != set(boundary.objectid) or set(populations) != set(by_id):
        raise ValueError("Layer input join must have exactly the same 14 district ids")
    from shapely.geometry import mapping
    features = []
    for _, polygon in boundary.sort_values("objectid").iterrows():
        bid = polygon.objectid
        row, population = by_id[bid], populations[bid]
        persons = data.parse_count(population["population_persons"])
        properties = {
            "boundary_unit_id": bid, "district": polygon.distname,
            "source_district": row["source_district"], "year": 2024,
            "period_start": "2024-01-01", "period_end": "2024-12-31",
            "source_id": data.SOURCE_ID, "source_file": data.PDF,
            "source_page": int(row["source_printed_page"]), "source_sha256": data.PDF_HASH,
            "population_persons_2024": persons, "population_source_id": population["source_id"],
            "population_source_file": population["source_file"],
            "population_source_pdf_page": int(population["source_pdf_page_index"]),
            "population_source_sha256": population["source_sha256"],
            "notes": "Confirmed dengue only. Probable dengue is retained in the tables and excluded from these maps. " + data.RATE_NOTE,
        }
        for key in ["dengue_confirmed", "chikungunya"]:
            cases = data.parse_count(row[f"{key}_cases"])
            properties[f"{key}_cases_2024"] = cases
            properties[f"{key}_deaths_2024"] = data.parse_count(row[f"{key}_deaths"])
            properties[f"{key}_per_100000_2024"] = rate(cases, persons)
        features.append({"type": "Feature", "id": bid, "properties": properties,
                         "geometry": mapping(polygon.geometry)})
    return {"type": "FeatureCollection", "name": "kerala_dhs_2024", "features": features}


def layer_notes():
    return {"file": GEOJSON, "qlr": QLR, "features": 14, "year": 2024,
            "source_id": data.SOURCE_ID, "source_file": data.PDF, "source_sha256": data.PDF_HASH,
            "notes": ["Annual district observations for January-December 2024. Each district matches one local polygon.",
                      "Dengue uses confirmed cases only. Probable cases stay separate in observations_2024.csv.",
                      "The chikungunya district category is reported as Chikungunya; the monthly header is Con:CG. No test method is stated.",
                      data.RATE_NOTE, "Rate = reported cases / population in persons * 100,000. Rates are not suitability scores.",
                      "Grey = missing; white = reported zero. Class limits are fixed per measure, not comparable between diseases.",
                      "Boundary vintage is mixed. Kerala has 14 matching districts. Census 2011 population fields are not used.",
                      data.MALARIA_NOTE + " Use the existing NCVBDC malaria layers from MAL-MAP; this QLR adds no malaria layer.",
                      "In the atlas this group sits below Kerala malaria. It is off by default; choose one layer."],
            "layers": list(SPECS)}


def renderer(field, breaks):
    from qgis.core import QgsFillSymbol, QgsRuleBasedRenderer
    root = QgsRuleBasedRenderer.Rule(None)

    def add(expression, color, label):
        symbol = QgsFillSymbol.createSimple({"color": color, "outline_color": "#666666", "outline_width": "0.18"})
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, label))

    add(f'"{field}" IS NULL', "#bdbdbd", "No data (missing)")
    add(f'"{field}" = 0', "#ffffff", "0 (reported zero)")
    low = 0
    for high, color in zip(breaks, ["#ffffb2", "#fecc5c", "#fd8d3c", "#bd0026"]):
        add(f'"{field}" > {low:g} AND "{field}" <= {high:g}', color, f"above {low:g} to {high:g}")
        low = high
    return QgsRuleBasedRenderer(root)


def make_qlr(out_dir):
    from qgis.core import Qgis, QgsLayerDefinition, QgsLayerNotesUtils, QgsProject, QgsVectorLayer
    project = QgsProject.instance()
    project.clear()
    group = project.layerTreeRoot().addGroup(GROUP)
    notes = layer_notes()
    for spec in SPECS:
        layer = QgsVectorLayer(str(out_dir / GEOJSON), spec["title"], "ogr")
        if not layer.isValid() or layer.featureCount() != 14:
            raise ValueError(f"Cannot load Kerala GeoJSON: {spec['field']}")
        layer.setRenderer(renderer(spec["field"], spec["breaks"]))
        layer.setDisplayExpression('"district"')
        metadata = layer.metadata()
        metadata.setTitle(spec["title"])
        metadata.setAbstract(" ".join(notes["notes"]))
        layer.setMetadata(metadata)
        QgsLayerNotesUtils.setLayerNotes(layer, "".join(f"<p>{escape(note)}</p>" for note in notes["notes"]))
        field = spec["field"]
        cases = spec["key"] + "_cases_2024"
        layer.setMapTipTemplate(
            '<b>[% "district" %]</b> - Kerala, DHS 2024<br>'
            f'{escape(spec["title"])}: [% coalesce("{field}", \'no data\') %]<br>'
            f'Reported cases: [% coalesce("{cases}", \'no data\') %]<br>'
            'Population, NCVBDC 2024 (persons): [% coalesce("population_persons_2024", \'no data\') %]<br>'
            'DHS printed page: [% "source_page" %]; NCVBDC PDF page index 5.<br>'
            'Confirmed dengue only; probable dengue is separate.'
        )
        project.addMapLayer(layer, False)
        group.addLayer(layer)
    group.setIsMutuallyExclusive(True, 0)
    group.setItemVisibilityChecked(False)
    group.setExpanded(True)
    okay, error = QgsLayerDefinition.exportLayerDefinition(str(out_dir / QLR), [group], Qgis.FilePathType.Relative)
    if not okay:
        raise ValueError(f"Cannot export QLR: {error}")
    project.clear()


def check_geojson(actual, expected, observations):
    """Verify values and geometry by id, not just state sums."""
    # Normalise tuples from shapely to the JSON array representation.
    expected = json.loads(json.dumps(expected))
    if actual != expected:
        raise ValueError("Saved GeoJSON differs from checked district values, rates, geometry or provenance")
    features = actual["features"]
    totals = {r["case_definition"]: int(r["cases"]) for r in observations if r["unit_type"] == "state_total"}
    results = []
    for spec in SPECS:
        field = spec["field"]
        cases_field = f"{spec['key']}_cases_2024"
        denominator_sum = 0
        count_sum = 0
        missing = 0
        for feature in features:
            properties = feature["properties"]
            numerator, denominator, value = properties[cases_field], properties["population_persons_2024"], properties[field]
            if numerator is None:
                missing += 1
            else:
                count_sum += numerator
            if denominator is not None:
                denominator_sum += denominator
            if spec["measure"] == "rate":
                expected_rate = rate(numerator, denominator)
                if ((value is None) != (expected_rate is None) or
                        (value is not None and not math.isclose(value, expected_rate, rel_tol=1e-12))):
                    raise ValueError(f"Rate formula failed: {properties['district']}/{field}")
            if value is not None and (not math.isfinite(value) or value < 0 or value > spec["breaks"][-1]):
                raise ValueError(f"Value outside the renderer classes: {field}/{value}")
        printed = totals["confirmed" if spec["key"] == "dengue_confirmed" else "reported (monthly header: Con:CG)"]
        if missing or count_sum != printed:
            raise ValueError(f"Layer cases differ from the DHS annual total: {field}")
        results.append({"state": "Kerala", "year": "2024", "field": field,
                        "features": "14", "mapped_cases": str(count_sum), "printed_cases": str(printed),
                        "unallocated_cases": "0", "missing_polygons": str(missing),
                        "population_persons": str(denominator_sum), "rate_scale": "100000" if spec["measure"] == "rate" else "",
                        "check": "PASS"})
    return results


def check_qlr(out_dir, preview_dir=None):
    from qgis.PyQt.QtCore import QSize
    from qgis.PyQt.QtGui import QColor
    from qgis.core import (QgsLayerDefinition, QgsLayerNotesUtils, QgsMapRendererSequentialJob,
                           QgsMapSettings, QgsProject, QgsReferencedRectangle)
    xml = ET.parse(out_dir / QLR).getroot()
    sources = [e.text for e in xml.findall("./maplayers/maplayer/datasource")]
    if len(sources) != 4 or any(source != "./" + GEOJSON for source in sources):
        raise ValueError(f"QLR must use four relative sibling data paths: {sources}")
    project = QgsProject.instance()
    project.clear()
    okay, error = QgsLayerDefinition.loadLayerDefinition(str(out_dir / QLR), project, project.layerTreeRoot())
    if not okay:
        raise ValueError(f"Cannot import saved QLR: {error}")
    group = project.layerTreeRoot().findGroup(GROUP)
    if (group is None or group.itemVisibilityChecked() or not group.isMutuallyExclusive()
            or len(group.findLayers()) != 4 or len(project.mapLayers()) != 4):
        raise ValueError("QLR group, layer count or default visibility failed")
    by_name = {layer.name(): layer for layer in project.mapLayers().values()}
    actual = json.loads((out_dir / GEOJSON).read_text())
    expected = {f["properties"]["boundary_unit_id"]: f["properties"] for f in actual["features"]}
    for spec in SPECS:
        layer = by_name.get(spec["title"])
        if layer is None or not layer.isValid() or layer.featureCount() != 14 or layer.crs().authid() != "EPSG:4326":
            raise ValueError(f"Reopened QGIS layer failed: {spec['title']}")
        for feature in layer.getFeatures():
            bid = str(feature["boundary_unit_id"])
            if feature[spec["field"]] != expected[bid][spec["field"]]:
                raise ValueError(f"QGIS feature value differs: {bid}/{spec['field']}")
        rules = layer.renderer().rootRule().children()
        if len(rules) != 6 or rules[0].filterExpression() != f'"{spec["field"]}" IS NULL' or rules[1].symbol().color().name() != "#ffffff":
            raise ValueError("Missing and reported-zero renderer rules failed")
        notes = QgsLayerNotesUtils.layerNotes(layer)
        if data.RATE_NOTE not in notes or "Probable cases stay separate" not in notes:
            raise ValueError("QLR source/denominator notes missing")
        if preview_dir is not None:
            preview_dir.mkdir(parents=True, exist_ok=True)
            settings = QgsMapSettings()
            settings.setLayers([layer])
            settings.setDestinationCrs(layer.crs())
            extent = layer.extent()
            extent.scale(1.05)
            settings.setExtent(extent)
            settings.setOutputSize(QSize(700, 900))
            settings.setBackgroundColor(QColor("#ffffff"))
            job = QgsMapRendererSequentialJob(settings)
            job.start()
            job.waitForFinished()
            if not job.renderedImage().save(str(preview_dir / f"{spec['field']}.png")):
                raise ValueError("QGIS preview render failed")
    # Reopen a new saved project as well as the QLR. This checks source paths
    # after the imported layers pass through QGIS project serialization.
    first = by_name[SPECS[0]["title"]]
    project.setCrs(first.crs())
    project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(first.extent(), first.crs()))
    with tempfile.TemporaryDirectory(prefix="kerala-qgis-") as folder:
        project_path = Path(folder) / "reopen.qgs"
        if not project.write(str(project_path)):
            raise ValueError("QGIS temporary project write failed")
        project.clear()
        if not project.read(str(project_path)) or len(project.mapLayers()) != 4 or not all(l.isValid() for l in project.mapLayers().values()):
            raise ValueError("Fresh QGIS project reopen failed")
    project.clear()


def run(out_dir, check=False, preview_dir=None):
    out_dir = Path(out_dir).resolve()
    # Re-read the original pages before using the saved tables.
    data.save_or_check(data.build_data(), out_dir, check=True)
    expected = expected_geojson(out_dir)
    derived = {
        GEOJSON: (json.dumps(expected, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode(),
        NOTES: (json.dumps(layer_notes(), indent=2, ensure_ascii=False) + "\n").encode(),
    }
    if not check and (out_dir / QLR).exists():
        raise ValueError("QLR already exists. Use --check or a fresh --output-dir to preserve it.")
    data.save_or_check(derived, out_dir, check)
    actual = json.loads((out_dir / GEOJSON).read_text())
    results = check_geojson(actual, expected, data.read_csv(out_dir / "observations_2024.csv"))
    # This is a headless exporter. Do not inherit the desktop Wayland/GTK
    # platform settings: they require a display and can abort in a headless run.
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QPA_PLATFORMTHEME"] = ""
    os.environ["QT_STYLE_OVERRIDE"] = "Fusion"
    from qgis.core import QgsApplication
    app = QgsApplication([], False)
    app.initQgis()
    try:
        if not check:
            make_qlr(out_dir)
        check_qlr(out_dir, preview_dir)
    finally:
        app.exitQgis()
    data.save_or_check({CHECKS: data.csv_bytes(results)}, out_dir, check)
    print("PASS: 4 layers; all 14 district values and geometries; count totals; rate formulas; "
          "distinct null/zero rules; relative QLR paths; fresh QGIS import and project reopen")
    print(f"{'Checked' if check else 'Wrote'} {GEOJSON}, {QLR}, {NOTES}, {CHECKS} in {out_dir}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=data.OUT)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--preview-dir", type=Path, help="Optional QGIS render folder (outside the atlas)")
    args = parser.parse_args()
    try:
        run(args.output_dir, args.check, args.preview_dir)
    except (ValueError, OSError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
