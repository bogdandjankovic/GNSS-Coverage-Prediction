"""
example_iss_tracking.py

ISS Tracking Example. Demonstrates fetching ISS TLE, propagating orbit, and
visualizing in 3D.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import sys
from pathlib import Path

# Add python directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "python"))

from leosatnet import TLEFetcher, SatellitePropagator, SatelliteVisualizer
from datetime import datetime, timedelta


def main():
    print("=" * 60)
    print("ISS Tracking Example")
    print("=" * 60)
    print()
    
    # Step 1: Fetch ISS TLE
    print("Step 1: Fetching ISS TLE from Celestrak...")
    fetcher = TLEFetcher(cache_enabled=True)
    iss_tle = fetcher.fetch_iss()
    
    if not iss_tle:
        print("ERROR: Failed to fetch ISS TLE")
        return
    
    print(f"✓ Fetched TLE for: {iss_tle.name}")
    print(f"  Epoch: {iss_tle.epoch}")
    print(f"  Catalog Number: {iss_tle.catalog_number}")
    print()
    
    # Step 2: Initialize propagator
    print("Step 2: Initializing SGP4 propagator...")
    propagator = SatellitePropagator()
    propagator.add_satellite(iss_tle)
    
    # Calculate orbital period
    period = propagator.get_orbital_period(iss_tle.catalog_number)
    print(f"✓ ISS Orbital Period: {period.total_seconds() / 60:.1f} minutes")
    print()
    
    # Step 3: Propagate trajectory for one orbit
    print("Step 3: Propagating ISS trajectory for one orbit...")
    start_time = datetime.utcnow()
    end_time = start_time + period
    time_step = timedelta(minutes=1)
    
    trajectory = propagator.propagate_trajectory(
        iss_tle.catalog_number,
        start_time,
        end_time,
        time_step
    )
    
    print(f"✓ Propagated {len(trajectory)} state vectors")
    print(f"  Start: {trajectory[0].epoch}")
    print(f"  End: {trajectory[-1].epoch}")
    print()
    
    # Print current state
    current_state = trajectory[0]
    print("Current ISS State:")
    print(f"  Position: {current_state.position / 1000} km")
    print(f"  Velocity: {current_state.velocity / 1000} km/s")
    altitude = (np.linalg.norm(current_state.position) - 6371000) / 1000
    print(f"  Altitude: {altitude:.1f} km")
    print()
    
    # Step 4: Visualize in 3D
    print("Step 4: Creating 3D visualization...")
    viz = SatelliteVisualizer(title="ISS Orbit Visualization")
    viz.add_satellite_trajectory(trajectory, "ISS", color='cyan')
    
    # Save and display
    output_path = "outputs/iss_orbit.html"
    viz.render(show=True, save_path=output_path)
    
    print(f"✓ Visualization saved to: {output_path}")
    print()
    print("=" * 60)
    print("ISS tracking complete!")
    print("=" * 60)


if __name__ == "__main__":
    import numpy as np
    main()
