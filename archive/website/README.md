# LEOSatNet

**High-Fidelity LEO Simulation and SDR Ground Station Toolkit**

A modular, high-performance system for satellite orbit propagation, visualization, and validation. This prototype focuses on Python-based visualization and orchestration using public TLE data.

## Features

- 📡 **TLE Data Ingestion**: Fetch satellite data from Celestrak with automatic caching
- 🛰️ **SGP4 Propagation**: High-fidelity orbit propagation using skyfield library
- 🌍 **3D Visualization**: Interactive Plotly visualizations with Earth sphere
- ✅ **State Validation**: Framework for validating propagated states
- 🎯 **Example Scripts**: Ready-to-run examples for ISS and GPS tracking

### Example 1: ISS Tracking

Track the International Space Station and visualize one complete orbit:

```bash
python examples/example_iss_tracking.py
```

This will:
- Fetch the latest ISS TLE from Celestrak
- Propagate the orbit for one complete revolution
- Display an interactive 3D visualization
- Save the visualization as `iss_orbit.html`

### Example 2: GPS Constellation

Visualize the entire GPS constellation:

```bash
python examples/example_gps_constellation.py
```

This will:
- Fetch all GPS satellite TLEs
- Propagate the constellation to current time
- Display all GPS satellites in 3D
- Show one sample trajectory

### Example 3: Combined Visualization

View ISS and GPS together:

```bash
python examples/example_combined.py
```

## Module Documentation

### TLE Fetcher (`leosatnet.tle_fetcher`)

Fetch Two-Line Element sets from Celestrak:

```python
from leosatnet import TLEFetcher

fetcher = TLEFetcher(cache_enabled=True)

# Fetch ISS
iss_tle = fetcher.fetch_iss()

# Fetch GPS constellation
gps_tles = fetcher.fetch_gps()

# Fetch by catalog number
tle = fetcher.fetch_by_catalog_number(25544)

# Fetch by group
starlink_tles = fetcher.fetch_celestrak("starlink")
```

### Propagator (`leosatnet.propagator`)

Propagate satellite orbits using SGP4:

```python
from leosatnet import SatellitePropagator
from datetime import datetime, timedelta

propagator = SatellitePropagator()
propagator.add_satellite(iss_tle)

# Propagate to specific time
state = propagator.propagate(25544, datetime.utcnow())

# Propagate trajectory
trajectory = propagator.propagate_trajectory(
    25544,
    start_time=datetime.utcnow(),
    end_time=datetime.utcnow() + timedelta(hours=2),
    time_step=timedelta(minutes=1)
)

# Get orbital period
period = propagator.get_orbital_period(25544)
```

### Visualizer (`leosatnet.visualizer`)

Create interactive 3D visualizations:

```python
from leosatnet import SatelliteVisualizer

viz = SatelliteVisualizer(title="My Visualization")

# Add satellite trajectory
viz.add_satellite_trajectory(trajectory, "ISS", color='cyan')

# Add constellation
viz.add_constellation(gps_states, name="GPS", color='gold')

# Add ground station
viz.add_ground_station(
    latitude=40.7128,
    longitude=-74.0060,
    name="New York"
)

# Render
viz.render(show=True, save_path="output.html")
```

### Validator (`leosatnet.validator`)

Validate propagated states:

```python
from leosatnet import StateValidator

validator = StateValidator()

# Validate position accuracy
result = validator.validate_position_accuracy(
    computed_state,
    reference_state,
    threshold_m=1000.0
)

# Validate orbital energy
result = validator.validate_orbital_energy(
    state,
    expected_semi_major_axis=6778000,
    tolerance_km=10.0
)

# Generate report
print(validator.generate_report())
```

## Project Structure

```
website/
├── python/
│   └── leosatnet/
│       ├── __init__.py
│       ├── tle_fetcher.py      # TLE data ingestion
│       ├── propagator.py       # SGP4 propagation
│       ├── visualizer.py       # 3D visualization
│       └── validator.py        # State validation
├── examples/
│   ├── example_iss_tracking.py
│   ├── example_gps_constellation.py
│   └── example_combined.py
├── data/
│   └── tle_cache/              # Cached TLE files
└── README.md
```

## Architecture

LEOSatNet uses a modular architecture:

1. **TLE Fetcher**: Retrieves satellite data from Celestrak with 6-hour caching
2. **Propagator**: SGP4 orbit propagation using skyfield library
3. **Visualizer**: Interactive 3D plots using Plotly
4. **Validator**: State validation framework

## Future Enhancements

- **Zig Physics Kernel**: High-performance SIMD-optimized propagators
- **Network Simulation**: DTN/CGR for constellation networking
- **Hardware Integration**: u-blox ZED-F9P GNSS and RTL-SDR support
- **Numerical Propagators**: RK4/RK45 with J2-J4 perturbations

## Data Sources

- **Celestrak**: https://celestrak.org/
  - Free, no authentication required
  - Updated multiple times per day
  - Comprehensive satellite catalog

## License

MIT License

## Contributing

Contributions welcome! Please open an issue or submit a pull request.

## Contact

For questions or feedback, please open an issue on GitHub.
