"""
overhead_passes.py

Displays a static image of GPS satellite trajectories over a user-chosen
observer.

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
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gps_common.analysis import segment_passes  # noqa: E402

os.chdir(Path(__file__).resolve().parent)

def polar_to_cartesian(az_rad, zenith_deg):
    r = zenith_deg
    x = r * np.cos(az_rad)
    y = r * np.sin(az_rad)
    return x, y

def plot_passes(filename):
    df = pd.read_csv(filename, parse_dates=['UTC Time'])
    unique_prns = df['PRN'].unique()

    fig = plt.figure(figsize=(10, 10))
    ax = fig.add_subplot(111, polar=True)

    # Updated colormap usage to avoid deprecation warning
    colors = plt.colormaps['tab20'].resampled(len(unique_prns))

    all_passes_coords = []

    for idx, prn in enumerate(sorted(unique_prns)):
        prn_data = df[df['PRN'] == prn]
        passes = segment_passes(prn_data)
        for pass_df in passes:
            if len(pass_df) < 2:
                print(f"Skipping pass for PRN {prn} with less than 2 points.")
                continue  # skip too-short passes

            az_rad = np.deg2rad(pass_df['Azimuth (deg)'])
            zenith_deg = 90 - pass_df['Elevation (deg)']

            ax.plot(az_rad, zenith_deg, linestyle='-', color=colors(idx), alpha=0.2)

            x, y = polar_to_cartesian(az_rad.values, zenith_deg.values)
            coords = list(zip(x, y))

            if len(coords) < 2:
                print(f"Skipping pass coords for PRN {prn} with less than 2 points.")
                continue  # skip single-point coords

            all_passes_coords.append(coords)



    ax.set_theta_zero_location('N')
    ax.set_theta_direction(-1)
    ax.set_rlim(0, 90)
    ax.set_title("Satellite Passes")
    ax.grid(True)

    # Remove duplicate legend entries
    handles, labels = ax.get_legend_handles_labels()
    by_label = dict(zip(labels, handles))
    ax.legend(by_label.values(), by_label.keys(), loc='upper right', bbox_to_anchor=(1.2, 1.05))

    fig.tight_layout()
    fig.canvas.draw()

    plt.show()

    save = input("Save this plot? (y/n): ").strip().lower()

    if save in ("y", "yes"):
        output_dir = Path(__file__).resolve().parent / "overhead_pass_images"
        output_dir.mkdir(exist_ok=True, parents=True)

        output_file = output_dir / f"{Path(filename).stem}_satellite_passes.png"

        fig.savefig(output_file, dpi=300, bbox_inches="tight")
        print(f"Saved to: {output_file}")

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

    plot_passes(selected_file)

if __name__ == "__main__":
    main()
