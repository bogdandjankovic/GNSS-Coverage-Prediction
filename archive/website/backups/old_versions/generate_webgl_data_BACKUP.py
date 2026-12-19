"""
generate_webgl_data.py

Generates constellations.json by fetching GPS and Starlink satellite data
online.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""
import json
from datetime import datetime
import os
from pathlib import Path
from python.leosatnet.tle_fetcher import TLEFetcher
from python.leosatnet.propagator import SatellitePropagator
import sys
os.chdir(Path(__file__).resolve().parent)


# Add python directory to path
sys.path.insert(0, str(Path(__file__).parent / "python"))

def generate_data():
    # Initialize
    fetcher = TLEFetcher()
    propagator = SatellitePropagator()
    from datetime import timezone
    now = datetime.now(timezone.utc)
    from skyfield.framelib import itrs
    
    # Pre-calculate time object for both loops
    ts = propagator.ts
    t = ts.from_datetime(now)
    
    output_data = []

    # 1. GPS Constellation
    print("Fetching GPS TLEs...", file=sys.stderr)
    gps_tles = fetcher.fetch_celestrak("gps-ops")
    print(f"Propagating {len(gps_tles)} GPS satellites...", file=sys.stderr)
    
    gps_positions = []
    gps_names = []
    gps_trajectories = []
    
    # 12 hour propagation
    trajectory_steps = 72 # 10 min intervals for 12 hours
    from datetime import timedelta

    propagator.add_satellites(gps_tles)
    for tle in gps_tles:
        try:
            if tle.catalog_number in propagator.satellites:
                sat = propagator.satellites[tle.catalog_number]
                # Position
                xyz = sat.at(t).frame_xyz(itrs).m
                gps_positions.append([xyz[0], xyz[2], -xyz[1]]) 
                gps_names.append(tle.name)
                
                # Trajectory
                traj = []
                for i in range(trajectory_steps):
                    future = now + timedelta(minutes=i*10)
                    tf = ts.from_datetime(future)
                    fxyz = sat.at(tf).frame_xyz(itrs).m
                    traj.append([fxyz[0], fxyz[2], -fxyz[1]])
                gps_trajectories.append(traj)

        except Exception:
            continue
            
    output_data.append({
        "name": "GPS",
        "color": "#00FF00", # Green
        "size": 500000,
        "positions": gps_positions,
        "names": gps_names,
        "trajectories": gps_trajectories
    })

    # 2. Starlink Constellation
    print("Fetching Starlink TLEs (this may take a moment)...", file=sys.stderr)
    starlink_tles = fetcher.fetch_celestrak("starlink")
    print(f"Propagating {len(starlink_tles)} Starlink satellites...", file=sys.stderr)
    
    starlink_positions = []
    starlink_names = []
    propagator.add_satellites(starlink_tles)
    
    # Pre-calculate time object to avoid overhead
    ts = propagator.ts
    t = ts.from_datetime(now)
    
    # Import ITRS frame for ECEF conversion
    from skyfield.framelib import itrs
    
    for tle in starlink_tles:
        try:
            # Optimization: Access Skyfield object directly
            if tle.catalog_number in propagator.satellites:
                 sat = propagator.satellites[tle.catalog_number]
                 # Use standard frame_xyz method
                 xyz = sat.at(t).frame_xyz(itrs).m
                 starlink_positions.append([xyz[0], xyz[2], -xyz[1]])
                 starlink_names.append(tle.name)
        except Exception as e:
            # Print first error and break/continue to avoid spam, or just print a counter
            if len(starlink_positions) == 0:
                print(f"Error in starlink loop: {e}", file=sys.stderr)
            continue
            
    output_data.append({
        "name": "Starlink",
        "color": "#00FFFF", # Cyan
        "size": 80000, # Smaller than GPS
        "positions": starlink_positions,
        "names": starlink_names
    })

    # Write to file

    output_path = Path(__file__).parent / "outputs" / "constellations.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w') as f:
        json.dump(output_data, f) # No indent to save space
    
    print(f"Successfully wrote {len(gps_positions)} GPS and {len(starlink_positions)} Starlink satellites to constellations.json", file=sys.stderr)

if __name__ == "__main__":
    generate_data()
