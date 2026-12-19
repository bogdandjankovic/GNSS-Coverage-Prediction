"""
3D Satellite Visualizer

Interactive 3D visualization using Plotly with Earth sphere,
satellite orbits, and ground station overlay.
"""

import plotly.graph_objects as go
import numpy as np
from typing import List, Optional, Tuple

from .propagator import StateVector


class SatelliteVisualizer:
    """3D satellite orbit visualizer"""
    
    EARTH_RADIUS_M = 6371000  # meters
    
    def __init__(self, title: str = "LEOSatNet Visualization", use_texture: bool = False):
        self.title = title
        self.fig = None
        self.traces = []
        self.use_texture = use_texture
        self.texture_path = None
    
    def create_earth_sphere(self, resolution: int = 50) -> go.Surface:
        """Create 3D Earth sphere with optional texture"""
        # Generate sphere coordinates
        u = np.linspace(0, 2 * np.pi, resolution)
        v = np.linspace(0, np.pi, resolution)
        
        x = self.EARTH_RADIUS_M * np.outer(np.cos(u), np.sin(v))
        y = self.EARTH_RADIUS_M * np.outer(np.sin(u), np.sin(v))
        z = self.EARTH_RADIUS_M * np.outer(np.ones(np.size(u)), np.cos(v))
        
        if self.use_texture and self.texture_path and self.texture_path.exists():
            # Load texture and sample colors using vectorized operations
            try:
                from PIL import Image
                from scipy.ndimage import map_coordinates
                
                # Load image
                img = Image.open(self.texture_path)
                img_array = np.array(img).astype(np.float32) / 255.0
                img_height, img_width = img_array.shape[:2]
                
                # Create meshgrid for texture coordinates (vectorized)
                U, V = np.meshgrid(u, v, indexing='ij')
                
                # Map sphere coordinates to texture coordinates
                # u (0 to 2π) -> texture x (0 to width-1)
                # v (0 to π) -> texture y (0 to height-1)
                tex_x = (U / (2 * np.pi)) * (img_width - 1)
                tex_y = (V / np.pi) * (img_height - 1)
                
                # Sample RGB channels using bilinear interpolation
                # This is much faster than pixel-by-pixel sampling
                coords_r = np.array([tex_y.ravel(), tex_x.ravel()])
                coords_g = np.array([tex_y.ravel(), tex_x.ravel()])
                coords_b = np.array([tex_y.ravel(), tex_x.ravel()])
                
                r_channel = map_coordinates(img_array[:, :, 0], coords_r, order=1, mode='wrap').reshape(resolution, resolution)
                g_channel = map_coordinates(img_array[:, :, 1], coords_g, order=1, mode='wrap').reshape(resolution, resolution)
                b_channel = map_coordinates(img_array[:, :, 2], coords_b, order=1, mode='wrap').reshape(resolution, resolution)
                
                # Use grayscale intensity for surfacecolor
                surfacecolor = 0.299 * r_channel + 0.587 * g_channel + 0.114 * b_channel
                
                # Create surface with textured appearance
                return go.Surface(
                    x=x, y=y, z=z,
                    surfacecolor=surfacecolor,
                    colorscale='Earth',
                    showscale=False,
                    hoverinfo='skip',
                    name='Earth',
                    lighting=dict(
                        ambient=0.7,
                        diffuse=0.8,
                        specular=0.2,
                        roughness=0.8
                    )
                )
            except ImportError:
                print("Warning: scipy not installed, falling back to simple texture sampling")
                # Fallback to simpler approach without scipy
                from PIL import Image
                img = Image.open(self.texture_path)
                img_resized = img.resize((resolution, resolution), Image.Resampling.BILINEAR)
                img_array = np.array(img_resized).astype(np.float32) / 255.0
                surfacecolor = 0.299 * img_array[:, :, 0] + 0.587 * img_array[:, :, 1] + 0.114 * img_array[:, :, 2]
                
                return go.Surface(
                    x=x, y=y, z=z,
                    surfacecolor=surfacecolor.T,  # Transpose for correct orientation
                    colorscale='Earth',
                    showscale=False,
                    hoverinfo='skip',
                    name='Earth'
                )
            except Exception as e:
                print(f"Warning: Failed to load texture: {e}")
                print("Falling back to blue colorscale")
        
        # Fallback to blue colorscale
        return go.Surface(
            x=x, y=y, z=z,
            colorscale='Blues',
            showscale=False,
            opacity=0.8,
            name='Earth',
            hoverinfo='skip'
        )
    
    def load_earth_texture(self, resolution: str = 'low') -> None:
        """Load Earth texture from file or download if needed"""
        from .earth_texture import download_earth_texture
        
        try:
            self.texture_path = download_earth_texture(resolution)
            self.use_texture = True
            print(f"✓ Loaded Earth texture: {self.texture_path}")
        except Exception as e:
            print(f"Failed to load Earth texture: {e}")
            self.use_texture = False
    
    def _latlon_to_xyz(self, lat: float, lon: float, alt: float = 0.0) -> Tuple[float, float, float]:
        """Convert lat/lon/alt to ECEF coordinates"""
        lat_rad = np.radians(lat)
        lon_rad = np.radians(lon)
        r = self.EARTH_RADIUS_M + alt
        
        x = r * np.cos(lat_rad) * np.cos(lon_rad)
        y = r * np.cos(lat_rad) * np.sin(lon_rad)
        z = r * np.sin(lat_rad)
        
        return x, y, z
    
    def add_latitude_line(self, latitude: float, color: str = 'yellow', width: int = 2, name: Optional[str] = None) -> None:
        """Add a latitude circle (parallel)"""
        lon_points = np.linspace(-180, 180, 100)
        x_coords = []
        y_coords = []
        z_coords = []
        
        for lon in lon_points:
            x, y, z = self._latlon_to_xyz(latitude, lon)
            x_coords.append(x)
            y_coords.append(y)
            z_coords.append(z)
        
        # Close the circle
        x_coords.append(x_coords[0])
        y_coords.append(y_coords[0])
        z_coords.append(z_coords[0])
        
        line_name = name if name else f"Lat {latitude}°"
        
        self.traces.append(go.Scatter3d(
            x=x_coords,
            y=y_coords,
            z=z_coords,
            mode='lines',
            line=dict(color=color, width=width),
            name=line_name,
            hoverinfo='skip',
            showlegend=False
        ))
    
    def add_longitude_line(self, longitude: float, color: str = 'yellow', width: int = 2, name: Optional[str] = None) -> None:
        """Add a longitude meridian"""
        lat_points = np.linspace(-90, 90, 100)
        x_coords = []
        y_coords = []
        z_coords = []
        
        for lat in lat_points:
            x, y, z = self._latlon_to_xyz(lat, longitude)
            x_coords.append(x)
            y_coords.append(y)
            z_coords.append(z)
        
        line_name = name if name else f"Lon {longitude}°"
        
        self.traces.append(go.Scatter3d(
            x=x_coords,
            y=y_coords,
            z=z_coords,
            mode='lines',
            line=dict(color=color, width=width),
            name=line_name,
            hoverinfo='skip',
            showlegend=False
        ))
    
    def add_geographic_grid(self, lat_spacing: int = 30, lon_spacing: int = 30) -> None:
        """Add latitude/longitude grid lines"""
        # Add latitude lines (parallels)
        for lat in range(-90, 91, lat_spacing):
            if lat == 0:
                # Equator - make it more prominent
                self.add_latitude_line(lat, color='red', width=3, name='Equator')
            elif lat in [-23.5, 23.5]:
                # Tropics
                tropic_name = 'Tropic of Cancer' if lat > 0 else 'Tropic of Capricorn'
                self.add_latitude_line(lat, color='orange', width=2, name=tropic_name)
            elif lat in [-66.5, 66.5]:
                # Arctic/Antarctic circles
                circle_name = 'Arctic Circle' if lat > 0 else 'Antarctic Circle'
                self.add_latitude_line(lat, color='lightblue', width=2, name=circle_name)
            else:
                self.add_latitude_line(lat, color='rgba(255,255,255,0.3)', width=1)
        
        # Add longitude lines (meridians)
        for lon in range(-180, 181, lon_spacing):
            if lon == 0:
                # Prime Meridian - make it more prominent
                self.add_longitude_line(lon, color='green', width=3, name='Prime Meridian')
            elif lon == 180 or lon == -180:
                # International Date Line
                self.add_longitude_line(lon, color='purple', width=2, name='Date Line')
            else:
                self.add_longitude_line(lon, color='rgba(255,255,255,0.3)', width=1)
    
    def add_landmark(self, latitude: float, longitude: float, name: str, color: str = 'white') -> None:
        """Add a landmark marker on Earth's surface"""
        x, y, z = self._latlon_to_xyz(latitude, longitude, alt=50000)  # Slightly above surface
        
        self.traces.append(go.Scatter3d(
            x=[x], y=[y], z=[z],
            mode='markers+text',
            marker=dict(size=5, color=color, symbol='circle'),
            text=[name],
            textposition='top center',
            textfont=dict(size=8, color=color),
            name=name,
            hovertemplate=(
                f"<b>{name}</b><br>"
                f"Lat: {latitude:.2f}°<br>"
                f"Lon: {longitude:.2f}°<br>"
                "<extra></extra>"
            ),
            showlegend=False
        ))
    
    def add_major_cities(self) -> None:
        """Add markers for major world cities as reference points"""
        cities = [
            # Name, Latitude, Longitude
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
            self.add_landmark(lat, lon, name, color='yellow')
    
    def add_satellite_trajectory(
        self,
        trajectory: List['StateVector'],
        name: str,
        color: str = 'red',
        show_current: bool = True
    ) -> None:
        """Add satellite trajectory to visualization"""
        positions = np.array([sv.position for sv in trajectory])
        
        # Trajectory line
        self.traces.append(go.Scatter3d(
            x=positions[:, 0],
            y=positions[:, 1],
            z=positions[:, 2],
            mode='lines',
            line=dict(color=color, width=2),
            name=f"{name} Trajectory",
            hovertemplate=(
                f"<b>{name}</b><br>"
                "X: %{x:.0f} m<br>"
                "Y: %{y:.0f} m<br>"
                "Z: %{z:.0f} m<br>"
                "<extra></extra>"
            )
        ))
        
        # Current position marker
        if show_current:
            self.traces.append(go.Scatter3d(
                x=[positions[-1, 0]],
                y=[positions[-1, 1]],
                z=[positions[-1, 2]],
                mode='markers+text',
                marker=dict(size=8, color=color, symbol='diamond'),
                text=[name],
                textposition='top center',
                name=f"{name} Current",
                hovertemplate=(
                    f"<b>{name} (Current)</b><br>"
                    "X: %{x:.0f} m<br>"
                    "Y: %{y:.0f} m<br>"
                    "Z: %{z:.0f} m<br>"
                    "<extra></extra>"
                )
            ))
    
    def add_ground_station(
        self,
        latitude: float,
        longitude: float,
        altitude: float = 0.0,
        name: str = "Ground Station"
    ) -> None:
        """Add ground station marker"""
        # Convert lat/lon/alt to ECEF
        lat_rad = np.radians(latitude)
        lon_rad = np.radians(longitude)
        
        r = self.EARTH_RADIUS_M + altitude
        x = r * np.cos(lat_rad) * np.cos(lon_rad)
        y = r * np.cos(lat_rad) * np.sin(lon_rad)
        z = r * np.sin(lat_rad)
        
        self.traces.append(go.Scatter3d(
            x=[x], y=[y], z=[z],
            mode='markers+text',
            marker=dict(size=10, color='green', symbol='square'),
            text=[name],
            textposition='top center',
            name=name,
            hovertemplate=(
                f"<b>{name}</b><br>"
                f"Lat: {latitude:.4f}°<br>"
                f"Lon: {longitude:.4f}°<br>"
                f"Alt: {altitude:.1f} m<br>"
                "<extra></extra>"
            )
        ))
    
    def add_constellation(
        self,
        states: List['StateVector'],
        name: str = "Constellation",
        color: str = 'orange'
    ) -> None:
        """Add constellation of satellites as scatter points"""
        positions = np.array([sv.position for sv in states])
        names = [sv.sat_name for sv in states]
        
        self.traces.append(go.Scatter3d(
            x=positions[:, 0],
            y=positions[:, 1],
            z=positions[:, 2],
            mode='markers',
            marker=dict(size=4, color=color, opacity=0.8),
            name=name,
            text=names,
            hovertemplate=(
                "<b>%{text}</b><br>"
                "X: %{x:.0f} m<br>"
                "Y: %{y:.0f} m<br>"
                "Z: %{z:.0f} m<br>"
                "<extra></extra>"
            )
        ))
    
    def clear(self) -> None:
        """Clear all traces"""
        self.traces = []
    
    def render(
        self,
        show: bool = True,
        save_path: Optional[str] = None,
        width: int = 1200,
        height: int = 800,
        show_grid: bool = True,
        show_cities: bool = True
    ) -> go.Figure:
        """Render the visualization"""
        # Add geographic reference points if requested
        if show_grid:
            self.add_geographic_grid(lat_spacing=30, lon_spacing=30)
        
        if show_cities:
            self.add_major_cities()
        
        # Create figure
        self.fig = go.Figure(data=[self.create_earth_sphere()] + self.traces)
        
        # Update layout
        self.fig.update_layout(
            title=dict(
                text=self.title,
                x=0.5,
                xanchor='center',
                font=dict(size=20)
            ),
            scene=dict(
                xaxis=dict(
                    title='X (m)',
                    showbackground=False,
                    gridcolor='lightgray'
                ),
                yaxis=dict(
                    title='Y (m)',
                    showbackground=False,
                    gridcolor='lightgray'
                ),
                zaxis=dict(
                    title='Z (m)',
                    showbackground=False,
                    gridcolor='lightgray'
                ),
                aspectmode='data',
                bgcolor='black'
            ),
            showlegend=True,
            legend=dict(
                x=0.02,
                y=0.98,
                bgcolor='rgba(255,255,255,0.8)'
            ),
            width=width,
            height=height,
            paper_bgcolor='white'
        )
        
        if save_path:
            self.fig.write_html(save_path)
            print(f"Visualization saved to: {save_path}")
        
        if show:
            self.fig.show()
        
        return self.fig
