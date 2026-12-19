import json
import base64
from pathlib import Path
from typing import List
import numpy as np

from .propagator import StateVector


class WebGLVisualizer:
    """WebGL-based 3D satellite visualizer using Three.js"""
    
    EARTH_RADIUS_M = 6371000  # meters
    
    def __init__(self, title: str = "LEOSatNet - WebGL Visualization"):
        self.title = title
        self.trajectories = []
        self.constellations = []
        self.landmarks = []
        self.ground_stations = []
        self.earth_texture_path = None
    
    def load_earth_texture(self, resolution: str = 'low') -> None:
        """Load Earth texture from file or download if needed"""
        from .earth_texture import download_earth_texture
        
        try:
            self.earth_texture_path = Path(download_earth_texture(resolution))
            print(f"✓ Loaded Earth texture: {self.earth_texture_path}")
        except Exception as e:
            print(f"Failed to load Earth texture: {e}")
    
    def _lat_lon_to_threejs(self, lat: float, lon: float, radius: float) -> List[float]:
        """
        Convert Lat/Lon/Radius to Three.js coordinate space (Y is Up).
        Matches standard equirectangular Three.js texture mapping.
        """
        lat_rad = np.radians(lat)
        lon_rad = np.radians(lon)
        
        # Standard Three.js mapping where:
        # Y is up (polar axis)
        # X/Z form the equatorial plane (Prime Meridian is along the positive Z-axis)
        x = -radius * np.cos(lat_rad) * np.sin(lon_rad)
        y = radius * np.sin(lat_rad)
        z = radius * np.cos(lat_rad) * np.cos(lon_rad)
        return [float(x), float(y), float(z)]

    def add_satellite_trajectory(
        self,
        trajectory: List['StateVector'],
        name: str,
        color: str = '#00ffff'
    ) -> None:
        """Add satellite trajectory to visualization"""
        # Assumes incoming state vector positions are already in Three.js coordinate system 
        # or ECEF (if ECEF matches the new Y-up convention)
        positions = [[float(sv.position[0]), float(sv.position[1]), float(sv.position[2])] 
                    for sv in trajectory]
        
        self.trajectories.append({
            'name': name,
            'color': color,
            'positions': positions
        })
    
    def add_constellation(
        self,
        states: List['StateVector'],
        name: str = "Constellation",
        color: str = '#ffaa00'
    ) -> None:
        """Add constellation of satellites as scatter points"""
        positions = [[float(sv.position[0]), float(sv.position[1]), float(sv.position[2])] 
                    for sv in states]
        
        self.constellations.append({
            'name': name,
            'color': color,
            'positions': positions
        })
    
    def add_ground_station(
        self,
        latitude: float,
        longitude: float,
        altitude: float = 0.0,
        name: str = "Ground Station"
    ) -> None:
        """Add ground station marker"""
        r = self.EARTH_RADIUS_M + altitude
        pos = self._lat_lon_to_threejs(latitude, longitude, r)
        
        self.ground_stations.append({
            'name': name,
            'position': pos,
            'color': '#00ff00'
        })
    
    def add_landmark(
        self,
        latitude: float,
        longitude: float,
        name: str,
        color: str = '#ffff00'
    ) -> None:
        """Add a landmark marker on Earth's surface"""
        r = self.EARTH_RADIUS_M * 1.005  # Slightly above surface to prevent clipping
        pos = self._lat_lon_to_threejs(latitude, longitude, r)
        
        self.landmarks.append({
            'name': name,
            'position': pos,
            'color': color
        })
    
    def add_major_cities(self) -> None:
        """Add markers for major world cities as reference points"""
        cities = [
            ('New York', 40.7128, -74.0060),
            ('London', 51.5074, -0.1278),
            ('Tokyo', 35.6762, 139.6503),
            ('Sydney', -33.8688, 151.2093),
            ('Moscow', 55.7558, 37.6173),
            ('Beijing', 39.9042, 116.4074),
            ('São Paulo', -23.5505, -46.6333),
            ('Cairo', 30.0444, 31.2357),
            ('Mumbai', 19.0760, 72.8777),
            ('Los Angeles', 34.0522, -118.2437),
        ]
        
        for name, lat, lon in cities:
            self.add_landmark(lat, lon, name, color='#ffff00')
    
    def render(
        self,
        save_path: str,
        show: bool = True,
        show_grid: bool = True,
        show_cities: bool = True,
        width: int = 1200,
        height: int = 800
    ) -> None:
        """Generate HTML file with WebGL visualization"""
        
        if show_cities and not self.landmarks:
            self.add_major_cities()
        
        texture_data_url = ""
        if self.earth_texture_path and Path(self.earth_texture_path).exists():
            with open(self.earth_texture_path, "rb") as f:
                texture_data_url = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()

        texture_data_url_json = json.dumps(texture_data_url)

        data = {
            'trajectories': self.trajectories,
            'constellations': self.constellations,
            'landmarks': self.landmarks,
            'ground_stations': self.ground_stations
        }
        
        config = {
            'title': self.title,
            'show_grid': show_grid,
            'show_cities': show_cities,
            'earth_radius': self.EARTH_RADIUS_M,
            'width': width,
            'height': height
        }
        
        html = self._generate_html_template(
            data=json.dumps(data, indent=2),
            config=json.dumps(config, indent=2),
            texture_data_url=texture_data_url_json
        )
        
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(html)
        
        print(f"WebGL visualization saved to: {save_path}")
        
        if show:
            import webbrowser
            webbrowser.open(f'file://{Path(save_path).absolute()}')
    
    def _generate_html_template(
        self,
        data: str,
        config: str,
        texture_data_url: str
    ) -> str:
        """Generate HTML template with embedded Three.js visualization using ES Modules"""
        
        return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{self.title}</title>
    <style>
        body {{
            margin: 0;
            overflow: hidden;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #000;
        }}
        canvas {{
            display: block;
        }}
        #info {{
            position: absolute;
            top: 10px;
            left: 10px;
            color: white;
            background: rgba(0, 0, 0, 0.8);
            padding: 15px;
            border-radius: 8px;
            font-size: 14px;
            max-width: 300px;
            backdrop-filter: blur(10px);
            z-index: 10;
        }}
        #info h3 {{
            margin: 0 0 10px 0;
            font-size: 18px;
            border-bottom: 2px solid #00ffff;
            padding-bottom: 5px;
        }}
        #stats {{
            font-family: monospace;
            font-size: 12px;
            line-height: 1.6;
        }}
        .stat-label {{
            color: #888;
        }}
        .stat-value {{
            color: #00ffff;
            font-weight: bold;
        }}
    </style>
    
    <script async src="https://unpkg.com/es-module-shims@1.6.3/dist/es-module-shims.js"></script>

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
    <div id="info">
        <h3>{self.title}</h3>
        <div id="stats">
            <div><span class="stat-label">FPS:</span> <span class="stat-value" id="fps">0</span></div>
            <div><span class="stat-label">Objects:</span> <span class="stat-value" id="objects">0</span></div>
            <div><span class="stat-label">Controls:</span> Mouse to rotate/zoom</div>
        </div>
    </div>
    
    <script type="module">
        import * as THREE from 'three';
        import {{ OrbitControls }} from 'three/addons/controls/OrbitControls.js';

        // Embedded data
        const satelliteData = {data};
        const config = {config};
        
        // Scene setup
        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0x0a0a1a);
        
        // Camera setup (Y is Up)
        const camera = new THREE.PerspectiveCamera(
            45,
            window.innerWidth / window.innerHeight,
            1000,
            100000000
        );
        camera.position.set(0, config.earth_radius * 2, config.earth_radius * 2);
        
        // Renderer setup
        const renderer = new THREE.WebGLRenderer({{ antialias: true }});
        renderer.setSize(window.innerWidth, window.innerHeight);
        renderer.setPixelRatio(window.devicePixelRatio);
        document.body.appendChild(renderer.domElement);
        
        // Controls (Instantiated using ES module syntax)
        const controls = new OrbitControls(camera, renderer.domElement);
        controls.enableDamping = true;
        controls.dampingFactor = 0.05;
        controls.minDistance = config.earth_radius * 1.1;
        controls.maxDistance = config.earth_radius * 10;
        controls.enablePan = true;
        
        // Lighting
        const ambientLight = new THREE.AmbientLight(0xffffff, 0.4);
        scene.add(ambientLight);
        
        const sunLight = new THREE.DirectionalLight(0xffffff, 1.2);
        sunLight.position.set(config.earth_radius * 5, config.earth_radius * 2, config.earth_radius * 5);
        scene.add(sunLight);
        
        // Create Earth sphere
        const earthGeometry = new THREE.SphereGeometry(config.earth_radius, 64, 64);
        
        const textureDataURL = {texture_data_url};
        let earthMaterial;
        
        if (textureDataURL) {{
            const loader = new THREE.TextureLoader();
            const earthTexture = loader.load(textureDataURL);

            earthMaterial = new THREE.MeshPhongMaterial({{
                map: earthTexture,
                bumpMap: earthTexture,
                bumpScale: 40000,
                specular: new THREE.Color(0x111111),
                shininess: 15
            }});
        }} else {{
            earthMaterial = new THREE.MeshPhongMaterial({{
                color: 0x2233ff,
                wireframe: false,
                specular: new THREE.Color(0x333333),
                shininess: 5
            }});
        }}
                
        const earthMesh = new THREE.Mesh(earthGeometry, earthMaterial);
        scene.add(earthMesh);
        
        // Helper function: Convert Lat/Lon to Three.js environment coordinates
        function latLonToVector3(lat, lon, radius) {{
            const latRad = THREE.MathUtils.degToRad(lat);
            const lonRad = THREE.MathUtils.degToRad(lon);
            return new THREE.Vector3(
                -radius * Math.cos(latRad) * Math.sin(lonRad),
                radius * Math.sin(latRad),
                radius * Math.cos(latRad) * Math.cos(lonRad)
            );
        }}
        
        // Helper function: Create latitude ring line
        function createLatitudeLine(lat, color, radius) {{
            const points = [];
            for (let lon = -180; lon <= 180; lon += 2) {{
                points.push(latLonToVector3(lat, lon, radius));
            }}
            const geometry = new THREE.BufferGeometry().setFromPoints(points);
            const material = new THREE.LineBasicMaterial({{ color: color, transparent: true, opacity: 0.4 }});
            return new THREE.Line(geometry, material);
        }}
        
        // Helper function: Create longitude arc line
        function createLongitudeLine(lon, color, radius) {{
            const points = [];
            for (let lat = -90; lat <= 90; lat += 2) {{
                points.push(latLonToVector3(lat, lon, radius));
            }}
            const geometry = new THREE.BufferGeometry().setFromPoints(points);
            const material = new THREE.LineBasicMaterial({{ color: color, transparent: true, opacity: 0.4 }});
            return new THREE.Line(geometry, material);
        }}
        
        // Add geographic reference grid
        if (config.show_grid) {{
            const gridRadius = config.earth_radius * 1.002;
            
            // Equator (red)
            scene.add(createLatitudeLine(0, 0xff3333, gridRadius));
            
            // Prime Meridian (green)
            scene.add(createLongitudeLine(0, 0x33ff33, gridRadius));
            
            // Grid increments every 30 degrees (white)
            for (let lat = -60; lat <= 60; lat += 30) {{
                if (lat !== 0) scene.add(createLatitudeLine(lat, 0x888888, gridRadius));
            }}
            for (let lon = -150; lon <= 180; lon += 30) {{
                if (lon !== 0) scene.add(createLongitudeLine(lon, 0x888888, gridRadius));
            }}
        }}
        
        // Add satellite trajectories
        satelliteData.trajectories.forEach(traj => {{
            const points = traj.positions.map(p => new THREE.Vector3(p[0], p[1], p[2]));
            const geometry = new THREE.BufferGeometry().setFromPoints(points);
            const material = new THREE.LineBasicMaterial({{ color: traj.color, linewidth: 2 }});
            const line = new THREE.Line(geometry, material);
            scene.add(line);
            
            // Add active location pointer
            if (points.length > 0) {{
                const markerGeometry = new THREE.SphereGeometry(60000, 16, 16);
                const markerMaterial = new THREE.MeshBasicMaterial({{ color: traj.color }});
                const marker = new THREE.Mesh(markerGeometry, markerMaterial);
                marker.position.copy(points[points.length - 1]);
                scene.add(marker);
            }}
        }});
        
        // Add constellations
        satelliteData.constellations.forEach(constellation => {{
            const geometry = new THREE.BufferGeometry();
            const positions = new Float32Array(constellation.positions.flat());
            geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
            
            const material = new THREE.PointsMaterial({{
                color: constellation.color,
                size: 70000,
                sizeAttenuation: true
            }});
            
            const points = new THREE.Points(geometry, material);
            scene.add(points);
        }});
        
        // Add landmarks
        satelliteData.landmarks.forEach(landmark => {{
            const geometry = new THREE.SphereGeometry(40000, 16, 16);
            const material = new THREE.MeshBasicMaterial({{ color: landmark.color }});
            const marker = new THREE.Mesh(geometry, material);
            marker.position.set(...landmark.position);
            scene.add(marker);
        }});
        
        // Add ground stations
        satelliteData.ground_stations.forEach(station => {{
            const geometry = new THREE.BoxGeometry(90000, 90000, 90000);
            const material = new THREE.MeshBasicMaterial({{ color: station.color }});
            const marker = new THREE.Mesh(geometry, material);
            marker.position.set(...station.position);
            scene.add(marker);
        }});
        
        // FPS metrics
        let lastTime = performance.now();
        let frames = 0;
        let fps = 0;
        
        // Animation loop
        function animate() {{
            requestAnimationFrame(animate);
            
            controls.update();
            renderer.render(scene, camera);
            
            frames++;
            const currentTime = performance.now();
            if (currentTime >= lastTime + 1000) {{
                fps = Math.round((frames * 1000) / (currentTime - lastTime));
                document.getElementById('fps').textContent = fps;
                frames = 0;
                lastTime = currentTime;
            }}
        }}
        
        document.getElementById('objects').textContent = scene.children.length;
        
        window.addEventListener('resize', () => {{
            camera.aspect = window.innerWidth / window.innerHeight;
            camera.updateProjectionMatrix();
            renderer.setSize(window.innerWidth, window.innerHeight);
        }});
        
        animate();
    </script>
</body>
</html>'''