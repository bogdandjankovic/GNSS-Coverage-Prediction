"""



generate_website_visuals.py - V3







High-quality Three.js GPS visualization with:



- layered Earth (day texture, city lights, clouds, atmosphere)



- GPS heatmap and interactive satellite telemetry



- city search using OpenStreetMap Nominatim



- automatic camera framing for the selected city and visible GPS satellites



- per-city azimuth/elevation visibility analysis using a 15 degree mask







V3 shares the Python backend from website/python and writes only to



website_v3/outputs.



"""







import json



import sys



from pathlib import Path



from datetime import datetime, timedelta, timezone







import numpy as np







HERE = Path(__file__).resolve().parent



V1_WEBSITE = HERE.parent / "website"



PYTHON_DIR = V1_WEBSITE / "python"



LEOSATNET_DIR = PYTHON_DIR / "leosatnet"







sys.path.insert(0, str(PYTHON_DIR))



sys.path.insert(0, str(LEOSATNET_DIR))







from leosatnet.tle_fetcher import TLEFetcher



from leosatnet.propagator import SatellitePropagator



from visibility import compute_visibility_grid







OUTPUT_DIR = HERE / "outputs"



CONSTELLATIONS_PATH = OUTPUT_DIR / "constellations.json"







ELEVATION_MASK_DEG = 15.0



GRID_STEP_DEG = 1.0



ISS_CATALOG_NUMBER = 25544







COLOR_BINS = [



    (0, 4, "#ff1f1f"),



    (5, 8, "#ffd400"),



    (9, 9999, "#20e070"),



]











def three_js_to_ecef(pos):



    x, z, neg_y = pos



    return [x, -neg_y, z]











def load_constellations():



    if not CONSTELLATIONS_PATH.exists():



        raise FileNotFoundError(



            f"{CONSTELLATIONS_PATH} not found.\n"



            "Run `python ./website_v3/generate_webgl_data.py` first."



        )



    with open(CONSTELLATIONS_PATH, encoding="utf-8") as f:



        return json.load(f)











def fetch_iss_trajectory(duration_minutes=95, step_minutes=1):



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



    return [p[0], p[2], -p[1]]











def _page_shell(title, info_panel_html, body_script):



    return f'''<!DOCTYPE html>



<html lang="en">



<head>



<meta charset="UTF-8">



<meta name="viewport" content="width=device-width, initial-scale=1.0">



<title>{title}</title>



<style>



  :root {{ --cyan:#67e8f9; --blue:#60a5fa; --gold:#fde68a; --panel:rgba(3,10,20,.78); --border:rgba(103,232,249,.22); }}



  * {{ box-sizing:border-box; }}



  html,body {{ width:100%; height:100%; }}



  body {{ margin:0; overflow:hidden; background:#01040a; color:#eefaff; font-family:Inter,'Segoe UI',Tahoma,sans-serif; }}



  canvas {{ display:block; }}



  button,input,select {{ font:inherit; }}



  .glass {{ background:linear-gradient(145deg,rgba(6,18,34,.88),rgba(2,8,18,.72)); border:1px solid var(--border); box-shadow:0 18px 60px rgba(0,0,0,.42),inset 0 1px 0 rgba(255,255,255,.035); backdrop-filter:blur(16px); }}



  #topbar {{ position:absolute; top:18px; left:334px; right:376px; width:auto; transform:none; z-index:40; padding:10px; border-radius:18px; display:flex; gap:8px; box-shadow:0 18px 70px rgba(0,0,0,.48),0 0 40px rgba(56,217,255,.08); }}



  #cityInput {{ flex:1; min-width:0; background:rgba(255,255,255,.055); border:1px solid rgba(255,255,255,.10); color:white; outline:none; padding:12px 14px; border-radius:11px; }}



  #cityInput:focus {{ border-color:rgba(103,232,249,.55); box-shadow:0 0 0 3px rgba(103,232,249,.08); }}



  #searchBtn,#resetBtn {{ border:1px solid rgba(103,232,249,.28); color:#eafcff; background:linear-gradient(180deg,rgba(20,125,165,.42),rgba(8,62,91,.34)); padding:0 16px; border-radius:11px; cursor:pointer; font-weight:700; }}



  #resetBtn {{ background:rgba(255,255,255,.045); color:#b9cfdd; }}



  #searchBtn:hover,#resetBtn:hover {{ border-color:rgba(103,232,249,.58); }}



  #searchStatus {{ position:absolute; top:78px; left:50%; transform:translateX(-50%); z-index:41; font-size:12px; color:#b8cedc; padding:7px 12px; border-radius:10px; display:none; }}



  #info,#legend,#tooltip,#satPanel,#cityPanel {{ position:absolute; z-index:20; }}



  #info {{ top:18px; left:18px; width:300px; padding:16px; border-radius:15px; }}



  #info h3 {{ margin:0 0 5px; font-size:18px; letter-spacing:.2px; }}



  .eyebrow {{ color:var(--cyan); font-size:10px; letter-spacing:1.8px; text-transform:uppercase; font-weight:800; margin-bottom:5px; }}



  #stats {{ margin-top:12px; font-family:Consolas,monospace; font-size:11px; line-height:1.7; }}



  .stat-label {{ color:#7690a4; }} .stat-value {{ color:#8be9ff; font-weight:700; }}



  .section {{ border-top:1px solid rgba(255,255,255,.07); margin-top:12px; padding-top:10px; }}



  label {{ display:block; margin:8px 0; font-size:12px; color:#c9d8e3; }}



  input[type=checkbox] {{ accent-color:#38d9ff; }}



  #legend {{ bottom:18px; right:18px; padding:12px 14px; border-radius:12px; font-size:11px; font-family:Consolas,monospace; }}



  .swatch {{ display:inline-block; width:11px; height:11px; margin-right:7px; vertical-align:middle; border-radius:50%; box-shadow:0 0 10px currentColor; }}



  #tooltip {{ display:none; pointer-events:none; min-width:250px; padding:12px 14px; border-radius:12px; font-size:12px; }}



  #tooltip .name {{ color:#9bf3ff; font-weight:800; font-size:14px; margin-bottom:7px; }}



  .trow {{ display:flex; justify-content:space-between; gap:22px; line-height:1.7; }} .tk {{ color:#7790a4; }} .tv {{ font-family:Consolas,monospace; color:#eefaff; }}



  #satPanel {{ display:none; top:92px; right:18px; width:340px; max-height:calc(100vh - 110px); overflow:auto; padding:16px; border-radius:15px; }}



  #satPanel h3,#cityPanel h3 {{ margin:0 28px 4px 0; color:#9bf3ff; font-size:16px; overflow-wrap:anywhere; }}



  #panelRows > div {{ display:grid; grid-template-columns:1fr auto; gap:12px; padding:5px 0; border-bottom:1px solid rgba(255,255,255,.05); font-size:12px; }}



  #panelRows span:first-child {{ color:#7891a5; }} #panelRows span:last-child {{ font-family:Consolas,monospace; }}



  #closePanel {{ position:absolute; right:10px; top:7px; border:0; background:none; color:#91a6b8; font-size:21px; cursor:pointer; }}



  #cityPanel {{ display:none; right:18px; top:92px; width:340px; max-height:calc(100vh - 110px); overflow:auto; padding:16px; border-radius:15px; }}



  #cityMeta {{ color:#839bad; font-size:11px; line-height:1.55; margin-bottom:10px; overflow-wrap:anywhere; }}



  #visibleCount {{ font-size:28px; font-weight:800; color:white; margin:4px 0 2px; }}



  #visibleCount span {{ color:var(--cyan); }}



  #satList {{ margin-top:12px; }}



  .citySat {{ display:grid; grid-template-columns:70px 1fr 1fr; gap:8px; align-items:center; padding:8px 9px; border-radius:9px; margin:5px 0; background:rgba(255,255,255,.035); border:1px solid rgba(255,255,255,.05); font-family:Consolas,monospace; font-size:11px; cursor:pointer; }}



  .citySat:hover {{ border-color:rgba(103,232,249,.35); background:rgba(103,232,249,.07); }}



  .citySat strong {{ color:#9bf3ff; }}



  .smallnote {{ color:#6f8799; font-size:10px; line-height:1.5; margin-top:12px; }}
  .heat-controls {{ display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-top:8px; }}
  .control-box {{ background:rgba(255,255,255,.035); border:1px solid rgba(255,255,255,.07); border-radius:9px; padding:8px; }}
  .control-box span {{ display:block; color:#7891a5; font-size:10px; margin-bottom:5px; }}
  #heatmapFrom,#heatmapTo,#satCountInput {{ width:100%; background:rgba(255,255,255,.055); border:1px solid rgba(103,232,249,.20); color:#eefaff; border-radius:7px; padding:7px 8px; outline:none; }}
  #heatmapFrom option,#heatmapTo option {{ background:#07111a; color:#eefaff; }}
  #applyHeatmapBtn,#showAllHeatmapBtn {{ width:100%; margin-top:8px; border:1px solid rgba(103,232,249,.30); color:#eafcff; background:rgba(14,92,124,.38); padding:8px; border-radius:8px; cursor:pointer; font-weight:700; font-size:11px; }}
  #showAllHeatmapBtn {{ background:rgba(255,255,255,.045); color:#b9cfdd; }}
  #heatFilterStatus {{ margin-top:8px; color:#8be9ff; font:10px/1.45 Consolas,monospace; }}



  #osmCredit {{ position:absolute; left:18px; bottom:15px; z-index:10; color:rgba(190,211,224,.55); font-size:9px; }}

  #previewBtn {{ position:absolute; top:18px; right:18px; z-index:60; border:1px solid rgba(103,232,249,.32); color:#dffaff; background:rgba(5,22,35,.78); padding:8px 12px; border-radius:10px; cursor:pointer; font-size:11px; font-weight:800; letter-spacing:.6px; backdrop-filter:blur(12px); }}

  #previewBtn:hover {{ border-color:rgba(103,232,249,.7); }}

  body.preview-mode #topbar, body.preview-mode #info, body.preview-mode #legend,

  body.preview-mode #tooltip, body.preview-mode #osmCredit {{ display:none !important; }}





  @media(max-width:1100px) {{ #topbar {{ left:18px; right:18px; }} #info {{ top:92px; }} #cityPanel,#satPanel {{ top:92px; }} }}



  @media(max-width:760px) {{ #info {{ display:none; }} #topbar {{ left:12px; right:12px; top:12px; }} #cityPanel,#satPanel {{ top:82px; right:12px; width:calc(100vw - 24px); max-height:calc(100vh - 94px); }} #legend {{ display:none; }} }}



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



    return f'''



