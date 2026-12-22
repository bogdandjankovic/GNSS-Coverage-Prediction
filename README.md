# Urban GPS Degradation: Simulation, Field Measurements, and Dataset Validation

## GPS Simulation

**Repository Owner and Maintainer:** Bogdan Djankovic  
**Research Developer:** Bogdan Djankovic  
**Faculty Advisor:** Professor Wei Dai  
**Research Lab:** AISL  
**Institution:** Purdue University Northwest (PNW), Hammond, Indiana, USA  
**LinkedIn:** [Bogdan Djankovic](https://www.linkedin.com/in/bogdan-djankovic-92a866344/)

GPS Simulation extends the existing satellite visibility and antenna simulation platform into a terrain-aware GPS coverage prediction and visualization system.

The research extensions were designed and developed by Bogdan Djankovic as a member of AISL at Purdue University Northwest, under the academic guidance of Professor Wei Dai.

### Research Contributions

- GPS-only satellite visibility prediction using satellite elevation and azimuth angles.
- Terrain-aware obstruction analysis using USGS DEM data, LiDAR, building footprints, and local horizon profiles.
- Interactive 3D Horizon Cone and satellite trajectory visualization.
- Location- and time-dependent GPS visibility heatmaps.
- Python geospatial calculations integrated with FastAPI, Leaflet.js, and Three.js.
- GPS field measurements extracted from GNSS Logger files at five campus locations.
- Preliminary comparison of simulated and field-based obstruction angles and GPS satellite counts.

### Research Results

- 3,872 GPS-bearing measurement epochs across five campus locations.
- Mean GPS satellite count of 10.04 on the parking garage rooftop and 5.32 inside the garage.
- Mean C/N0 of 37.91 dB-Hz on the rooftop and 24.88 dB-Hz inside the garage.
- Mean absolute obstruction-angle difference of 3.0 degrees across seven directional comparisons.
- Satellite-count differences of -0.83, -1.10, and +0.33 at GTB, GSPB, and SLB after applying a 15-degree elevation mask to the field data.
- Time-dependent GPS visibility heatmaps using a 10-meter campus grid.

The research focuses exclusively on the GPS constellation. GNSS Logger files serve as the raw field-data source. The simulation predicts geometric satellite visibility rather than direct signal strength or positioning accuracy.

The original underlying platform and earlier contributions retain their original author attributions and licensing terms.


### Quick Start — GPS Simulation

From the repository root on Windows (PowerShell):

```powershell
py -3.13 -m venv gpsenv
.\gpsenv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cd website_v4
python -m uvicorn v4_server:app --host 127.0.0.1 --port 8004
```

Open [http://127.0.0.1:8004](http://127.0.0.1:8004) in your browser.
Python 3.13 was used for the latest successful local startup. JupyterLab is optional
for launching the server.

See [Additional startup instructions](website_v4/V4_README.txt) for additional instructions. Some
terrain features require local datasets that are not included in the public Git
repository. The expected files include:

- `website_v4/terrain_data/starved_rock_usgs_1m_dem.tif` (USGS 3DEP elevation data)
- `website_v4/terrain_data/PNW_lidar.laz` (PNW campus LiDAR data)

See [Terrain Mode technical documentation](website_v4/TERRAIN_MODE_PROJECT_README_EN.txt)
for the DEM source and further background. Obtain the appropriate terrain datasets
separately before running the corresponding terrain analyses.

---

## Original Platform Documentation

The following sections preserve the original platform documentation. References to
the former `website/` directory describe the legacy version, now under
`archive/website/`. Use the GPS Simulation Quick Start above for the current application.

## Description

This project provides a complete GPS satellite visibility analysis pipeline using old and current satellite data. It can:

* Download precise GPS orbit data (SP3 files) from NASA CDDIS archives
* Convert orbital data into azimuth/elevation coordinates for a selected location
* Simulate antenna reception patterns and satellite coverage
* Generate visibility zones and coverage analysis
* Stream and visualize live GPS satellite positions using NTRIP broadcast ephemeris
* Control external antenna hardware and tracking systems
* Create interactive satellite orbit visualizations using Orekit and WebGL

The project combines Python, Java Orekit, and visualization tools to analyze satellite geometry and antenna performance using real-world GPS data.

---

## Demo / Presentation

A project presentation is available here:

[View Project Presentation](https://docs.google.com/presentation/d/19PvgTjMwR1B2qTbIaLPMmjauH-rCh_eM-5yAW9pe0uY/edit?usp=sharing)

[Watch Tutorial Video](https://youtu.be/TfPbXVwyzDw)

> **Note:** The information in the tutorial video regarding executing the programs is outdated. Follow the instructions in the README instead, and ensure to run the programs from the root directory rather than changing diretories each time you want to run a program. For example, from the root directory: `python antenna_simulation/antenna_simulator`

---

## Features

* Historical and current GPS satellite orbit analysis
* Automated SP3 data downloading from CDDIS
* Azimuth/elevation coordinate generation
* Antenna reception simulation
* Satellite visibility clustering and zone generation
* Live GPS ephemeris streaming through NTRIP
* Real-time satellite constellation visualization
* Motorized antenna tracking support
* Interactive WebGL orbit visualization

---

## Project Structure

```text
gps_project/
│
├── antenna_simulation/
│   └── antenna_simulator.py
│
├── data/
│   ├── get_satellite_data/
│   │   ├── fetch_sp3.py
│   │   └── sp3_to_az_el.py
│   │
│   ├── raw/
│   ├── processed_coordinates/
│   ├── centroid_data/
│   └── excluded_prns/
│
├── java_orekit/
│   ├── libs/
│   ├── orekit-data/
│   └── src/
|       └── ConvertSP3_to_AzEl_V3.java
|
├── live_sat/
│   ├── gps_solver.py
│   ├── live_sat_server.py
│   └── live_passes.py
│
├── motor_control/
│   ├── calibrate_laser_control.py
│   └── live_cmd.py
│
├── python_analysis/src/visualization
│   ├── overhead_pass_images/
│   ├── centroid_selection_with_weighting.py
│   ├── generate_zone_data.py
│   ├── overhead_passes.py
│   ├── passes_animated.py
│   ├── send_control_passes_animated.py
│   ├── step_through_combos.py
│   └── test_plot_points.py
│
└── website/
│   ├── data/
│   ├── examples/
|   |   ├── example_combined.py
|   |   ├── example_gps_constellation.py
|   |   └── example_iss_tracking.py
|   |   
│   ├── outputs/
│   ├── python/
|   |   └── leosatnet/
|   |   
│   ├── validation/
│   ├── generate_stress_test.py
│   ├── generate_webgl_data.py
│   ├── launch_heatmap.py
│   └── launch_sat_orbit.py
```

---

## Requirements

Before running the project, install:

* Python 3.11+
* Java Runtime Environment (for Orekit components)
* Git (optional)

The project dependencies are listed in:

```bash
requirements.txt
```

---

## Installation

## 1. Clone the Repository

```bash
git clone <repository-url>
cd gps_project
```

## 2. Create a Virtual Environment

Create a Python virtual environment named `gpsenv`.

### Windows

Using the Python launcher (recommended):

```powershell
py -3.11 -m venv gpsenv
```

Or, if `python` is on your PATH:

```powershell
python -m venv gpsenv
```

### macOS / Linux

```bash
python3 -m venv gpsenv
```

> **Note:** If your system uses a specific Python version (for example, Python 3.11), you can use `python3.11 -m venv gpsenv` instead.

## 3. Activate the Virtual Environment

### Windows (PowerShell)

```powershell
.\gpsenv\Scripts\Activate.ps1
```

### Windows (Command Prompt)

```cmd
gpsenv\Scripts\activate.bat
```

### macOS / Linux

```bash
source gpsenv/bin/activate
```

## 4. Install Dependencies

```bash
pip install -r requirements.txt
```

## 5. Download Java Orekit
```
https://gitlab.orekit.org/orekit/orekit-data/-/archive/main/orekit-data-main.zip
```
Unzip it to java_orekit/orekit-data under the project's root folder.
---

## Earthdata Credentials

Downloading SP3 files from NASA CDDIS requires an Earthdata account.

Create an account at:

https://urs.earthdata.nasa.gov

When you create your account, make sure to log in to make sure that it's authenticated

Then configure credentials as environment variables.

To access the real-time data streams, your Earthdata account requires authorization.
It takes up to 24 hours to recieve authorization.

Request authorization at:

https://www.earthdata.nasa.gov/centers/cddis-daac/data-caster-user-registration

For clarification, an Earthdata account is REQUIRED for this project.
Real-time data stream authorization is OPTIONAL and only needed for the live-data programs in the live_sat directory.

### Windows PowerShell

```powershell
$env:EARTHDATA_USERNAME="your_username"
$env:EARTHDATA_PASSWORD="your_password"
```

### Linux / macOS

```bash
export EARTHDATA_USERNAME="your_username"
export EARTHDATA_PASSWORD="your_password"
```

---

## Usage

Ensure that the virtual environment is activated before running programs.

### Download SP3 Satellite Data

To recieve the latest available data:
```bash
python data/get_satellite_data/fetch_sp3.py --latest
```

To receive data from a specific date:
```bash
python data/get_satellite_data/fetch_sp3.py --date YYYY-MM-DD
```

> **Note:** This program may not support some older dates, as GNSS product architecture has changed over time. You may manually install data from this website: https://cddis.nasa.gov/archive/gnss/products/ unzip the downloaded file, and then put the file in gps_project/data/raw/unzipped_raw

Downloads GPS orbit products from CDDIS and stores them locally.

---

### Convert SP3 Data to Azimuth/Elevation Coordinates

```bash
python data/get_satellite_data/sp3_to_az_el.py
```

Generates processed satellite visibility data for a selected location.

---

### Run the Antenna Simulator

```bash
python antenna_simulation/antenna_simulator.py
```

Simulates antenna coverage and evaluates satellite visibility under different antenna orientations.

You may choose the number of antennas in the simulation through the terminal. Then when the plot opens, choose the desired antenna to manipulate by pressing the key associated with that antenna's number on the keyboard. Then, move the antenna using the arrow keys and change its size using the + and - keys.

When the orientation is complete, close the window, which will reveal the timestamps that you may view using the
left and right arrow keys. Finally, close the new window to reveal the final antenna statistics.

---

### Generate Centroid Data

```bash
python python_analysis/src/visualization/generate_zone_data.py
```

Generates a file full of satellite centroid data from a specified satellite locations file.

---

### Visualize Centroid Plots

```bash
python python_analysis/src/visualization/centroid_selection_with_weighting.py
```

Skyview plot of satellite timestamps with the best centroid chosen by a scoring algorithm. Move through timestamps using the left and right arrow keys.

### Visualize Other Plots

```bash
python python_analysis/src/visualization/overhead_passes.py
```

```bash
python python_analysis/src/visualization/passes_animated.py
```

Skyview plot of satellite passes and and trajectories.

---

> **Note:** The following two programs are intended for use with a Raspberry Pi-based motor controller. The Raspberry Pi interfaces with the motor hardware, and these scripts generate calibration data and transmit tracking commands to orient the antenna or laser toward selected satellite positions

### Generate Homography

```bash
python motor_control/calibrate_laser_control.py
```

Prompts user to input motor and plot coordinate pairs to generate a homography transformation matrix.
Must copy and paste generated matrix into motor programs such as send_control_passes_animated.py

---

### Visualize Passes with Motor

```bash
python python_analysis/src/visualizationsend_control_passes_animated.py
```

Visualizes satellite passes from chosen file, and sends densest centroid locations to a motor which points a laser to those centroids on a projected skyview plot.

---

### Run the Live GPS Satellite Server

> **Note:** To retrieve live satellite data, you need an authorized Earthdata account. You must also have the server and the visualization programs running in different terminals.

```bash
python live_sat/live_sat_server.py
```

Connects to an NTRIP source and computes live GPS satellite positions.

---

### Visualize Live Satellite Passes

```bash
python live_sat/live_passes.py
```

Displays a real-time visualization of the current GPS constellation.

---

### 3D Model Data Generation

```bash
python website/generate_webgl_data.py
```

Fetches and stores GPS and Starlink satellite location data.

---

### 3D Global Visualization

```bash
python website/launch_sat_orbit.py
```

Displays a 3D model of Earth as well as GPS and Starlink satellite positions.

```bash
python website/launch_heatmap.py
```

Displays a 3D model of Earth with a satellite visibility heatmap.

---

## Roadmap

Potential future improvements:

* Multi-GNSS support (Galileo, GLONASS, BeiDou)
* Improved antenna beam pattern modeling
* Real-time orbit prediction dashboard
* Automated calibration workflows
* Additional WebGL visualization tools
* Docker deployment support

---

## Contributing

Contributions are welcome.

To contribute:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test your changes
5. Submit a pull request

When contributing, ensure:

* Code follows existing style conventions
* New functionality is documented
* Existing functionality is not broken
* Dependencies remain up to date

---

## Authors and Contributors

* Bogdan Djankovic — GPS Simulation Research developer, researcher, and repository maintainer

**Original platform authors and contributors:**

* Jesse Dance (dancej@pnw.edu)
* Amadeo Kincaid (kincai10@purdue.edu)
* Wei Dai (weidai@pnw.edu)

---

## Acknowledgments

This project utilizes:

* NASA CDDIS GNSS data archives
* Earthdata Login services
* Orekit astrodynamics library
* IGS (International GNSS Service) products

---

## License

This project is available under two licensing options:

1. Academic and non-commercial users:
   Free use is permitted for educational and research purposes.

2. Commercial users:
   A commercial license is required for use in business, products, or services.

Contact: weidai@pnw.edu

Original licensing terms remain in [LICENSE](LICENSE). The separately documented
Research contributions are subject to [LICENSE-RESEARCH.txt](LICENSE-RESEARCH.txt)
only to the extent that Bogdan Djankovic owns and has authority to license those
contributions. Neither license supersedes applicable third-party rights or notices.

---

## Project Status

Active development.

Features and functionality are continually being expanded as the project evolves.

## Research Paper

Urban GPS Degradation: Simulation, Field Measurements, and Preliminary Validation

## Field Measurement Equipment

- Smartphone: Samsung Galaxy S25+
- Model number: SM-S936U
- Operating system: Android 17
- Data collection software: Google GNSS Logger v3.1.1.3
- Simulation software: GPS Explorer V4

## Latest Features

- Minute-by-minute GPS satellite visibility simulation
- Custom date and time selection
- Adjustable elevation mask
- CSV export of satellite IDs, timestamps, positions, azimuth, elevation, and visibility status
- Time-dependent GPS visibility heatmaps
