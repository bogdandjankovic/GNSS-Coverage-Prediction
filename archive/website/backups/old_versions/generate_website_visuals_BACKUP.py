"""
generate_website_visuals.py

Generates the two WebGL pages that launch_sat_orbit.py and launch_heatmap.py
expect to find in website/outputs/:

    iss_orbit_webgl_final.html   - Earth + GPS/Starlink + ISS orbit,
                                    with a Lat/Lon "visibility filter" panel
    gps_coverage_heatmap.html    - Earth colored by number of GPS satellites
                                    visible (>15 deg elevation) at each point

Run this AFTER generate_webgl_data.py (it reuses outputs/constellations.json
for the GPS/Starlink positions) and BEFORE launch_sat_orbit.py / launch_heatmap.py.

Organization:
    Purdue Northwest

Place this file at:
    website/generate_website_visuals.py

Usage (from the project root, same as the other website/ scripts):
    python website/generate_website_visuals.py
"""
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "python"))          # for `leosatnet`
sys.path.insert(0, str(HERE / "python" / "leosatnet"))  # for `visibility`

from leosatnet.tle_fetcher import TLEFetcher
from leosatnet.propagator import SatellitePropagator
from visibility import compute_visibility_grid  # website/python/leosatnet/visibility.py

OUTPUT_DIR = HERE / "outputs"
CONSTELLATIONS_PATH = OUTPUT_DIR / "constellations.json"

ELEVATION_MASK_DEG = 15.0
GRID_STEP_DEG = 2.0
ISS_CATALOG_NUMBER = 25544

# (min_count, max_count, color) - matches the coverage legend
COLOR_BINS = [
    (0, 4, "#e63946"),     # red    1-4
    (5, 8, "#f4a261"),     # orange 5-8
    (9, 13, "#2a9d8f"),    # green  9-13
    (14, 9999, "#457b9d"), # blue   14+
]


# ---------------------------------------------------------------------------
# Data loading / computation
# ---------------------------------------------------------------------------

def three_js_to_ecef(pos):
    """Invert the [X, Z, -Y] transform used by generate_webgl_data.py."""
    x, z, neg_y = pos
    return [x, -neg_y, z]


def load_constellations():
    if not CONSTELLATIONS_PATH.exists():
        raise FileNotFoundError(
            f"{CONSTELLATIONS_PATH} not found.\n"
            "Run `python website/generate_webgl_data.py` first."
        )
    with open(CONSTELLATIONS_PATH) as f:
        return json.load(f)


def fetch_iss_trajectory(duration_minutes=95, step_minutes=1):
    """Propagate one full ISS orbit and return positions as ECEF meters."""
    from skyfield.framelib import itrs

    fetcher = TLEFetcher()
    propagator = SatellitePropagator()

    iss_tle = fetcher.fetch_by_catalog_number(ISS_CATALOG_NUMBER)
    propagator.add_satellites([iss_tle])

    ts = propagator.ts
    now = datetime.now(timezone.utc)
    sat = propagator.satellites[iss_tle.catalog_number]

    steps = int(duration_minutes / step_minutes)
    trajectory_ecef = []
    for i in range(steps + 1):
        t = ts.from_datetime(now + timedelta(minutes=i * step_minutes))
        xyz = sat.at(t).frame_xyz(itrs).m
        trajectory_ecef.append([float(xyz[0]), float(xyz[1]), float(xyz[2])])
    return trajectory_ecef


def ecef_to_tjs(p):
    """Standard ECEF (Z-up) -> Three.js scene coords (Y-up), matching
    generate_webgl_data.py's [x, z, -y] convention."""
    return [p[0], p[2], -p[1]]


# ---------------------------------------------------------------------------
# HTML builders
# ---------------------------------------------------------------------------