import * as THREE from 'three';



import {{ OrbitControls }} from 'three/addons/controls/OrbitControls.js';







const EARTH_RADIUS={earth_radius};



const scene=new THREE.Scene();



scene.background=new THREE.Color(0x01040a);



scene.fog=new THREE.FogExp2(0x01040a,1.2e-9);







const camera=new THREE.PerspectiveCamera(42,innerWidth/innerHeight,1000,160000000);



camera.position.set(EARTH_RADIUS*.14,EARTH_RADIUS*.60,EARTH_RADIUS*2.65);



camera.lookAt(0,0,0);







const renderer=new THREE.WebGLRenderer({{antialias:true,powerPreference:'high-performance',alpha:false}});



renderer.setSize(innerWidth,innerHeight);



renderer.setPixelRatio(Math.min(devicePixelRatio,2.25));



renderer.outputColorSpace=THREE.SRGBColorSpace;



renderer.toneMapping=THREE.ACESFilmicToneMapping;



renderer.toneMappingExposure=1.30;



renderer.shadowMap.enabled=true;



renderer.shadowMap.type=THREE.PCFSoftShadowMap;



document.body.appendChild(renderer.domElement);







const controls=new OrbitControls(camera,renderer.domElement);



controls.enableDamping=true; controls.dampingFactor=.045;



controls.minDistance=EARTH_RADIUS*1.08; controls.maxDistance=EARTH_RADIUS*13;



controls.rotateSpeed=.48; controls.zoomSpeed=.75;







// Multi-layer star field for depth.



function makeStars(count,minR,maxR,size,opacity,color){{



  const a=[];



  for(let i=0;i<count;i++){{



    const r=EARTH_RADIUS*(minR+Math.random()*(maxR-minR));



    const u=Math.random()*2-1,theta=Math.random()*Math.PI*2,q=Math.sqrt(1-u*u);



    a.push(r*q*Math.cos(theta),r*u,r*q*Math.sin(theta));



  }}



  const g=new THREE.BufferGeometry(); g.setAttribute('position',new THREE.Float32BufferAttribute(a,3));



  scene.add(new THREE.Points(g,new THREE.PointsMaterial({{color,size,transparent:true,opacity,depthWrite:false,sizeAttenuation:true}})));



}}



makeStars(3600,9,28,15000,.68,0xd7edff);



makeStars(700,8,24,30000,.35,0x8fc7ff);







scene.add(new THREE.AmbientLight(0x13243a,.48));



const sun=new THREE.DirectionalLight(0xfff4df,3.6); sun.position.set(EARTH_RADIUS*6,EARTH_RADIUS*2.3,EARTH_RADIUS*4.5); scene.add(sun);



const rim=new THREE.DirectionalLight(0x3ea6ff,.82); rim.position.set(-EARTH_RADIUS*4,EARTH_RADIUS*1.5,-EARTH_RADIUS*3); scene.add(rim);







const loader=new THREE.TextureLoader();



const earthMap=loader.load('https://threejs.org/examples/textures/planets/earth_atmos_2048.jpg',t=>{{t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=renderer.capabilities.getMaxAnisotropy();}});



const specMap=loader.load('https://threejs.org/examples/textures/planets/earth_specular_2048.jpg');



