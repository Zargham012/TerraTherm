"""
FortyGuard Temperature API client — rewritten using the CONFIRMED real
endpoints and formats found at https://docs-api.fortyguard.com (verified
via screenshots of the actual docs pages on 2026-08-29).

CONFIRMED FACTS (no more guessing):
- Base URL: https://api.fortyguard.com
- Auth header: 'api-key': '<your key>'  (lowercase, no "Bearer" prefix)
- To get temperature for an AREA, you POST /v1/heatmap with a GeoJSON
  polygon (polygon_aoi) + a date_time config. This returns an activity_id
  immediately (status 200, "Heatmap Submitted Successfully").
- You then poll GET /v1/status/{activity_id} (same api-key header) until
  the response's data.status becomes "Completed". At that point,
  data.result.map_data holds the actual heatmap tiles and
  data.result.stats_data holds summary stats.
- There is NO simple "give me one point's temperature" endpoint — the API
  is area/polygon based. So instead of querying per-node like before, we
  submit ONE heatmap request covering the whole road network's bounding
  box, then look up each node's temperature from the returned tiles
  (nearest-tile match). This is also far more credit-efficient.

If no API key is configured (config.py still has the placeholder), this
client falls back to MOCK MODE — synthetic but spatially-coherent data —
so the rest of the pipeline can be built/tested without spending credits.
"""

import os
import time
import math
import random
from datetime import datetime, timezone

import requests

try:
    import config
except ImportError:
    config = None


