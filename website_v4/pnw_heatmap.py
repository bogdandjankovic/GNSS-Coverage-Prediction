"""PNW GPS visibility grid: TLE propagation and approximate building skyline.
Results are estimates, not measured RF signal strength.
"""
import json
import math
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from fastapi import HTTPException
from pyproj import Transformer
from skyfield.api import EarthSatellite, load, wgs84
from pnw_horizon import load_buildings, point_in_building, ray_distance, building_distance

HERE = Path(__file__).resolve().parent
TLE_FILE = HERE / 'data' / 'tle_cache' / 'celestrak_gps-ops.json'
TS = load.timescale()

@lru_cache(maxsize=1)
def satellites():
    if not TLE_FILE.exists():
        raise HTTPException(503, 'GPS TLE cache missing')
    entries = json.loads(TLE_FILE.read_text(encoding='utf-8'))
    return [(e['name'], EarthSatellite(e['line1'], e['line2'], e['name'], TS))
            for e in entries if e.get('line1') and e.get('line2')]


def satellite_angles(lat, lon, when):
    observer = wgs84.latlon(lat, lon)
    t = TS.from_datetime(when)
    result = []
    for name, sat in satellites():
        alt, az, _ = (sat - observer).at(t).altaz()
        if alt.degrees > 0:
            prn = re.search(r'PRN\s*(\d+)', name)
            result.append((f'G{int(prn.group(1)):02d}' if prn else name,
                           az.degrees, alt.degrees))
    return result


def grid(bounds, spacing_m=10, max_points=2500):
    south, west, north, east = bounds
    if not (41.578 <= south < north <= 41.590 and -87.484 <= west < east <= -87.461):
        raise HTTPException(400, 'Bounds must be inside the PNW dataset region')
    if spacing_m != 10:
        raise HTTPException(400, 'This heatmap uses a fixed 10 m spacing')
    midlat, midlon = (south+north)/2, (west+east)/2
    proj = f'+proj=aeqd +lat_0={midlat} +lon_0={midlon} +datum=WGS84 +units=m +no_defs'
    to_xy = Transformer.from_crs('EPSG:4326', proj, always_xy=True)
    to_ll = Transformer.from_crs(proj, 'EPSG:4326', always_xy=True)
    x0,y0=to_xy.transform(west,south); x1,y1=to_xy.transform(east,north)
    nx=math.floor((x1-x0)/spacing_m)+1
    ny=math.floor((y1-y0)/spacing_m)+1
    if nx*ny > max_points:
        raise HTTPException(400, f'Area contains {nx*ny} grid points; zoom in or select a smaller area (maximum {max_points}).')
    return [(to_ll.transform(x0+i*spacing_m,y0+j*spacing_m)[1],
             to_ll.transform(x0+i*spacing_m,y0+j*spacing_m)[0])
            for j in range(ny) for i in range(nx)]


def evaluate(lat, lon, when, features, radius_m=350):
    # Geometry-only obstruction, with an estimated ground height.
    projection = f'+proj=aeqd +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m +no_defs'
    trans = Transformer.from_crs('EPSG:4326', projection, always_xy=True)
    near=[]; grounds=[]
    for polygons_ll, roof, ground, osm_id in features:
        polygons=[]
        for rings_ll in polygons_ll:
            rings=[]
            for ring in rings_ll:
                xs,ys=trans.transform([p[0] for p in ring],[p[1] for p in ring])
                rings.append(list(zip(xs,ys)))
            polygons.append(rings)
        dist=building_distance(polygons)
        if dist <= radius_m+100:
            if point_in_building(0,0,polygons):
                return {'status':'building'}
            near.append((polygons,roof))
            if dist < 80: grounds.append((dist,ground))
    if not grounds:
        return {'status':'unknown', 'reason':'No ground elevation estimate within 80 m'}
    grounds.sort(key=lambda a:a[0]); gs=sorted(g for _,g in grounds[:8]); observer_z=gs[len(gs)//2]+1.7
    visible=[]; blocked=[]
    for prn,az,alt in satellite_angles(lat,lon,when):
        theta=math.radians(az)
        dx,dy=math.sin(theta),math.cos(theta)
        horizon=0.0
        for polygons,roof in near:
            if roof<=observer_z:continue
            dist=ray_distance(dx,dy,polygons)
            if dist <= radius_m:
                horizon=max(horizon,math.degrees(math.atan2(roof-observer_z,max(dist,0.5))))
        (visible if alt>horizon else blocked).append(prn)
    count=len(visible)
    return {'status':'ok','visible_count':count,'blocked_count':len(blocked),
            'visible_prns':visible,'blocked_prns':blocked,
            'color':'green' if count>=7 else 'orange' if count>=4 else 'red'}


def compute_points(bounds, start=0, limit=20, at=None):
    if not 0<=start or not 1<=limit<=30:
        raise HTTPException(400,'Invalid start/limit')
    points=grid(bounds)
    if at:
        try:
            when=datetime.fromisoformat(at.replace('Z','+00:00'))
            if when.tzinfo is None:when=when.replace(tzinfo=timezone.utc)
            when=when.astimezone(timezone.utc)
        except ValueError:
            raise HTTPException(400,'Invalid ISO timestamp')
    else: when=datetime.now(timezone.utc)
    data,features=load_buildings()
    output=[]
    for lat,lon in points[start:start+limit]:
        item=evaluate(lat,lon,when,features)
        output.append({'lat':round(lat,7),'lon':round(lon,7),**item})
    return {'total':len(points),'start':start,'points':output,'timestamp_utc':when.isoformat(),
            'spacing_m':10,'method':'TLE orbital geometry + estimated OSM/LiDAR building obstruction',
            'warning':'Predicted GPS visibility only. Buildings unverified; trees, multipath and signal strength not modeled.'}
