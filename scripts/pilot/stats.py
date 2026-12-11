"""District-level statistics for the pilot evaluation (method file, section 5).

All functions take plain sequences of equal length (one value per district).
"""
import numpy as np
from scipy.stats import rankdata

SEED = 20261114
RESAMPLES = 2000


def spearman(x, y):
    """Spearman rank correlation (average ranks). NaN if a side is constant."""
    rx, ry = rankdata(x), rankdata(y)
    if np.ptp(rx) == 0 or np.ptp(ry) == 0:
        return float('nan')
    return float(np.corrcoef(rx, ry)[0, 1])


def partial_spearman(x, y, z):
    """Rank correlation of x and y after removing z (first-order partial)."""
    xy, xz, yz = spearman(x, y), spearman(x, z), spearman(y, z)
    denominator = (1 - xz ** 2) * (1 - yz ** 2)
    if not np.isfinite(xy + xz + yz) or denominator <= 1e-12:
        return float('nan')
    return float((xy - xz * yz) / np.sqrt(denominator))


def resample_indices(n, resamples=RESAMPLES, seed=SEED):
    """The same district resamples for every statistic of one test."""
    return np.random.default_rng(seed).integers(0, n, size=(resamples, n))


def interval(statistic, columns, indices):
    """95% percentile interval of statistic(*columns) over the resamples.

    Returns (low, high, resamples used). A resample with an undefined value
    (for example a constant column) is left out and counted.
    """
    columns = [np.asarray(c, dtype='float64') for c in columns]
    values = np.array([statistic(*(c[row] for c in columns)) for row in indices])
    values = values[np.isfinite(values)]
    if len(values) == 0:
        return float('nan'), float('nan'), 0
    low, high = np.percentile(values, [2.5, 97.5])
    return float(low), float(high), int(len(values))


def quarter_means(score, outcome):
    """Mean outcome of the top and the bottom quarter of districts by score.

    Quarter size = n // 4. Ties in the score are broken by input order (stable sort).
    Returns (top mean, bottom mean, quarter size).
    """
    score, outcome = np.asarray(score, dtype='float64'), np.asarray(outcome, dtype='float64')
    k = len(score) // 4
    order = np.argsort(score, kind='stable')
    return float(outcome[order[-k:]].mean()), float(outcome[order[:k]].mean()), k


def descending_ranks(values):
    """Rank 1 = highest value; ties share the lowest rank number of the tie."""
    return rankdata(-np.asarray(values, dtype='float64'), method='min').astype(int)
