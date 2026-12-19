"""Shared satellite-pass and clustering algorithms."""

from itertools import combinations

import numpy as np
import pandas as pd


def segment_passes(prn_data, minimum_elevation_deg=0.0):
    """Split one satellite's samples into contiguous above-mask passes."""
    sorted_data = prn_data.sort_values("UTC Time").reset_index(drop=True)
    passes = []
    current_pass = []

    for _, row in sorted_data.iterrows():
        if row["Elevation (deg)"] > minimum_elevation_deg:
            current_pass.append(row)
        elif current_pass:
            passes.append(pd.DataFrame(current_pass))
            current_pass = []

    if current_pass:
        passes.append(pd.DataFrame(current_pass))

    return passes


def densest_quad_indices(points):
    """Return indices of the four-point group with the smallest spread."""
    if len(points) < 4:
        raise ValueError("At least four points are required")

    best_quad = None
    min_spread = np.inf

    for quad in combinations(range(len(points)), 4):
        quad_points = points[list(quad)]
        center = quad_points.mean(axis=0)
        spread = np.max(np.linalg.norm(quad_points - center, axis=1))

        if spread < min_spread:
            min_spread = spread
            best_quad = quad

    return list(best_quad)
