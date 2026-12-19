"""
generate_zone_data.py

Generates centroid data from a satellite CSV file to be used by
centroid_selection_with_weighting.py and step_through_combos.py

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Amadeo Kincaid Rivadeneyra
    Wei Dai

Date:
    2026-07-08
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from itertools import combinations
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gps_common.analysis import segment_passes  # noqa: E402
from gps_common.cli import choose_csv_file  # noqa: E402

os.chdir(Path(__file__).resolve().parent)

def process_satellite_clusters(filename, cluster_size):
    df = pd.read_csv(filename, parse_dates=['UTC Time'])
    unique_prns = df['PRN'].unique()

    # Prepare satellite passes
    all_passes = []
    for prn in sorted(unique_prns):
        prn_data = df[df['PRN'] == prn]
        passes = segment_passes(prn_data, minimum_elevation_deg=15)
        for pass_df in passes:
            if len(pass_df) < 2: 
                continue
            az_rad = np.deg2rad(pass_df['Azimuth (deg)'].values)
            zenith_deg = 90 - pass_df['Elevation (deg)'].values
            times = pass_df['UTC Time'].values
            # all_passes.append({'az': az_rad, 'zenith': zenith_deg, 'time': times})
            all_passes.append({
                'PRN': prn,
                'az': az_rad,
                'zenith': zenith_deg,
                'time': times
            })

    # All timestamps
    unique_times = np.unique(np.concatenate([p['time'] for p in all_passes]))
    print(f"Processing {len(unique_times)} timestamps...")

    sat_azel_records = []
    centroid_records = []


    for t in unique_times:
        xs, ys, contributing_indices = [], [], []
        for i, p in enumerate(all_passes):
            times = p['time']
            if t < times[0] or t > times[-1]:
                continue
            idx = np.argmin(np.abs(times - t))
            az, zen = p['az'][idx], p['zenith'][idx]
            x, y = zen * np.cos(az), zen * np.sin(az)
            xs.append(x)
            ys.append(y)
            contributing_indices.append(i)

        if len(xs) >= 2:
            points = np.stack([xs, ys], axis=1)
            for combo in combinations(range(len(points)), cluster_size):
                combo_points = points[list(combo)]
                center = combo_points.mean(axis=0)
                spread = np.max(np.linalg.norm(combo_points - center, axis=1))

                prn_str = ''

                # Save each satellite's data in combination
                for idx in combo:

                    sat_data = all_passes[contributing_indices[idx]]
                    prn = sat_data['PRN']  # actual PRN
                    az_rad = sat_data['az'][np.argmin(np.abs(sat_data['time'] - t))]
                    zen_deg = sat_data['zenith'][np.argmin(np.abs(sat_data['time'] - t))]

                    prn_str = f"{prn_str}{prn}_{az_rad}_{zen_deg};"

                    sat_azel_records.append({
                        'timestamp': t,
                        'center_x': center[0],
                        'center_y': center[1],
                        'spread': spread,
                        'prn': prn,
                        'sat_az_rad': az_rad,
                        'sat_zenith_deg': zen_deg
                    })

                centroid_records.append({
                    'timestamp': t,
                    'center_x': center[0],
                    'center_y': center[1],
                    'spread': spread,
                    'cluster_size': len(combo),
                    'prn_list': prn_str
                })


    # Save CSVs
    azel_df = pd.DataFrame(sat_azel_records).sort_values(['timestamp','spread']).reset_index(drop=True)
    centroid_df = pd.DataFrame(centroid_records).sort_values(['timestamp','spread']).reset_index(drop=True)

    output_dir = Path(__file__).resolve().parents[3] / "data" / "centroid_data"
    output_dir.mkdir(parents=True, exist_ok=True)

    azel_out = output_dir / "all_clusters_az_el_with_SATmask.csv"
    centroid_out = output_dir / "centroid_data_with_SATmask.csv"

    source_line = f"# source_file: {str(filename)}\n"

    # Write azel file with header line first
    with open(azel_out, "w", newline="") as f:
        f.write(source_line)
        azel_df.to_csv(f, index=False)

    # Write centroid file with header line first
    with open(centroid_out, "w", newline="") as f:
        f.write(source_line)
        centroid_df.to_csv(f, index=False)

    print(f"Saved CSVs: {azel_out}, {centroid_out}")
    # plot_clusters()

    return

def plot_clusters(azel_csv="all_clusters_az_el_with_SATmask.csv"):
    azel_df = pd.read_csv(azel_csv, parse_dates=['timestamp'])


    # Example 1: Polar plot of azimuth/zenith 
    fig, ax = plt.subplots(subplot_kw={'projection':'polar'}, figsize=(10,10))
    ax.set_theta_zero_location('N')
    ax.set_theta_direction(-1)
    ax.set_rlim(0, 90)
    ax.set_title("Satellite Clusters (Azimuth/Zenith)")

    timestamps = azel_df['timestamp'].unique()
    # for t in timestamps[:20]:  # limit to first 20 timestamps for clarity
    for t in timestamps:
        df_t = azel_df[azel_df['timestamp'] == t]
        # Satellite positions
        az = df_t['sat_az_rad'].values
        zen = df_t['sat_zenith_deg'].values
        ax.scatter(az, zen, c='red', s=10, alpha=0.6)
        # Centroid
        center_x = df_t['center_x'].iloc[0]
        center_y = df_t['center_y'].iloc[0]
        r = np.sqrt(center_x**2 + center_y**2)
        theta = np.arctan2(center_y, center_x)
        ax.scatter(theta, r, c='blue', s=30, marker='x')


    plt.savefig("hotspot_test_fig2.png", dpi=300, bbox_inches='tight')
    plt.show()

def main():
    filename = choose_csv_file(Path("./../../../data/processed_coordinates"))
    if not filename:
        return
    cluster_size = 4
    process_satellite_clusters(filename, cluster_size)

if __name__ == "__main__":
    main()
