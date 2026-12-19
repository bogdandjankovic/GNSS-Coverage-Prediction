"""
live_passes.py

Displays real-time GPS satellite locations above a user-chosen observer
location. Retrieves data from a JSON server hosted by live_sat_server.py

Organization:
    Purdue Northwest

Authors:
    Amadeo Kincaid Rivadeneyra
    Wei Dai

Date:
    2026-07-08
"""

import socket
import json
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from collections import defaultdict
import threading
import os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)

# CONFIG
STREAM_HOST = "127.0.0.1"
STREAM_PORT = 9000

# shared state
latest_constellation = None
state_lock = threading.Lock()
stream_connected = False

# stable colors
color_map = {}
color_cycle = plt.get_cmap("tab20")


# COORDS
def lla_to_ecef(lat_deg, lon_deg, alt=0.0):
    a = 6378137.0
    f = 1 / 298.257223563
    e2 = f * (2 - f)

    lat = np.radians(lat_deg)
    lon = np.radians(lon_deg)

    N = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)

    x = (N + alt) * np.cos(lat) * np.cos(lon)
    y = (N + alt) * np.cos(lat) * np.sin(lon)
    z = (N * (1 - e2) + alt) * np.sin(lat)

    return np.array([x, y, z])


def ecef_to_az_el(sat, obs_lat, obs_lon, obs_ecef):
    x, y, z = sat
    xo, yo, zo = obs_ecef

    dx, dy, dz = x - xo, y - yo, z - zo

    slat = np.sin(obs_lat)
    clat = np.cos(obs_lat)
    slon = np.sin(obs_lon)
    clon = np.cos(obs_lon)

    e = -slon * dx + clon * dy
    n = -slat * clon * dx - slat * slon * dy + clat * dz
    u =  clat * clon * dx + clat * slon * dy + slat * dz

    az = np.arctan2(e, n)
    el = np.arctan2(u, np.sqrt(e**2 + n**2))

    return np.degrees(az) % 360, np.degrees(el)


# STREAM
def connect_stream():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((STREAM_HOST, STREAM_PORT))
    return sock.makefile("r")


def read_stream(stream):
    for line in stream:
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


# STREAM THREAD
def stream_reader():
    global latest_constellation, stream_connected

    print("[STREAM] connecting...")

    try:
        stream = connect_stream()
        data_gen = read_stream(stream)

        stream_connected = True
        print("[STREAM] connected OK")

        for msg in data_gen:
            if msg.get("type") != "constellation":
                continue

            with state_lock:
                latest_constellation = msg

    except Exception as e:
        print("[STREAM ERROR]", e)


# MAIN PLOT
def plot_live(observer_lat, observer_lon):

    global ani

    print("[INFO] Connecting...")

    threading.Thread(target=stream_reader, daemon=True).start()

    obs_ecef = lla_to_ecef(observer_lat, observer_lon)
    obs_lat = np.radians(observer_lat)
    obs_lon = np.radians(observer_lon)

    fig = plt.figure(figsize=(10, 10))
    ax = fig.add_subplot(111, polar=True)

    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_rlim(0, 90)
    ax.grid(True)

    sat_tracks = defaultdict(list)

    def update(_):

        with state_lock:
            msg = latest_constellation

        if not msg:
            print("[UI] waiting for data...")
            return []

        sats = msg.get("satellites", [])

        for sat in sats:
            prn = sat["prn"]
            ecef = sat["ecef"]

            sat_vec = np.array([
                ecef["x"],
                ecef["y"],
                ecef["z"]
            ])

            az, el = ecef_to_az_el(
                sat_vec,
                obs_lat,
                obs_lon,
                obs_ecef
            )

            if el < 0:
                continue

            theta = np.radians(az)
            r = 90 - el

            sat_tracks[prn].append((theta, r))

            # keep bounded memory ONLY
            if len(sat_tracks[prn]) > 80:
                sat_tracks[prn] = sat_tracks[prn][-80:]

        ax.clear()

        ax.set_theta_zero_location("N")
        ax.set_theta_direction(-1)
        ax.set_rlim(0, 90)
        ax.grid(True)

        # Angles where labels go (in degrees)
        cardinal_angles = [0, 45, 90, 135, 180, 225, 270, 315]
        # Text labels matching those angles
        cardinal_labels = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
        
        # Apply the text labels to the angular grid lines
        ax.set_thetagrids(cardinal_angles, labels=cardinal_labels, fontsize=9, fontweight='bold')

        for prn, pts in sat_tracks.items():
            if len(pts) < 2:
                continue

            pts = np.array(pts)

            if prn not in color_map:
                color_map[prn] = color_cycle(len(color_map) % 20)

            c = color_map[prn]

            ax.plot(pts[:, 0], pts[:, 1], color=c, linewidth=1)
            ax.plot(pts[-1, 0], pts[-1, 1], "o", color=c)

        # print(f"[UI] rendering {len(sats)} sats")


        legend_labels = []
        legend_handles = []

        for prn in sorted(color_map.keys()):
            c = color_map[prn]

            # dummy point for legend
            handle, = ax.plot([], [], color=c, marker='o', linestyle='')

            legend_handles.append(handle)
            legend_labels.append(f"PRN {prn}")

        ax.legend(
            legend_handles,
            legend_labels,
            loc="upper right",
            fontsize=7,
            framealpha=0.7,
            title="GPS Satellites"
        )

        return []

    print("[INFO] Starting plot window...")

    ani = animation.FuncAnimation(
        fig,
        update,
        interval=100,
        blit=False
    )

    plt.show()


# MAIN
def main():

    print("\n=== OBSERVER LOCATION ===")
    print("[1] Chicago")
    print("[2] Custom lat/lon")

    choice = input("Select option: ").strip()

    if choice == "1":
        print("[INFO] Using Chicago")
        lat, lon = 41.8781, -87.6298
    else:
        lat = float(input("Latitude: "))
        lon = float(input("Longitude: "))

    plot_live(lat, lon)


if __name__ == "__main__":
    main()