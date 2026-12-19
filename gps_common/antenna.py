"""Shared spherical geometry and antenna plotting helpers."""

import numpy as np

ROLE_COLORS = {
    "STATIC_PRIMARY": "green",
    "STATIC_SECONDARY": "lime",
    "PREDICTIVE": "orange",
    "IDLE": "gray",
}


def spherical_distance(az1, el1, az2, el2):
    """Return the great-circle angular distance in degrees."""
    az1_rad = np.deg2rad(az1)
    el1_rad = np.deg2rad(el1)
    az2_rad = np.deg2rad(az2)
    el2_rad = np.deg2rad(el2)

    cos_distance = (
        np.sin(el1_rad) * np.sin(el2_rad)
        + np.cos(el1_rad) * np.cos(el2_rad) * np.cos(az1_rad - az2_rad)
    )
    return np.rad2deg(np.arccos(np.clip(cos_distance, -1.0, 1.0)))


def spherical_circle_point(azimuth, elevation, radius, direction):
    """Return one point on a spherical circle around an az/el center."""
    azimuth_rad = np.deg2rad(azimuth)
    elevation_rad = np.deg2rad(elevation)
    radius_rad = np.deg2rad(radius)
    direction_rad = np.deg2rad(direction)

    center = np.array(
        [
            np.cos(elevation_rad) * np.cos(azimuth_rad),
            np.cos(elevation_rad) * np.sin(azimuth_rad),
            np.sin(elevation_rad),
        ]
    )
    east = np.array([-np.sin(azimuth_rad), np.cos(azimuth_rad), 0.0])
    north = np.array(
        [
            -np.sin(elevation_rad) * np.cos(azimuth_rad),
            -np.sin(elevation_rad) * np.sin(azimuth_rad),
            np.cos(elevation_rad),
        ]
    )

    point = (
        np.cos(radius_rad) * center
        + np.sin(radius_rad)
        * (np.cos(direction_rad) * north + np.sin(direction_rad) * east)
    )

    point_azimuth = (np.rad2deg(np.arctan2(point[1], point[0])) + 360) % 360
    point_elevation = np.rad2deg(np.arcsin(np.clip(point[2], -1.0, 1.0)))
    return point_azimuth, point_elevation


def draw_antenna_circle(axis, antenna, samples=361):
    """Draw an antenna field-of-view boundary, fill, and center marker."""
    directions = np.linspace(0, 360, samples)
    boundary = [
        spherical_circle_point(
            antenna.center_az,
            antenna.center_el,
            antenna.scope_radius,
            direction,
        )
        for direction in directions
    ]
    boundary_az, boundary_el = zip(*boundary)
    theta = np.deg2rad(boundary_az)
    polar_radius = 90 - np.asarray(boundary_el)
    color = ROLE_COLORS.get(antenna.role, "gray")

    axis.plot(theta, polar_radius, color=color, linewidth=2, alpha=0.9)
    axis.fill(theta, polar_radius, color=color, alpha=0.15)
    axis.scatter(
        [np.deg2rad(antenna.center_az)],
        [90 - antenna.center_el],
        s=40,
        c=color,
        edgecolors="black",
        marker="^",
        label=f"Antenna {antenna.id} ({antenna.role})",
    )
