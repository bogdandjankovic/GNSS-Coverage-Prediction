"""Shared coordinate transformations."""

import math

import numpy as np


def graph_to_plane(az_deg, zen_deg):
    """Convert sky-plot polar coordinates to normalized planar coordinates."""
    radius = zen_deg / 90.0
    azimuth = math.radians(az_deg)
    return radius * math.cos(azimuth), radius * math.sin(azimuth)


def apply_homography(matrix, x, y):
    """Apply a 3x3 projective transform to a two-dimensional point."""
    point = np.array([x, y, 1.0])
    mapped = matrix @ point
    denominator = mapped[2]

    if not np.isfinite(denominator) or abs(denominator) < 1e-9:
        raise ValueError("Homography result is singular")

    mapped = mapped / denominator
    if not np.isfinite(mapped).all():
        raise ValueError("Homography produced non-finite coordinates")

    return mapped[0], mapped[1]
