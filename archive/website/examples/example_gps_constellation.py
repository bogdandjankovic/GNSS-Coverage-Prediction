"""
example_gps_constellation.py

GPS Constellation Visualization. Demonstrates fetching GPS constellation TLEs
and visualizing all satellites.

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
    print("GPS Constellation Visualization")
    print("=" * 60)
    print()
    
    # Step 1: Fetch GPS constellation TLEs
    print("Step 1: Fetching GPS constellation TLEs from Celestrak...")
    fetcher = TLEFetcher(cache_enabled=True)
    gps_tles = fetcher.fetch_gps()
    
    print(f"✓ Fetched {len(gps_tles)} GPS satellites")
    print()
    
    # Print satellite names
    print("GPS Satellites:")
    for i, tle in enumerate(gps_tles[:10], 1):  # Show first 10
        print(f"  {i}. {tle.name} (catalog {tle.catalog_number})")
    if len(gps_tles) > 10:
        print(f"  ... and {len(gps_tles) - 10} more")
    print()
    
    # Step 2: Initialize propagator
    print("Step 2: Initializing SGP4 propagator...")
    propagator = SatellitePropagator()
    propagator.add_satellites(gps_tles)
    print(f"✓ Added {len(gps_tles)} satellites to propagator")
    print()
    
    # Step 3: Propagate all satellites to current time
    print("Step 3: Propagating GPS constellation...")
    current_time = datetime.utcnow()
    
    catalog_numbers = [tle.catalog_number for tle in gps_tles]
    states = propagator.propagate_batch(catalog_numbers, current_time)
    
    print(f"✓ Propagated {len(states)} satellites")
    print()
    
    # Calculate statistics
    import numpy as np
    altitudes = [(np.linalg.norm(s.position) - 6371000) / 1000 for s in states]
    print("GPS Constellation Statistics:")
    print(f"  Mean Altitude: {np.mean(altitudes):.1f} km")
    print(f"  Min Altitude: {np.min(altitudes):.1f} km")
    print(f"  Max Altitude: {np.max(altitudes):.1f} km")
    print()
    
    # Step 4: Visualize constellation
    print("Step 4: Creating 3D visualization...")
    viz = SatelliteVisualizer(title="GPS Constellation Visualization")
    viz.add_constellation(states, name="GPS", color='gold')
    
    # Optionally add one satellite's trajectory
    print("Step 5: Adding sample trajectory for first GPS satellite...")
    sample_tle = gps_tles[0]
    period = propagator.get_orbital_period(sample_tle.catalog_number)
    
    trajectory = propagator.propagate_trajectory(
        sample_tle.catalog_number,
        current_time,
        current_time + period,
        timedelta(minutes=5)
    )
    
    viz.add_satellite_trajectory(trajectory, sample_tle.name, color='red')
    print(f"✓ Added trajectory for {sample_tle.name}")
    print()
    
    # Save and display
    output_path = "outputs/gps_constellation.html"
    viz.render(show=True, save_path=output_path)
    
    print(f"✓ Visualization saved to: {output_path}")
    print()
    print("=" * 60)
    print("GPS constellation visualization complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
