"""Check selected local path regressions without importing QGIS or scientific libraries."""
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile
import ast
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
errors = []
config = (ROOT / 'scripts/multi-state/state_config.py').read_text()
if 'C:\\Users\\' in config:
    errors.append('state_config.py still points to the old Windows location')
for project in (ROOT / 'states/Uttar Pradesh/qgis-projects').glob('*.qgz'):
    with ZipFile(project) as archive:
        xml = ET.fromstring(archive.read(next(n for n in archive.namelist() if n.endswith('.qgs'))))
    for node in xml.findall('.//projectlayers/maplayer/datasource'):
        source = node.text or ''
        path = unquote(source.split('|', 1)[0].split('?', 1)[0].removeprefix('file:'))
        if not (project.parent / path).is_file():
            errors.append(f'{project.name}: {source}')
for p in (ROOT / 'scripts').rglob('*.py'):
    try:
        ast.parse(p.read_bytes(), filename=str(p))
    except SyntaxError as exc:
        errors.append(f'{p}: {exc}')
if errors:
    print('\n'.join(errors)); raise SystemExit(1)
print('Selected configuration, UP QGIS layer paths and Python syntax: OK')
