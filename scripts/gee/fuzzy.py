"""Old-method fuzzy membership functions, copied from the method reports.

Source: docs/reports/Malaria_UP_Full_Guide_v2.docx (GEE code) and
docs/reports/GEE_Methodology (1).docx. Do not change these: they define the
OLD method (DECISIONS D6). Corrected-method functions belong to S04B.
"""
import numpy as np


def trapezoid(x, a, b, c, d):
    """0 below a; rises a..b; 1 for b..c; falls c..d; 0 above d."""
    x = np.asarray(x, dtype="float64")
    y = np.zeros_like(x)
    y = np.where((x >= a) & (x < b), (x - a) / (b - a), y)
    y = np.where((x >= b) & (x <= c), 1.0, y)
    y = np.where((x > c) & (x <= d), (d - x) / (d - c), y)
    return np.where(np.isnan(x), np.nan, y)


def linear(x, lo, hi):
    """0 at lo, 1 at hi, clamped."""
    return np.clip((np.asarray(x, dtype="float64") - lo) / (hi - lo), 0, 1)


def rain(mm):
    return trapezoid(mm, 500, 1000, 2500, 3500)


def rain_linear(mm):
    """Found from the stored Bihar 2023 layer (S04A round 1), not documented:
    June-September CHIRPS sum, linear 0 at 0 mm, 1 at 1500 mm."""
    return linear(mm, 0, 1500)


def lst(celsius):
    return trapezoid(celsius, 18, 22, 30, 35)


def ndvi(v):
    return linear(v, 0.1, 0.7)


def ndmi(v):
    return linear(v, -1, 1)


def distance(metres, cap=5000.0):
    """1 at the water, 0 at `cap` metres and beyond."""
    return np.clip(1 - np.asarray(metres, dtype="float64") / cap, 0, 1)


def elevation(metres):
    """1 at or below 100 m, 0 at or above 800 m."""
    return np.clip(1 - (np.asarray(metres, dtype="float64") - 100) / 700, 0, 1)


def population(persons_per_cell):
    """Persons per 100 m cell / 2000 (the old method: not persons per km2)."""
    return np.clip(np.asarray(persons_per_cell, dtype="float64") / 2000, 0, 1)


def identity(v):
    return np.asarray(v, dtype="float64")
