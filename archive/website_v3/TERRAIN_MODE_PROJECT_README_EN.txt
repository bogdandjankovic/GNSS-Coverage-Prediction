SENIOR DESIGN PROJECT — GPS TERRAIN HORIZON
README / Technical Documentation
Date: October 2026
Project: GPS Coverage Explorer V3 + Terrain Mode
Author: Bogdan Djankovic

1. PROJECT OBJECTIVE

The goal is to determine how many GPS satellites are actually visible from a selected location when surrounding terrain (cliffs, hills, and canyons) obstructs parts of the sky.

The existing GPS Explorer calculates satellite positions and geometric visibility. Terrain Mode adds a local terrain horizon: a satellite may be above the mathematical horizon but still hidden behind terrain.

Final visibility rule:
A SATELLITE IS VISIBLE when its elevation angle is greater than the terrain horizon angle at the satellite's azimuth.

Standard standalone 3D GPS positioning generally requires at least four suitable satellite measurements. Satellite count is not the only factor determining positioning quality.

2. PROJECT FILE LOCATIONS

Project root:
C:\Users\djank\SENIOR_DESIGN_PROJECT\gps-source-code

Python virtual environment:
C:\Users\djank\SENIOR_DESIGN_PROJECT\gpsenv

Existing GPS Explorer V3:
gps-source-code\website_v3\
    launch_heatmap.py                 — launches the existing V3 application
    generate_webgl_data.py           — prepares satellite data
    generate_website_visuals.py      — generates the V3 web visualization
    outputs\                         — generated output data and web pages
    terrain_data\
        starved_rock_usgs_1m_dem.tif — USGS elevation map
    terrain_api.py                   — NEW Python terrain API
    terrain_viewer.html              — NEW 3D Horizon Cone interface

IMPORTANT: Terrain Mode V1 is currently a separate local page on port 8003. It has not yet been integrated into V3 on port 8002.

3. TERRAIN DATA: USGS 3DEP DEM

Source: USGS 3D Elevation Program (3DEP), The National Map.
Original filename: USGS_1M_16_x33y458_IL_19County_D24.tif
Project filename: starved_rock_usgs_1m_dem.tif
Format: GeoTIFF (.tif)
Area: part of the Starved Rock region in Illinois covered by this DEM tile.

A DEM (Digital Elevation Model) is a raster grid in which each cell stores an elevation value. A 1-meter resolution means approximately one elevation sample per 1 m × 1 m ground cell. It does NOT mean that the elevation error is +/-1 meter. The stated vertical accuracy must be checked in the source dataset's metadata.

A USGS bare-earth DEM represents the ground without trees or buildings. Therefore, our current model does not simulate obstruction by trees or buildings, or multipath reflections.

------------Why use a DEM? Four manually entered angles cannot detect a real peak or cliff between north and east. The DEM allows us to calculate a detailed horizon profile across 360 directions.

Official program: https://www.usgs.gov/3d-elevation-program
Download portal: https://www.usgs.gov/tools/download-data-maps-national-map

4. TECHNOLOGIES — WHAT THEY DO, WHY WE USE THEM, AND WHERE

PYTHON
- What: Programming language used for backend calculations.
- Why: Well suited to geospatial processing and mathematics.
- Where: terrain_api.py and the existing V3 Python scripts.

#####FASTAPI
- What: Python framework for defining HTTP API endpoints.
- Why: The browser submits observer coordinates, and Python returns calculated horizon angles as JSON.
- Where: terrain_api.py, including FastAPI() and routes such as /, /api/info, and /api/horizon.

#####UVICORN
- What: ASGI web server that runs the FastAPI application.
- Why: Makes the local page and API requests accessible through a browser.
- Where: Started from the terminal with:
  python -m uvicorn terrain_api:app --host 127.0.0.1 --port 8003
- Uvicorn does not calculate terrain angles itself.

#####RASTERIO
- What: Python library for reading georeferenced raster datasets.
- Why: Reads the .tif file, its coordinate system, bounds, NoData values, and sampled ground elevations.
- Where: terrain_api.py, including rasterio.open(DEM), ds.sample(...), ds.bounds, and ds.crs.

#####PYPROJ
- What: Library for coordinate transformations and geodetic calculations.
- Why: GPS latitude/longitude coordinates may use a different coordinate reference system from the DEM.
- Where: terrain_api.py, including Transformer.from_crs('EPSG:4326', ds.crs, always_xy=True), Geod(ellps='WGS84'), and GEOD.fwd(...).

