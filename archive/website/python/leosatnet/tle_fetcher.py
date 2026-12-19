"""
TLE Data Fetcher Module

Fetches Two-Line Element sets from public sources (Celestrak, Space-Track).
Supports caching to minimize API requests.
"""

import requests
from typing import List, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
from pathlib import Path


@dataclass
class TLE:
    """Two-Line Element set"""
    name: str
    line1: str
    line2: str
    epoch: datetime
    catalog_number: int
    
    @classmethod
    def from_lines(cls, name: str, line1: str, line2: str) -> 'TLE':
        """Parse TLE from three lines"""
        # Extract epoch from line 1
        epoch_year = int(line1[18:20])
        epoch_day = float(line1[20:32])
        
        # Convert to datetime
        year = 2000 + epoch_year if epoch_year < 57 else 1900 + epoch_year
        epoch = datetime(year, 1, 1) + timedelta(days=epoch_day - 1)
        
        # Extract catalog number
        catalog_number = int(line1[2:7])
        
        return cls(
            name=name.strip(),
            line1=line1.strip(),
            line2=line2.strip(),
            epoch=epoch,
            catalog_number=catalog_number
        )
    
    def __str__(self) -> str:
        return f"{self.name}\n{self.line1}\n{self.line2}"


class TLEFetcher:
    """Fetch TLEs from public sources with caching"""
    
    CELESTRAK_BASE = "https://celestrak.org/NORAD/elements/gp.php"
    CACHE_DIR = Path("data/tle_cache")
    CACHE_DURATION = timedelta(hours=6)  # Refresh every 6 hours
    
    def __init__(self, cache_enabled: bool = True):
        self.cache_enabled = cache_enabled
        if cache_enabled:
            self.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    
    def fetch_celestrak(self, group: str = "active") -> List[TLE]:
        """
        Fetch TLEs from Celestrak
        
        Args:
            group: Satellite group (active, starlink, gps-ops, etc.)
        
        Returns:
            List of TLE objects
        """
        cache_file = self.CACHE_DIR / f"celestrak_{group}.json"
        
        # Check cache
        if self.cache_enabled and self._is_cache_valid(cache_file):
            return self._load_from_cache(cache_file)
        
        # Fetch from API
        url = f"{self.CELESTRAK_BASE}?GROUP={group}&FORMAT=tle"
        print(f"Fetching TLEs from Celestrak: {group}")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        # Parse TLEs
        lines = response.text.strip().split('\n')
        tles = []
        for i in range(0, len(lines), 3):
            if i + 2 < len(lines):
                tle = TLE.from_lines(lines[i], lines[i+1], lines[i+2])
                tles.append(tle)
        
        print(f"Fetched {len(tles)} TLEs")
        
        # Cache results
        if self.cache_enabled:
            self._save_to_cache(cache_file, tles)
        
        return tles
    
    def fetch_by_catalog_number(self, catalog_number: int) -> Optional[TLE]:
        """Fetch single satellite TLE by NORAD catalog number"""
        url = f"{self.CELESTRAK_BASE}?CATNR={catalog_number}&FORMAT=tle"
        print(f"Fetching TLE for catalog number: {catalog_number}")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        lines = response.text.strip().split('\n')
        if len(lines) >= 3:
            return TLE.from_lines(lines[0], lines[1], lines[2])
        return None
    
    def fetch_iss(self) -> Optional[TLE]:
        """Fetch ISS TLE (catalog number 25544)"""
        return self.fetch_by_catalog_number(25544)
    
    def fetch_gps(self) -> List[TLE]:
        """Fetch GPS constellation TLEs"""
        return self.fetch_celestrak("gps-ops")
    
    def _is_cache_valid(self, cache_file: Path) -> bool:
        """Check if cache file exists and is recent"""
        if not cache_file.exists():
            return False
        
        mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
        return datetime.now() - mtime < self.CACHE_DURATION
    
    def _load_from_cache(self, cache_file: Path) -> List[TLE]:
        """Load TLEs from cache file"""
        print(f"Loading TLEs from cache: {cache_file.name}")
        with open(cache_file, 'r') as f:
            data = json.load(f)
        
        return [
            TLE(
                name=item['name'],
                line1=item['line1'],
                line2=item['line2'],
                epoch=datetime.fromisoformat(item['epoch']),
                catalog_number=item['catalog_number']
            )
            for item in data
        ]
    
    def _save_to_cache(self, cache_file: Path, tles: List[TLE]) -> None:
        """Save TLEs to cache file"""
        data = [
            {
                'name': tle.name,
                'line1': tle.line1,
                'line2': tle.line2,
                'epoch': tle.epoch.isoformat(),
                'catalog_number': tle.catalog_number
            }
            for tle in tles
        ]
        
        with open(cache_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"Cached {len(tles)} TLEs to {cache_file.name}")
