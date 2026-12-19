"""
passes_animated.py

Animates satellite passes over a user-chosen observer.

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
import matplotlib.animation as animation
from matplotlib.collections import LineCollection
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gps_common.analysis import densest_quad_indices, segment_passes  # noqa: E402

os.chdir(Path(__file__).resolve().parent)

def plot_passes_synchronized(filename):
    df = pd.read_csv(filename, parse_dates=['UTC Time'])
    unique_prns = df['PRN'].unique()

    fig = plt.figure(figsize=(10, 10))
    ax = fig.add_subplot(111, polar=True)

    # Prepare satellite passes 
    all_passes = []
    for prn in sorted(unique_prns):
        prn_data = df[df['PRN'] == prn]
        passes = segment_passes(prn_data)
        for pass_df in passes:
            if len(pass_df) < 2:
                continue
            az_rad = np.deg2rad(pass_df['Azimuth (deg)'].values)
            zenith_deg = 90 - pass_df['Elevation (deg)'].values
            times = pass_df['UTC Time'].values

            all_passes.append({
                'PRN': prn,  # Store the actual PRN value
                'az': az_rad,
                'zenith': zenith_deg,
                'time': times
            })

    # Time range 
    all_times = np.concatenate([p['time'] for p in all_passes])
    start_time = all_times.min()
    end_time = all_times.max()

    # Auto step size 
    time_diffs = np.concatenate([
        np.diff(p['time']) / np.timedelta64(1, 's')
        for p in all_passes if len(p['time']) > 1
    ])
    median_diff_sec = np.median(time_diffs) if len(time_diffs) > 0 else 60
    real_time_step = median_diff_sec
    print(f"Detected median timestep ≈ {real_time_step:.1f} seconds per frame")

    # Plot setup 
    ax.set_theta_zero_location('N')
    ax.set_theta_direction(-1)
    ax.set_rlim(0, 90)
    ax.set_title("Satellite Passes + Dynamic Minimal Circle")
    ax.grid(True)

    color = 'red'
    fade_duration = np.timedelta64(60, 'm')

    # Animation collections 
    line_collections = []
    head_points = []
    for _ in all_passes:
        lc = LineCollection([], linewidths=2, cmap='Reds', alpha=1.0)
        ax.add_collection(lc)
        line_collections.append(lc)
        point, = ax.plot([], [], 'o', color=color, markersize=6, alpha=0.0)
        head_points.append(point)

    # Circle setup 
    circle_points = 100
    circle_line, = ax.plot([], [], 'b--', linewidth=1.5)

    # Precompute circle centers and radii 
    unique_times = np.unique(np.concatenate([p['time'] for p in all_passes]))
    circle_centers = {}

    print("Precomputing densest 4-satellite centroids and radii for each timestamp...")
    for t in unique_times:
        xs, ys = [], []
        for p in all_passes:
            times = p['time']
            if t < times[0] or t > times[-1]:
                continue
            idx = np.argmin(np.abs(times - t))
            az, zen = p['az'][idx], p['zenith'][idx]
            x, y = zen * np.cos(az), zen * np.sin(az)
            xs.append(x)
            ys.append(y)
        if len(xs) >= 4:
            points = np.stack([xs, ys], axis=1)
            densest_idx = densest_quad_indices(points)
            densest_points = points[densest_idx]
            center = densest_points.mean(axis=0)
            radius = np.max(np.linalg.norm(densest_points - center, axis=1))
        else:
            center = np.array([np.nan, np.nan])
            radius = np.nan
        circle_centers[t] = (center, radius)

    # Total frames 
    total_duration_sec = (end_time - start_time) / np.timedelta64(1, 's')
    total_frames = int(total_duration_sec / real_time_step) + 1

    # Init function 
    def init():
        for lc, point in zip(line_collections, head_points):
            lc.set_segments([])
            point.set_data([], [])
            point.set_alpha(0.0)
        circle_line.set_data([], [])
        return line_collections + head_points + [circle_line]

    # Update function 
    def update(frame):
        current_time = start_time + np.timedelta64(int(frame * real_time_step), 's')

        # Update satellites 
        for i, pass_data in enumerate(all_passes):
            times = pass_data['time']
            az = pass_data['az']
            zen = pass_data['zenith']

            if current_time < times[0] or current_time > times[-1] + fade_duration:
                line_collections[i].set_segments([])
                head_points[i].set_data([], [])
                head_points[i].set_alpha(0.0)
                continue

            time_deltas = (current_time - times)
            visible_mask = (time_deltas >= np.timedelta64(0, 's')) & (time_deltas <= fade_duration)
            if not np.any(visible_mask):
                continue

            visible_idx = np.where(visible_mask)[0]
            az_vis = az[visible_idx]
            zen_vis = zen[visible_idx]
            times_vis = times[visible_idx]

            ages = (current_time - times_vis) / fade_duration
            ages = np.clip(ages, 0, 1)
            min_alpha = 0.05
            fade_factors = min_alpha + (1.0 - min_alpha) * (1.0 - ages)**1.0

            points_arr = np.array([az_vis, zen_vis]).T.reshape(-1, 1, 2)
            if len(points_arr) >= 2:
                segments = np.concatenate([points_arr[:-1], points_arr[1:]], axis=1)
                seg_alpha = (fade_factors[:-1] + fade_factors[1:]) / 2.0
                lc = line_collections[i]
                lc.set_segments(segments)
                lc.set_color([(1, 0, 0, alpha) for alpha in seg_alpha])
                lc.set_alpha(None)

            head_points[i].set_data([az_vis[-1]], [zen_vis[-1]])
            head_points[i].set_alpha(1.0)

        # Update circle 
        if len(circle_centers) > 0:
            closest_time = min(circle_centers.keys(), key=lambda t: abs(t - current_time))
            (center_x, center_y), radius = circle_centers[closest_time]

            if not np.isnan(center_x):
                phi = np.linspace(0, 2*np.pi, circle_points)
                x = center_x + radius * np.cos(phi)
                y = center_y + radius * np.sin(phi)
                r = np.sqrt(x**2 + y**2)
                theta = np.arctan2(y, x)
                circle_line.set_data(theta, r)

            else:
                circle_line.set_data([], [])

        return line_collections + head_points + [circle_line]

    _ani = animation.FuncAnimation(
        fig, update, frames=total_frames, init_func=init,
        blit=True, interval=300, repeat=True
    )

    plt.tight_layout()
    plt.show()

def main():
    data_dir = Path(__file__).resolve().parents[3] / "data" / "processed_coordinates"
    csv_files = sorted(data_dir.glob("*.csv"))

    if not csv_files:
        print("No CSV files found in:", data_dir)
        return

    print("\nAvailable CSV files:\n")
    for i, f in enumerate(csv_files):
        print(f"[{i}] {f.name}")

    selected_file = None

    while selected_file is None:
        user_input = input("\nSelect a file index: ").strip()

        try:
            choice = int(user_input)
            if 0 <= choice < len(csv_files):
                selected_file = csv_files[choice]
            else:
                print("Out of range. Try again.")
        except ValueError:
            print("Invalid input. Please enter a number.")

    print("\nSelected:", selected_file.name)
    plot_passes_synchronized(selected_file)

if __name__ == "__main__":
    main()
