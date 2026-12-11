"""Check real imports using the same Python interpreter as the model."""
from importlib import import_module
from pathlib import Path
import os
import sys


def main(backend='qgis'):
    cache = Path(__file__).resolve().parents[1] / '.cache' / 'matplotlib'
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault('MPLCONFIGDIR', str(cache))
    # QGIS Processing is installed as a plugin, outside normal site-packages.
    for location in ('/usr/share/qgis/python', '/usr/share/qgis/python/plugins'):
        if Path(location).is_dir():
            sys.path.insert(0, location)
    failed = []
    print(f'Python: {sys.executable} ({sys.version.split()[0]})')
    names = ['numpy', 'pandas', 'scipy', 'openpyxl', 'geopandas', 'matplotlib', 'osgeo.gdal']
    if backend == 'qgis':
        names.extend(['qgis.core', 'qgis.analysis', 'processing'])
    for name in names:
        try:
            module = import_module(name)
            print(f'OK      {name}: {getattr(module, "__version__", "imported")}')
        except Exception as exc:
            failed.append(name)
            status = 'MISSING' if isinstance(exc, ModuleNotFoundError) else 'BROKEN'
            print(f'{status} {name}: {exc}')
    if failed:
        print('\nRun bash scripts/install_arch.sh in your normal desktop terminal.')
        return 1
    print('\nRuntime imports: OK. Raster processing has not been tested by this check.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