def _page_shell(title, info_panel_html, body_script):
    """Common HTML/CSS shell shared by both pages."""
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
  body {{ margin:0; overflow:hidden; background:#000; font-family:'Segoe UI',Tahoma,sans-serif; }}
  canvas {{ display:block; }}
  #info {{
    position:absolute; top:10px; left:10px; color:#fff;
    background:rgba(0,0,0,0.8); padding:14px; border-radius:8px;
    font-size:13px; max-width:280px; backdrop-filter:blur(10px); z-index:10;
  }}
  #info h3 {{ margin:0 0 8px 0; font-size:16px; border-bottom:2px solid #00ffff; padding-bottom:5px; }}
  #stats {{ font-family:monospace; font-size:12px; line-height:1.6; }}
  .stat-label {{ color:#888; }}
  .stat-value {{ color:#00ffff; font-weight:bold; }}
  label {{ display:block; margin:4px 0 2px 0; }}
  input[type=number] {{ width:60px; }}
  #legend {{
    position:absolute; bottom:10px; right:10px; color:#fff;
    background:rgba(0,0,0,0.8); padding:10px 14px; border-radius:8px;
    font-size:12px; font-family:monospace; z-index:10;
  }}
  .swatch {{ display:inline-block; width:14px; height:14px; margin-right:6px; vertical-align:middle; border-radius:2px; }}
</style>
<script type="importmap">
{{
  "imports": {{
    "three": "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
    "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"
  }}
}}
</script>
</head>
<body>
{info_panel_html}
<script type="module">
{body_script}
</script>
</body>
</html>'''


def _base_scene_js(earth_radius):
    """Shared Three.js scene / Earth / grid / render-loop setup."""
    return f'''
import * as THREE from 'three';
import {{ OrbitControls }} from 'three/addons/controls/OrbitControls.js';

const EARTH_RADIUS = {earth_radius};

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0a0a1a);

const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 1000, 100000000);
camera.position.set(0, EARTH_RADIUS * 2, EARTH_RADIUS * 2);
camera.lookAt(0, 0, 0);

const renderer = new THREE.WebGLRenderer({{ antialias: true }});
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(window.devicePixelRatio);
document.body.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.05;
controls.minDistance = EARTH_RADIUS * 1.05;
controls.maxDistance = EARTH_RADIUS * 12;

scene.add(new THREE.AmbientLight(0xffffff, 0.5));
const sun = new THREE.DirectionalLight(0xffffff, 1.1);
sun.position.set(EARTH_RADIUS * 5, EARTH_RADIUS * 2, EARTH_RADIUS * 5);
scene.add(sun);

const earthGeometry = new THREE.SphereGeometry(EARTH_RADIUS, 64, 64);
const earthMaterial = new THREE.MeshPhongMaterial({{
  color: 0x14304d, specular: 0x222222, shininess: 8, transparent: true, opacity: 0.96
}});
scene.add(new THREE.Mesh(earthGeometry, earthMaterial));

function latLonToVec3(lat, lon, radius) {{
  const latRad = THREE.MathUtils.degToRad(lat);
  const lonRad = THREE.MathUtils.degToRad(lon);
  // Matches Python: x = R*cos(lat)*cos(lon), y = R*cos(lat)*sin(lon), z = R*sin(lat)
  // then ECEF -> three.js via [x, z, -y]
  const x = radius * Math.cos(latRad) * Math.cos(lonRad);
  const y = radius * Math.cos(latRad) * Math.sin(lonRad);
  const z = radius * Math.sin(latRad);
  return new THREE.Vector3(x, z, -y);
}}

function createLatLine(lat, color, radius) {{
  const pts = [];
  for (let lon = -180; lon <= 180; lon += 2) pts.push(latLonToVec3(lat, lon, radius));
  const geo = new THREE.BufferGeometry().setFromPoints(pts);
  return new THREE.Line(geo, new THREE.LineBasicMaterial({{ color, transparent:true, opacity:0.35 }}));
}}
function createLonLine(lon, color, radius) {{
  const pts = [];
  for (let lat = -90; lat <= 90; lat += 2) pts.push(latLonToVec3(lat, lon, radius));
  const geo = new THREE.BufferGeometry().setFromPoints(pts);
  return new THREE.Line(geo, new THREE.LineBasicMaterial({{ color, transparent:true, opacity:0.35 }}));
}}

const gridR = EARTH_RADIUS * 1.002;
scene.add(createLatLine(0, 0xff3333, gridR));
scene.add(createLonLine(0, 0x33ff33, gridR));
for (let lat = -60; lat <= 60; lat += 30) if (lat !== 0) scene.add(createLatLine(lat, 0x888888, gridR));
for (let lon = -150; lon <= 180; lon += 30) if (lon !== 0) scene.add(createLonLine(lon, 0x888888, gridR));

let lastTime = performance.now(), frames = 0;
function animate() {{
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
  frames++;
  const now = performance.now();
  if (now >= lastTime + 1000) {{
    const fpsEl = document.getElementById('fps');
    if (fpsEl) fpsEl.textContent = Math.round(frames * 1000 / (now - lastTime));
    frames = 0; lastTime = now;
  }}
}}
window.addEventListener('resize', () => {{
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
}});
'''


def build_orbit_html(constellations, iss_traj_tjs):
    gps = next((c for c in constellations if c["name"] == "GPS"), {"positions": []})
    starlink = next((c for c in constellations if c["name"] == "Starlink"), {"positions": []})
    sat_positions = gps["positions"] + starlink["positions"]
    sat_names = gps.get("names", []) + starlink.get("names", [])

    info_panel = '''
