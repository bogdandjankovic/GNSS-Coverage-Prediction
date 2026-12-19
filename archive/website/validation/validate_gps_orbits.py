"""
validate_gps_orbits.py

Validates the GPS satellite locations in constellations.json

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import json
import math

with open('constellations.json', 'r') as f:
    data = json.load(f)

gps = [c for c in data if c['name'] == 'GPS'][0]

EARTH_R = 6371.0
GPS_EXPECTED_R = 26571.0

print(f"{'Idx':>3s}  {'Name':25s}  {'Radius(km)':>12s}  {'Alt(km)':>10s}  {'Status'}")
print("-" * 75)

for i, p in enumerate(gps['positions']):
    r = math.sqrt(p[0]**2 + p[1]**2 + p[2]**2) / 1000.0
    alt = r - EARTH_R
    name = gps['names'][i] if i < len(gps.get('names', [])) else f"GPS-{i}"
    status = "ANOMALOUS" if abs(r - GPS_EXPECTED_R) > 2000 else "ok"
    print(f"[{i:2d}]  {name:25s}  {r:12.1f}  {alt:10.1f}  {status}")

# Also check trajectory for anomalous sat
print("\n\nTrajectory check for anomalous satellites:")
for i, traj in enumerate(gps.get('trajectories', [])):
    name = gps['names'][i] if i < len(gps.get('names', [])) else f"GPS-{i}"
    radii = [math.sqrt(pt[0]**2 + pt[1]**2 + pt[2]**2) / 1000 for pt in traj]
    avg = sum(radii) / len(radii)
    if abs(avg - GPS_EXPECTED_R) > 2000:
        print(f"  [{i:2d}] {name}: avg_r={avg:.1f} km, min={min(radii):.1f}, max={max(radii):.1f}, spread={max(radii)-min(radii):.1f}")
