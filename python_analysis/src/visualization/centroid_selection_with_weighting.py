"""
centroid_selection_with_weighting.py

Displays timestamps of satellite passes with the "best" centroid of 4
satellites, determined by a weighted scoring system.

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
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)

class CentroidGraphViewer:
    def __init__(
        self,
        azel_csv = "centroid_data_with_SATmask.csv",
        max_edges_per_timestamp=40,
        all_sats_csv=None
    ):

        print("Loading centroid data:", azel_csv)
        print("Loading original satellite data:", all_sats_csv)

        self.all_sats_df = pd.read_csv(all_sats_csv)
        self.all_sats_df['UTC Time'] = pd.to_datetime(
            self.all_sats_df['UTC Time'],
            utc=True
        )
        self.all_sats_df['UTC Time'] = self.all_sats_df['UTC Time'].dt.floor('s')

        #   LOAD CENTROID DATA
        self.df = pd.read_csv(azel_csv, parse_dates=['timestamp'], comment='#')
        self.df['timestamp'] = pd.to_datetime(self.df['timestamp'], utc=True)

        self.timestamps = sorted(self.df['timestamp'].unique())
        self.current_idx = 0
        self.max_edges = max_edges_per_timestamp

        # Organize centroids per timestamp
        self.centroids_per_time = {}
        for t in self.timestamps:
            cents = self.df[self.df['timestamp'] == t][['center_x','center_y','spread','prn_list']].copy()
            cents = cents.sort_values('spread').reset_index(drop=True)
            self.centroids_per_time[t] = cents

        #   HARD-CODED SCORING PARAMETERS
        self.w_s = 1.0       # weight on spread
        self.w_d = 0.5       # weight on distance
        self.w_penalty = 20  # satellite elevation penalty

        #   COMPUTE BEST TRACK AND METRICS
        self.best_track, self.metrics_df = self.compute_best_track(
            self.w_s, self.w_d, self.w_penalty
        )

        #   SETUP POLAR PLOT
        self.fig, self.ax = plt.subplots(subplot_kw={'projection': 'polar'}, figsize=(10,10))
        self.fig.canvas.mpl_connect('key_press_event', self.on_key)

        # initial draw
        self.update_plot()

    #   SATELLITE STRING PARSER
    def parse_satellites(self, sat_string):
        if pd.isna(sat_string) or sat_string.strip() == "":
            return []

        sats = sat_string.split(";")
        results = []
        for sat in sats:
            parts = sat.split("_")
            if len(parts) != 3:
                continue
            _, az, el = parts
            theta = float(az)
            elev = float(el)
            r = elev   # for your plotting convention
            results.append((theta, r))
        return results

    #   TRACK COMPUTATION + SCORING
    def compute_best_track(self, w_s, w_d, w_penalty):
        track = {}
        metric_rows = []

        # First timestamp: pick minimum spread
        t0 = self.timestamps[0]
        cents0 = self.centroids_per_time[t0]
        first_idx = cents0['spread'].idxmin()
        prev = cents0.loc[first_idx]
        track[t0] = prev

        metric_rows.append({
            'timestamp': t0,
            'spread': prev['spread'],
            'distance': 0.0,
            'penalty': 0.0,
            'score': w_s * prev['spread']
        })

        # Loop through the remaining timestamps
        for t in self.timestamps[1:]:
            cents = self.centroids_per_time[t]

            dx = cents['center_x'] - prev['center_x']
            dy = cents['center_y'] - prev['center_y']
            dist = np.sqrt(dx*dx + dy*dy)

            # satellite penalty
            penalties = []
            max_allowed_r = 60
            for _, row in cents.iterrows():
                sats = self.parse_satellites(row.get('prn_list', ""))
                if len(sats) == 0:
                    penalties.append(0)
                else:
                    rvals = [s[1] for s in sats]
                    penalties.append(max(0, max(rvals) - max_allowed_r))
            penalties = np.array(penalties)

            # Score
            score = w_s * cents['spread'] + w_d * dist + w_penalty * penalties
            best_idx = score.idxmin()
            best = cents.loc[best_idx]

            track[t] = best

            metric_rows.append({
                'timestamp': t,
                'spread': best['spread'],
                'distance': dist.loc[best_idx],
                'penalty': penalties[best_idx],
                'score': score.loc[best_idx]
            })

            prev = best

        metrics_df = pd.DataFrame(metric_rows)
        return track, metrics_df

    #   PLOT METRIC CURVES
    def plot_metric_curves(self):
        m = self.metrics_df

        plt.figure(figsize=(12,6))
        plt.plot(m['timestamp'], m['spread'], label="Spread", marker='o', c='lime')
        plt.plot(m['timestamp'], m['distance'], label="Distance", marker='o', c='red')
        plt.plot(m['timestamp'], m['penalty'], label="Penalty", marker='o')
        plt.plot(m['timestamp'], m['score'], label="Total Score", linewidth=2)

        plt.title(f"Scoring Metrics Over Time (w_s={self.w_s}, w_d={self.w_d}, w_pen={self.w_penalty})")
        plt.xlabel("Timestamp")
        plt.xticks(rotation=45)
        plt.ylabel("Value")
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        plt.show()

    #   UPDATE POLAR PLOT
    def update_plot(self):
        t = self.timestamps[self.current_idx]
        centroids = self.centroids_per_time[t]

        self.ax.clear()
        self.ax.set_theta_zero_location('N')
        self.ax.set_theta_direction(-1)
        self.ax.set_rlim(0, 90)
        self.ax.set_title(f"Timestamp {self.current_idx+1}/{len(self.timestamps)}")

        # 60° reference circle 
        r_elev = 60
        theta_full = np.linspace(0, 2*np.pi, 400)
        self.ax.plot(theta_full, np.full_like(theta_full, r_elev),
                     linestyle='dotted', linewidth=3.0, color='blue', alpha=1.0, label='60° Elevation')

        # All centroids
        theta = np.arctan2(centroids['center_y'], centroids['center_x'])
        r = np.sqrt(centroids['center_x']**2 + centroids['center_y']**2)
        self.ax.scatter(theta, r, s=40, c='blue', alpha=0.15, label='Centroids')

        # Best centroid 
        best = self.best_track[t]
        theta_b = np.arctan2(best['center_y'], best['center_x'])
        r_b = np.sqrt(best['center_x']**2 + best['center_y']**2)
        self.ax.scatter(theta_b, r_b, s=50, c='blue', edgecolors='black',
                        marker='*', label='Best Centroid')

        # Satellites of best centroid 
        best_prns = []
        if 'prn_list' in best and best['prn_list']:
            sat_points = self.parse_satellites(best['prn_list'])
            if len(sat_points) > 0:
                sat_thetas = [s[0] for s in sat_points]
                sat_rs = [s[1] for s in sat_points]
                self.ax.scatter(sat_thetas, sat_rs, s=80, c='lime', edgecolors='black',
                                marker='o', label='Satellites')

            # Extract PRNs for filtering
            best_prns = [s.split('_')[0] for s in best['prn_list'].split(';') if len(s.split('_'))==3]

        # Other satellites 
        other_sats = self.all_sats_df[
            (self.all_sats_df['UTC Time'] == t) &
            (~self.all_sats_df['PRN'].isin(best_prns))
        ]
        if not other_sats.empty:
            theta_other = np.deg2rad(other_sats['Azimuth (deg)'].values)
            r_other = 90 - other_sats['Elevation (deg)'].values
            self.ax.scatter(theta_other, r_other, s=30, c='red', edgecolors='black',
                            marker='o', label='Other Satellites')

        # Spread boundary 
        spread = best['spread']
        cx = best['center_x']
        cy = best['center_y']
        tvals = np.linspace(0, 2*np.pi, 400)
        x_circ = cx + spread * np.cos(tvals)
        y_circ = cy + spread * np.sin(tvals)
        theta_circ = np.arctan2(y_circ, x_circ)
        r_circ = np.sqrt(x_circ**2 + y_circ**2)
        self.ax.plot(theta_circ, r_circ, linestyle='dotted', linewidth=2.0,
                     color='lime', alpha=1.0, label='Spread Boundary')

        self.ax.legend(loc='upper left', bbox_to_anchor=(1.05, 1.0), fontsize=8, markerscale=0.8)
        self.fig.canvas.draw_idle()

    #   KEYBOARD CONTROLS
    def on_key(self, event):
        if event.key == 'right':
            self.current_idx = (self.current_idx + 1) % len(self.timestamps)
            self.update_plot()
        elif event.key == 'left':
            self.current_idx = (self.current_idx - 1) % len(self.timestamps)
            self.update_plot()


#   MAIN
def main():
    azel_csv = (
        Path(__file__).resolve().parents[3]
        / "data"
        / "centroid_data"
        / "centroid_data_with_SATmask.csv"
    )

    if not azel_csv.exists():
        raise FileNotFoundError(f"Centroid file not found:\n{azel_csv}. Use generate_zone_data.py to create a centroid file")

    # read first line metadata 
    with open(azel_csv, "r") as f:
        first_line = f.readline().strip()

    all_sats_csv = None

    if first_line.startswith("# source_file:"):
        all_sats_csv = first_line.split(":", 1)[1].strip()

    if all_sats_csv is None:
        raise ValueError("No source_file metadata found in centroid CSV.")

    if not Path(all_sats_csv).exists():
        raise FileNotFoundError(
            f"Original az/el file not found:\n{all_sats_csv}"
        )


    viewer = CentroidGraphViewer(
        azel_csv=azel_csv,
        all_sats_csv=all_sats_csv
    )

    viewer.plot_metric_curves()
    plt.show()


if __name__ == "__main__":
    main()
