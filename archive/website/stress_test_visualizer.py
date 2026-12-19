import json
import time
import numpy as np
from datetime import datetime, timezone

from website.python.leosatnet.visualizer import SatelliteVisualizer
from website.python.leosatnet.propagator import StateVector


# Load stress-test data
input_path = "website/outputs/stress_test_data.json"

with open(input_path, "r") as f:
    data = json.load(f)

positions = data["positions"]

print(f"Loaded {len(positions)} satellite positions")

# Convert positions into StateVector objects
states = []

epoch = datetime.now(timezone.utc)

for i, position in enumerate(positions):
    states.append(
        StateVector(
            position=np.array(position, dtype=float),
            velocity=np.zeros(3),
            epoch=epoch,
            sat_name=f"StressSat-{i + 1}",
            catalog_number=900000 + i
        )
    )

print(f"Created {len(states)} StateVector objects")

# Create visualizer
viz = SatelliteVisualizer(
    title=f"LEOSatNet Stress Test - {len(states):,} Satellites"
)

# Add satellites
start = time.perf_counter()

viz.add_constellation(
    states,
    name=f"Stress Test ({len(states):,} satellites)",
    color="red"
)

add_time = time.perf_counter() - start

print(f"Time to add satellites: {add_time:.3f} seconds")

# Render and save
output_path = "website/outputs/stress_test_10000.html"

start = time.perf_counter()

viz.render(
    show=False,
    save_path=output_path,
    show_grid=False,
    show_cities=False
)

render_time = time.perf_counter() - start

print(f"Render time: {render_time:.3f} seconds")
print(f"Saved visualization to: {output_path}")

print()
print("===== STRESS TEST RESULTS =====")
print(f"Satellites:       {len(states):,}")
print(f"Add time:         {add_time:.3f} s")
print(f"Render time:      {render_time:.3f} s")
print(f"Total time:       {add_time + render_time:.3f} s")