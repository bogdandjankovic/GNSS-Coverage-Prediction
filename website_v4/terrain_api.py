"""Terrain Horizon API — USGS 3DEP 1m DEM. Run: uvicorn terrain_api:app --port 8003"""
from pathlib import Path
import math
import os
from functools import lru_cache
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pyproj import Transformer, Geod
import rasterio

ROOT = Path(__file__).resolve().parent
DEM = Path(os.environ.get('TERRAIN_DEM', str(ROOT / 'terrain_data' / 'starved_rock_usgs_1m_dem.tif')))
app = FastAPI(title='Terrain Horizon API', version='1.0')
GEOD = Geod(ellps='WGS84')

@lru_cache(maxsize=1)
def dataset():
    if not DEM.is_file():
        raise HTTPException(404, f'DEM not found: {DEM}. Put the GeoTIFF in terrain_data/.')
    ds = rasterio.open(DEM)
    if ds.crs is None:
        raise HTTPException(422, 'DEM has no coordinate reference system')
    to_dem = Transformer.from_crs('EPSG:4326', ds.crs, always_xy=True)
    return ds, to_dem

def elevations(lonlat):
    ds, transform = dataset()
    xy = [transform.transform(lon, lat) for lon, lat in lonlat]
    result = []
    for (x,y), sample in zip(xy, ds.sample(xy, masked=True)):
        value = sample[0]
        if not (ds.bounds.left <= x <= ds.bounds.right and ds.bounds.bottom <= y <= ds.bounds.top) or bool(getattr(value, 'mask', False)):
            result.append(None)
        else:
            v = float(value)
            result.append(v if math.isfinite(v) and (ds.nodata is None or v != ds.nodata) else None)
    return result

@app.get('/')
def home():
    return FileResponse(ROOT / 'terrain_viewer.html')

@app.get('/api/info')
def info():
    ds, _ = dataset()
    from_dem = Transformer.from_crs(ds.crs, 'EPSG:4326', always_xy=True)
    b = ds.bounds
    # Densify each raster boundary in projected coordinates before WGS84 conversion.
    corners = [(b.left,b.bottom),(b.right,b.bottom),(b.right,b.top),(b.left,b.top)]
    ring = []
    for i in range(4):
        x0,y0 = corners[i]; x1,y1 = corners[(i+1)%4]
        for j in range(21):
            t = j/20
            lon,lat = from_dem.transform(x0+(x1-x0)*t, y0+(y1-y0)*t)
            ring.append([lat,lon])  # Leaflet latitude, longitude order
    return {'dem': DEM.name, 'crs': str(ds.crs), 'resolution': list(ds.res),
            'bounds_projected': list(ds.bounds), 'coverage_polygon_latlon': ring,
            'note': 'Outline is the GeoTIFF extent, not a guarantee of valid data at every pixel.'}

@app.get('/api/horizon')
def horizon(lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180),
            observer_height_m: float = Query(1.7, ge=0, le=100), radius_m: int = Query(1500, ge=100, le=5000),
            step_m: int = Query(20, ge=5, le=100), azimuth_step_deg: int = Query(1, ge=1, le=15)):
    ds, _ = dataset()
    base = elevations([(lon, lat)])[0]
    if base is None:
        raise HTTPException(422, 'Observer outside DEM or on NoData pixel. Choose a point inside the tile.')
    eye = base + observer_height_m
    azimuths = list(range(0, 360, azimuth_step_deg))
    distances = list(range(step_m, radius_m + 1, step_m))
    points = []
    for az in azimuths:
        for d in distances:
            p_lon, p_lat, _ = GEOD.fwd(lon, lat, az, d)
            points.append((p_lon, p_lat))
    values = elevations(points)
    profile = []
    k = 0
    for az in azimuths:
        max_angle = -90.0
        best_distance = None
        samples = 0
        for d in distances:
            height = values[k]; k += 1
            if height is None:
                continue
            samples += 1
            # Geometric local tangent-plane approximation, sufficient at <=5km.
            angle = math.degrees(math.atan2(height - eye, d))
            if angle > max_angle:
                max_angle = angle
                best_distance = d
        profile.append({'azimuth_deg': az, 'horizon_deg': round(max(0.0, max_angle), 3),
                        'blocking_distance_m': best_distance, 'valid_samples': samples})
    return {'lat': lat, 'lon': lon, 'observer_elevation_m': round(eye, 2),
            'radius_m': radius_m, 'step_m': step_m, 'azimuth_step_deg': azimuth_step_deg,
            'angles': profile, 'source': 'USGS 3DEP DEM',
            'warning': 'Bare-earth terrain only; no trees/buildings. Outside-tile directions may be incomplete.'}
