"""
antenna_simulator.py

Antenna reception simulator using real satellite data with
orientation customization.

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

os.chdir(Path(__file__).resolve().parent)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gps_common.antenna import draw_antenna_circle, spherical_distance  # noqa: E402


class DataProvider:
    """
    Loads satellite coordinate data from CSV and constructs:
        - self.timeline: { timestamp -> [ {prn, az, zenith, range}, ... ] }
        - self.timestamps: sorted list of timestamps
    """

    def __init__(self, all_sats_csv, exclusion_list_csv="./../data/excluded_prns/invalid_prns.csv"):
        self.csv_path = all_sats_csv
        self.exclusion_list_path = exclusion_list_csv

        # Load exclusion list
        self.exclusion_list = self.load_exclusion_list(self.exclusion_list_path)

        # Parse CSV and build the internal timeline
        self.timeline, self.timestamps = self.parse_sat_csv(self.csv_path)


    def load_exclusion_list(self, csv_path):
        try:
            with open(csv_path, "r") as f:
                return [
                    line.strip()
                    for line in f
                    if line.strip() and not line.lstrip().startswith("#")
                ]

        except FileNotFoundError:
            print(f"Exclusion list not found: {csv_path}. Continuing without exclusions.")
            return []

    def parse_sat_csv(self, csv_path):
        """
        Loads CSV, normalizes timestamps, and builds:
            timeline[timestamp] = list of satellite records
        """
        df = pd.read_csv(csv_path)

        # Ensure timestamp is proper datetime
        df['timestamp'] = pd.to_datetime(df['UTC Time'], utc=True)
        df['timestamp'] = df['timestamp'].dt.floor("s")

        # Sort by time (and PRN just for determinism)
        df = df.sort_values(['timestamp', 'PRN']).reset_index(drop=True)

        # Extract unique timestamps
        timestamps = sorted(df['timestamp'].unique())

        # Build timeline dictionary
        timeline = {}

        for t in timestamps:
            rows = df[df['timestamp'] == t]

            sat_list = []
            for _, row in rows.iterrows():
                sat = {
                    "prn": row["PRN"],
                    "az": float(row["Azimuth (deg)"]),
                    "zenith": float(row["Elevation (deg)"]),
                    "range": float(row["Range (m)"])
                }
                if(sat["prn"] in self.exclusion_list):
                    continue
                sat_list.append(sat)

            timeline[t] = sat_list

        return timeline, timestamps

    # Optional convenience accessors (future use)

    def get_satellites_at(self, timestamp):
        """Return list of satellite dicts at a given timestamp."""
        return self.timeline.get(timestamp, [])

    def get_all_timestamps(self):
        """Return the sorted list of timestamps."""
        return self.timestamps


class Antenna:
    """
    Represents a directional antenna with a CIRCULAR field of view
    on the sky plot.

    center_az : degrees (0-360)
    center_el : degrees (0-90)
    scope_radius : radius of circular FoV (degrees)
    """

    def __init__(self, antenna_id, center_az=0.0, center_el=55.0, scope_radius=30.0):
        self.id = antenna_id
        self.center_az = center_az
        self.center_el = center_el
        self.scope_radius = scope_radius  # circular FoV radius

        # optional state
        self.role = "IDLE"
        self.locked = False
        self.satellites_in_view = []

    def set_role(self, role_name):
        self.role = role_name

    def point_to(self, az, el):
        """Sets antenna direction immediately"""
        if not self.locked:
            self.center_az = az
            self.center_el = el

    def move_towards(self, az, el, max_step=5.0):
        """Slew antenna toward a target"""
        if self.locked:
            return

        da = az - self.center_az
        de = el - self.center_el

        # clamp
        if abs(da) > max_step:
            da = np.sign(da) * max_step
        if abs(de) > max_step:
            de = np.sign(de) * max_step

        self.center_az += da
        self.center_el += de

    @staticmethod
    def _azimuth_diff(a1, a2):
        """Returns shortest azimuth difference (degrees)."""
        diff = (a1 - a2 + 180) % 360 - 180
        return abs(diff)

    def is_satellite_in_view(self, sat_az, sat_el):
        """True circular FoV using spherical geometry."""
        dist = spherical_distance(self.center_az, self.center_el, sat_az, sat_el)
        return dist <= self.scope_radius

    def compute_visibility(self, satellite_list):
        """Determine which satellites are inside FoV."""
        self.satellites_in_view = [
            sat for sat in satellite_list
            if self.is_satellite_in_view(sat["az"], sat["zenith"])
        ]
        return len(self.satellites_in_view)

class AntennaControl:
    """
    Manages multiple antennas.
    You can specify N antennas at initialization.
    """

    def __init__(self, num_antennas=3, default_scope_radius=30.0):
        self.num_antennas = num_antennas
        self.default_scope_radius = default_scope_radius

        # Create antennas positioned evenly around the horizon by default
        self.antennas = []
        spacing = 360.0 / num_antennas

        for i in range(num_antennas):
            initial_az = i * spacing
            ant = Antenna(
                antenna_id=i,
                center_az=initial_az,
                center_el=55.0,
                scope_radius=self.default_scope_radius
            )
            self.antennas.append(ant)


    def get_states(self):
        """Returns list of antenna pointing directions + roles."""
        return [
            {
                "id": ant.id,
                "az": ant.center_az,
                "el": ant.center_el,
                "role": ant.role,
                "visible": len(ant.satellites_in_view)
            }
            for ant in self.antennas
        ]


    def compute_all_visibility(self, satellite_list):
        """Compute visibility for all antennas."""
        total = 0
        for ant in self.antennas:
            total += ant.compute_visibility(satellite_list)
        return total

    def assign_roles(self):
        """
        Placeholder logic:
        - antennas with most visible satellites become static
        - rest become predictive

        Optimizer will later override this with better logic.
        """
        # Sort antennas by current satellite count
        sorted_ants = sorted(
            self.antennas,
            key=lambda a: len(a.satellites_in_view),
            reverse=True
        )

        if len(sorted_ants) >= 1:
            sorted_ants[0].role = "STATIC_PRIMARY"
            sorted_ants[0].locked = True

        if len(sorted_ants) >= 2:
            sorted_ants[1].role = "STATIC_SECONDARY"
            sorted_ants[1].locked = True

        # Remaining automove
        for ant in sorted_ants[2:]:
            ant.role = "PREDICTIVE"
            ant.locked = False



class SatelliteOnlyVisualizer:
    """
    Visualizes satellite positions over time in a polar plot.
    Accepts:
        - timeline: { timestamp -> [ {prn, az, zenith, range}, ... ] }
        - timestamps: sorted list of timestamps
    """

    def __init__(self, timeline, timestamps):
        self.timeline = timeline
        self.timestamps = timestamps
        self.current_idx = 0

        # Setup polar plot
        self.fig, self.ax = plt.subplots(subplot_kw={'projection': 'polar'}, figsize=(10, 10))
        self.fig.canvas.mpl_connect('key_press_event', self.on_key)

        # Initial draw
        self.update_plot()

    def update_plot(self):
        t = self.timestamps[self.current_idx]
        sats = self.timeline[t]

        self.ax.clear()
        self.ax.set_theta_zero_location('N')  # 0° at top
        self.ax.set_theta_direction(-1)       # Clockwise
        self.ax.set_rlim(0, 90)               # Zenith from 0° to 90°
        self.ax.set_title(f"Timestamp {self.current_idx+1}/{len(self.timestamps)}: {t}")

        # Plot satellites
        if sats:
            theta = np.deg2rad([s['az'] for s in sats])
            r = [90 - s['zenith'] for s in sats]  # Convert elevation → polar radius
            self.ax.scatter(theta, r, s=50, c='blue', edgecolors='black', marker='o', label='Satellites')

        # # Optional: reference circles at 30°, 60°, 90° elevation
        # for elev in [30, 60, 90]:
        #     self.ax.plot(np.linspace(0, 2*np.pi, 400), np.full(400, 90 - elev), linestyle='dotted', color='gray', alpha=0.5)
        #     self.ax.text(np.pi/4, 90 - elev + 1, f"{elev}°", color='gray')

        self.ax.legend(loc='upper left', bbox_to_anchor=(1.05, 1.0))
        self.fig.canvas.draw_idle()

    def on_key(self, event):
        if event.key == 'right':
            self.current_idx = (self.current_idx + 1) % len(self.timestamps)
            self.update_plot()
        elif event.key == 'left':
            self.current_idx = (self.current_idx - 1) % len(self.timestamps)
            self.update_plot()


class AntennaVisualizer:
    """
    Visualizes:
      - Satellites
      - Antenna pointing directions
      - Circular antenna FoV (scope_radius)
    """

    def __init__(self, timeline, timestamps, antenna_control):
        self.timeline = timeline
        self.timestamps = timestamps
        self.ant_ctrl = antenna_control
        self.current_idx = 0

        # Setup polar plot
        self.fig, self.ax = plt.subplots(
            subplot_kw={'projection': 'polar'},
            figsize=(10, 10)
        )
        self.fig.canvas.mpl_connect('key_press_event', self.on_key)

        self.update_plot()

    def update_plot(self):
        t = self.timestamps[self.current_idx]
        sats = self.timeline[t]

        # Recompute visibility for all antennas
        self.ant_ctrl.compute_all_visibility(sats)

        # Clear plot
        self.ax.clear()

        # Polar config
        self.ax.set_theta_zero_location('N')
        self.ax.set_theta_direction(-1)
        self.ax.set_rlim(0, 90)
        self.ax.set_title(
            f"Timestamp {self.current_idx + 1}/{len(self.timestamps)}   {t}"
        )

        # 1) Plot satellites
        if sats:
            theta = np.deg2rad([s['az'] for s in sats])
            r = [90 - s['zenith'] for s in sats]
            self.ax.scatter(theta, r, s=50, c='blue',
                            edgecolors='black', marker='o',
                            label='Satellites')

        # 2) Plot antennas with circular FoV
        for ant in self.ant_ctrl.antennas:
            draw_antenna_circle(self.ax, ant)

        # Legend
        self.ax.legend(loc='upper left', bbox_to_anchor=(1.05, 1.0))
        self.fig.canvas.draw_idle()

    def on_key(self, event):
        if event.key == 'right':
            self.current_idx = (self.current_idx + 1) % len(self.timestamps)
            self.update_plot()
        elif event.key == 'left':
            self.current_idx = (self.current_idx - 1) % len(self.timestamps)
            self.update_plot()


class AntennaStatsVisualizer:
    """
    Visualizes the number of satellites in view over time.
    - Total satellites in view as the upper bound
    - Individual antennas stacked underneath
    """

    def __init__(self, timestamps, antenna_control):
        self.timestamps = timestamps
        self.ant_ctrl = antenna_control
        self.num_antennas = len(antenna_control.antennas)
        self.stats_history = {ant.id: [] for ant in self.ant_ctrl.antennas}

        # Plot setup
        self.fig, self.ax = plt.subplots(figsize=(12, 5))
        self.ax.set_title("Satellites in View per Antenna Over Time")
        self.ax.set_xlabel("Time Step")
        self.ax.set_ylabel("Number of Satellites")
        self.ax.grid(True)

    def record_stats(self, satellite_list):
        """Compute current visibility and record counts per antenna"""
        self.ant_ctrl.compute_all_visibility(satellite_list)
        for ant in self.ant_ctrl.antennas:
            self.stats_history[ant.id].append(len(ant.satellites_in_view))

    def plot_stats(self):
        self.ax.clear()
        self.ax.set_title("Satellites in View per Antenna Over Time")
        self.ax.set_xlabel("Time Step")
        self.ax.set_ylabel("Number of Satellites")
        self.ax.grid(True)

        # Stack antennas
        data = np.array([self.stats_history[ant.id] for ant in self.ant_ctrl.antennas])
        if data.size == 0:
            return

        # Use only the number of recorded steps so far
        time_steps = range(data.shape[1])  # number of recorded timestamps

        colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']  # extendable

        self.ax.stackplot(time_steps, data, labels=[f"Antenna {ant.id}" for ant in self.ant_ctrl.antennas],
                          colors=colors[:self.num_antennas], alpha=0.6)

        # Draw total line on top
        total = np.sum(data, axis=0)
        self.ax.plot(time_steps, total, color='black', linestyle='--', label='Total', linewidth=1.5)

        self.ax.legend(loc='upper left')
        self.fig.canvas.draw_idle()


    def update(self, satellite_list):
        """Convenience: record + plot in one step"""
        self.record_stats(satellite_list)
        self.plot_stats()




class TestAntennaMovementVisualizer:
    """
    A sandbox visualizer that lets you move antennas manually
    using keyboard input. Useful for testing FoV geometry, 
    slewing limits, roles, etc.
    """

    def __init__(self, antenna_control):
        self.ant_ctrl = antenna_control
        self.selected_ant = 0  # default selected antenna

        self.fig, self.ax = plt.subplots(
            subplot_kw={'projection': 'polar'},
            figsize=(10, 10)
        )
        self.fig.canvas.mpl_connect('key_press_event', self.on_key)

        self.update_plot()

    # ============================================================
    def update_plot(self):
        self.ax.clear()

        self.ax.set_theta_zero_location('N')
        self.ax.set_theta_direction(-1)
        self.ax.set_rlim(0, 90)
        self.ax.set_title(
            f"Test Antenna Control   (Selected Antenna: {self.selected_ant})"
        )

        # Draw antennas
        for ant in self.ant_ctrl.antennas:
            draw_antenna_circle(self.ax, ant)

        self.ax.legend(loc='upper left', bbox_to_anchor=(1.05, 1.0))
        self.fig.canvas.draw_idle()

    # Keyboard controls
    def on_key(self, event):
        ant = self.ant_ctrl.antennas[self.selected_ant]

        # Select antenna (0–9)
        if event.key.isdigit():
            idx = int(event.key)
            if idx < len(self.ant_ctrl.antennas):
                self.selected_ant = idx
                self.update_plot()
            return

        # Movement controls
        if event.key == 'left':
            ant.center_az = (ant.center_az - 2) % 360
        elif event.key == 'right':
            ant.center_az = (ant.center_az + 2) % 360
        elif event.key == 'up':
            ant.center_el = min(90, ant.center_el + 2)
        elif event.key == 'down':
            ant.center_el = max(0, ant.center_el - 2)

        # Change scope radius
        elif event.key == '+':
            ant.scope_radius = min(90, ant.scope_radius + 2)
        elif event.key == '-':
            ant.scope_radius = max(1, ant.scope_radius - 2)

        # Toggle lock/unlock
        elif event.key == 'l':
            ant.locked = not ant.locked

        # Cycle role
        # Currently unused feature
        elif event.key == 'r':
            cycle = ["IDLE", "STATIC_PRIMARY", "STATIC_SECONDARY", "PREDICTIVE"]
            ind = cycle.index(ant.role)
            ant.role = cycle[(ind + 1) % len(cycle)]

        # Reset all antennas
        elif event.key == ' ':
            for i, a in enumerate(self.ant_ctrl.antennas):
                a.center_az = i * (360 / len(self.ant_ctrl.antennas))
                a.center_el = 45
                a.scope_radius = self.ant_ctrl.antennas[0].scope_radius

        self.update_plot()

def run_manual_setup(antenna_control):
    TestAntennaMovementVisualizer(antenna_control)
    plt.show()  # user configures everything here

def run_simulation(dp, antenna_control):
    antenna_stats_viz = AntennaStatsVisualizer(dp.timestamps, antenna_control)

    for t in dp.timestamps:
        sats = dp.get_satellites_at(t)
        antenna_control.compute_all_visibility(sats)
        antenna_stats_viz.update(sats)

    plt.show()

def choose_processed_coordinate_file(folder="./../data/processed_coordinates"):
    folder_path = Path(folder)

    files = sorted([f for f in folder_path.iterdir() if f.is_file() and f.suffix == ".csv"])

    if not files:
        raise FileNotFoundError(f"No CSV files found in {folder_path}")

    print("\nAvailable datasets:\n")

    for i, f in enumerate(files):
        print(f"[{i}] {f.name}")

    print("\nEnter index of file to use:")
    
    while True:
        try:
            choice = int(input("> "))
            if 0 <= choice < len(files):
                selected = files[choice]
                print(f"\nSelected: {selected.name}\n")
                return str(selected)
            else:
                print("Invalid index, try again.")
        except ValueError:
            print("Please enter a number.")

def choose_num_antennas():
    MIN_ANTS = 1
    WARN_ANTS = 15
    MAX_ANTS = 30

    while True:
        choice = input(f"Enter number of antennas ({MIN_ANTS}-{MAX_ANTS}): ").strip()

        if not choice.isdigit():
            print("Invalid input. Please enter a whole number.")
            continue

        num = int(choice)

        if num < MIN_ANTS:
            print(f"Must be at least {MIN_ANTS}.")
            continue

        if num > MAX_ANTS:
            print(f"Too many antennas. Capping at {MAX_ANTS}.")
            num = MAX_ANTS

        if num > WARN_ANTS:
            print("Warning: More than 15 antennas may cause lag in visualization.")

        return num

def main():
    all_sats_csv = choose_processed_coordinate_file()
    num_antennas = choose_num_antennas()
    dp = DataProvider(
        all_sats_csv,
        "./../data/excluded_prns/invalid_prns.csv"
    )

    antenna_control = AntennaControl(
        num_antennas,
        default_scope_radius=30
    )

    # Manual setup
    TestAntennaMovementVisualizer(antenna_control)
    plt.show()  # block until user closes window

    print("Preparing timestamps...")

    # Time simulation viewer
    AntennaVisualizer(dp.timeline, dp.timestamps, antenna_control)
    plt.show()  # user steps through time with arrows

    print("Calculating statistics...")
    # Final stats
    stats = AntennaStatsVisualizer(dp.timestamps, antenna_control)

    for t in dp.timestamps:
        sats = dp.get_satellites_at(t)
        antenna_control.compute_all_visibility(sats)
        stats.update(sats)

    plt.show()

if __name__ == "__main__":
    main()
