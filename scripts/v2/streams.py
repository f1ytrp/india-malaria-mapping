"""Fine-grid stream proximity and independent distance checks (method §6)."""
import math

import numpy as np
from pyproj import Geod
from scipy.ndimage import distance_transform_edt

from scripts.v2.inputs import HYDRO, SUBDIVISIONS, check_values, read_values

THRESHOLDS = (10, 1)
CAP = 1000
BAND_HEIGHT = 0.25
OVERLAP = 1200
WGS84 = Geod(ellps='WGS84')
SEED = 20261116
GEODESIC_SAMPLES = 1000


def band_spacing(step, latitude):
    """WGS84 centre-to-centre spacing in metres for one latitude band."""
    offset = step / 2
    _, _, north = WGS84.inv(0, latitude - offset, 0, latitude + offset)
    _, _, east = WGS84.inv(-offset, latitude, offset, latitude)
    return north, east


def inspect_hydro(band, inside, report):
    """Count missing subcells before any transform or aggregation."""
    complete = np.zeros_like(inside)
    name, limits = next(iter(HYDRO.items()))
    for start in range(0, inside.shape[0], 32):
        stripe = inside[start:start + 32]
        area = read_values(band, 0, start * SUBDIVISIONS, band.XSize,
                           len(stripe) * SUBDIVISIONS)
        missing = check_values(area, stripe, name, limits, report, SUBDIVISIONS)
        complete[start:start + len(stripe)] = missing == 0
    return complete


def sample_fine(inside):
    """Random fine-cell centres from the 1 km state footprint."""
    coarse = np.flatnonzero(inside)
    per_cell = SUBDIVISIONS ** 2
    rng = np.random.default_rng(SEED)
    cells = rng.choice(len(coarse) * per_cell, size=GEODESIC_SAMPLES, replace=False)
    index, fine = np.divmod(cells, per_cell)
    rows, cols = np.divmod(coarse[index], inside.shape[1])
    return rows * SUBDIVISIONS + fine // SUBDIVISIONS, cols * SUBDIVISIONS + fine % SUBDIVISIONS


def stream_layers(band, grid, complete, sample_rows, sample_cols):
    """Transform overlapping latitude bands and sum proximity before the 1 km mean."""
    step = grid.gt[1] / SUBDIVISIONS
    latitude = grid.gt[3] - (np.arange(band.YSize) + 0.5) * step
    band_index = np.floor(latitude / BAND_HEIGHT).astype(int)
    edges = np.r_[0, np.flatnonzero(np.diff(band_index)) + 1, band.YSize]
    layers = {limit: np.zeros(complete.shape) for limit in THRESHOLDS}
    sampled = {limit: np.full(sample_rows.shape, np.inf) for limit in THRESHOLDS}
    for first, last in zip(edges[:-1], edges[1:]):
        centre = (band_index[first] + 0.5) * BAND_HEIGHT
        dy, dx = band_spacing(step, centre)
        overlap_rows = math.ceil(OVERLAP / dy)
        top = max(0, first - overlap_rows)
        bottom = min(band.YSize, last + overlap_rows)
        area = read_values(band, 0, top, band.XSize, bottom - top)
        samples = (first <= sample_rows) & (sample_rows < last)
        coarse_rows = np.arange(first, last) // SUBDIVISIONS
        starts = np.r_[0, np.flatnonzero(np.diff(coarse_rows)) + 1]
        for limit in THRESHOLDS:
            streams = area >= limit
            if not streams.any():
                continue
            distances = distance_transform_edt(~streams, sampling=(dy, dx))
            sampled[limit][samples] = distances[sample_rows[samples] - top, sample_cols[samples]]
            core = distances[first - top:last - top]
            proximity = np.maximum(0, 1 - core / CAP)
            column_sums = proximity.reshape(last - first, -1, SUBDIVISIONS).sum(axis=2)
            layers[limit][coarse_rows[0]:coarse_rows[-1] + 1] += np.add.reduceat(
                column_sums, starts, axis=0)
    for layer in layers.values():
        layer /= SUBDIVISIONS ** 2
        layer[~complete] = np.nan
    return layers, sampled