const normalMap=loader.load('https://threejs.org/examples/textures/planets/earth_normal_2048.jpg');



const lightsMap=loader.load('https://threejs.org/examples/textures/planets/earth_lights_2048.png',t=>t.colorSpace=THREE.SRGBColorSpace);



const cloudsMap=loader.load('https://threejs.org/examples/textures/planets/earth_clouds_1024.png',t=>t.colorSpace=THREE.SRGBColorSpace);







const earthGeo=new THREE.SphereGeometry(EARTH_RADIUS,160,112);



const earth=new THREE.Mesh(earthGeo,new THREE.MeshPhongMaterial({{map:earthMap,specularMap:specMap,normalMap:normalMap,normalScale:new THREE.Vector2(.7,.7),specular:0x4f718d,shininess:16}}));



scene.add(earth);







// Night lights are subtle and additive, giving depth without hiding the day map.



const nightEarth=new THREE.Mesh(new THREE.SphereGeometry(EARTH_RADIUS*1.0007,160,112),new THREE.MeshBasicMaterial({{map:lightsMap,transparent:true,opacity:.34,blending:THREE.AdditiveBlending,depthWrite:false}}));



scene.add(nightEarth);







const clouds=new THREE.Mesh(new THREE.SphereGeometry(EARTH_RADIUS*1.009,144,96),new THREE.MeshPhongMaterial({{map:cloudsMap,transparent:true,opacity:.38,depthWrite:false,blending:THREE.NormalBlending}}));



scene.add(clouds);







const atmosphere=new THREE.Mesh(new THREE.SphereGeometry(EARTH_RADIUS*1.045,128,96),new THREE.ShaderMaterial({{



  transparent:true, side:THREE.BackSide, blending:THREE.AdditiveBlending, depthWrite:false,



  vertexShader:`varying vec3 vNormal; varying vec3 vWorldPosition; void main(){{vNormal=normalize(normalMatrix*normal);vec4 wp=modelMatrix*vec4(position,1.0);vWorldPosition=wp.xyz;gl_Position=projectionMatrix*viewMatrix*wp;}}`,



  fragmentShader:`varying vec3 vNormal; varying vec3 vWorldPosition; void main(){{vec3 viewDir=normalize(cameraPosition-vWorldPosition);float fresnel=pow(1.0-max(dot(normalize(vNormal),viewDir),0.0),2.35);vec3 c=mix(vec3(.08,.38,.95),vec3(.22,.86,1.0),fresnel);gl_FragColor=vec4(c,fresnel*.62);}}`



}}));



atmosphere.visible=false; // V3: remove the bright cyan atmospheric ring.
scene.add(atmosphere);







function latLonToVec3(lat,lon,radius){{



  const a=THREE.MathUtils.degToRad(lat),o=THREE.MathUtils.degToRad(lon);



  return new THREE.Vector3(radius*Math.cos(a)*Math.cos(o),radius*Math.sin(a),-radius*Math.cos(a)*Math.sin(o));



}}



function createLatLine(lat,color,radius){{const pts=[];for(let lon=-180;lon<=180;lon+=2)pts.push(latLonToVec3(lat,lon,radius));return new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),new THREE.LineBasicMaterial({{color,transparent:true,opacity:.13}}));}}



function createLonLine(lon,color,radius){{const pts=[];for(let lat=-90;lat<=90;lat+=2)pts.push(latLonToVec3(lat,lon,radius));return new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),new THREE.LineBasicMaterial({{color,transparent:true,opacity:.13}}));}}



const gridGroup=new THREE.Group(),gridR=EARTH_RADIUS*1.004;scene.add(gridGroup);



for(let lat=-60;lat<=60;lat+=30)gridGroup.add(createLatLine(lat,0x78a9c4,gridR));



for(let lon=-150;lon<=180;lon+=30)gridGroup.add(createLonLine(lon,0x78a9c4,gridR));







// Camera tween used by city search and reset.



let cameraTween=null;



function flyCamera(toPos,toTarget,duration=1500){{cameraTween={{start:performance.now(),duration,fromPos:camera.position.clone(),toPos:toPos.clone(),fromTarget:controls.target.clone(),toTarget:toTarget.clone()}};}}



function updateCameraTween(now){{if(!cameraTween)return;const t=Math.min(1,(now-cameraTween.start)/cameraTween.duration);const e=t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;camera.position.lerpVectors(cameraTween.fromPos,cameraTween.toPos,e);controls.target.lerpVectors(cameraTween.fromTarget,cameraTween.toTarget,e);if(t>=1)cameraTween=null;}}







let lastTime=performance.now(),frames=0;



function animate(){{requestAnimationFrame(animate);const now=performance.now();updateCameraTween(now);controls.update();clouds.rotation.y+=0.000035;if(typeof selectionMarker!=='undefined'&&selectionMarker.visible){{selectionMarker.quaternion.copy(camera.quaternion);selectionRing.rotation.z+=0.012;}}renderer.render(scene,camera);frames++;if(now>=lastTime+1000){{const e=document.getElementById('fps');if(e)e.textContent=Math.round(frames*1000/(now-lastTime));frames=0;lastTime=now;}}}}



addEventListener('resize',()=>{{camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight);}});



'''











def build_orbit_html(constellations, iss_traj_tjs):



    gps = next((c for c in constellations if c["name"] == "GPS"), {"positions": []})



    starlink = next((c for c in constellations if c["name"] == "Starlink"), {"positions": []})



    sat_positions = gps["positions"] + starlink["positions"]







    info_panel = '''



<div id="info" class="glass"><div class="eyebrow">Orbital infrastructure</div><h3>ISS Orbit - WebGL</h3><div id="stats"><div><span class="stat-label">FPS:</span> <span class="stat-value" id="fps">0</span></div><div><span class="stat-label">Controls:</span> Mouse to rotate / zoom</div></div></div>



'''



    script = _base_scene_js(6371000) + f'''



const satData={json.dumps(sat_positions)}; const issTraj={json.dumps(iss_traj_tjs)};



const satGeo=new THREE.BufferGeometry();satGeo.setAttribute('position',new THREE.BufferAttribute(new Float32Array(satData.flat()),3));scene.add(new THREE.Points(satGeo,new THREE.PointsMaterial({{color:0x58dfff,size:60000,transparent:true,opacity:.6}})));



const issGeo=new THREE.BufferGeometry().setFromPoints(issTraj.map(p=>new THREE.Vector3(...p)));scene.add(new THREE.Line(issGeo,new THREE.LineBasicMaterial({{color:0xffffff,transparent:true,opacity:.72}})));



animate();



'''



    return _page_shell("ISS Orbit - WebGL V3", info_panel, script)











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







    grid_payload = [{"lat": g["lat"], "lon": g["lon"], "count": g["count"], "color": color_for_count(g["count"])} for g in grid]



    legend_rows = "".join(f'<div><span class="swatch" style="background:{color}"></span>{lo}{"+" if hi >= 9999 else "-" + str(hi)}</div>' for lo, hi, color in COLOR_BINS)







    info_panel = f'''



