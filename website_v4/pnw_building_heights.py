"""Estimate PNW building heights from OSM ways/relations and classified USGS LAZ.
Run: python pnw_building_heights_v4_updated.py
Dependencies: laspy[lazrs], numpy, pyproj. Internet needed to refresh OSM cache.
Gyte Building uses a manual, unverified height of 9 m.
"""
from pathlib import Path
import json
import urllib.request
import xml.etree.ElementTree as ET
import numpy as np
import laspy
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent
LAZ = ROOT / 'terrain_data' / 'PNW_lidar.laz'
OUT = ROOT / 'outputs' / 'pnw_building_heights.geojson'
OSM = ROOT / 'terrain_data' / 'pnw_osm_buildings.geojson'
FT_TO_M = 0.3048006096012192
GYTE_NAME = 'Millard E Gyte Building'
GYTE_HEIGHT_M = 9.0


def inside_polygon(x, y, poly):
    inside = np.zeros(x.size, dtype=bool)
    x0, y0 = poly[-1]
    for x1, y1 in poly:
        mask = ((y0 > y) != (y1 > y))
        xcross = (x1 - x0) * (y - y0) / (y1 - y0 if y1 != y0 else 1) + x0
        inside ^= mask & (x < xcross)
        x0, y0 = x1, y1
    return inside


def closed_ring(points):
    ring = [[p['lon'], p['lat']] for p in points]
    if len(ring) < 3:
        return None
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    return ring if len(ring) >= 4 else None


def parse_osm(raw):
    features = []
    relation_outer_ways = set()
    for item in raw.get('elements', []):
        if item.get('type') != 'relation':
            continue
        tags = item.get('tags', {})
        if tags.get('type') != 'multipolygon' or 'building' not in tags:
            continue
        outer = []
        inner = []
        for member in item.get('members', []):
            if member.get('type') != 'way':
                continue
            ring = closed_ring(member.get('geometry', []))
            if member.get('role') == 'outer':
                relation_outer_ways.add(member['ref'])
                if ring: outer.append(ring)
            elif member.get('role') == 'inner' and ring:
                inner.append(ring)
        # A full outer ring is required. Don't silently invent joined geometry.
        if len(outer) != 1:
            print(f"WARNING: skipping relation {item['id']} with {len(outer)} complete outer rings")
            continue
        features.append({'type': 'Feature',
                         'geometry': {'type': 'Polygon', 'coordinates': [outer[0], *inner]},
                         'properties': {'osm_id': item['id'], 'osm_type': 'relation',
                                        'name': tags.get('name', ''), 'building': tags.get('building', '')}})
    for item in raw.get('elements', []):
        if item.get('type') != 'way' or item['id'] in relation_outer_ways:
            continue
        if 'building' not in item.get('tags', {}):
            continue
        ring = closed_ring(item.get('geometry', []))
        if ring:
            tags = item['tags']
            features.append({'type': 'Feature',
                             'geometry': {'type': 'Polygon', 'coordinates': [ring]},
                             'properties': {'osm_id': item['id'], 'osm_type': 'way',
                                            'name': tags.get('name', ''), 'building': tags.get('building', '')}})
    return {'type': 'FeatureCollection', 'features': features}


def fetch_osm():
    """Keep existing OSM cache and add only Gyte relation 6448045."""
    if not OSM.exists():
        raise RuntimeError(f'Missing existing OSM cache: {OSM}')
    cached = json.loads(OSM.read_text(encoding='utf-8'))
    features = cached.get('features', [])
    if any(str(f.get('properties', {}).get('osm_id')) == '6448045'
           and f.get('properties', {}).get('osm_type') == 'relation' for f in features):
        print('Gyte relation already saved in local OSM cache')
        return cached

    url = 'https://api.openstreetmap.org/api/0.6/relation/6448045/full'
    print('Downloading only Gyte relation 6448045 from OSM API...')
    req = urllib.request.Request(url, headers={'User-Agent': 'PNW-GPS-Senior-Design/1.0 (academic research)'})
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            root = ET.parse(resp).getroot()
    except Exception as exc:
        raise RuntimeError(f'Cannot fetch Gyte relation: {exc}; original cache unchanged') from exc

    nodes = {n.attrib['id']: [float(n.attrib['lon']), float(n.attrib['lat'])]
             for n in root.findall('node')}
    ways = {w.attrib['id']: [nd.attrib['ref'] for nd in w.findall('nd')]
            for w in root.findall('way')}
    relation = next((r for r in root.findall('relation') if r.attrib.get('id') == '6448045'), None)
    if relation is None:
        raise RuntimeError('Relation 6448045 not found; cache unchanged')
    tags = {t.attrib['k']: t.attrib['v'] for t in relation.findall('tag')}
    if tags.get('type') != 'multipolygon' or 'building' not in tags:
        raise RuntimeError(f'Unexpected Gyte relation tags: {tags}; cache unchanged')

    rings = {'outer': [], 'inner': []}
    for member in relation.findall('member'):
        role = member.attrib.get('role')
        if member.attrib.get('type') != 'way' or role not in rings:
            continue
        refs = ways.get(member.attrib.get('ref'), [])
        if len(refs) < 4 or refs[0] != refs[-1]:
            raise RuntimeError('Relation contains non-closed member way; cache unchanged')
        try:
            ring = [nodes[n] for n in refs]
        except KeyError as exc:
            raise RuntimeError('Missing OSM node in relation response; cache unchanged') from exc
        rings[role].append(ring)
    if len(rings['outer']) != 1:
        raise RuntimeError(f'Expected one closed outer ring; found {len(rings["outer"])}; cache unchanged')
    if not rings['inner']:
        raise RuntimeError('Expected Gyte inner courtyard ring; none found; cache unchanged')

    gyte = {'type': 'Feature',
            'geometry': {'type': 'Polygon', 'coordinates': [rings['outer'][0], *rings['inner']]},
            'properties': {'osm_id': 6448045, 'osm_type': 'relation',
                           'name': GYTE_NAME, 'building': tags['building']}}
    # Avoid duplicate outlines from any previously cached member ways.
    member_way_ids = {int(m.attrib['ref']) for m in relation.findall('member')
                      if m.attrib.get('type') == 'way'}
    features = [f for f in features
                if not (f.get('properties', {}).get('osm_type', 'way') == 'way'
                        and f.get('properties', {}).get('osm_id') in member_way_ids)]
    features.append(gyte)
    updated = dict(cached)
    updated['features'] = features
    # Atomic cache replacement only after successful parsing/validation.
    temp = OSM.with_suffix('.tmp')
    temp.write_text(json.dumps(updated, ensure_ascii=False), encoding='utf-8')
    temp.replace(OSM)
    print(f'Gyte added: relation 6448045, {len(rings["inner"])} courtyard ring(s)')
    return updated


