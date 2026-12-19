"""
generate_stress_test.py

Generates a stress test for how many satellites the visualizer can handle.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import json
import random
import math
import os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)


def generate_stress_data(count=10000):
    earth_radius = 6371000
    positions = []
    
    # Generate satellites in different shells
    for i in range(count):
        # Mix of LEO (400-2000km), MEO (20000km), and GEO (35786km)
        r_type = random.random()
        if r_type < 0.6: # 60% LEO
            alt = random.uniform(400000, 2000000)
        elif r_type < 0.9: # 30% MEO
            alt = random.uniform(10000000, 30000000)
        else: # 10% GEO
            alt = random.uniform(35700000, 35900000)
            
        r = earth_radius + alt
        
        # Random spherical coordinates
        theta = random.uniform(0, 2 * math.pi)
        phi = math.acos(2 * random.random() - 1)
        
        # Convert to Cartesian (matching WebGL coordinate system)
        # In the WebGL app:
        # Y is up (North)? 
        # Actually checking the HTML helper:
        # x = -(radius * Math.sin(phi) * Math.cos(theta));
        # z = (radius * Math.sin(phi) * Math.sin(theta));
        # y = (radius * Math.cos(phi));
        # But my random generator uses standard math. 
        # Let's just generate standard XYZ Sphere points, visualizer handles rotation/etc.
        
        x = r * math.sin(phi) * math.cos(theta)
        y = r * math.sin(phi) * math.sin(theta)
        z = r * math.cos(phi)
        
        # WebGL expects [x, y, z]
        # In the previous GPS script we swapped Y/Z to match Three.js Y-up
        # If we assume standard physics frame (Z-up), mapping to Y-up (Three.js):
        # Physics X -> Three X
        # Physics Y -> Three -Z
        # Physics Z -> Three Y
        
        # However, for random noise it doesn't strictly matter orientation-wise
        # as long as they form a sphere.
        positions.append([x, z, -y]) # Swap to match previous logic if needed, or just [x,y,z]
        
    output = {
        "color": "#FF5555", # Red for stress
        "name": f"Stress Test ({count} sats)",
        "positions": positions
    }
    
    output_path = Path(__file__).parent / "outputs" / "stress_test_data.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w') as f:
        json.dump(output, f)
        
    print(f"Generated {count} satellites to {output_path}")

if __name__ == "__main__":
    generate_stress_data()