<button id="previewBtn">PREVIEW</button>
<div id="topbar" class="glass">



  <input id="cityInput" type="text" placeholder="Search your city (example: Chicago)" autocomplete="off">



  <button id="searchBtn">Search</button><button id="resetBtn">Reset</button>



</div>



<div id="searchStatus" class="glass"></div>



<div id="info" class="glass">



  <div class="eyebrow">Global Navigation Satellite System</div>



  <h3>GPS Coverage Explorer</h3>



  <div id="stats">



    <div><span class="stat-label">FPS:</span> <span class="stat-value" id="fps">0</span></div>



    <div><span class="stat-label">GPS satellites:</span> <span class="stat-value">{len(gps_positions)}</span></div>



    <div><span class="stat-label">Grid points:</span> <span class="stat-value">{len(grid)}</span></div>



    <div><span class="stat-label">Coverage min/avg/max:</span> <span class="stat-value">{stats["min"]} / {stats["avg"]:.1f} / {stats["max"]}</span></div>



  </div>



  <div class="section">



    <label><input type="checkbox" id="coverageToggle"> Coverage heatmap</label>



    <label><input type="checkbox" id="satToggle" checked> GPS satellites</label>



    <label><input type="checkbox" id="orbitToggle" checked> Selected satellite orbit</label>



    <label><input type="checkbox" id="gridToggle"> Latitude / longitude grid</label>

  </div>
  <div class="section">
    <div style="font-size:11px;font-weight:800;color:#9bf3ff">HEATMAP CONTROLS</div>
    <div class="heat-controls">
      <div class="control-box"><span>From</span><select id="heatmapFrom"></select></div>
      <div class="control-box"><span>To</span><select id="heatmapTo"></select></div>
      <div class="control-box"><span>Number of satellites (&le;)</span><input id="satCountInput" type="number" min="0" max="32" step="1" value="4"></div>
      <div class="control-box"><span>Time step</span><div style="padding:8px 4px;color:#eefaff;font-size:12px">30 minutes</div></div>
    </div>
    <button id="applyHeatmapBtn">FIND AREAS</button>
    <div id="heatFilterStatus">Choose an available time period and satellite threshold.</div>
  </div>
  <div class="smallnote">Search a city to calculate GPS satellites geometrically visible above the {ELEVATION_MASK_DEG:.0f}\u00B0 elevation mask.</div>



</div>



<div id="legend" class="glass"><div style="margin-bottom:6px"><strong>GPS visible (&gt;{ELEVATION_MASK_DEG:.0f}\u00B0)</strong></div>{legend_rows}<div style="margin-top:6px">Min {stats["min"]} &nbsp; Avg {stats["avg"]:.1f} &nbsp; Max {stats["max"]}</div></div>



<div id="tooltip" class="glass"></div>



<div id="satPanel" class="glass"><button id="closePanel">&times;</button><h3 id="panelName">GPS Satellite</h3><div style="color:#8094a7;font-size:11px;margin-bottom:10px">Selected satellite telemetry</div><div id="panelRows"></div></div>



<div id="cityPanel" class="glass"><h3 id="cityName">City</h3><div id="cityMeta"></div><div id="visibleCount"><span>0</span> GPS</div><div style="font-size:11px;color:#8198aa">satellites visible above {ELEVATION_MASK_DEG:.0f}\u00B0 elevation</div><div id="satList"></div><div class="smallnote">These are satellites geometrically available from the selected city at the generated constellation timestamp. A specific phone or receiver may use a different subset depending on signal quality, obstructions, hardware and receiver logic.</div></div>



<div id="osmCredit">City search: © OpenStreetMap contributors / Nominatim</div>



'''







    script = _base_scene_js(6371000) + f'''



const gridData={json.dumps(grid_payload)};



const gpsPositions={json.dumps(gps_positions)};



const gpsNames={json.dumps(gps_names)};



const gpsMeta={json.dumps(gps_metadata)};



const gpsTrajectories={json.dumps(gps_trajectories)};



const ELEV_MASK_DEG={ELEVATION_MASK_DEG};



gridGroup.visible=false;







function hexToRgb(hex){{const c=new THREE.Color(hex);return[c.r,c.g,c.b];}}



const coverageGroup=new THREE.Group(),gridPositions=[],gridColors=[];coverageGroup.visible=false;
for(const g of gridData){{const p=latLonToVec3(g.lat,g.lon,EARTH_RADIUS*1.008);gridPositions.push(p.x,p.y,p.z);const c=hexToRgb(g.color);gridColors.push(...c);}}
const covGeo=new THREE.BufferGeometry();covGeo.setAttribute('position',new THREE.Float32BufferAttribute(gridPositions,3));covGeo.setAttribute('color',new THREE.Float32BufferAttribute(gridColors,3));
const covMat=new THREE.PointsMaterial({{size:42000,vertexColors:true,transparent:true,opacity:.92,depthWrite:false,depthTest:true}});
coverageGroup.add(new THREE.Points(covGeo,covMat));scene.add(coverageGroup);

