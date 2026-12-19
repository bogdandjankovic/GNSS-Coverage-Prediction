"""
gps_solver.py

Calculates a satellite's ECEF location at a specific time using provided
ephemeris data.

Organization:
    Purdue Northwest

Authors:
    Amadeo Kincaid Rivadeneyra
    Wei Dai

Date:
    2026-07-08
"""

import numpy as np
import os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)

# Constants (GPS ICD-GPS-200)
MU = 3.986005e14
OMEGA_E = 7.2921151467e-5
F_REL = -4.442807633e-10


def gps_satellite_position(eph, tk):
    """
    Fully ICD-compliant GPS broadcast orbit model.

    INPUT:
        eph : RTCM 1019 / RINEX broadcast ephemeris object
        tk  : time elapsed from ephemeris reference epoch TOE (seconds)

    OUTPUT:
        (x, y, z) : numpy array containing ECEF coordinates in meters
        rel_corr  : relativistic clock correction factor (seconds)
    """

    # 1. Broadcast parameters & Semi-circle to Radian conversion
    A = eph.DF092 ** 2          # Semi-major axis (meters^1/2 squared -> meters)
    e = eph.DF090               # Eccentricity (dimensionless)
    toe = eph.DF093             # Time of ephemeris (seconds)

    # Core angular elements (Convert semi-circles to radians by multiplying by pi)
    M0 = eph.DF088 * np.pi
    dn = eph.DF087 * np.pi
    omega = eph.DF099 * np.pi
    i0 = eph.DF097 * np.pi
    Omega0 = eph.DF095 * np.pi
    Omega_dot = eph.DF100 * np.pi
    IDOT = eph.DF079 * np.pi

    # Harmonic corrections (Stored directly in radians or meters)
    Cuc = eph.DF089
    Cus = eph.DF091
    Crc = eph.DF098
    Crs = eph.DF086
    Cic = eph.DF094
    Cis = eph.DF096

    # 2. Correct mean motion & mean anomaly
    n0 = np.sqrt(MU / (A ** 3))
    n = n0 + dn
    M = M0 + n * tk
    M = np.mod(M, 2 * np.pi)

    # 4. Solve Kepler Equation (Newton-Raphson)
    E = M
    for _ in range(10):
        E = E - (E - e * np.sin(E) - M) / (1 - e * np.cos(E))

    # 5. True anomaly & Argument of Latitude
    sin_v = (np.sqrt(1 - e**2) * np.sin(E)) / (1 - e * np.cos(E))
    cos_v = (np.cos(E) - e) / (1 - e * np.cos(E))
    v = np.arctan2(sin_v, cos_v)

    phi = v + omega

    # 6. Harmonic corrections
    du = Cus * np.sin(2 * phi) + Cuc * np.cos(2 * phi)
    dr = Crs * np.sin(2 * phi) + Crc * np.cos(2 * phi)
    di = Cis * np.sin(2 * phi) + Cic * np.cos(2 * phi)

    u = phi + du
    r = A * (1 - e * np.cos(E)) + dr
    i = i0 + di + IDOT * tk

    # 7. Orbital plane position positions
    x_orb = r * np.cos(u)
    y_orb = r * np.sin(u)

    # 8. Corrected longitude of ascending node (ECEF tracking)
    Omega = Omega0 + (Omega_dot - OMEGA_E) * tk - (OMEGA_E * toe)

    # 9. Final ECEF coordinates
    x = x_orb * np.cos(Omega) - y_orb * np.cos(i) * np.sin(Omega)
    y = x_orb * np.sin(Omega) + y_orb * np.cos(i) * np.cos(Omega)
    z = y_orb * np.sin(i)

    # 10. Relativistic clock correction
    rel_corr = F_REL * e * np.sqrt(A) * np.sin(E)

    return np.array([x, y, z]), rel_corr