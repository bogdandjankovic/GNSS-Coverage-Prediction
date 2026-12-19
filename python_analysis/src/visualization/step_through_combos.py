"""
step_through_combos.py

Displays satellite passes over timestamps as well as the many possible centroids,
color-coding them based on their density.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)

class SatelliteClusterViewer:
    def __init__(self, azel_csv="all_clusters_az_el_with_SATmask.csv"):
        # Load data
        print("Loading cluster data:", azel_csv)
        self.azel_df = pd.read_csv(azel_csv, parse_dates=['timestamp'], comment='#')
        self.timestamps = np.unique(self.azel_df['timestamp'])
        self.current_idx = 0

        # Setup polar plot 
        self.fig, self.ax_polar = plt.subplots(subplot_kw={'projection':'polar'}, figsize=(8,8))
        self.fig.canvas.mpl_connect('key_press_event', self.on_key)

        # Normalize spread values for colormap 
        self.min_spread = self.azel_df['spread'].min()
        self.max_spread = self.azel_df['spread'].max()
        self.cmap = plt.get_cmap('viridis')

        self.update_plot()
        plt.show()

    def spread_to_color(self, spread):
        """Map spread to colormap"""
        norm = (spread - self.min_spread) / (self.max_spread - self.min_spread + 1e-9)
        return self.cmap(1 - norm)  # invert so denser = darker

    def update_plot(self):
        t = self.timestamps[self.current_idx]
        azel_t = self.azel_df[self.azel_df['timestamp'] == t]

        self.ax_polar.clear()
        self.ax_polar.set_theta_zero_location('N')
        self.ax_polar.set_theta_direction(-1)
        self.ax_polar.set_rlim(0, 90)
        self.ax_polar.set_title(f"Timestamp: {t}")

        # Satellite positions
        self.ax_polar.scatter(
            azel_t['sat_az_rad'], azel_t['sat_zenith_deg'],
            c='red', s=20, alpha=0.7, label='Satellites'
        )

        # Plot all centroids (smaller, colored by spread)
        unique_centroids = azel_t[['center_x','center_y','spread']].drop_duplicates()
        for _, row in unique_centroids.iterrows():
            r = np.sqrt(row['center_x']**2 + row['center_y']**2)
            theta = np.arctan2(row['center_y'], row['center_x'])
            color = self.spread_to_color(row['spread'])
            self.ax_polar.scatter(theta, r, c=[color], s=40, marker='x', alpha=0.7)

        # Highlight densest centroid (lowest spread)
        densest = unique_centroids.loc[unique_centroids['spread'].idxmin()]
        r = np.sqrt(densest['center_x']**2 + densest['center_y']**2)
        theta = np.arctan2(densest['center_y'], densest['center_x'])
        self.ax_polar.scatter(theta, r, c='yellow', s=120, marker='*', edgecolors='black', label='Densest', zorder=10)

        self.fig.suptitle(f"Timestamp {self.current_idx+1}/{len(self.timestamps)}")
        self.fig.canvas.draw_idle()

    def on_key(self, event):
        if event.key == 'right':
            self.current_idx = (self.current_idx + 1) % len(self.timestamps)
            self.update_plot()
        elif event.key == 'left':
            self.current_idx = (self.current_idx - 1) % len(self.timestamps)
            self.update_plot()

def main():
    filename = (
        Path(__file__).resolve().parents[3]
        / "data"
        / "centroid_data"
        / "all_clusters_az_el_with_SATmask.csv"
    )

    if not filename.exists():
        raise FileNotFoundError(f"Centroid file not found:\n{filename}. Use generate_zone_data.py to create a centroid file")

    with open(filename, "r") as f:
        first_line = f.readline().strip()

    all_sats_csv = None

    if first_line.startswith("# source_file:"):
        all_sats_csv = first_line.split(":", 1)[1].strip()

    if all_sats_csv is None:
        raise ValueError("No source_file metadata found in centroid CSV.")

    print("Original satellite data:", all_sats_csv)

if __name__ == "__main__":
    main()