function coverageColor(count){{if(count<=4)return new THREE.Color(0xff1f1f);if(count<=8)return new THREE.Color(0xffd400);return new THREE.Color(0x20e070);}}
function positionAtOffset(i,offsetMinutes){{
  const tr=gpsTrajectories[i]||{{}},step=10;
  if(Math.abs(offsetMinutes)<5)return new THREE.Vector3(...gpsPositions[i]);
  if(offsetMinutes>0){{const a=tr.future||[];if(!a.length)return new THREE.Vector3(...gpsPositions[i]);const idx=Math.min(a.length-1,Math.round(offsetMinutes/step));return new THREE.Vector3(...a[idx]);}}
  const a=tr.past||[];if(!a.length)return new THREE.Vector3(...gpsPositions[i]);const idx=Math.max(0,a.length-1-Math.round(Math.abs(offsetMinutes)/step));return new THREE.Vector3(...a[idx]);
}}
function countVisibleAt(lat,lon,satPositions){{
  const cityPos=latLonToVec3(lat,lon,EARTH_RADIUS),latR=THREE.MathUtils.degToRad(lat),lonR=THREE.MathUtils.degToRad(lon);
  const up=cityPos.clone().normalize();let count=0;
  for(const sat of satPositions){{const dir=sat.clone().sub(cityPos).normalize();const elev=THREE.MathUtils.radToDeg(Math.asin(THREE.MathUtils.clamp(dir.dot(up),-1,1)));if(elev>ELEV_MASK_DEG)count++;}}
  return count;
}}
function applyDynamicHeatmap(offsetMinutes,exactCount=null){{
  const satPositions=gpsPositions.map((_,i)=>positionAtOffset(i,offsetMinutes));
  for(let i=0;i<satMeshes.length;i++)satMeshes[i].position.copy(satPositions[i]);
  const colors=covGeo.attributes.color.array;let matches=0,min=999,max=-1,sum=0;
  for(let i=0;i<gridData.length;i++){{const g=gridData[i],count=countVisibleAt(g.lat,g.lon,satPositions);min=Math.min(min,count);max=Math.max(max,count);sum+=count;const match=exactCount===null||count===exactCount;if(exactCount!==null&&count===exactCount)matches++;const c=match?coverageColor(count):new THREE.Color(0x07111a);const k=i*3;colors[k]=c.r;colors[k+1]=c.g;colors[k+2]=c.b;}}
  covGeo.attributes.color.needsUpdate=true;covMat.opacity=exactCount===null?.68:.96;covMat.size=exactCount===null?46000:56000;coverageGroup.visible=true;document.getElementById('coverageToggle').checked=true;
  if(bestUSA){{
    // Automatically show one concrete matching U.S. example after every heatmap search.
    // This uses the heatmap grid point itself; it does not pretend the point is a named city.
    clearVisibilityLines();
    cityGroup.visible=true;
    const surface=latLonToVec3(bestUSA.lat,bestUSA.lon,EARTH_RADIUS*1.018);
    cityMarker.position.copy(surface);
    document.getElementById('cityName').textContent='USA heatmap result';
    document.getElementById('cityMeta').innerHTML=`Latitude ${{bestUSA.lat.toFixed(2)}}° &nbsp; Longitude ${{bestUSA.lon.toFixed(2)}}°<br>Minimum GPS in selected period: ${{bestUSA.count}}`;
    document.querySelector('#visibleCount span').textContent=bestUSA.count;
    document.getElementById('satList').innerHTML='<div class="smallnote">Automatically selected U.S. grid location matching the heatmap search.</div>';
    document.getElementById('satPanel').style.display='none';
    document.getElementById('cityPanel').style.display='block';
    const target=latLonToVec3(bestUSA.lat,bestUSA.lon,EARTH_RADIUS);
    const cam=target.clone().normalize().multiplyScalar(EARTH_RADIUS*2.15);
    flyCamera(cam,target.clone().multiplyScalar(0.72),1250);
  }}
  return {{matches,min,max,avg:sum/gridData.length,bestUSA}};
}}







// GPS satellites: bright core + halo.



const satGroup=new THREE.Group(),satMeshes=[],satLabels=[];scene.add(satGroup);

const satGeo=new THREE.SphereGeometry(105000,20,16);



function makeTextSprite(text){{

  const canvas=document.createElement('canvas');canvas.width=256;canvas.height=96;

  const ctx=canvas.getContext('2d');ctx.clearRect(0,0,256,96);

  ctx.font='700 38px Consolas, monospace';ctx.textAlign='center';ctx.textBaseline='middle';

  ctx.lineWidth=7;ctx.strokeStyle='rgba(0,5,12,.95)';ctx.strokeText(text,128,48);

  ctx.fillStyle='#bff7ff';ctx.fillText(text,128,48);

  const tex=new THREE.CanvasTexture(canvas);tex.colorSpace=THREE.SRGBColorSpace;tex.minFilter=THREE.LinearFilter;

  const sp=new THREE.Sprite(new THREE.SpriteMaterial({{map:tex,transparent:true,depthWrite:false,depthTest:false}}));

  sp.scale.set(560000,210000,1);sp.position.set(0,260000,0);sp.renderOrder=20;return sp;

}}



for(let i=0;i<gpsPositions.length;i++){{

  const m=new THREE.Mesh(satGeo,new THREE.MeshBasicMaterial({{color:0x65e7ff,transparent:true,opacity:.98}}));

  m.position.set(...gpsPositions[i]);m.userData.index=i;satGroup.add(m);satMeshes.push(m);

  const halo=new THREE.Sprite(new THREE.SpriteMaterial({{color:0x2dd4ff,transparent:true,opacity:.32,blending:THREE.AdditiveBlending,depthWrite:false}}));

  halo.scale.set(620000,620000,1);m.add(halo);

  const meta=gpsMeta[i]||{{}};

  const shortName=meta.prn?('PRN '+meta.prn):((gpsNames[i]||('GPS '+(i+1))).replace(/^GPS\s*/,'').slice(0,14));

  const label=makeTextSprite(shortName);m.add(label);satLabels.push(label);

}}



const selectionMarker=new THREE.Group();selectionMarker.visible=false;scene.add(selectionMarker);

const selectionRing=new THREE.Mesh(

  new THREE.RingGeometry(185000,235000,48),

  new THREE.MeshBasicMaterial({{color:0xffe27a,side:THREE.DoubleSide,transparent:true,opacity:.95,depthTest:false}})

);

selectionRing.renderOrder=25;selectionMarker.add(selectionRing);

const selectionHalo=new THREE.Sprite(new THREE.SpriteMaterial({{color:0xffd54a,transparent:true,opacity:.55,blending:THREE.AdditiveBlending,depthWrite:false,depthTest:false}}));

selectionHalo.scale.set(1050000,1050000,1);selectionHalo.renderOrder=24;selectionMarker.add(selectionHalo);



const orbitGroup=new THREE.Group();scene.add(orbitGroup);



function clearOrbit(){{while(orbitGroup.children.length){{const o=orbitGroup.children.pop();o.geometry?.dispose();o.material?.dispose();}}}}



function showOrbit(i){{

  clearOrbit();

  if(!document.getElementById('orbitToggle').checked)return;

  const tr=gpsTrajectories[i]||{{}},past=tr.past||[],future=tr.future||[];

  if(past.length>=2){{

    const pts=past.map(p=>new THREE.Vector3(...p));

    orbitGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),new THREE.LineBasicMaterial({{color:0x8be9ff,transparent:true,opacity:.72}})));

  }}

  if(future.length>=2){{

    const pts=future.map(p=>new THREE.Vector3(...p));

    const line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),new THREE.LineDashedMaterial({{color:0x8be9ff,transparent:true,opacity:.86,dashSize:350000,gapSize:220000}}));

    line.computeLineDistances();orbitGroup.add(line);

    for(const fraction of [.14,.34,.54,.74,.90]){{

      const idx=Math.min(Math.floor((pts.length-1)*fraction),pts.length-2);

      const start=pts[idx].clone(),dir=pts[idx+1].clone().sub(start).normalize();

      orbitGroup.add(new THREE.ArrowHelper(dir,start,1450000,0xffe27a,520000,300000));

    }}

  }}

}}



// City marker and line-of-sight group.



const cityGroup=new THREE.Group();scene.add(cityGroup);cityGroup.visible=false;



const cityMarker=new THREE.Mesh(new THREE.SphereGeometry(90000,24,18),new THREE.MeshBasicMaterial({{color:0xffe07a}}));cityGroup.add(cityMarker);



const cityHalo=new THREE.Sprite(new THREE.SpriteMaterial({{color:0xffcf4a,transparent:true,opacity:.52,blending:THREE.AdditiveBlending,depthWrite:false}}));cityHalo.scale.set(780000,780000,1);cityMarker.add(cityHalo);



