"""
visibility.py

Computes GPS satellite visibility (elevation-angle based) over a grid of
points on Earth's surface. Used to generate the coverage heatmap shown by
launch_heatmap.py.

Coordinate convention: standard ECEF, Earth-centered, Z along the polar axis:
    x = R * cos(lat) * cos(lon)
    y = R * cos(lat) * sin(lon)
    z = R * sin(lat)

Place this file at:
    website/python/leosatnet/visibility.py
"""
import numpy as np

EARTH_RADIUS_M = 6371000.0


def latlon_to_ecef(lat_deg, lon_deg, radius=EARTH_RADIUS_M):
    """Convert arrays (or scalars) of lat/lon in degrees to ECEF meters."""
    lat_rad = np.radians(lat_deg)
    lon_rad = np.radians(lon_deg)
    x = radius * np.cos(lat_rad) * np.cos(lon_rad)
    y = radius * np.cos(lat_rad) * np.sin(lon_rad)
    z = radius * np.sin(lat_rad)
    return np.stack([x, y, z], axis=-1)


def _grid_points(lat_step_deg=2.0, lon_step_deg=2.0):
    lats = np.arange(-90, 90 + 1e-6, lat_step_deg)
    lons = np.arange(-180, 180, lon_step_deg)
    lon_grid, lat_grid = np.meshgrid(lons, lats)
    lat_flat = lat_grid.ravel()
    lon_flat = lon_grid.ravel()
    obs_ecef = latlon_to_ecef(lat_flat, lon_flat)
    return lat_flat, lon_flat, obs_ecef


def compute_visibility_grid(gps_ecef, lat_step_deg=2.0, lon_step_deg=2.0,
                             elevation_mask_deg=15.0):
    """
    Count, for each point on a lat/lon grid over Earth's surface, how many
    GPS satellites are above the given elevation mask.

    Args:
        gps_ecef: (N, 3) array-like of GPS satellite ECEF positions (meters).
        lat_step_deg / lon_step_deg: grid resolution.
        elevation_mask_deg: minimum elevation angle to count as "visible".

    Returns:
        list of dicts: [{"lat": float, "lon": float, "count": int}, ...]
    """
    gps_ecef = np.asarray(gps_ecef, dtype=np.float64)
    if gps_ecef.ndim != 2 or gps_ecef.shape[1] != 3:
        raise ValueError("gps_ecef must have shape (N, 3)")

    lat_flat, lon_flat, obs_ecef = _grid_points(lat_step_deg, lon_step_deg)

    # Local "up" (zenith) direction at each observer point.
    up = obs_ecef / np.linalg.norm(obs_ecef, axis=1, keepdims=True)  # (M, 3)

    # Vector from every observer to every satellite: (M, N, 3)
    d = gps_ecef[np.newaxis, :, :] - obs_ecef[:, np.newaxis, :]
    d_norm = np.linalg.norm(d, axis=2, keepdims=True)
    d_norm[d_norm == 0] = 1.0  # guard against div-by-zero (shouldn't happen)
    d_unit = d / d_norm

    # sin(elevation) = dot(direction_to_satellite, local_up)
    sin_elev = np.einsum('mnk,mk->mn', d_unit, up)
    elev_deg = np.degrees(np.arcsin(np.clip(sin_elev, -1.0, 1.0)))

    visible = elev_deg > elevation_mask_deg
    counts = visible.sum(axis=1)

    return [
        {"lat": float(lat), "lon": float(lon), "count": int(count)}
        for lat, lon, count in zip(lat_flat, lon_flat, counts)
    ]