def main():
    if not LAZ.exists():
        raise SystemExit(f'Missing LiDAR file: {LAZ}')
    footprints = fetch_osm()['features']
    print('Reading LiDAR...')
    cloud = laspy.read(LAZ)
    crs = cloud.header.parse_crs()
    if crs is None:
        raise SystemExit('LiDAR CRS missing')
    xy_transform = Transformer.from_crs('EPSG:4326', crs, always_xy=True)
    x = np.asarray(cloud.x)
    y = np.asarray(cloud.y)
    z = np.asarray(cloud.z)
    cls = np.asarray(cloud.classification)
    order = np.argsort(x)
    sx = x[order]
    results = []
    measured = 0
    gyte_found = 0
    for i, f in enumerate(footprints, 1):
        rings_ll = f['geometry']['coordinates']
        projected = []
        for ring in rings_ll:
            px, py = xy_transform.transform([p[0] for p in ring], [p[1] for p in ring])
            projected.append(list(zip(px, py)))
        outer = projected[0]
        px = [p[0] for p in outer]
        py = [p[1] for p in outer]
        pad = 8 / FT_TO_M
        lo = np.searchsorted(sx, min(px) - pad, 'left')
        hi = np.searchsorted(sx, max(px) + pad, 'right')
        ids = order[lo:hi]
        ids = ids[(y[ids] >= min(py) - pad) & (y[ids] <= max(py) + pad)]
        if not ids.size:
            continue
        inside = inside_polygon(x[ids], y[ids], outer)
        for hole in projected[1:]:
            inside &= ~inside_polygon(x[ids], y[ids], hole)
        roof = z[ids][inside & (cls[ids] == 1)]
        ground = z[ids][(~inside) & (cls[ids] == 2)]
        props = dict(f['properties'])
        props.update({'height_m': None, 'roof_elevation_m': None,
                      'ground_elevation_m': None, 'lidar_roof_points': int(roof.size),
                      'lidar_ground_points': int(ground.size),
                      'height_source': 'USGS 3DEP LiDAR (estimated)',
                      'height_status': 'insufficient_data'})
        if ground.size >= 20:
            ground_ft = float(np.median(ground))
            ground_m = ground_ft * FT_TO_M
            props['ground_elevation_m'] = round(ground_m, 2)
            if props.get('name', '').lower() == GYTE_NAME.lower():
                gyte_found += 1
                props.update({'height_m': GYTE_HEIGHT_M,
                              'roof_elevation_m': round(ground_m + GYTE_HEIGHT_M, 2),
                              'height_source': 'manual assumption (9 m)',
                              'height_status': 'manual_unverified'})
            elif roof.size >= 20:
                roof_ft = float(np.quantile(roof, .85))
                height_m = (roof_ft - ground_ft) * FT_TO_M
                if 2 <= height_m <= 100:
                    props.update({'height_m': round(height_m, 2),
                                  'roof_elevation_m': round(roof_ft * FT_TO_M, 2),
                                  'height_status': 'estimated_unverified'})
                    measured += 1
                else:
                    props['height_status'] = 'rejected_outlier'
        results.append({'type': 'Feature', 'geometry': f['geometry'], 'properties': props})
        if i % 250 == 0:
            print(f'  {i}/{len(footprints)} footprints processed')
    if gyte_found != 1:
        raise RuntimeError(f'Expected one Gyte Building with LiDAR ground data; found {gyte_found}. Output NOT overwritten.')
    result = {'type': 'FeatureCollection', 'features': results,
              'metadata': {'source': 'OSM building footprints + USGS LiDAR',
                           'method': 'LiDAR estimates, with Gyte manual 9 m override',
                           'units': 'meters', 'survey_foot_conversion': FT_TO_M,
                           'warning': 'UNVERIFIED heights; Gyte 9 m is a manual assumption. '
                                      '2017 LiDAR may be outdated. Roof classification can include vegetation.'}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
    print(f'DONE: {OUT}; LiDAR estimates: {measured}; Gyte manual 9 m: {gyte_found}')
    print('Restart V4 server to clear pnw_horizon.load_buildings() cache.')


if __name__ == '__main__':
    main()