const cityBeaconMat=new THREE.LineBasicMaterial({{color:0xffd76a,transparent:true,opacity:.75}});



const visibilityLines=new THREE.Group();scene.add(visibilityLines);



function clearVisibilityLines(){{while(visibilityLines.children.length){{const o=visibilityLines.children.pop();o.geometry?.dispose();o.material?.dispose();}}}}







const raycaster=new THREE.Raycaster(),mouse=new THREE.Vector2(),tooltip=document.getElementById('tooltip');let hovered=null,selected=null;let visibleSet=new Set();



const fmt=(v,d=2)=>Number.isFinite(Number(v))?Number(v).toFixed(d):'-';



function dataRows(m){{const pm=Number(m?.orbital_period_minutes),period=Number.isFinite(pm)?`${{Math.floor(pm/60)}}h ${{Math.round(pm%60)}}m`:'-';return[['Constellation',m?.constellation||'GPS'],['PRN',m?.prn||'-'],['NORAD ID',m?.catalog_number??'-'],['Latitude',`${{fmt(m?.latitude)}}\u00B0`],['Longitude',`${{fmt(m?.longitude)}}\u00B0`],['Altitude',`${{fmt(m?.altitude_km,0)}} km`],['Velocity',`${{fmt(m?.velocity_km_s,3)}} km/s`],['Orbital period',period],['TLE epoch',m?.tle_epoch?String(m.tle_epoch).replace('T',' '):'-']];}}



function normalColor(i){{return visibleSet.size?(visibleSet.has(i)?0x8ff3ff:0x214457):0x65e7ff;}}



function refreshSatelliteColors(){{for(let i=0;i<satMeshes.length;i++){{const s=i===selected;satMeshes[i].material.color.set(s?0xffe27a:normalColor(i));satMeshes[i].material.opacity=s?1:(visibleSet.size?(visibleSet.has(i)?.98:.22):.98);satMeshes[i].scale.setScalar(s?1.85:1);if(satLabels[i]){{satLabels[i].material.opacity=s?1:.82;satLabels[i].scale.set(s?760000:560000,s?285000:210000,1);}}}}}}



function pick(e){{mouse.x=e.clientX/innerWidth*2-1;mouse.y=-(e.clientY/innerHeight)*2+1;raycaster.setFromCamera(mouse,camera);return raycaster.intersectObjects(satMeshes,false)[0]||null;}}



function selectSatellite(i){{
  if(i==null)return;
  selected=i;
  refreshSatelliteColors();

  const m=gpsMeta[i]||{{}};
  selectionMarker.position.copy(satMeshes[i].position);
  selectionMarker.visible=true;

  document.getElementById('panelName').textContent=m.name||gpsNames[i]||'GPS Satellite';
  document.getElementById('panelRows').innerHTML=dataRows(m)
    .map(r=>`<div><span>${{r[0]}}</span><span>${{r[1]}}</span></div>`)
    .join('');

  if(!document.body.classList.contains('preview-mode')){{
    document.getElementById('satPanel').style.display='block';
  }}

  document.getElementById('cityPanel').style.display='none';
  showOrbit(i);
}}

renderer.domElement.addEventListener('pointermove',e=>{{const h=pick(e);if(h){{const i=h.object.userData.index;hovered=i;h.object.material.color.set(0xffffff);h.object.material.opacity=1;const m=gpsMeta[i]||{{}};tooltip.innerHTML=`<div class="name">${{m.name||gpsNames[i]||'GPS Satellite'}}</div>`+dataRows(m).slice(0,7).map(r=>`<div class="trow"><span class="tk">${{r[0]}}</span><span class="tv">${{r[1]}}</span></div>`).join('');tooltip.style.display='block';tooltip.style.left=Math.min(e.clientX+14,innerWidth-280)+'px';tooltip.style.top=Math.min(e.clientY+14,innerHeight-230)+'px';renderer.domElement.style.cursor='pointer';}}else{{if(hovered!==null&&hovered!==selected){{satMeshes[hovered].material.color.set(normalColor(hovered));satMeshes[hovered].material.opacity=visibleSet.size?(visibleSet.has(hovered)?.98:.22):.98;}}hovered=null;tooltip.style.display='none';renderer.domElement.style.cursor='grab';}}}});



renderer.domElement.addEventListener('click',e=>{{const h=pick(e);if(h)selectSatellite(h.object.userData.index);}});



document.getElementById('closePanel').onclick=()=>{{document.getElementById('satPanel').style.display='none';selected=null;selectionMarker.visible=false;clearOrbit();refreshSatelliteColors();}};







// ENU-style azimuth/elevation from ECEF-compatible Three.js coordinates.



function visibilityFromCity(lat,lon){{



  const cityPos=latLonToVec3(lat,lon,EARTH_RADIUS);



  const latR=THREE.MathUtils.degToRad(lat),lonR=THREE.MathUtils.degToRad(lon);



  // ECEF basis converted to project Three.js [X,Z,-Y].



  const east=new THREE.Vector3(-Math.sin(lonR),0,-Math.cos(lonR)).normalize();



  const north=new THREE.Vector3(-Math.sin(latR)*Math.cos(lonR),Math.cos(latR),Math.sin(latR)*Math.sin(lonR)).normalize();



  const up=cityPos.clone().normalize();



  const out=[];



  for(let i=0;i<gpsPositions.length;i++){{



    const sat=positionAtOffset(i,activeHeatOffset);const los=sat.clone().sub(cityPos);const range=los.length();const dir=los.clone().normalize();



    const elev=THREE.MathUtils.radToDeg(Math.asin(THREE.MathUtils.clamp(dir.dot(up),-1,1)));



    let az=THREE.MathUtils.radToDeg(Math.atan2(dir.dot(east),dir.dot(north)));if(az<0)az+=360;



    if(elev>ELEV_MASK_DEG)out.push({{index:i,elevation:elev,azimuth:az,rangeKm:range/1000}});



  }}



  out.sort((a,b)=>b.elevation-a.elevation);return {{cityPos,out}};



}}







function frameCityAndSatellites(cityPos,visible){{
  const outward=cityPos.clone().normalize();
  const side=new THREE.Vector3(0,1,0).cross(outward);if(side.lengthSq()<.01)side.set(1,0,0);side.normalize();
  const target=cityPos.clone().multiplyScalar(.96);
  const cameraPos=cityPos.clone().add(outward.multiplyScalar(EARTH_RADIUS*1.15)).add(side.multiplyScalar(EARTH_RADIUS*.20));
  flyCamera(cameraPos,target,1500);
}}



