"""
Satellite Propagator Module

Propagates satellite orbits using SGP4 algorithm via skyfield library.
Provides state vector extraction and coordinate frame conversions.
"""

from skyfield.api import load, EarthSatellite, wgs84
import numpy as np
from typing import List, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass

from .tle_fetcher import TLE


@dataclass
class StateVector:
    """Satellite state vector in TEME frame"""
    position: np.ndarray  # [x, y, z] in meters
    velocity: np.ndarray  # [vx, vy, vz] in m/s
    epoch: datetime
    sat_name: str
    catalog_number: int
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization"""
        return {
            'position': self.position.tolist(),
            'velocity': self.velocity.tolist(),
            'epoch': self.epoch.isoformat(),
            'sat_name': self.sat_name,
            'catalog_number': self.catalog_number
        }
    
    def __str__(self) -> str:
        return (f"StateVector({self.sat_name})\n"
                f"  Position: {self.position / 1000:.2f} km\n"
                f"  Velocity: {self.velocity / 1000:.2f} km/s\n"
                f"  Epoch: {self.epoch}")


class SatellitePropagator:
    """SGP4-based satellite propagator"""
    
    def __init__(self):
        self.ts = load.timescale()
        self.satellites = {}
    
    def add_satellite(self, tle: 'TLE') -> None:
        """Add satellite from TLE"""
        sat = EarthSatellite(tle.line1, tle.line2, tle.name, self.ts)
        self.satellites[tle.catalog_number] = sat
        print(f"Added satellite: {tle.name} (catalog {tle.catalog_number})")
    
    def add_satellites(self, tles: List['TLE']) -> None:
        """Add multiple satellites from TLE list"""
        for tle in tles:
            self.add_satellite(tle)
    
    def propagate(
        self,
        catalog_number: int,
        target_time: datetime
    ) -> StateVector:
        """
        Propagate satellite to target time
        
        Args:
            catalog_number: NORAD catalog number
            target_time: Target datetime (naive datetime treated as UTC)
        
        Returns:
            StateVector in TEME frame
        """
        sat = self.satellites[catalog_number]
        
        # Convert datetime to Skyfield time
        # Handle both naive and timezone-aware datetimes
        if target_time.tzinfo is None:
            # Naive datetime - treat as UTC
            t = self.ts.utc(
                target_time.year,
                target_time.month,
                target_time.day,
                target_time.hour,
                target_time.minute,
                target_time.second
            )
        else:
            t = self.ts.from_datetime(target_time)
        
        # Get position and velocity in TEME frame
        geocentric = sat.at(t)
        pos = geocentric.position.km * 1000  # Convert to meters
        vel = geocentric.velocity.km_per_s * 1000  # Convert to m/s
        
        return StateVector(
            position=np.array(pos),
            velocity=np.array(vel),
            epoch=target_time,
            sat_name=sat.name,
            catalog_number=catalog_number
        )
    
    def propagate_batch(
        self,
        catalog_numbers: List[int],
        target_time: datetime
    ) -> List[StateVector]:
        """Propagate multiple satellites to same time"""
        return [
            self.propagate(cat_num, target_time)
            for cat_num in catalog_numbers
        ]
    
    def propagate_trajectory(
        self,
        catalog_number: int,
        start_time: datetime,
        end_time: datetime,
        time_step: timedelta
    ) -> List[StateVector]:
        """
        Propagate satellite trajectory over time range
        
        Args:
            catalog_number: NORAD catalog number
            start_time: Start datetime (naive treated as UTC)
            end_time: End datetime (naive treated as UTC)
            time_step: Time step between samples
        
        Returns:
            List of StateVectors
        """
        trajectory = []
        current_time = start_time
        
        while current_time <= end_time:
            state = self.propagate(catalog_number, current_time)
            trajectory.append(state)
            current_time += time_step
        
        return trajectory
    
    def get_ground_track(
        self,
        catalog_number: int,
        start_time: datetime,
        end_time: datetime,
        time_step: timedelta
    ) -> Tuple[List[float], List[float], List[float]]:
        """
        Get ground track (lat, lon, alt) over time range
        
        Returns:
            Tuple of (latitudes, longitudes, altitudes)
        """
        sat = self.satellites[catalog_number]
        
        # Generate time array
        times = []
        current_time = start_time
        while current_time <= end_time:
            # Handle naive datetimes as UTC
            if current_time.tzinfo is None:
                t = self.ts.utc(
                    current_time.year,
                    current_time.month,
                    current_time.day,
                    current_time.hour,
                    current_time.minute,
                    current_time.second
                )
            else:
                t = self.ts.from_datetime(current_time)
            times.append(t)
            current_time += time_step
        
        # Compute ground track
        geocentric = sat.at(times)
        subpoint = wgs84.subpoint(geocentric)
        
        return (
            subpoint.latitude.degrees.tolist(),
            subpoint.longitude.degrees.tolist(),
            subpoint.elevation.m.tolist()
        )
    
    def get_orbital_period(self, catalog_number: int) -> timedelta:
        """
        Calculate orbital period from mean motion
        
        Args:
            catalog_number: NORAD catalog number
        
        Returns:
            Orbital period as timedelta
        """
        sat = self.satellites[catalog_number]
        # Mean motion is in revolutions per day
        mean_motion = sat.model.no_kozai * 720.0 / np.pi  # Convert to rev/day
        period_minutes = 1440.0 / mean_motion  # Minutes per revolution
        
        return timedelta(minutes=period_minutes)
