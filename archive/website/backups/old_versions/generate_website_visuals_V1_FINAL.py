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
  * {{ box-sizing:border-box; }}
  body {{ margin:0; overflow:hidden; background:#01040a; color:#eefaff; font-family:'Segoe UI',Tahoma,sans-serif; }}
  canvas {{ display:block; }}
  #info, #legend, #tooltip, #satPanel {{ background:rgba(3,12,23,.88); border:1px solid rgba(75,205,255,.28); box-shadow:0 12px 40px rgba(0,0,0,.35); backdrop-filter:blur(12px); }}
  #info {{ position:absolute; top:16px; left:16px; width:290px; padding:15px; border-radius:12px; z-index:10; }}
  #info h3 {{ margin:0 0 10px; font-size:17px; border-bottom:1px solid rgba(72,205,255,.4); padding-bottom:8px; }}
  #stats {{ font-family:Consolas,monospace; font-size:12px; line-height:1.65; }}
  .stat-label {{ color:#8094a7; }} .stat-value {{ color:#5ee3ff; font-weight:bold; }}
  label {{ display:block; margin:7px 0; font-size:12px; color:#c9d7e1; }} input[type=checkbox] {{ accent-color:#35d7ff; }}
  input[type=number] {{ width:60px; }}
  #legend {{ position:absolute; bottom:16px; right:16px; padding:12px 15px; border-radius:10px; font-size:11px; font-family:Consolas,monospace; z-index:10; }}
  .swatch {{ display:inline-block; width:12px; height:12px; margin-right:7px; vertical-align:middle; border-radius:3px; }}
  #tooltip {{ display:none; position:absolute; pointer-events:none; min-width:245px; padding:12px 14px; border-radius:10px; z-index:30; font-size:12px; }}
  #tooltip .name {{ color:#70e8ff; font-weight:700; font-size:14px; margin-bottom:7px; }}
  .trow {{ display:flex; justify-content:space-between; gap:20px; line-height:1.65; }} .tk {{ color:#8094a7; }} .tv {{ font-family:Consolas,monospace; }}
  #satPanel {{ display:none; position:absolute; top:16px; right:16px; width:300px; padding:15px; border-radius:12px; z-index:20; }}
  #satPanel h3 {{ margin:0 24px 4px 0; color:#72e9ff; font-size:16px; }}
  #panelRows > div {{ display:grid; grid-template-columns:1fr auto; gap:12px; padding:5px 0; border-bottom:1px solid rgba(255,255,255,.05); font-size:12px; }}
  #panelRows span:first-child {{ color:#8195a8; }} #panelRows span:last-child {{ font-family:Consolas,monospace; }}
  #closePanel {{ position:absolute; right:9px; top:6px; border:0; background:none; color:#91a6b8; font-size:21px; cursor:pointer; }}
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
    """Shared Three.js scene / realistic Earth / grid / render-loop setup."""
    return f'''
import * as THREE from 'three';
import {{ OrbitControls }} from 'three/addons/controls/OrbitControls.js';

const EARTH_RADIUS = {earth_radius};
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x01040a);
const camera = new THREE.PerspectiveCamera(45, innerWidth/innerHeight, 1000, 120000000);
camera.position.set(EARTH_RADIUS*.25, EARTH_RADIUS*1.15, EARTH_RADIUS*2.75);
camera.lookAt(0,0,0);
const renderer = new THREE.WebGLRenderer({{antialias:true,powerPreference:'high-performance'}});
renderer.setSize(innerWidth,innerHeight); renderer.setPixelRatio(Math.min(devicePixelRatio,2));
renderer.outputColorSpace=THREE.SRGBColorSpace; renderer.toneMapping=THREE.ACESFilmicToneMapping; renderer.toneMappingExposure=1.05;
document.body.appendChild(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement); controls.enableDamping=true; controls.dampingFactor=.05; controls.minDistance=EARTH_RADIUS*1.05; controls.maxDistance=EARTH_RADIUS*12;

// star field
const starPos=[]; for(let i=0;i<3000;i++){{ const r=EARTH_RADIUS*(10+Math.random()*20),u=Math.random()*2-1,a=Math.random()*Math.PI*2,q=Math.sqrt(1-u*u); starPos.push(r*q*Math.cos(a),r*u,r*q*Math.sin(a)); }}
const starGeo=new THREE.BufferGeometry(); starGeo.setAttribute('position',new THREE.Float32BufferAttribute(starPos,3));
scene.add(new THREE.Points(starGeo,new THREE.PointsMaterial({{color:0xcfeaff,size:18000,transparent:true,opacity:.7}})));

scene.add(new THREE.HemisphereLight(0x9bdcff,0x07101a,1.05));
const sun=new THREE.DirectionalLight(0xffffff,2.3); sun.position.set(EARTH_RADIUS*5,EARTH_RADIUS*2.5,EARTH_RADIUS*4); scene.add(sun);
const loader=new THREE.TextureLoader();
const earthMap=loader.load('https://threejs.org/examples/textures/planets/earth_atmos_2048.jpg',t=>t.colorSpace=THREE.SRGBColorSpace);
const specMap=loader.load('https://threejs.org/examples/textures/planets/earth_specular_2048.jpg');
const earth=new THREE.Mesh(new THREE.SphereGeometry(EARTH_RADIUS,128,96),new THREE.MeshPhongMaterial({{map:earthMap,specularMap:specMap,specular:0x6688aa,shininess:12}})); scene.add(earth);
const atmosphere=new THREE.Mesh(new THREE.SphereGeometry(EARTH_RADIUS*1.035,96,64),new THREE.MeshBasicMaterial({{color:0x36a8ff,transparent:true,opacity:.10,side:THREE.BackSide,blending:THREE.AdditiveBlending}})); scene.add(atmosphere);

function latLonToVec3(lat,lon,radius){{ const a=THREE.MathUtils.degToRad(lat),o=THREE.MathUtils.degToRad(lon); const x=radius*Math.cos(a)*Math.cos(o),y=radius*Math.cos(a)*Math.sin(o),z=radius*Math.sin(a); return new THREE.Vector3(x,z,-y); }}
function createLatLine(lat,color,radius){{ const pts=[]; for(let lon=-180;lon<=180;lon+=2)pts.push(latLonToVec3(lat,lon,radius)); return new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),new THREE.LineBasicMaterial({{color,transparent:true,opacity:.18}})); }}
function createLonLine(lon,color,radius){{ const pts=[]; for(let lat=-90;lat<=90;lat+=2)pts.push(latLonToVec3(lat,lon,radius)); return new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),new THREE.LineBasicMaterial({{color,transparent:true,opacity:.18}})); }}
const gridGroup=new THREE.Group(),gridR=EARTH_RADIUS*1.004; scene.add(gridGroup); for(let lat=-60;lat<=60;lat+=30)gridGroup.add(createLatLine(lat,0x7a9eb1,gridR)); for(let lon=-150;lon<=180;lon+=30)gridGroup.add(createLonLine(lon,0x7a9eb1,gridR));

let lastTime=performance.now(),frames=0; function animate(){{requestAnimationFrame(animate);controls.update();renderer.render(scene,camera);frames++;const now=performance.now();if(now>=lastTime+1000){{const e=document.getElementById('fps');if(e)e.textContent=Math.round(frames*1000/(now-lastTime));frames=0;lastTime=now;}}}}
addEventListener('resize',()=>{{camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight);}});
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
    gps_positions = gps.get("positions", [])
    gps_names = gps.get("names", [])
    gps_metadata = gps.get("metadata", [])
    gps_trajectories = gps.get("trajectories", [])

    def color_for_count(count):
        for lo, hi, color in COLOR_BINS:
            if lo <= count <= hi:
                return color
        return COLOR_BINS[-1][2]

    grid_payload = [{"lat":g["lat"],"lon":g["lon"],"count":g["count"],"color":color_for_count(g["count"])} for g in grid]
    legend_rows = "".join(f'<div><span class="swatch" style="background:{color}"></span>{lo}{"+" if hi >= 9999 else "-" + str(hi)}</div>' for lo,hi,color in COLOR_BINS)

    info_panel = f'''
<div id="info">
  <h3>GPS Coverage Explorer</h3>
  <div id="stats">
    <div><span class="stat-label">FPS:</span> <span class="stat-value" id="fps">0</span></div>
    <div><span class="stat-label">GPS satellites:</span> <span class="stat-value">{len(gps_positions)}</span></div>
    <div><span class="stat-label">Grid points:</span> <span class="stat-value">{len(grid)}</span></div>
    <div><span class="stat-label">Coverage:</span> <span class="stat-value">{stats["min"]} / {stats["avg"]:.1f} / {stats["max"]}</span></div>
  </div>
  <hr style="border-color:#183244">
  <label><input type="checkbox" id="coverageToggle" checked> Coverage heatmap</label>
  <label><input type="checkbox" id="satToggle" checked> GPS satellites</label>
  <label><input type="checkbox" id="orbitToggle" checked> Selected satellite orbit</label>
  <label><input type="checkbox" id="gridToggle"> Latitude / longitude grid</label>
  <div style="margin-top:10px;color:#8298aa;font-size:11px;line-height:1.5">Hover a GPS satellite for data.<br>Click it to pin details and show its orbit.</div>
</div>
<div id="legend"><div style="margin-bottom:6px"><strong>GPS visible (&gt;{ELEVATION_MASK_DEG:.0f}&deg; elev)</strong></div>{legend_rows}<div style="margin-top:6px">Min {stats["min"]} &nbsp; Avg {stats["avg"]:.1f} &nbsp; Max {stats["max"]}</div></div>
<div id="tooltip"></div>
<div id="satPanel"><button id="closePanel">&times;</button><h3 id="panelName">GPS Satellite</h3><div style="color:#8094a7;font-size:11px;margin-bottom:10px">Selected satellite telemetry</div><div id="panelRows"></div></div>
'''

    script = _base_scene_js(6371000) + f'''
const gridData={json.dumps(grid_payload)};
const gpsPositions={json.dumps(gps_positions)};
const gpsNames={json.dumps(gps_names)};
const gpsMeta={json.dumps(gps_metadata)};
const gpsTrajectories={json.dumps(gps_trajectories)};
gridGroup.visible=false;

function hexToRgb(hex){{const c=new THREE.Color(hex);return[c.r,c.g,c.b];}}
const coverageGroup=new THREE.Group(),gridPositions=[],gridColors=[];
for(const g of gridData){{const p=latLonToVec3(g.lat,g.lon,EARTH_RADIUS*1.009);gridPositions.push(p.x,p.y,p.z);const c=hexToRgb(g.color);gridColors.push(...c);}}
const covGeo=new THREE.BufferGeometry();covGeo.setAttribute('position',new THREE.Float32BufferAttribute(gridPositions,3));covGeo.setAttribute('color',new THREE.Float32BufferAttribute(gridColors,3));
coverageGroup.add(new THREE.Points(covGeo,new THREE.PointsMaterial({{size:105000,vertexColors:true,transparent:true,opacity:.52,depthWrite:false}})));scene.add(coverageGroup);

const satGroup=new THREE.Group(),satMeshes=[];scene.add(satGroup);const satGeo=new THREE.SphereGeometry(110000,14,14);
for(let i=0;i<gpsPositions.length;i++){{const m=new THREE.Mesh(satGeo,new THREE.MeshBasicMaterial({{color:0x55e5ff}}));m.position.set(...gpsPositions[i]);m.userData.index=i;satGroup.add(m);satMeshes.push(m);const halo=new THREE.Sprite(new THREE.SpriteMaterial({{color:0x31cfff,transparent:true,opacity:.38,blending:THREE.AdditiveBlending,depthWrite:false}}));halo.scale.set(520000,520000,1);m.add(halo);}}
const orbitGroup=new THREE.Group();scene.add(orbitGroup);
function clearOrbit(){{while(orbitGroup.children.length){{const o=orbitGroup.children.pop();o.geometry?.dispose();o.material?.dispose();}}}}
function showOrbit(i){{clearOrbit();if(!document.getElementById('orbitToggle').checked)return;const tr=gpsTrajectories[i]||[];if(tr.length<2)return;const geo=new THREE.BufferGeometry().setFromPoints(tr.map(p=>new THREE.Vector3(...p)));orbitGroup.add(new THREE.Line(geo,new THREE.LineBasicMaterial({{color:0x62e8ff,transparent:true,opacity:.7}})));}}

const raycaster=new THREE.Raycaster(),mouse=new THREE.Vector2(),tooltip=document.getElementById('tooltip');let hovered=null,selected=null;
const fmt=(v,d=2)=>Number.isFinite(Number(v))?Number(v).toFixed(d):'—';
function dataRows(m){{const pm=Number(m?.orbital_period_minutes),period=Number.isFinite(pm)?`${{Math.floor(pm/60)}}h ${{Math.round(pm%60)}}m`:'—';return[['Constellation',m?.constellation||'GPS'],['PRN',m?.prn||'—'],['NORAD ID',m?.catalog_number??'—'],['Latitude',`${{fmt(m?.latitude)}}°`],['Longitude',`${{fmt(m?.longitude)}}°`],['Altitude',`${{fmt(m?.altitude_km,0)}} km`],['Velocity',`${{fmt(m?.velocity_km_s,3)}} km/s`],['Orbital period',period],['TLE epoch',m?.tle_epoch?String(m.tle_epoch).replace('T',' '):'—']];}}
function pick(e){{mouse.x=e.clientX/innerWidth*2-1;mouse.y=-(e.clientY/innerHeight)*2+1;raycaster.setFromCamera(mouse,camera);return raycaster.intersectObjects(satMeshes,false)[0]||null;}}
renderer.domElement.addEventListener('pointermove',e=>{{const h=pick(e);if(h){{const i=h.object.userData.index;if(hovered!==null&&hovered!==i&&hovered!==selected)satMeshes[hovered].material.color.set(0x55e5ff);hovered=i;h.object.material.color.set(0xffffff);const m=gpsMeta[i]||{{}};tooltip.innerHTML=`<div class="name">${{m.name||gpsNames[i]||'GPS Satellite'}}</div>`+dataRows(m).slice(0,7).map(r=>`<div class="trow"><span class="tk">${{r[0]}}</span><span class="tv">${{r[1]}}</span></div>`).join('');tooltip.style.display='block';tooltip.style.left=(e.clientX+14)+'px';tooltip.style.top=(e.clientY+14)+'px';renderer.domElement.style.cursor='pointer';}}else{{if(hovered!==null&&hovered!==selected)satMeshes[hovered].material.color.set(0x55e5ff);hovered=null;tooltip.style.display='none';renderer.domElement.style.cursor='grab';}}}});
renderer.domElement.addEventListener('click',e=>{{const h=pick(e);if(!h)return;if(selected!==null)satMeshes[selected].material.color.set(0x55e5ff);selected=h.object.userData.index;satMeshes[selected].material.color.set(0xffe57a);const m=gpsMeta[selected]||{{}};document.getElementById('panelName').textContent=m.name||gpsNames[selected]||'GPS Satellite';document.getElementById('panelRows').innerHTML=dataRows(m).map(r=>`<div><span>${{r[0]}}</span><span>${{r[1]}}</span></div>`).join('');document.getElementById('satPanel').style.display='block';showOrbit(selected);}});
document.getElementById('closePanel').onclick=()=>{{document.getElementById('satPanel').style.display='none';if(selected!==null)satMeshes[selected].material.color.set(0x55e5ff);selected=null;clearOrbit();}};
document.getElementById('coverageToggle').onchange=e=>coverageGroup.visible=e.target.checked;document.getElementById('satToggle').onchange=e=>satGroup.visible=e.target.checked;document.getElementById('gridToggle').onchange=e=>gridGroup.visible=e.target.checked;document.getElementById('orbitToggle').onchange=e=>{{orbitGroup.visible=e.target.checked;if(e.target.checked&&selected!==null)showOrbit(selected);}};
animate();
'''
    return _page_shell("GPS Coverage Explorer", info_panel, script)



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