<div id="info">
  <h3>ISS Orbit - WebGL</h3>
  <div id="stats">
    <div><span class="stat-label">FPS:</span> <span class="stat-value" id="fps">0</span></div>
    <div><span class="stat-label">Objects:</span> <span class="stat-value" id="objCount">0</span></div>
    <div><span class="stat-label">Controls:</span> Mouse to rotate/zoom</div>
  </div>
  <hr style="border-color:#333;">
  <div><strong>Visibility Filter</strong></div>
  <label>Lat <input type="number" id="latInput" value="41.6" step="0.1"></label>
  <label>Lon <input type="number" id="lonInput" value="-87.5" step="0.1"></label>
  <label><input type="checkbox" id="showOrbits" checked> Show Orbits</label>
  <label><input type="checkbox" id="filterVisibility"> Filter Visibility (&gt;15&deg;)</label>
  <button id="updateBtn" style="margin-top:6px;">Update</button>
</div>'''

    script = _base_scene_js(6371000) + f'''
const satData = {json.dumps(sat_positions)};
const satNames = {json.dumps(sat_names)};
const issTraj = {json.dumps(iss_traj_tjs)};
const ELEV_MASK_DEG = {ELEVATION_MASK_DEG};

// Satellite point cloud (red)
const satGeo = new THREE.BufferGeometry();
satGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(satData.flat()), 3));
const satMat = new THREE.PointsMaterial({{ color: 0xff3333, size: 70000, sizeAttenuation: true }});
const satPoints = new THREE.Points(satGeo, satMat);
scene.add(satPoints);

// ISS orbit line + marker
const issGeo = new THREE.BufferGeometry().setFromPoints(issTraj.map(p => new THREE.Vector3(...p)));
const issLine = new THREE.Line(issGeo, new THREE.LineBasicMaterial({{ color: 0xffffff, transparent:true, opacity:0.8 }}));
scene.add(issLine);

const issMarkerGeo = new THREE.SphereGeometry(90000, 16, 16);
const issMarker = new THREE.Mesh(issMarkerGeo, new THREE.MeshBasicMaterial({{ color: 0xffff00 }}));
if (issTraj.length) issMarker.position.set(...issTraj[0]);
scene.add(issMarker);

// City / ground marker
const cityGeo = new THREE.SphereGeometry(70000, 16, 16);
const cityMarker = new THREE.Mesh(cityGeo, new THREE.MeshBasicMaterial({{ color: 0xff00ff }}));
scene.add(cityMarker);

function updateCity() {{
  const lat = parseFloat(document.getElementById('latInput').value) || 0;
  const lon = parseFloat(document.getElementById('lonInput').value) || 0;
  const pos = latLonToVec3(lat, lon, EARTH_RADIUS * 1.01);
  cityMarker.position.copy(pos);
  return {{ lat, lon, pos }};
}}

function applyFilters() {{
  const {{ pos: cityPos }} = updateCity();
  issLine.visible = document.getElementById('showOrbits').checked;

  const filterOn = document.getElementById('filterVisibility').checked;
  if (!filterOn) {{
    satGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(satData.flat()), 3));
    satGeo.attributes.position.needsUpdate = true;
    return;
  }}

  const up = cityPos.clone().normalize();
  const visiblePositions = [];
  for (const p of satData) {{
    const satVec = new THREE.Vector3(p[0], p[1], p[2]);
    const dir = satVec.clone().sub(cityPos).normalize();
    const elevDeg = THREE.MathUtils.radToDeg(Math.asin(THREE.MathUtils.clamp(dir.dot(up), -1, 1)));
    if (elevDeg > ELEV_MASK_DEG) visiblePositions.push(p[0], p[1], p[2]);
  }}
  satGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(visiblePositions), 3));
  satGeo.attributes.position.needsUpdate = true;
}}

document.getElementById('updateBtn').addEventListener('click', applyFilters);
updateCity();

document.getElementById('objCount').textContent = scene.children.length;
animate();
'''
    return _page_shell("ISS Orbit - WebGL", info_panel, script)


def build_heatmap_html(grid, stats, constellations):
    gps = next((c for c in constellations if c["name"] == "GPS"), {"positions": []})
    starlink = next((c for c in constellations if c["name"] == "Starlink"), {"positions": []})
    sat_positions = gps["positions"] + starlink["positions"]

    def color_for_count(count):
        for lo, hi, color in COLOR_BINS:
            if lo <= count <= hi:
                return color
        return COLOR_BINS[-1][2]

    grid_payload = [
        {"lat": g["lat"], "lon": g["lon"], "count": g["count"], "color": color_for_count(g["count"])}
        for g in grid
    ]

    legend_rows = "".join(
        f'<div><span class="swatch" style="background:{color}"></span>{lo}{"+" if hi >= 9999 else "-" + str(hi)}</div>'
        for lo, hi, color in COLOR_BINS
    )

    info_panel = f'''
