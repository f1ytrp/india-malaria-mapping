"""Map exports (PNG) of the north-east observation layers, in the style of maps/demonstration/.

For Arunachal Pradesh, Assam, Manipur, Meghalaya and Nagaland, years 2023 and 2025, total cases and API: the layer is
styled with the atlas rule (scripts/build_qgis_atlas.py observation_renderer: grey = no data, white = reported 0, then
the class breaks written by the layer builder in maps/interactive/ne/ne-states-malaria-notes.json), titled as in the
atlas, and exported with the page layout of scripts/build_qgis_atlas.py export_maps (A4 landscape, 120 dpi, title, map, legend,
layer note). Writes maps/demonstration/<slug>-malaria-<year>-<total-cases|api>.png. Run with QGIS Python:

  python-qgis-ltr.bat scripts/observations/ne_exports.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts' / 'multi-state'))

from qgis.core import (QgsApplication, QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap,
                       QgsLayoutPoint, QgsLayoutSize, QgsLegendRenderer, QgsLegendStyle, QgsPrintLayout, QgsProject,
                       QgsUnitTypes, QgsVectorLayer)
from qgis.PyQt.QtGui import QFont

GROUPS = {'ne': ('maps/interactive/ne', 'ne-states-malaria-notes.json', 'north-east entry'),
          'older': ('maps/interactive/older', 'older-states-malaria-notes.json', 'older-states entry'),
          'wb': ('maps/interactive/wb', 'wb-malaria-notes.json', 'West Bengal entry'),
          'rest': ('maps/interactive/rest', 'rest-states-malaria-notes.json', 'twelve-states entry'),
          'ap': ('maps/interactive/ap', 'ap-malaria-notes.json', 'Andhra Pradesh entry')}
LAYERS = ROOT / GROUPS['ne'][0]
NOTES_FILE, HANDOFF_ENTRY = GROUPS['ne'][1], GROUPS['ne'][2]
EXPORTS = ROOT / 'maps/demonstration'
YEARS = (2023, 2025)
MEASURES = (('total', 'Total cases (indigenous + imported)', 'total-cases'),
            ('api', 'API, total cases per 1,000 population', 'api'))


def export(project, layer, title, path, above=(), below=(), extent_layer=None, legend_extra=()):
    """Page layout copied from scripts/build_qgis_atlas.py (export_maps)."""
    from osgeo import gdal
    mm = QgsUnitTypes.LayoutMillimeters
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    item = QgsLayoutItemMap(layout)
    item.attemptMove(QgsLayoutPoint(8, 24, mm))
    item.attemptResize(QgsLayoutSize(196, 178, mm))
    item.setLayers([*above, layer, *below])
    item.setCrs(layer.crs())
    item.zoomToExtent((extent_layer or layer).extent())
    item.setScale(item.scale() * 1.06)
    layout.addLayoutItem(item)
    heading = QgsLayoutItemLabel(layout)
    heading.setText(title)
    bold = QFont('DejaVu Sans', 11)
    bold.setBold(True)
    heading.setFont(bold)
    heading.attemptMove(QgsLayoutPoint(8, 6, mm))
    heading.attemptResize(QgsLayoutSize(281, 16, mm))
    layout.addLayoutItem(heading)
    legend = QgsLayoutItemLegend(layout)
    legend.setAutoUpdateModel(False)
    legend.model().rootGroup().clear()
    node = legend.model().rootGroup().addLayer(layer)
    for extra in (*legend_extra, *below):              # e.g. the grey 'not yet mapped' background
        legend.model().rootGroup().addLayer(extra)
    QgsLegendRenderer.setNodeLegendStyle(node, QgsLegendStyle.Hidden)
    legend.setWrapString(', ')
    legend.setTitle('Legend')
    legend.attemptMove(QgsLayoutPoint(208, 24, mm))
    layout.addLayoutItem(legend)
    note = QgsLayoutItemLabel(layout)
    note.setText(layer.abstract() + f'\n\nStatus and limits: docs/planning/HANDOFF_B.md ({HANDOFF_ENTRY}) and the '
                 f'layer notes in {(LAYERS / NOTES_FILE).relative_to(ROOT).as_posix()}. Not yet in the atlas.')
    note.setFont(QFont('DejaVu Sans', 7))
    note.attemptMove(QgsLayoutPoint(208, 110, mm))
    note.attemptResize(QgsLayoutSize(82, 92, mm))
    layout.addLayoutItem(note)
    settings = QgsLayoutExporter.ImageExportSettings()
    settings.dpi = 120
    gdal.PushErrorHandler('CPLQuietErrorHandler')
    result = QgsLayoutExporter(layout).exportToImage(str(path), settings)
    gdal.PopErrorHandler()
    if result != QgsLayoutExporter.Success:
        raise RuntimeError(f'Could not export {path}')


def main():
    app = QgsApplication([], False)
    app.initQgis()
    from build_qgis_atlas import observation_renderer
    project = QgsProject.instance()
    notes = json.loads((LAYERS / NOTES_FILE).read_text(encoding='utf-8'))
    written = []
    for info in notes.values():
        for year in YEARS:
            for measure, label, word in MEASURES:
                spec = info['layers'][str(year)][measure]
                suffix = f' - WARNING: {spec["warning"]}' if spec['warning'] else ''
                title = f'{info["name"]} | Malaria {year} | {label}{suffix}'
                layer = QgsVectorLayer(str(LAYERS / info['file']), title, 'ogr')
                if not layer.isValid() or layer.featureCount() != info['features']:
                    raise ValueError(f'Cannot open {info["file"]}')
                layer.setRenderer(observation_renderer(spec['field'], spec['breaks']))
                extra = [n for n in spec['notes'][2:] if 'Census 2011 population as the rate denominator' in n]
                layer.setAbstract(' '.join([spec['notes'][0], spec['notes'][1], *extra]))
                project.addMapLayer(layer, False)
                path = EXPORTS / f'{info["slug"]}-malaria-{year}-{word}.png'
                export(project, layer, title, path)
                written.append(path)
                print(f'{path.relative_to(ROOT)}: {path.stat().st_size} bytes | {title}')
    project.clear()
    app.exitQgis()
    print(f'{len(written)} exports')


if __name__ == '__main__':
    KEY = sys.argv[1] if len(sys.argv) > 1 else 'ne'
    LAYERS, NOTES_FILE, HANDOFF_ENTRY = ROOT / GROUPS[KEY][0], GROUPS[KEY][1], GROUPS[KEY][2]
    main()
