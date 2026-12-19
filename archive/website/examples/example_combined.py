"""
example_combined.py

Combined ISS and GPS Visualization. Demonstrates visualizing both ISS and GPS
constellation together.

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

from leosatnet import TLEFetcher, SatellitePropagator, SatelliteVisualizer, StateValidator
from datetime import datetime, timedelta
import numpy as np


def main():
    print("=" * 60)
    print("ISS + GPS Combined Visualization")
    print("=" * 60)
    print()
    
    # Step 1: Fetch TLEs
    print("Step 1: Fetching TLEs...")
    fetcher = TLEFetcher(cache_enabled=True)
    
    iss_tle = fetcher.fetch_iss()
    gps_tles = fetcher.fetch_gps()
    
    print("✓ Fetched ISS TLE")
    print(f"✓ Fetched {len(gps_tles)} GPS satellites")
    print()
    
    # Step 2: Initialize propagator
    print("Step 2: Initializing propagator...")
    propagator = SatellitePropagator()
    propagator.add_satellite(iss_tle)
    propagator.add_satellites(gps_tles)
    print(f"✓ Added {1 + len(gps_tles)} satellites")
    print()
    
    # Step 3: Propagate
    print("Step 3: Propagating orbits...")
    current_time = datetime.utcnow()
    
    # ISS trajectory for one orbit
    iss_period = propagator.get_orbital_period(iss_tle.catalog_number)
    iss_trajectory = propagator.propagate_trajectory(
        iss_tle.catalog_number,
        current_time,
        current_time + iss_period,
        timedelta(minutes=1)
    )
    
    # GPS constellation at current time
    gps_catalog_numbers = [tle.catalog_number for tle in gps_tles]
    gps_states = propagator.propagate_batch(gps_catalog_numbers, current_time)
    
    print(f"✓ ISS trajectory: {len(iss_trajectory)} points")
    print(f"✓ GPS constellation: {len(gps_states)} satellites")
    print()
    
    # Step 4: Validate ISS orbital parameters
    print("Step 4: Validating ISS orbital parameters...")
    validator = StateValidator()
    
    # ISS expected semi-major axis (approximately 6778 km)
    expected_sma = 6778000  # meters
    result = validator.validate_orbital_energy(
        iss_trajectory[0],
        expected_sma,
        tolerance_km=50
    )
    print(f"  {result}")
    print()
    
    # Step 5: Visualize
    print("Step 5: Creating combined visualization...")
    viz = SatelliteVisualizer(title="ISS + GPS Constellation")
    
    # Add ISS trajectory
    viz.add_satellite_trajectory(iss_trajectory, "ISS", color='cyan')
    
    # Add GPS constellation
    viz.add_constellation(gps_states, name="GPS", color='gold')
    
    # Save and display
    output_path = "outputs/iss_gps_combined.html"
    viz.render(show=True, save_path=output_path)
    
    print(f"✓ Visualization saved to: {output_path}")
    print()
    
    # Print statistics
    print("=" * 60)
    print("Statistics:")
    print("=" * 60)
    
    iss_alt = (np.linalg.norm(iss_trajectory[0].position) - 6371000) / 1000
    print(f"ISS Altitude: {iss_alt:.1f} km")
    print(f"ISS Orbital Period: {iss_period.total_seconds() / 60:.1f} minutes")
    
    gps_alts = [(np.linalg.norm(s.position) - 6371000) / 1000 for s in gps_states]
    print(f"\nGPS Mean Altitude: {np.mean(gps_alts):.1f} km")
    print(f"GPS Satellites: {len(gps_states)}")
    
    print()
    print("=" * 60)
    print("Visualization complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