<div id="info">
  <h3>GPS Coverage Heatmap</h3>
  <div id="stats">
    <div><span class="stat-label">FPS:</span> <span class="stat-value" id="fps">0</span></div>
    <div><span class="stat-label">Grid points:</span> <span class="stat-value">{len(grid)}</span></div>
    <div><span class="stat-label">Controls:</span> Mouse to rotate/zoom</div>
  </div>
</div>
<div id="legend">
  <div style="margin-bottom:6px;"><strong>GPS Satellites Visible (&gt;{ELEVATION_MASK_DEG:.0f}&deg; elev)</strong></div>
  {legend_rows}
  <div style="margin-top:6px;">Min: {stats["min"]} &nbsp; Avg: {stats["avg"]:.1f} &nbsp; Max: {stats["max"]} sats</div>
</div>'''

    script = _base_scene_js(6371000) + f'''
const gridData = {json.dumps(grid_payload)};
const satData = {json.dumps(sat_positions)};

function hexToRgb(hex) {{
  const c = new THREE.Color(hex);
  return [c.r, c.g, c.b];
}}

// Coverage grid, rendered as colored points just above the Earth's surface
const gridPositions = [];
const gridColors = [];
for (const g of gridData) {{
  const p = latLonToVec3(g.lat, g.lon, EARTH_RADIUS * 1.004);
  gridPositions.push(p.x, p.y, p.z);
  const [r, gCol, b] = hexToRgb(g.color);
  gridColors.push(r, gCol, b);
}}
const gridGeo = new THREE.BufferGeometry();
gridGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(gridPositions), 3));
gridGeo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(gridColors), 3));
const gridMat = new THREE.PointsMaterial({{ size: 140000, vertexColors: true, sizeAttenuation: true }});
scene.add(new THREE.Points(gridGeo, gridMat));

// Faint satellite context dots
const satGeo = new THREE.BufferGeometry();
satGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(satData.flat()), 3));
const satMat = new THREE.PointsMaterial({{ color: 0x66e0ff, size: 40000, transparent:true, opacity:0.5 }});
scene.add(new THREE.Points(satGeo, satMat));

animate();
'''
    return _page_shell("GPS Coverage Heatmap", info_panel, script)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("Loading outputs/constellations.json ...")
    constellations = load_constellations()

    gps_block = next((c for c in constellations if c["name"] == "GPS"), None)
    if gps_block is None or not gps_block["positions"]:
        raise RuntimeError("No GPS constellation data found in constellations.json")

    gps_ecef = np.array([three_js_to_ecef(p) for p in gps_block["positions"]])

    print("Fetching ISS TLE and propagating one orbit...")
    iss_traj_ecef = fetch_iss_trajectory()
    iss_traj_tjs = [ecef_to_tjs(p) for p in iss_traj_ecef]

    print(f"Computing visibility grid ({GRID_STEP_DEG} deg spacing, "
          f"{ELEVATION_MASK_DEG} deg elevation mask)...")
    grid = compute_visibility_grid(
        gps_ecef,
        lat_step_deg=GRID_STEP_DEG,
        lon_step_deg=GRID_STEP_DEG,
        elevation_mask_deg=ELEVATION_MASK_DEG,
    )
    counts = [g["count"] for g in grid]
    stats = {"min": min(counts), "max": max(counts), "avg": sum(counts) / len(counts)}
    print(f"  min={stats['min']} avg={stats['avg']:.1f} max={stats['max']} satellites visible")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    orbit_html = build_orbit_html(constellations, iss_traj_tjs)
    (OUTPUT_DIR / "iss_orbit_webgl_final.html").write_text(orbit_html, encoding="utf-8")
    print("Wrote outputs/iss_orbit_webgl_final.html")

    heatmap_html = build_heatmap_html(grid, stats, constellations)
    (OUTPUT_DIR / "gps_coverage_heatmap.html").write_text(heatmap_html, encoding="utf-8")
    print("Wrote outputs/gps_coverage_heatmap.html")

    print("\nDone. You can now run:")
    print("  python website/launch_sat_orbit.py")
    print("  python website/launch_heatmap.py")


if __name__ == "__main__":
    main()