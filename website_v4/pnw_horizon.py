"""Approximate building skyline from OSM footprints and LiDAR/manual heights.
Supports Polygon holes and MultiPolygon geometries. Not surveyed geometry.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException
from pyproj import Transformer

FILE = Path(__file__).resolve().parent / 'outputs' / 'pnw_building_heights.geojson'
VALID_STATUSES = {'estimated_unverified', 'manual_unverified'}


@lru_cache(maxsize=4)
def _load_buildings_for_mtime(mtime_ns):
    data = json.loads(FILE.read_text(encoding='utf-8'))
    features = []
    for f in data.get('features', []):
        p = f.get('properties', {})
        roof, ground = p.get('roof_elevation_m'), p.get('ground_elevation_m')
        if (p.get('height_status') not in VALID_STATUSES
                or not isinstance(roof, (int, float))
                or not isinstance(ground, (int, float))
                or not math.isfinite(roof) or not math.isfinite(ground)):
            continue
        geometry = f.get('geometry') or {}
        kind = geometry.get('type')
        coords = geometry.get('coordinates', [])
        if kind == 'Polygon':
            polygons = [coords]
        elif kind == 'MultiPolygon':
            polygons = coords
        else:
            continue
        if not polygons or any(not poly or len(poly[0]) < 4 for poly in polygons):
            continue
        features.append((polygons, float(roof), float(ground),
                         f"{p.get('osm_type', 'way')}:{p.get('osm_id')}"))
    return data, features


def load_buildings():
    if not FILE.exists():
        raise HTTPException(503, 'Missing outputs/pnw_building_heights.geojson')
    return _load_buildings_for_mtime(FILE.stat().st_mtime_ns)


def point_in_ring(x, y, ring):
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y):
            xcross = x1 + (x2 - x1) * (y - y1) / (y2 - y1)
            if x < xcross:
                inside = not inside
    return inside


def point_in_building(x, y, polygons):
    for rings in polygons:
        if point_in_ring(x, y, rings[0]) and not any(
                point_in_ring(x, y, hole) for hole in rings[1:]):
            return True
    return False


def segment_distance_origin(a, b):
    ax, ay = a
    bx, by = b
    vx, vy = bx - ax, by - ay
    length2 = vx * vx + vy * vy
    if length2 == 0:
        return math.hypot(ax, ay)
    u = max(0.0, min(1.0, -(ax * vx + ay * vy) / length2))
    return math.hypot(ax + u * vx, ay + u * vy)


def building_distance(polygons):
    if point_in_building(0, 0, polygons):
        return 0.0
    return min(segment_distance_origin(a, b)
               for rings in polygons for ring in rings
               for a, b in zip(ring, ring[1:] + ring[:1]))


def ray_distance(dx, dy, polygons):
    """Distance to first ray entry into building solid, excluding courtyard holes."""
    intersections = []
    for rings in polygons:
        for ring in rings:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
                sx, sy = x2 - x1, y2 - y1
                den = dx * sy - dy * sx
                if abs(den) < 1e-12:
                    continue
                t = (x1 * sy - y1 * sx) / den
                u = (x1 * dy - y1 * dx) / den
                if t >= 0 and -1e-9 <= u <= 1 + 1e-9:
                    intersections.append(t)
    intersections.sort()
    # At an intersection, probe just beyond it: only a transition into the
    # solid counts. An inner courtyard wall is correctly considered if the
    # observer is in the courtyard and the ray enters the surrounding building.
    for i, t in enumerate(intersections):
        next_t = next((v for v in intersections[i + 1:] if v > t + 1e-7), None)
        probe = t + min(0.001, (next_t - t) / 2) if next_t is not None else t + 0.001
        if point_in_building(dx * probe, dy * probe, polygons):
            return t
    return float('inf')


def calculate(lat, lon, radius_m=500, observer_height_m=1.7):
    if not (41.575 <= lat <= 41.592 and -87.487 <= lon <= -87.458):
        raise HTTPException(400, 'Observer outside PNW building dataset area')
    if not (0 < radius_m <= 3000 and 0 <= observer_height_m <= 50):
        raise HTTPException(400, 'Invalid radius or observer height')

    data, features = load_buildings()
    trans = Transformer.from_crs(
        'EPSG:4326',
        f'+proj=aeqd +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m +no_defs',
        always_xy=True)
    nearby, ground_candidates = [], []
    for polygons_ll, roof, ground, osm_id in features:
        polygons = []
        for rings_ll in polygons_ll:
            rings = []
            for ring in rings_ll:
                xs, ys = trans.transform([p[0] for p in ring], [p[1] for p in ring])
                rings.append(list(zip(xs, ys)))
            polygons.append(rings)
        d = building_distance(polygons)
        if d > radius_m + 150:
            continue
        if point_in_building(0, 0, polygons):
            raise HTTPException(400, 'Observer inside a building footprint; choose a point outside buildings')
        nearby.append((polygons, roof, osm_id))
        if d < 80:
            ground_candidates.append((d, ground))

    if not ground_candidates:
        raise HTTPException(422, 'No nearby LiDAR ground estimate (within 80 m); choose a point closer to mapped buildings')
    ground_candidates.sort(key=lambda item: item[0])
    ground_values = sorted(g for _, g in ground_candidates[:8])
    observer_ground = ground_values[len(ground_values) // 2]
    observer_z = observer_ground + observer_height_m

    angles, contributors = [], set()
    for az in range(360):
        theta = math.radians(az)
        dx, dy = math.sin(theta), math.cos(theta)
        best, source = 0.0, None
        for polygons, roof, osm_id in nearby:
            if roof <= observer_z:
                continue
            t = ray_distance(dx, dy, polygons)
            if not math.isfinite(t) or t > radius_m:
                continue
            angle = math.degrees(math.atan2(roof - observer_z, max(t, 0.5)))
            if angle > best:
                best, source = angle, osm_id
        if source is not None:
            contributors.add(source)
        angles.append({'azimuth_deg': az, 'horizon_deg': round(min(best, 89.0), 3)})

    return {
        'site': 'pnw', 'lat': lat, 'lon': lon, 'radius_m': radius_m,
        'observer_elevation_m': round(observer_z, 2), 'angles': angles,
        'buildings_considered': len(nearby), 'blocking_buildings': len(contributors),
        'source': 'OSM + LiDAR approximate elevations; manual Gyte height 9 m',
        'warning': 'UNVERIFIED. Gyte height 9 m is assumed; observer ground estimated from nearby buildings. No vegetation or continuous terrain modeled. GPS results are geometry-only estimates.'
    }
