"""
calibrate_laser_control.py

Calculates homography matrix using 4+ pairs of motor/plot coordinates measured
by the user, to be used for programs which require a laser pointer such as
send_control_passes_animated.py

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Amadeo Kincaid
    Wei Dai

Date:
    2026-07-08
"""

import numpy as np
import matplotlib.pyplot as plt
import os
import sys
from functools import partial
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gps_common.coordinates import apply_homography, graph_to_plane  # noqa: E402
from gps_common.motor import manual_motor_control, send_motor_command  # noqa: E402

os.chdir(Path(__file__).resolve().parent)

# CONFIGURATION

url = "http://192.168.1.14:5000/send_command"
send_command = partial(send_motor_command, url)

# HOMOGRAPHY SOLVER

def compute_homography(graph_pts, laser_pts):
    A = []

    for (x, y), (u, v) in zip(graph_pts, laser_pts):
        A.append([x, y, 1, 0, 0, 0, -u*x, -u*y])
        A.append([0, 0, 0, x, y, 1, -v*x, -v*y])

    A = np.array(A)
    b = np.array([coord for pt in laser_pts for coord in pt])


    h, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
    H = np.append(h, 1).reshape(3, 3)
    # Turns vector of h values into H transformation matrix with h9 = 1

    return H

# CALIBRATION INPUT MODE

def calibration_mode():
    graph_points = []
    laser_points = []

    print("\nCalibration Mode")
    print("For each point:")
    print("1) Move laser manually until it hits graph location")
    print("2) Enter graph az el (0=N, 90=E, etc.)")
    print("3) Enter laser az el used to hit it")
    print("Type 'done' when finished\n")

    while True:
        line = input("Graph az el (or 'done'): ").strip()
        if line.lower() == "done":
            break

        try:
            g_az, g_zen = map(float, line.split())
            l_line = input("Laser az el: ").strip()
            l_az, l_el = map(float, l_line.split())

            gx, gy = graph_to_plane(g_az, g_zen)

            graph_points.append((gx, gy))
            laser_points.append((l_az, l_el))

            print("Point recorded.\n")
        except ValueError:
            print("Invalid input. Try again.\n")

    return graph_points, laser_points


def plot_graph():
    fig = plt.figure(figsize=(10, 10), dpi=100)

    ax = fig.add_subplot(111, polar=True)

    fig.subplots_adjust(
        left=0.05,
        right=0.95,
        bottom=0.05,
        top=0.95
    )

    ax.set_theta_zero_location('N')   # 0° = North
    ax.set_theta_direction(-1)        # clockwise
    ax.set_rlim(0, 90)                # radius = 0 to 90 (zenith style)
    ax.set_thetagrids(np.arange(0, 360, 10))

    ax.grid(True)
    ax.set_title("Empty Graph for Calibration")
    plt.show(block=False)

# MAIN PROGRAM

def main():
    send_command(0.0, 0.0)
    plot_graph()
    print("LASER HOMOGRAPHY CALIBRATION TOOL\n")

    print("Step 1: Use manual control to find laser angles.")
    manual_motor_control(send_command)

    print("\nStep 2: Enter calibration point pairs.")
    graph_pts, laser_pts = calibration_mode()

    if len(graph_pts) < 4:
        print("Need at least 4 calibration points.")
        return

    H = compute_homography(graph_pts, laser_pts)

    print("\n==============================")
    print("HOMOGRAPHY MATRIX (Copy This)")
    print("==============================\n")
    print("H = np.array([")
    for row in H:
        print(f"    [{row[0]}, {row[1]}, {row[2]}],")
    print("])")

    print("\n==============================")
    print("Calibration Residuals")
    print("==============================\n")

    total_error = 0

    for (gx, gy), (lu, lv) in zip(graph_pts, laser_pts):
        pu, pv = apply_homography(H, gx, gy)
        error = np.sqrt((pu - lu)**2 + (pv - lv)**2)
        total_error += error
        print(f"Graph ({gx:.3f}, {gy:.3f}) -> "
              f"Predicted ({pu:.3f}, {pv:.3f}) "
              f"Actual ({lu}, {lv}) "
              f"Error = {error:.4f}")

    print("\nAverage error:", total_error / len(graph_pts))
    print("\nCalibration complete.")

if __name__ == "__main__":
    main()
