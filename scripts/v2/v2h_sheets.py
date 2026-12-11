"""Draw one V2-H map sheet per state (2022-2025) from checked V2-H runs, plus one PDF."""
import argparse
from pathlib import Path

import numpy as np

from scripts.pilot import core
from scripts.v2 import inputs, reference
from scripts.v2.select import v2h_path

STATES = ('MadhyaPradesh', 'Jharkhand', 'Maharashtra', 'Karnataka', 'Kerala')
LABEL = 'V2-H habitat (selected on Madhya Pradesh + Jharkhand 2022–2023; hold-out not opened)'
NOTE = 'Environmental suitability = climate index x max(forest-stream, built-up). No outcome used.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New directory for the sheets')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    from matplotlib.backends.backend_pdf import PdfPages
    with PdfPages(out / 'v2h-malaria-suitability-maps.pdf') as pdf:
        for state in STATES:
            maps, grid = {}, None
            for year in reference.YEARS:
                ds = core.open_raster(v2h_path(state, year))
                grid = grid or core.Grid(ds)
                if not grid.same_as(ds):
                    raise ValueError(f'{state} {year}: grid differs between years')
                maps[year] = core.to_float(ds.GetRasterBand(1).ReadAsArray(), ds.GetRasterBand(1))
            name = inputs.STATES[state][0]
            zone, _ = core.zones(grid, inputs.BOUNDARY, 'objectid', 'distname', f"statename = '{name}'")
            for year, score in maps.items():
                score[zone == 0] = np.nan          # show the state only
            sheet = reference.map_sheet(name, grid, zone, maps, LABEL, NOTE)
            sheet.savefig(out / f'{state}-v2h-malaria-suitability.png', dpi=180)
            pdf.savefig(sheet)
            print(state, 'sheet written', flush=True)
    print(out)


if __name__ == '__main__':
    main()