class FortyGuardClient:
    def __init__(self, api_key: str = None, base_url: str = None,
                 mock_mode: bool = None, poll_interval: float = 2.0,
                 poll_timeout: float = 60.0):
        config_key = getattr(config, "FORTYGUARD_API_KEY", None) if config else None
        if config_key == "PUT_YOUR_KEY_HERE":
            config_key = None

        self.api_key = api_key or os.environ.get("FORTYGUARD_API_KEY") or config_key

        config_url = getattr(config, "FORTYGUARD_BASE_URL", None) if config else None
        # NOTE: the confirmed real base URL is https://api.fortyguard.com
        # (NOT dashboard-api.apps.fortyguard.com — that one is the
        # dashboard's own internal/session-based backend, not this API).
        self.base_url = (
            base_url
            or os.environ.get("FORTYGUARD_API_BASE_URL")
            or config_url
            or "https://api.fortyguard.com"
        )

        self.poll_interval = poll_interval
        self.poll_timeout = poll_timeout
        self.mock_mode = mock_mode if mock_mode is not None else (self.api_key is None)

        if self.mock_mode:
            print("[FortyGuardClient] No API key found — running in MOCK MODE. "
                  "Set FORTYGUARD_API_KEY (config.py) to use the real API.")

    def _headers(self):
        return {"api-key": self.api_key, "Content-Type": "application/json"}

    # ==================================================================
    # PUBLIC: get temperatures for a whole set of graph nodes at once
    # ==================================================================
    def get_temperatures_for_nodes(self, node_latlons: list) -> dict:
        """
        node_latlons: list of (lat, lon) tuples.
        Returns: dict mapping (lat, lon) -> {"temperature_c": .., "risk_level": ..}

        In mock mode, generates synthetic data per point (cheap, no API calls).
        In real mode, submits ONE /v1/heatmap request covering the bounding
        box of all points, polls until done, then nearest-tile-matches each
        point against the returned heatmap tiles.
        """
        if self.mock_mode:
            return {(lat, lon): self._mock_temperature(lat, lon) for lat, lon in node_latlons}
        return self._real_area_temperatures(node_latlons)

    # ==================================================================
    # REAL API — area heatmap (submit -> poll -> parse)
    # ==================================================================
    def _real_area_temperatures(self, node_latlons: list) -> dict:
        # Buffer enlarged (~1km on each side) so the requested area is
        # comfortably bigger than FortyGuard's tile resolution — a too-small
        # polygon was returning empty results (features: []).
        polygon_coords = self._bounding_polygon(node_latlons, buffer_deg=0.009)
        activity_id = self._submit_heatmap(polygon_coords)
        result = self._poll_status(activity_id)
        tiles = self._extract_tiles(result.get("map_data", {}))

        print(f"[FortyGuardClient] DEBUG: got {len(tiles)} tiles. "
        f"Temp range: min={min((t[2] for t in tiles), default='N/A')}, "
        f"max={max((t[2] for t in tiles), default='N/A')}")

        out = {}
        for lat, lon in node_latlons:
            temp = self._nearest_tile_temp(lat, lon, tiles)
            out[(lat, lon)] = {
                "temperature_c": temp,
                "risk_level": self._risk_level(temp),
            }
        return out

    @staticmethod
    def _bounding_polygon(node_latlons: list, buffer_deg: float = 0.001) -> list:
        """Returns a GeoJSON-style [[lon,lat], ...] ring covering all points, with a small buffer."""
        lats = [p[0] for p in node_latlons]
        lons = [p[1] for p in node_latlons]
        min_lat, max_lat = min(lats) - buffer_deg, max(lats) + buffer_deg
        min_lon, max_lon = min(lons) - buffer_deg, max(lons) + buffer_deg
        return [
            [min_lon, min_lat],
            [max_lon, min_lat],
            [max_lon, max_lat],
            [min_lon, max_lat],
            [min_lon, min_lat],  # close the ring
        ]

    def _submit_heatmap(self, polygon_coords: list) -> str:
        url = f"{self.base_url}/v1/heatmap"
        # TEMP DEBUG: trying a solidly historical date (well within the
        # documented 2019-onward range) instead of "a few hours ago", to
        # test whether recency was the reason map_data came back empty.
        from datetime import timedelta
        target_time = datetime(2025, 7, 15, 14, 0, tzinfo=timezone.utc)
        payload = {
            "polygon_aoi": {
                "type": "FeatureCollection",
                "features": [{
                    "type": "Feature",
                    "properties": {},
                    "geometry": {"type": "Polygon", "coordinates": [polygon_coords]},
                }],
            },
            "date_time": {
                "start_date": target_time.strftime("%Y-%m-%d"),
                "start_time": target_time.strftime("%H:%M"),
                "filter_type": 1,  # "Single Hour" — a single snapshot
            },
        }
        print(f"[FortyGuardClient] Requesting heatmap for {payload['date_time']} "
              f"over polygon bounds {polygon_coords[0]} to {polygon_coords[2]}")
        resp = requests.post(url, json=payload, headers=self._headers(), timeout=20)
        resp.raise_for_status()
        data = resp.json()
        if data.get("error"):
            raise RuntimeError(f"FortyGuard heatmap submission failed: {data}")
        return data["data"]["activity_id"]

    def _poll_status(self, activity_id: str) -> dict:
        url = f"{self.base_url}/v1/status/{activity_id}"
        elapsed = 0.0
        while elapsed < self.poll_timeout:
            resp = requests.get(url, headers=self._headers(), timeout=20)
            resp.raise_for_status()
            data = resp.json()
            status = data.get("data", {}).get("status")
            if status == "Completed":
                return data["data"]["result"]
            if status == "Failed":
                raise RuntimeError(f"FortyGuard activity {activity_id} failed: {data}")
            time.sleep(self.poll_interval)
            elapsed += self.poll_interval
        raise TimeoutError(f"FortyGuard activity {activity_id} did not complete in {self.poll_timeout}s")

    @staticmethod
    def _extract_tiles(map_data) -> list:
        """
        Best-effort parser for map_data's tile format, since FortyGuard's docs
        show an empty {} placeholder for this field. Handles the most likely
        shapes (GeoJSON FeatureCollection, or a plain 'tiles' list). If the
        real shape doesn't match, prints the raw structure so it can be fixed.

        Returns: list of (lat, lon, temperature_c) tuples.
        """
        tiles = []

        if isinstance(map_data, dict) and "features" in map_data:
            for feat in map_data["features"]:
                props = feat.get("properties", {})
                temp = None
                for key in props:
                    if "temp" in key.lower():
                        temp = props[key]
                        break
                geom = feat.get("geometry", {})
                coords = geom.get("coordinates")
                if coords and temp is not None:
                    # Handle Point [lon,lat] or Polygon [[[lon,lat],...]] (use centroid)
                    if geom.get("type") == "Point":
                        lon, lat = coords[0], coords[1]
                    else:
                        ring = coords[0] if isinstance(coords[0][0], (list, tuple)) else coords
                        lons = [c[0] for c in ring]
                        lats = [c[1] for c in ring]
                        lon, lat = sum(lons) / len(lons), sum(lats) / len(lats)
                    tiles.append((lat, lon, float(temp)))

        elif isinstance(map_data, dict) and "tiles" in map_data:
            for t in map_data["tiles"]:
                lat = t.get("latitude") or t.get("lat")
                lon = t.get("longitude") or t.get("lon") or t.get("lng")
                temp = t.get("temperature") or t.get("temperature_c") or t.get("temp")
                if lat is not None and lon is not None and temp is not None:
                    tiles.append((lat, lon, float(temp)))

        if not tiles:
            print("[FortyGuardClient] WARNING: could not parse map_data into tiles. "
                  "Raw structure (share this if temperatures look wrong):")
            print(map_data)

        return tiles

    @staticmethod
    def _nearest_tile_temp(lat: float, lon: float, tiles: list) -> float:
        if not tiles:
            return 34.0  # neutral fallback if parsing failed entirely
        best = min(tiles, key=lambda t: (t[0] - lat) ** 2 + (t[1] - lon) ** 2)
        return best[2]

    @staticmethod
    def _risk_level(temp_c: float) -> str:
        if temp_c >= 40:
            return "extreme"
        elif temp_c >= 36:
            return "high"
        elif temp_c >= 32:
            return "moderate"
        return "low"

    # ==================================================================
    # MOCK MODE — synthetic but spatially-coherent urban heat pattern
    # ==================================================================
    _REF_LAT = getattr(config, "CITY_CENTER_LAT", 33.4484) if config else 33.4484
    _REF_LON = getattr(config, "CITY_CENTER_LON", -112.0740) if config else -112.0740
    _HOT_ZONES = [(_REF_LAT + 0.0035, _REF_LON + 0.0035), (_REF_LAT - 0.003, _REF_LON + 0.002)]
    _COOL_ZONES = [(_REF_LAT - 0.0035, _REF_LON - 0.0035), (_REF_LAT + 0.002, _REF_LON - 0.003)]

    def _mock_temperature(self, lat: float, lon: float) -> dict:
        base_temp = 33.0

        def distance(a, b):
            return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)

        heat_boost = sum(7.0 * math.exp(-distance((lat, lon), z) / 0.0025) for z in self._HOT_ZONES)
        heat_reduction = sum(7.0 * math.exp(-distance((lat, lon), z) / 0.0025) for z in self._COOL_ZONES)
        temp_c = base_temp + heat_boost - heat_reduction + random.uniform(-0.3, 0.3)

        return {"temperature_c": round(temp_c, 1), "risk_level": self._risk_level(temp_c)}

    # ------------------------------------------------------------------
    # Backward-compatible single-point method (mock only — real API has
    # no single-point endpoint, so this raises in real mode).
    # ------------------------------------------------------------------
    def get_temperature(self, lat: float, lon: float) -> dict:
        if self.mock_mode:
            r = self._mock_temperature(lat, lon)
            return {"latitude": lat, "longitude": lon, **r}
        result = self.get_temperatures_for_nodes([(lat, lon)])
        r = result[(lat, lon)]
        return {"latitude": lat, "longitude": lon, **r}
