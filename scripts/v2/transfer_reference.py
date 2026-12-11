"""B9 (NEW-MODEL): frozen version 1 (Jharkhand OLD) maps for Odisha and Chhattisgarh.

Calls the frozen builder scripts/v2/reference.py (build_state, map_sheet) without any change: same criteria,
functions, weights, grid rule, NoData rule and checks as the Maharashtra, Karnataka and Kerala maps.
Uses environmental exports and district boundaries only; no case data.

  python -m scripts.v2.transfer_reference --out runs/b9-v1-<stamp>
"""
import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from osgeo import gdal

from scripts.v2 import reference

STATES = ('Odisha', 'Chhattisgarh')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New directory for the state maps and checks')
    args = parser.parse_args()
    output = args.out.resolve()
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    gdal.SetCacheMax(128 * 1024 ** 2)
    with TemporaryDirectory(prefix=f'.{output.name}-', dir=output.parent) as temp:
        stage = Path(temp)
        for state in STATES:
            directory = stage / state
            directory.mkdir()
            sheet = reference.map_sheet(*reference.build_state(state, list(reference.YEARS), directory))
            sheet.savefig(directory / f'{state}-malaria-suitability.png', dpi=180)
            sheet.clear()
        os.rename(stage, output)
    print(f'Maps and checks: {output}')


if __name__ == '__main__':
    main()