HTML + CSS + JAVASCRIPT
- What: Page structure, styling, and interactive behavior.
- Why: Displays controls and the rotatable 3D-looking visualization.
- Where: terrain_viewer.html.

HTML CANVAS 2D
- What: Browser API for drawing graphics on a canvas element.
- Why: The current prototype draws a projected 3D cone using manually implemented mathematical transformations.
- Where: terrain_viewer.html, including canvas.getContext('2d'), proj(), and draw().
- IMPORTANT: The current cone is not a Three.js 3D scene; it is a 3D projection drawn onto a 2D canvas.

LEAFLET.JS — PLANNED, NOT YET IMPLEMENTED
- What: JavaScript library for interactive 2D maps.
- Why: Displays a map, supports zooming and panning, allows clicking to choose an observer location, and places a red marker.
- Where: To be added to the Terrain Mode V2 interface.
- Map tiles: We plan to use an OpenStreetMap basemap with the required attribution and in accordance with its usage policy. Leaflet is the mapping library; OpenStreetMap supplies map data. They are not the same thing.
- Leaflet does not calculate terrain obstruction angles; it is used to select and display locations.

EXISTING V3 GPS DATA
- The existing satellite part of the project uses CelesTrak TLE data and Skyfield.
- generate_webgl_data.py prepares satellite positions and trajectories.
- Terrain API V1 does not yet calculate satellite visibility. Combining satellite azimuth/elevation with the terrain horizon is a later phase.

5. HOW THE CURRENT TERRAIN API WORKS — STEP BY STEP

1. The user enters latitude, longitude, and radius_m in terrain_viewer.html.
2. JavaScript sends an HTTP GET request, for example:
   /api/horizon?lat=41.32&lon=-88.99&radius_m=1500&azimuth_step_deg=1
3. The FastAPI horizon(...) endpoint receives and validates the parameters.
4. Rasterio opens the DEM and reads its coordinate reference system (CRS).
5. PyProj Transformer converts longitude/latitude (EPSG:4326) to the DEM CRS.
6. Rasterio samples ground elevation at the observer's location.
7. Observer eye elevation = DEM ground elevation + observer_height_m (default: 1.7 m).
8. For azimuths 0, 1, 2, ... 359 degrees, PyProj Geod.fwd locates points along each direction up to the selected radius.
9. Rasterio reads elevations at those points; the default sampling interval is 20 m.
10. Python calculates the elevation angle from the observer to every valid terrain point and keeps the maximum angle for each direction.
11. The API returns JSON including azimuth_deg, horizon_deg, blocking_distance_m, valid_samples, observer_elevation_m, and metadata.
12. JavaScript uses angles[] to redraw the green cone.

API routes:
GET /            -> terrain_viewer.html
GET /api/info    -> DEM filename, CRS, resolution, and bounds
GET /api/horizon -> calculated terrain horizon profile

6. MATHEMATICS

A) Azimuth convention:
0° = north; 90° = east; 180° = south; 270° = west.

B) Elevation angle to a terrain point:
alpha = atan2(h_terrain - h_observer_eye, d) * 180 / pi
where d is horizontal distance in meters.

C) Terrain horizon at an azimuth:
H(az) = max(0°, largest alpha among all valid samples along that direction)

D) 3D Horizon Cone:
x = r * sin(az)
y = r * cos(az)
z = r * tan(H(az))

The observer is at the coordinate origin, and the edge rises according to the obstruction angle. This is a VISUALIZATION OF THE ANGULAR HORIZON, not the literal 3D shape of the mountain.

E) Four-angle manual demonstration:
N=35°, E=15°, S=35°, W=25°.
Between two neighboring known directions, the current demonstration uses linear interpolation:
H(t) = (1-t)*H1 + t*H2, where 0 <= t <= 1.
For example, NW lies halfway between W=25° and N=35°, so H_NW = 30°.
In DEM mode, we do not depend on those four angles: the profile is calculated from actual terrain elevations.

F) Future satellite visibility check:
visible = satellite_elevation_deg > H(satellite_azimuth_deg)
The satellite's azimuth and elevation must be computed for the SAME observer and the SAME time.

7. FEATURES ALREADY IMPLEMENTED

- DEM loading and elevation sampling using Rasterio.
- Coordinate transformation using PyProj.
- FastAPI endpoint for terrain horizon calculation.
- 360 azimuth directions at 1° increments.
- Rotatable green Horizon Cone with the observer at the center.
- Button to load DEM data and a fixed demonstration with N35 E15 S35 W25.
- Display of observer elevation and loading status.
- In the observed test with latitude 41.32, longitude -88.99, and radius 1500 m, the interface displayed 'DEM loaded' and observer elevation 151.28 m.