def local_window(band, grid, row, col, size):
    """A square fine-grid window large enough to include all streams within 1 km."""
    step = grid.gt[1] / SUBDIVISIONS
    max_lat = max(abs(grid.gt[3]), abs(grid.gt[3] - grid.height * grid.gt[1]))
    # 110 km per degree is below the local WGS84 meridional scale.
    pad = math.ceil(OVERLAP / (step * 110_000 * math.cos(math.radians(max_lat))))
    top, left = max(0, row - pad), max(0, col - pad)
    height = min(band.YSize, row + size + pad) - top
    width = min(band.XSize, col + size + pad) - left
    return top, left, read_values(band, left, top, width, height)


def geodesic_check(band, grid, rows, cols, sampled, report):
    """Brute-force the closest WGS84 stream centre, independent of the EDT."""
    step = grid.gt[1] / SUBDIVISIONS
    reference = {limit: np.full(len(rows), np.inf) for limit in THRESHOLDS}
    for i, (row, col) in enumerate(zip(rows, cols)):
        top, left, area = local_window(band, grid, int(row), int(col), 1)
        rr, cc = np.where(area >= min(THRESHOLDS))
        if not rr.size:
            continue
        lon = grid.gt[0] + (col + 0.5) * step
        lat = grid.gt[3] - (row + 0.5) * step
        _, _, metres = WGS84.inv(
            np.full(rr.shape, lon), np.full(rr.shape, lat),
            grid.gt[0] + (left + cc + 0.5) * step,
            grid.gt[3] - (top + rr + 0.5) * step)
        for limit in THRESHOLDS:
            reference[limit][i] = metres[area[rr, cc] >= limit].min(initial=np.inf)

    for limit in THRESHOLDS:
        actual, expected = sampled[limit], reference[limit]
        near = expected <= CAP
        raw_error = np.zeros(len(rows))
        raw_error[near] = np.abs(actual[near] - expected[near])
        clipped_error = np.abs(np.minimum(actual, CAP) - np.minimum(expected, CAP))
        errors = np.maximum(raw_error, clipped_error)
        worst = errors.argmax()
        report[str(limit)] = {
            'random_fine_cells': len(rows), 'seed': SEED,
            'reference_within_1000m': int(near.sum()),
            'max_error_within_1000m': float(raw_error.max()) if near.any() else None,
            'max_error_after_capping_at_1000m': float(clipped_error.max()),
            'cells_over_tolerance': int((errors > 5).sum()),
            'worst_cell': {
                'row': int(rows[worst]), 'column': int(cols[worst]),
                'latitude': float(grid.gt[3] - (rows[worst] + 0.5) * step),
                'longitude': float(grid.gt[0] + (cols[worst] + 0.5) * step),
                'edt_m': float(actual[worst]) if np.isfinite(actual[worst]) else None,
                'geodesic_m': float(expected[worst]) if np.isfinite(expected[worst]) else None,
            },
            'tolerance_m': 5,
            'pass': bool(errors[worst] <= 5),
        }
    if not all(check['pass'] for check in report.values()):
        raise ValueError('Stream distances exceed the approved 5 m geodesic check. See checks.json.')


def direct_proximity(area, top, left, grid, row, col, limit):
    """Independent nearest-centre calculation for all 144 subcells of one cell."""
    sr, sc = np.where(area >= limit)
    if not sr.size:
        return 0.0
    sr, sc = sr + top, sc + left
    step = grid.gt[1] / SUBDIVISIONS
    total = 0.0
    for r in range(row, row + SUBDIVISIONS):
        latitude = grid.gt[3] - (r + 0.5) * step
        centre = (math.floor(latitude / 0.25) + 0.5) * 0.25
        # Independent WGS84 radii of curvature at the band centre.
        phi = math.radians(centre)
        eccentricity_squared = 6.6943799901413165e-3
        q = 1 - eccentricity_squared * math.sin(phi) ** 2
        dy = math.radians(step) * 6_378_137 * (1 - eccentricity_squared) / q ** 1.5
        dx = math.radians(step) * 6_378_137 * math.cos(phi) / math.sqrt(q)
        north_sq = ((r - sr) * dy) ** 2
        for c in range(col, col + SUBDIVISIONS):
            distance = math.sqrt(np.min(north_sq + ((c - sc) * dx) ** 2))
            total += max(0, 1 - distance / 1000)
    return total / SUBDIVISIONS ** 2
