"""
generate_webgl_data.py

Generates constellations.json with GPS and Starlink satellite data.
GPS satellites include metadata used by the interactive WebGL heatmap.

V2 uses the existing backend from website/python,
but writes generated data into website_v2/outputs.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import json
import sys
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from skyfield.api import wgs84
from skyfield.framelib import itrs


# ============================================================
# PATHS
# ============================================================

# website_v2/
HERE = Path(__file__).resolve().parent

# Original website/ directory
V1_WEBSITE = HERE.parent / "website"

# Shared backend remains inside website/python
PYTHON_DIR = V1_WEBSITE / "python"

# V2 has its own outputs directory
OUTPUT_DIR = HERE / "outputs"

os.chdir(HERE)

# Import backend modules from website/python
sys.path.insert(0, str(PYTHON_DIR))

from leosatnet.tle_fetcher import TLEFetcher
from leosatnet.propagator import SatellitePropagator


def generate_data():

    fetcher = TLEFetcher()
    propagator = SatellitePropagator()

    now = datetime.now(timezone.utc)

    ts = propagator.ts
    t = ts.from_datetime(now)

    output_data = []

    # ============================================================
    # GPS CONSTELLATION
    # ============================================================

    print("Fetching GPS TLEs...", file=sys.stderr)

    gps_tles = fetcher.fetch_celestrak("gps-ops")

    print(
        f"Propagating {len(gps_tles)} GPS satellites...",
        file=sys.stderr
    )

    gps_positions = []
    gps_names = []
    gps_trajectories = []
    gps_metadata = []

    # Approximately 12 hours:
    # 72 points, one point every 10 minutes
    trajectory_steps = 72

    propagator.add_satellites(gps_tles)

    for tle in gps_tles:

        try:

            if tle.catalog_number not in propagator.satellites:
                continue

            sat = propagator.satellites[tle.catalog_number]

            # ====================================================
            # CURRENT ECEF POSITION
            # ====================================================

            geocentric = sat.at(t)

            xyz = geocentric.frame_xyz(itrs).m

            # Existing project coordinate convention:
            #
            # ECEF [X, Y, Z]
            #       ↓
            # Three.js [X, Z, -Y]

            three_position = [
                float(xyz[0]),
                float(xyz[2]),
                float(-xyz[1])
            ]

            gps_positions.append(three_position)
            gps_names.append(tle.name)

            # ====================================================
            # GEOGRAPHIC POSITION
            # ====================================================

            subpoint = wgs84.subpoint(geocentric)

            latitude = float(
                subpoint.latitude.degrees
            )

            longitude = float(
                subpoint.longitude.degrees
            )

            altitude_m = float(
                subpoint.elevation.m
            )

            # ====================================================
            # VELOCITY
            # ====================================================

            velocity = geocentric.velocity.km_per_s

            velocity_km_s = float(
                np.linalg.norm(velocity)
            )

            # ====================================================
            # ORBITAL PERIOD
            # ====================================================

            period = propagator.get_orbital_period(
                tle.catalog_number
            )

            orbital_period_minutes = (
                period.total_seconds() / 60.0
            )

            # ====================================================
            # PRN EXTRACTION
            #
            # Example:
            # GPS BIIR-5 (PRN 22)
            # ====================================================

            prn = None

            if "PRN" in tle.name:

                try:

                    prn_part = (
                        tle.name
                        .split("PRN")[1]
                        .replace(")", "")
                        .strip()
                    )

                    prn = prn_part.split()[0]

                except Exception:
                    prn = None

            # ====================================================
            # GPS METADATA
            # ====================================================

            gps_metadata.append({
                "name": tle.name,
                "constellation": "GPS",
                "catalog_number": tle.catalog_number,
                "prn": prn,
                "latitude": latitude,
                "longitude": longitude,
                "altitude_m": altitude_m,
                "altitude_km": altitude_m / 1000.0,
                "velocity_km_s": velocity_km_s,
                "orbital_period_minutes": orbital_period_minutes,
                "tle_epoch": tle.epoch.isoformat(),
                "generated_at": now.isoformat()
            })

            # ====================================================
            # 12-HOUR GPS TRAJECTORY
            # ====================================================

            trajectory = []

            for i in range(trajectory_steps):

                future = now + timedelta(
                    minutes=i * 10
                )

                tf = ts.from_datetime(future)

                fxyz = (
                    sat
                    .at(tf)
                    .frame_xyz(itrs)
                    .m
                )

                trajectory.append([
                    float(fxyz[0]),
                    float(fxyz[2]),
                    float(-fxyz[1])
                ])

            gps_trajectories.append(
                trajectory
            )

        except Exception as e:

            print(
                f"GPS error for {tle.name}: {e}",
                file=sys.stderr
            )

            continue

    output_data.append({
        "name": "GPS",
        "color": "#00FF00",
        "size": 500000,
        "positions": gps_positions,
        "names": gps_names,
        "metadata": gps_metadata,
        "trajectories": gps_trajectories
    })

    # ============================================================
    # STARLINK CONSTELLATION
    # ============================================================

    print(
        "Fetching Starlink TLEs (this may take a moment)...",
        file=sys.stderr
    )

    starlink_tles = fetcher.fetch_celestrak(
        "starlink"
    )

    print(
        f"Propagating {len(starlink_tles)} "
        f"Starlink satellites...",
        file=sys.stderr
    )

    starlink_positions = []
    starlink_names = []

    propagator.add_satellites(
        starlink_tles
    )

    for tle in starlink_tles:

        try:

            if tle.catalog_number not in propagator.satellites:
                continue

            sat = propagator.satellites[
                tle.catalog_number
            ]

            xyz = (
                sat
                .at(t)
                .frame_xyz(itrs)
                .m
            )

            starlink_positions.append([
                float(xyz[0]),
                float(xyz[2]),
                float(-xyz[1])
            ])

            starlink_names.append(
                tle.name
            )

        except Exception as e:

            if len(starlink_positions) == 0:

                print(
                    f"Error in Starlink loop: {e}",
                    file=sys.stderr
                )

            continue

    output_data.append({
        "name": "Starlink",
        "color": "#00FFFF",
        "size": 80000,
        "positions": starlink_positions,
        "names": starlink_names
    })

    # ============================================================
    # WRITE V2 JSON
    # ============================================================

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        OUTPUT_DIR /
        "constellations.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            output_data,
            f,
            separators=(",", ":")
        )

    # ============================================================
    # RESULT
    # ============================================================

    print(
        f"\nSuccessfully wrote "
        f"{len(gps_positions)} GPS and "
        f"{len(starlink_positions)} Starlink satellites "
        f"to:\n{output_path}",
        file=sys.stderr
    )

    print(
        f"GPS metadata records: "
        f"{len(gps_metadata)}",
        file=sys.stderr
    )


if __name__ == "__main__":
    generate_data()