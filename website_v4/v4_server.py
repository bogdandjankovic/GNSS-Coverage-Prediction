
"""Unified GPS Explorer V4 server.

Run:
python -m uvicorn v4_server:app --host 127.0.0.1 --port 8004
"""

from pathlib import Path
import json
import re
import time
import urllib.request

from fastapi import HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from terrain_api import app
from pnw_horizon import calculate, load_buildings

ROOT = Path(__file__).resolve().parent

# ==========================================
# REMOVE OLD V2 HOMEPAGE
# ==========================================

# terrain_api already defines "/" for V2.
# Remove only that route. Keep terrain APIs.
app.router.routes = [
    route
    for route in app.router.routes
    if getattr(route, "path", None) != "/"
]

# ==========================================
# GPS EXPLORER V4 - DEFAULT HOMEPAGE
# ==========================================

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "index_v4.html")

@app.get("/v4")
def v4():
    return FileResponse(ROOT / "index_v4.html")

@app.get("/terrain")
def terrain():
    return FileResponse(ROOT / "terrain_viewer.html")

# ==========================================
# GPS STATIC FILES
# ==========================================

app.mount(
    "/gps",
    StaticFiles(
        directory=str(ROOT / "outputs"),
        html=True
    ),
    name="gps"
)

# ==========================================
# PNW OSM BUILDINGS
# ==========================================

_pnw_cache = {
    "when": 0,
    "data": None
}

@app.get("/api/pnw/buildings")
def pnw_buildings():

    if (
        _pnw_cache["data"] is not None
        and time.time() - _pnw_cache["when"] < 86400
    ):
        return JSONResponse(_pnw_cache["data"])

    query = (
        '[out:json][timeout:35];'
        'way["building"](41.578,-87.482,41.589,-87.463);'
        'out geom;'
    )

    req = urllib.request.Request(
        "https://overpass-api.de/api/interpreter",
        data=query.encode("utf-8"),
        headers={
            "User-Agent":
                "GPS-Explorer-V4-Senior-Design/1.0 "
                "(educational project)",
            "Content-Type":
                "text/plain; charset=utf-8"
        }
    )

    try:
        with urllib.request.urlopen(
            req,
            timeout=45
        ) as resp:
            raw = json.load(resp)

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "OSM Overpass request failed: "
                + str(exc)
            )
        )

    features = []

    for element in raw.get("elements", []):

        geom = element.get("geometry", [])

        if len(geom) < 3:
            continue

        coords = [
            [p["lon"], p["lat"]]
            for p in geom
        ]

        if coords[0] != coords[-1]:
            coords.append(coords[0])

        tags = element.get("tags", {})

        height = None
        h = tags.get("height", "").strip().lower()

        # Parse explicitly tagged metric heights only.
        match = re.fullmatch(
            r"(\d+(?:\.\d+)?)\s*(?:m|meters?)?",
            h
        )

        if match:
            height = float(match.group(1))

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [coords]
            },
            "properties": {
                "osm_id": element["id"],
                "name": tags.get("name", ""),
                "height_m": height,
                "building_levels":
                    tags.get("building:levels")
            }
        })

    result = {
        "type": "FeatureCollection",
        "features": features,
        "source": "OpenStreetMap via Overpass",
        "note": (
            "Footprints and optional unverified "
            "height tags; not a complete verified "
            "building height dataset."
        )
    }

    _pnw_cache.update(
        when=time.time(),
        data=result
    )

    return JSONResponse(result)

# ==========================================
# PNW LIDAR BUILDINGS
# ==========================================

@app.get("/api/pnw/lidar-buildings")
def pnw_lidar_buildings():

    data, _ = load_buildings()

    return JSONResponse(data)

# ==========================================
# PNW HORIZON
# ==========================================

@app.get("/api/pnw/horizon")
def pnw_horizon(
    lat: float,
    lon: float,
    radius_m: float = Query(
        500,
        ge=50,
        le=1500
    )
):

    return JSONResponse(
        calculate(lat, lon, radius_m)
    )

# PNW GPS visibility heatmap (10 m grid)
from pnw_heatmap import compute_points

@app.get('/api/pnw/heatmap')
def pnw_heatmap(south: float, west: float, north: float, east: float,
                start: int = 0, limit: int = 20, at: str | None = None):
    return JSONResponse(compute_points((south, west, north, east), start, limit, at))

# GPS minute-by-minute timeline
from pnw_timeline import router as timeline_router
app.include_router(timeline_router)
