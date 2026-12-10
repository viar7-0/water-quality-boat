"""Zigzag (lawnmower / boustrophedon) survey waypoint generator."""

from dataclasses import dataclass
import math
from typing import List, Tuple

EARTH_RADIUS_M = 6371000.0


@dataclass(frozen=True)
class Waypoint:
    """Single survey waypoint in both local meters and WGS84 lat/lon."""

    index: int
    east_m: float
    north_m: float
    lat: float
    lon: float


def local_meters_to_latlon(
    origin_lat: float, origin_lon: float, east_m: float, north_m: float
) -> Tuple[float, float]:
    """Convert local (east, north) meter offsets to (lat, lon) decimal degrees."""
    lat = origin_lat + math.degrees(north_m / EARTH_RADIUS_M)
    cos_lat = max(1e-6, math.cos(math.radians(origin_lat)))
    lon = origin_lon + math.degrees(east_m / (EARTH_RADIUS_M * cos_lat))
    return lat, lon


def latlon_to_local_meters(
    origin_lat: float, origin_lon: float, lat: float, lon: float
) -> Tuple[float, float]:
    """Convert (lat, lon) decimal degrees to local (east_m, north_m) offsets."""
    north_m = math.radians(lat - origin_lat) * EARTH_RADIUS_M
    cos_lat = max(1e-6, math.cos(math.radians(origin_lat)))
    east_m = math.radians(lon - origin_lon) * EARTH_RADIUS_M * cos_lat
    return east_m, north_m


def generate_zigzag_waypoints(
    origin_lat: float = 12.971600,
    origin_lon: float = 77.594600,
    width_m: float = 100.0,
    height_m: float = 80.0,
    lane_spacing_m: float = 20.0,
    margin_m: float = 0.0,
) -> List[Waypoint]:
    """Generate a boustrophedon (zigzag) coverage path over a rectangular area.

    Args:
        origin_lat: Southwest corner latitude in decimal degrees.
        origin_lon: Southwest corner longitude in decimal degrees.
        width_m: East-West extent of the survey box in meters.
        height_m: North-South extent of the survey box in meters.
        lane_spacing_m: Distance between parallel survey transects in meters.
        margin_m: Optional inset margin from the box boundary in meters.

    Returns:
        Ordered list of Waypoint objects covering the survey area.
    """
    if width_m <= 2 * margin_m or height_m <= 2 * margin_m:
        raise ValueError("Survey dimensions must exceed 2 * margin_m")
    if lane_spacing_m <= 0:
        raise ValueError("lane_spacing_m must be positive")

    x_min = margin_m
    x_max = width_m - margin_m
    y_min = margin_m
    y_max = height_m - margin_m

    lanes: List[float] = []
    y = y_min
    while y <= y_max + 1e-6:
        lanes.append(min(y, y_max))
        y += lane_spacing_m
    if abs(lanes[-1] - y_max) > 1.0:
        lanes.append(y_max)

    waypoints: List[Waypoint] = []
    idx = 0
    for lane_idx, north in enumerate(lanes):
        pair = (x_min, x_max) if lane_idx % 2 == 0 else (x_max, x_min)
        for east in pair:
            lat, lon = local_meters_to_latlon(origin_lat, origin_lon, east, north)
            waypoints.append(
                Waypoint(
                    index=idx,
                    east_m=round(east, 3),
                    north_m=round(north, 3),
                    lat=round(lat, 7),
                    lon=round(lon, 7),
                )
            )
            idx += 1

    return waypoints


if __name__ == "__main__":
    wps = generate_zigzag_waypoints()
    print(f"Generated {len(wps)} zigzag waypoints:")
    for wp in wps:
        print(f"  WP{wp.index:02d}: E={wp.east_m:6.1f}m N={wp.north_m:6.1f}m -> ({wp.lat:.6f}, {wp.lon:.6f})")