function showCityResult(displayName,lat,lon){{



  clearVisibilityLines();const result=visibilityFromCity(lat,lon);visibleSet=new Set(result.out.map(x=>x.index));refreshSatelliteColors();



  cityGroup.visible=true;const surface=latLonToVec3(lat,lon,EARTH_RADIUS*1.012);cityMarker.position.copy(surface);



  const beaconTop=latLonToVec3(lat,lon,EARTH_RADIUS*1.13);const beaconGeo=new THREE.BufferGeometry().setFromPoints([surface,beaconTop]);cityGroup.add(new THREE.Line(beaconGeo,cityBeaconMat));



  for(const v of result.out){{const sat=positionAtOffset(v.index,activeHeatOffset);const g=new THREE.BufferGeometry().setFromPoints([surface,sat]);visibilityLines.add(new THREE.Line(g,new THREE.LineBasicMaterial({{color:0x55dff5,transparent:true,opacity:.20}})));}}



  document.getElementById('cityName').textContent=displayName;



  document.getElementById('cityMeta').innerHTML=`Latitude ${{lat.toFixed(4)}}\u00B0 &nbsp; Longitude ${{lon.toFixed(4)}}\u00B0<br>Elevation mask: ${{ELEV_MASK_DEG.toFixed(0)}}\u00B0`;



  document.querySelector('#visibleCount span').textContent=result.out.length;



  document.getElementById('satList').innerHTML=result.out.map(v=>{{const m=gpsMeta[v.index]||{{}};return `<div class="citySat" data-index="${{v.index}}"><strong>PRN ${{m.prn||'-'}}</strong><span>El ${{v.elevation.toFixed(1)}}\u00B0</span><span>Az ${{v.azimuth.toFixed(0)}}\u00B0</span></div>`;}}).join('');



  document.querySelectorAll('.citySat').forEach(el=>el.onclick=()=>selectSatellite(Number(el.dataset.index)));



  document.getElementById('satPanel').style.display='none';document.getElementById('cityPanel').style.display='block';



  frameCityAndSatellites(result.cityPos,result.out);



}}







async function searchCity(){{



  const q=document.getElementById('cityInput').value.trim();if(!q)return;



  const status=document.getElementById('searchStatus');status.style.display='block';status.textContent='Searching city...';



  document.getElementById('searchBtn').disabled=true;



  try{{



    // Deliberate, user-triggered single search. No autocomplete/bulk requests.



    const url='https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&addressdetails=1&q='+encodeURIComponent(q);



    const res=await fetch(url,{{headers:{{'Accept':'application/json'}}}});if(!res.ok)throw new Error('Geocoding request failed');



    const data=await res.json();if(!data.length)throw new Error('City not found');



    const hit=data[0],lat=Number(hit.lat),lon=Number(hit.lon);showCityResult(hit.display_name,lat,lon);status.textContent=`Found: ${{hit.display_name}}`;setTimeout(()=>status.style.display='none',2200);



  }}catch(err){{status.textContent=err.message||'City search failed';setTimeout(()=>status.style.display='none',3000);}}



  finally{{document.getElementById('searchBtn').disabled=false;}}



}}







const heatReference=new Date();
let activeHeatOffset=0;
function minutesOfDay(d){{return d.getHours()*60+d.getMinutes();}}
function clockLabel(mins){{
  mins=((mins%1440)+1440)%1440;
  let h=Math.floor(mins/60),m=mins%60;
  const ap=h>=12?'PM':'AM';let h12=h%12;if(h12===0)h12=12;
  return h12+':'+String(m).padStart(2,'0')+' '+ap;
}}
function offsetClockLabel(offset){{
  const refRounded=Math.round(minutesOfDay(heatReference)/30)*30;
  return clockLabel(refRounded+offset);
}}
const AVAILABLE_OFFSETS=[];
for(let off=-720;off<=720;off+=30)AVAILABLE_OFFSETS.push(off);

function addTimeOption(select,offset){{
  const o=document.createElement('option');
  o.value=String(offset);
  o.textContent=offsetClockLabel(offset);
  select.appendChild(o);
}}

function rebuildToOptions(){{
  const from=document.getElementById('heatmapFrom'),to=document.getElementById('heatmapTo');
  const start=Number(from.value);
  const previous=Number(to.value);
  to.innerHTML='';
  for(const off of AVAILABLE_OFFSETS){{
    if(off>start)addTimeOption(to,off);
  }}
  if(!to.options.length){{
    const o=document.createElement('option');o.value=String(start);o.textContent=offsetClockLabel(start);to.appendChild(o);
  }}else{{
    const valid=[...to.options].some(o=>Number(o.value)===previous);
    if(valid)to.value=String(previous);
    else{{
      const preferred=Math.min(start+240,720);
      let chosen=[...to.options].find(o=>Number(o.value)>=preferred);
      if(!chosen)chosen=to.options[to.options.length-1];
      to.value=chosen.value;
    }}
  }}
}}

function buildTimeSelectors(){{
  const from=document.getElementById('heatmapFrom');
  from.innerHTML='';
  // FROM contains only valid half-hour samples that have at least one later TO sample.
  for(const off of AVAILABLE_OFFSETS){{
    if(off<720)addTimeOption(from,off);
  }}
  // Default to the trajectory sample nearest the generation/current time.
  from.value='0';
  rebuildToOptions();
}}
buildTimeSelectors();
document.getElementById('heatmapFrom').addEventListener('change',rebuildToOptions);

