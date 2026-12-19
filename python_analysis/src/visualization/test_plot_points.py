"""
test_plot_points.py

Tests homography accuracy by pointing laser to the edges of the projected
skyview plot.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import time
import math
import numpy as np
import os
import sys
from functools import partial
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gps_common.coordinates import apply_homography, graph_to_plane  # noqa: E402
from gps_common.motor import send_motor_command  # noqa: E402

os.chdir(Path(__file__).resolve().parent)

# Configuration
url = "http://192.168.1.14:5000/send_command"  # Change if needed
send_command = partial(send_motor_command, url)

measured_radius = 14.75 #inches

H = np.array([
    [-0.2592592592592582, -9.76315789473684, 3.499999999999993],
    [-9.296296296296285, -0.4736842105263171, 4.666666666666662],
    [-0.07407407407407085, -0.10526315789473586, 1.0],
])

def x_y_z_to_camera_angle(x, y, z):
    """
    Convert coordinates to azimuth and elevation.
    X = North, Y = East, Z = Up
    Azimuth: -180 to 180 degrees
    Elevation: degrees above XY plane
    """
    # Azimuth: atan2(East, North)
    camera_azimuth = math.degrees(math.atan2(y, x))
    
    # Normalize camera_azimuth to -180° to +180°
    if camera_azimuth > 180:
        camera_azimuth -= 360
    elif camera_azimuth < -180:
        camera_azimuth += 360
    
    # Elevation: atan2(Z, horizontal distance)
    camera_elevation = math.degrees(math.atan2(z, math.sqrt(x**2 + y**2)))
    
    return camera_azimuth, camera_elevation


center = 0
outer_edge = 90
top = 0
right = 90
bottom = 180
left = 270

positions = [(center, center), 
             (top, outer_edge), 
             (right, outer_edge), 
             (bottom, outer_edge), 
             (left, outer_edge)]

def main():
    i = 0
    while i < 10:
        for pos in positions:
            az, el = pos
            x, y = graph_to_plane(az, el)
            laser_az, laser_el = apply_homography(H, x, y)
            send_command(laser_az, laser_el)
            time.sleep(1)
        i += 1


if __name__ == "__main__":
    main()