8. FEATURES NOT YET IMPLEMENTED — V2 AND BEYOND

A) Manual Angles:
Four editable inputs: North, East, South, West (0–90°), updating the cone immediately. Currently, only a fixed Demo button exists.

B) Starved Rock Map:
Leaflet.js + OpenStreetMap 2D basemap, zoom/pan, click-to-select location, red Observer marker, and coordinate display. After clicking, the API calculates the DEM horizon and the interface switches to the 3D cone. Clicks outside the DEM coverage area should be handled clearly.

C) Single Website:
Add a Terrain Mode button to the existing V3 application. Hide the globe and unrelated panels while Terrain Mode is active. The terrain API can continue running locally on port 8003 in the background. The two pages are currently separate.

D) Satellites:
Calculate GPS satellite azimuth/elevation for the chosen location and time, compare against the DEM horizon, display green (visible) and red (blocked) lines, and count visible satellites over time.

E) Accuracy and Reliability:
Check DEM bounds, NoData values, vertical datum, reported vertical accuracy in original metadata, and sample coverage. Warn about incomplete horizon profiles and test multiple observer locations.

9. CURRENT MODEL LIMITATIONS

- The DEM represents bare earth: trees and buildings are excluded.
- If a sampling ray exits the DEM tile, missing samples are skipped; obstruction may be underestimated.
- Maximum API radius_m is 5000 m; default is 1500 m. More distant terrain is not included.
- Sampling is discrete (20 m by default), so very narrow obstacles may be missed.
- Negative obstruction angles are clamped to 0° in the current model.
- Geometry uses a local flat-tangent-plane approximation over distances up to 5 km.
- Earth's curvature, atmospheric refraction, multipath, GNSS signal quality, and DOP are not included.
- The horizon angle is not a precise reconstruction of the mountain's physical surface.
- A successful 'DEM loaded' message confirms that the calculation ran; it does not prove the observer is inside the administrative boundary of Starved Rock State Park.

10. RUNNING THE PROJECT ON WINDOWS

PowerShell, from the project root:
cd C:\Users\djank\SENIOR_DESIGN_PROJECT\gps-source-code
..\gpsenv\Scripts\Activate.ps1

Start JupyterLab:
jupyter lab

Existing V3 (from website_v3):
cd website_v3
python launch_heatmap.py
URL: http://127.0.0.1:8002/gps_coverage_heatmap.html?v=3

Terrain API (NEW, SECOND terminal; from website_v3):
..\..\gpsenv\Scripts\Activate.ps1
python -m uvicorn terrain_api:app --host 127.0.0.1 --port 8003
URL: http://127.0.0.1:8003
API documentation: http://127.0.0.1:8003/docs

If packages are missing in gpsenv:
python -m pip install fastapi uvicorn rasterio pyproj

NOTE: A new JupyterLab terminal may start with the system Python rather than gpsenv. Activate the environment in each new terminal. If already inside website_v3, the relative activation path is ..\..\gpsenv\Scripts\Activate.ps1.

11. DATA FLOW (ONE LINE)

Observer coordinates -> FastAPI -> PyProj coordinate transformation -> Rasterio/USGS DEM elevations -> Python horizon calculations -> JSON containing 360 angles -> JavaScript Canvas Horizon Cone.

Future flow:
Leaflet map click -> red Observer -> DEM API -> 3D cone -> satellite azimuth/elevation -> visible/blocked lines -> satellite count over time.


---------------------------------------------------------------------------------------------------------------------------
We use a USGS 3DEP one-meter digital elevation model to calculate terrain obstruction around a selected observer. Rasterio reads elevation samples, PyProj handles geographic coordinates, and Python calculates the maximum terrain elevation angle in each azimuth. FastAPI, served by Uvicorn, returns a 360-degree horizon profile to a browser visualization. Our next step is to add a Leaflet map for selecting observer locations and compare the terrain horizon with satellite elevation angles over time.'
---------------------------------------------------------------------------------------------------------------------------------
13. THREE IMPORTANT DISTINCTIONS

1. TERRAIN DATA: Actual ground elevations from the USGS GeoTIFF.
2. HORIZON MODEL: Maximum terrain obstruction angle from the observer in each direction.
3. HORIZON CONE: Visualization of the model; not the physical mountain itself.

14. DOCUMENT STATUS

This README describes the implemented Terrain Mode V1 and the agreed next steps. The Leaflet map, editable manual angle inputs, and V3 integration are PLANNED features, not completed features.
