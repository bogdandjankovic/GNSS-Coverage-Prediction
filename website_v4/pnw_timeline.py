"""Minute-by-minute GPS visibility and per-satellite transaction logs for PNW."""
import csv
import io
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response
from skyfield.api import EarthSatellite, wgs84

from pnw_heatmap import TS, TLE_FILE
from pnw_horizon import calculate

router = APIRouter()
ROOT = Path(__file__).resolve().parent
MAX_MINUTES = 180
STALE_DAYS = 7  # Screening rule, not a guarantee of orbital accuracy.


def utc_timestamp(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None:
            raise ValueError("timezone required")
        return result.astimezone(timezone.utc)
    except (ValueError, AttributeError):
        raise HTTPException(400, "Use an ISO timestamp with UTC offset or Z.")


def load_orbits(tle_date=None):
    path = Path(TLE_FILE)
    if tle_date:
        try:
            date = datetime.strptime(tle_date, "%Y-%m-%d").date()
            if str(date) != tle_date:
                raise ValueError
        except ValueError:
            raise HTTPException(400, "Historical TLE date must be YYYY-MM-DD.")
        path = path.parent / f"gps_{date}.json"
    if not path.is_file():
        raise HTTPException(503, f"Missing TLE cache: {path.name}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        sats = []
        seen = set()
        for e in data:
            if not e.get("line1") or not e.get("line2"):
                continue
            name = e["name"]
            sat = EarthSatellite(e["line1"], e["line2"], name, TS)
            match = re.search(r"PRN\s*(\d+)", name, re.I)
            prn = f"G{int(match.group(1)):02d}" if match else ""
            identifier = prn or f"NORAD-{sat.model.satnum}"
            if identifier in seen:
                raise ValueError(f"Duplicate satellite ID: {identifier}")
            seen.add(identifier)
            sats.append((identifier, prn, name, sat))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise HTTPException(422, f"Invalid GPS TLE cache: {exc}")
    if not sats:
        raise HTTPException(422, "No satellites in TLE cache.")
    return path.name, sats


def minute_times(start, end):
    first, last = utc_timestamp(start), utc_timestamp(end)
    if last < first or last - first > timedelta(minutes=MAX_MINUTES):
        raise HTTPException(400, f"Select a range between 0 and {MAX_MINUTES} minutes.")
    if first.second or first.microsecond or last.second or last.microsecond:
        raise HTTPException(400, "Start and end must be aligned to whole minutes.")
    return [first + timedelta(minutes=i)
            for i in range(int((last-first).total_seconds() // 60) + 1)]


def classify(elevation, skyline, mask):
    if elevation < 0:
        return "below_horizon"
    if elevation <= mask:
        return "below_elevation_mask"
    if elevation <= skyline:
        return "blocked_by_building"
    return "visible"


def generate_timeline(lat, lon, start, end, radius_m=500,
                      elevation_mask_deg=15.0, tle_date=None,
                      allow_stale=False):
    """Return one sample per whole UTC minute and one log row per GPS satellite."""
    times = minute_times(start, end)
    source, sats = load_orbits(tle_date)
    ages = [abs((moment - sat.epoch.utc_datetime()).total_seconds()) / 86400
            for moment in (times[0], times[-1]) for _, _, _, sat in sats]
    max_age = max(ages)
    if max_age > STALE_DAYS and not allow_stale:
        raise HTTPException(422, f"TLE data are up to {max_age:.1f} days from the requested "
                            "times. Supply a date-matched historical TLE cache, or explicitly "
                            "allow stale TLEs for an exploratory run only.")

    # Buildings are static at a fixed point: calculate the existing 360-degree
    # skyline just once. Reuse it for every requested minute.
    geometry = calculate(lat, lon, radius_m, 1.7)
    skyline = {int(a["azimuth_deg"]): float(a["horizon_deg"])
               for a in geometry["angles"]}
    if set(skyline) != set(range(360)):
        raise HTTPException(422, "The skyline must have all 360 azimuth angles.")

    observer = wgs84.latlon(lat, lon)  # Same angular observer convention as pnw_heatmap.
    details, summary = [], []
    for moment in times:
        timestamp = moment.isoformat().replace("+00:00", "Z")
        t = TS.from_datetime(moment)
        counts = dict(visible=0, blocked_by_building=0, below_elevation_mask=0,
                      below_horizon=0, invalid=0)
        for identifier, prn, name, sat in sats:
            epoch = sat.epoch.utc_datetime()
            age = abs((moment - epoch).total_seconds()) / 86400
            row = dict(timestamp_utc=timestamp, observer_lat_deg=lat,
                       observer_lon_deg=lon, satellite_id=identifier, prn=prn,
                       norad_id=sat.model.satnum, satellite_name=name,
                       tle_epoch_utc=epoch.isoformat().replace("+00:00", "Z"),
                       tle_age_days=round(age, 4), tle_source=source, stale_tle=age > STALE_DAYS, radius_m=radius_m,
                       elevation_mask_deg=elevation_mask_deg,
                       satellite_lat_deg=None, satellite_lon_deg=None,
                       satellite_altitude_km=None, range_km=None,
                       azimuth_deg=None, elevation_deg=None, skyline_deg=None,
                       error="")
            try:
                position = sat.at(t)
                if getattr(position, "message", None):
                    raise ValueError(str(position.message))
                geo = wgs84.geographic_position_of(position)
                alt, az, distance = (sat - observer).at(t).altaz()
                azimuth, elevation = float(az.degrees) % 360, float(alt.degrees)
                values = (azimuth, elevation, geo.latitude.degrees,
                          geo.longitude.degrees, geo.elevation.km, distance.km)
                if not all(math.isfinite(float(v)) for v in values):
                    raise ValueError("Non-finite orbital result")
                # Nearest one-degree skyline bin; no change to the existing heatmap.
                angle = skyline[int(math.floor(azimuth + 0.5)) % 360]
                status = classify(elevation, angle, elevation_mask_deg)
                row.update(satellite_lat_deg=round(float(values[2]), 7),
                           satellite_lon_deg=round(float(values[3]), 7),
                           satellite_altitude_km=round(float(values[4]), 3),
                           range_km=round(float(values[5]), 3),
                           azimuth_deg=round(azimuth, 4), elevation_deg=round(elevation, 4),
                           skyline_deg=round(angle, 3), status=status)
            except (ValueError, ArithmeticError) as exc:
                row.update(status="invalid", error=str(exc))
            counts[row["status"]] += 1
            details.append(row)
        summary.append(dict(timestamp_utc=timestamp, observer_lat_deg=lat,
                            observer_lon_deg=lon, radius_m=radius_m,
                            elevation_mask_deg=elevation_mask_deg,
                            satellites_in_cache=len(sats),
                            visible_count=counts["visible"],
                            blocked_count=counts["blocked_by_building"],
                            below_mask_count=counts["below_elevation_mask"],
                            below_horizon_count=counts["below_horizon"],
                            invalid_count=counts["invalid"],
                            status="partial" if counts["invalid"] else "ok",
                            stale_tle=max_age > STALE_DAYS,
                            tle_source=source))
    return dict(summary=summary, satellites=details,
                metadata=dict(tle_source=source, maximum_tle_age_days=round(max_age, 3),
                              stale_tle=max_age > STALE_DAYS,
                              skyline_method="Nearest one-degree PNW building skyline",
                              observer_height_m=1.7,
                              note="Geometric GPS visibility only; no multipath, RF strength or positioning accuracy. "
                                   "One instantaneous simulation sample per minute; field averages need separate aggregation."))


def csv_text(rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


@router.get("/api/pnw/timeline")
def timeline(lat: float = Query(..., ge=41.575, le=41.592),
             lon: float = Query(..., ge=-87.487, le=-87.458),
             start: str = Query(...), end: str = Query(...),
             radius_m: float = Query(500, ge=50, le=1500),
             elevation_mask_deg: float = Query(15, ge=0, le=90),
             tle_date: str | None = None, allow_stale: bool = False,
             output: str = Query("json")):
    if output not in {"json", "summary", "satellites"}:
        raise HTTPException(400, "output must be json, summary, or satellites")
    result = generate_timeline(lat, lon, start, end, radius_m,
                               elevation_mask_deg, tle_date, allow_stale)
    if output == "json":
        return result
    return Response(csv_text(result[output]), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=gps_{output}.csv"})


@router.get("/timeline-tools.js", include_in_schema=False)
def timeline_tools():
    return FileResponse(ROOT / "timeline-tools.js", media_type="application/javascript")