function selectedPeriodOffsets(){{
  const start=Number(document.getElementById('heatmapFrom').value);
  const end=Number(document.getElementById('heatmapTo').value);
  if(!Number.isFinite(start)||!Number.isFinite(end)||end<start||start<-720||end>720)return null;
  const out=[];for(let off=start;off<=end;off+=30)out.push(off);
  return {{from:start,to:end,offsets:out}};
}}
function analyzePeriod(offsets,threshold){{
  const minCounts=new Uint8Array(gridData.length);minCounts.fill(255);
  const thresholdHits=new Uint8Array(gridData.length);
  for(const off of offsets){{
    const satPositions=gpsPositions.map((_,i)=>positionAtOffset(i,off));
    for(let i=0;i<gridData.length;i++){{
      const g=gridData[i],count=countVisibleAt(g.lat,g.lon,satPositions);
      if(count<minCounts[i])minCounts[i]=count;
      if(count<=threshold)thresholdHits[i]=1;
    }}
  }}
  const colors=covGeo.attributes.color.array;
  const positions=covGeo.attributes.position.array;
  let matches=0,min=255,max=0,sum=0;
  // Best matching grid point inside the contiguous U.S. (approximate bounds).
  // We prefer the lowest minimum satellite count, then the point nearest the U.S. center.
  let bestUSA=null;
  for(let i=0;i<gridData.length;i++){{
    const v=minCounts[i];min=Math.min(min,v);max=Math.max(max,v);sum+=v;
    const match=thresholdHits[i]===1;
    const k=i*3;
    if(match){{
      matches++;
      const glat=gridData[i].lat,glon=gridData[i].lon;
      if(glat>=24 && glat<=50 && glon>=-125 && glon<=-66){{
        const centerScore=(glat-39)*(glat-39)+(glon+98)*(glon+98);
        if(!bestUSA || v<bestUSA.count || (v===bestUSA.count && centerScore<bestUSA.centerScore)){{
          bestUSA={{lat:glat,lon:glon,count:v,centerScore}};
        }}
      }}
      const p=latLonToVec3(glat,glon,EARTH_RADIUS*1.006);
      positions[k]=p.x;positions[k+1]=p.y;positions[k+2]=p.z;
      // Keep heatmap colors meaningful: red = 0-4, orange/yellow = 5-8, green = 9+.
      let c;
      if(v<=4)c=new THREE.Color('#ef476f');
      else if(v<=8)c=new THREE.Color('#f4a261');
      else c=new THREE.Color('#2dd4bf');
      colors[k]=c.r;colors[k+1]=c.g;colors[k+2]=c.b;
    }}else{{
      // Put non-matching points inside the Earth so they are completely hidden.
      positions[k]=0;positions[k+1]=0;positions[k+2]=0;
      colors[k]=0;colors[k+1]=0;colors[k+2]=0;
    }}
  }}
  covGeo.attributes.position.needsUpdate=true;
  covGeo.attributes.color.needsUpdate=true;
  covMat.opacity=.94;covMat.size=42000;
  coverageGroup.visible=matches>0;
  document.getElementById('coverageToggle').checked=matches>0;
  const endOff=offsets[offsets.length-1]||0;activeHeatOffset=endOff;
  const endPositions=gpsPositions.map((_,i)=>positionAtOffset(i,endOff));
  for(let i=0;i<satMeshes.length;i++)satMeshes[i].position.copy(endPositions[i]);
  return {{matches,min,max,avg:sum/gridData.length}};
}}
function fmtPeriod(){{return document.getElementById('heatmapFrom').selectedOptions[0].textContent+' → '+document.getElementById('heatmapTo').selectedOptions[0].textContent;}}
document.getElementById('applyHeatmapBtn').onclick=()=>{{
  const n=Number(document.getElementById('satCountInput').value),status=document.getElementById('heatFilterStatus');
  if(!Number.isInteger(n)||n<0||n>gpsPositions.length){{status.textContent='Enter a threshold from 0 to '+gpsPositions.length;return;}}const p=selectedPeriodOffsets();if(!p){{status.textContent='Choose a valid From and To time from the available trajectory window.';return;}}
  status.textContent='Calculating '+p.offsets.length+' half-hour steps...';setTimeout(()=>{{const r=analyzePeriod(p.offsets,n);status.textContent=r.matches===0?(fmtPeriod()+' · no locations reached ≤ '+n+' satellites'):(fmtPeriod()+' · ≤ '+n+' satellites · '+r.matches+' grid locations'+(r.bestUSA?' · USA example shown':''));}},20);
}};

document.getElementById('searchBtn').onclick=searchCity;



document.getElementById('cityInput').addEventListener('keydown',e=>{{if(e.key==='Enter')searchCity();}});



document.getElementById('resetBtn').onclick=()=>{{visibleSet.clear();refreshSatelliteColors();clearVisibilityLines();cityGroup.visible=false;document.getElementById('cityPanel').style.display='none';document.getElementById('satPanel').style.display='none';selected=null;selectionMarker.visible=false;clearOrbit();buildTimeSelectors();activeHeatOffset=0;for(let i=0;i<satMeshes.length;i++)satMeshes[i].position.set(...gpsPositions[i]);for(let i=0;i<gridData.length;i++){{const c=coverageColor(gridData[i].count),k=i*3;covGeo.attributes.color.array[k]=c.r;covGeo.attributes.color.array[k+1]=c.g;covGeo.attributes.color.array[k+2]=c.b;}}covGeo.attributes.color.needsUpdate=true;coverageGroup.visible=false;document.getElementById('coverageToggle').checked=false;document.getElementById('heatFilterStatus').textContent='Current generated time / all counts';flyCamera(new THREE.Vector3(EARTH_RADIUS*.14,EARTH_RADIUS*.60,EARTH_RADIUS*2.65),new THREE.Vector3(0,0,0),1400);}};







let previewMode=false;

const previewBtn=document.getElementById('previewBtn');

previewBtn.onclick=()=>{{

  previewMode=!previewMode;

  document.body.classList.toggle('preview-mode',previewMode);

  previewBtn.textContent=previewMode?'EXIT PREVIEW':'PREVIEW';

  if(previewMode){{

    controls.maxDistance=EARTH_RADIUS*28;

    // Preview keeps the searched city, line-of-sight lines, satellites and selected orbit.
    cityGroup.visible=cityGroup.visible;visibilityLines.visible=true;satGroup.visible=true;orbitGroup.visible=document.getElementById('orbitToggle').checked;

    coverageGroup.visible=document.getElementById('coverageToggle').checked;

    gridGroup.visible=document.getElementById('gridToggle').checked;

    const dir=camera.position.clone().sub(controls.target).normalize();

    flyCamera(controls.target.clone().add(dir.multiplyScalar(EARTH_RADIUS*5.8)),controls.target.clone(),1200);

  }}else{{

    controls.maxDistance=EARTH_RADIUS*13;visibilityLines.visible=true;

    coverageGroup.visible=document.getElementById('coverageToggle').checked;

    gridGroup.visible=document.getElementById('gridToggle').checked;

  }}

}};



document.getElementById('coverageToggle').onchange=e=>coverageGroup.visible=e.target.checked;



document.getElementById('satToggle').onchange=e=>satGroup.visible=e.target.checked;



document.getElementById('gridToggle').onchange=e=>gridGroup.visible=e.target.checked;



document.getElementById('orbitToggle').onchange=e=>{{orbitGroup.visible=e.target.checked;if(e.target.checked&&selected!==null)showOrbit(selected);}};



animate();



'''



    return _page_shell("GPS Coverage Explorer V3", info_panel, script)











def main():



    print("Loading website_v3/outputs/constellations.json ...")



    constellations = load_constellations()







    gps_block = next((c for c in constellations if c["name"] == "GPS"), None)



    if gps_block is None or not gps_block["positions"]:



        raise RuntimeError("No GPS constellation data found in constellations.json")







    gps_ecef = np.array([three_js_to_ecef(p) for p in gps_block["positions"]])







    print("Fetching ISS TLE and propagating one orbit...")



    iss_traj_ecef = fetch_iss_trajectory()



    iss_traj_tjs = [ecef_to_tjs(p) for p in iss_traj_ecef]







    print(f"Computing visibility grid ({GRID_STEP_DEG} deg spacing, {ELEVATION_MASK_DEG} deg elevation mask)...")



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



    (OUTPUT_DIR / "iss_orbit_webgl_final.html").write_text(build_orbit_html(constellations, iss_traj_tjs), encoding="utf-8")



    print("Wrote website_v3/outputs/iss_orbit_webgl_final.html")



    (OUTPUT_DIR / "gps_coverage_heatmap.html").write_text(build_heatmap_html(grid, stats, constellations), encoding="utf-8")



    print("Wrote website_v3/outputs/gps_coverage_heatmap.html")







    print("\nDone. Run:")



    print("  python ./website_v3/launch_heatmap.py")











if __name__ == "__main__":



    main()