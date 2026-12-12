import math
from dataclasses import dataclass
import random

from shapely.geometry import Point, Polygon


SQ_METERS_PER_HECTARE = 10_000.0
ACRES_PER_HECTARE = 2.47105381


@dataclass(frozen=True)
class PolygonMetrics:
    coordinates: list[list[float]]
    centroid_lat: float
    centroid_lon: float
    area_hectares: float
    area_acres: float


def validate_and_measure_polygon(coordinates: list[list[float]]) -> PolygonMetrics:
    """Validate a [lon, lat] polygon ring and compute centroid + area in ha/acres."""
    if len(coordinates) < 3:
        raise ValueError("Plot boundary must have at least 3 coordinates.")

    ring = [list(pt[:2]) for pt in coordinates]
    if ring[0] != ring[-1]:
        ring.append(ring[0])

    poly = Polygon(ring)
    if not poly.is_valid or poly.area <= 0:
        raise ValueError("Plot boundary polygon is invalid or self-intersecting.")

    centroid = poly.centroid
    centroid_lon = float(centroid.x)
    centroid_lat = float(centroid.y)

    # Local equirectangular projection in meters for accurate farm-scale area
    meters_per_deg_lat = 111_320.0
    meters_per_deg_lon = 111_320.0 * math.cos(math.radians(centroid_lat))
    projected = Polygon([(lon * meters_per_deg_lon, lat * meters_per_deg_lat) for lon, lat in ring])

    area_ha = round(projected.area / SQ_METERS_PER_HECTARE, 4)
    area_acres = round(area_ha * ACRES_PER_HECTARE, 4)
    if area_ha <= 0:
        raise ValueError("Plot area must be greater than zero.")

    return PolygonMetrics(
        coordinates=ring,
        centroid_lat=round(centroid_lat, 6),
        centroid_lon=round(centroid_lon, 6),
        area_hectares=area_ha,
        area_acres=area_acres,
    )


def is_point_inside_plot(coordinates: list[list[float]], lat: float, lon: float) -> bool:
    """Return True if (lat, lon) lies inside or on the boundary of the plot polygon (G10)."""
    ring = [list(pt[:2]) for pt in coordinates]
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    poly = Polygon(ring)
    return bool(poly.covers(Point(lon, lat)))


def generate_sampling_points(
    coordinates: list[list[float]],
    pattern: str = "grid",
    spacing_m: float = 20.0,
) -> list[tuple[float, float]]:
    """Generate (lat, lon) sampling points strictly inside the plot polygon (F20)."""
    ring = [list(pt[:2]) for pt in coordinates]
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    poly = Polygon(ring)
    minx, miny, maxx, maxy = poly.bounds
    mid_lat = (miny + maxy) / 2.0

    deg_lat = spacing_m / 111_320.0
    deg_lon = spacing_m / max(1.0, 111_320.0 * math.cos(math.radians(mid_lat)))

    rows: list[list[tuple[float, float]]] = []
    lat = miny + deg_lat * 0.5
    while lat < maxy:
        row_pts: list[tuple[float, float]] = []
        lon = minx + deg_lon * 0.5
        while lon < maxx:
            if poly.contains(Point(lon, lat)):
                row_pts.append((round(lat, 6), round(lon, 6)))
            lon += deg_lon
        if row_pts:
            rows.append(row_pts)
        lat += deg_lat

    if not rows:
        c = poly.centroid
        return [(round(float(c.y), 6), round(float(c.x), 6))]

    ordered: list[tuple[float, float]] = []
    for idx, row_pts in enumerate(rows):
        if pattern == "zigzag" and idx % 2 == 1:
            ordered.extend(reversed(row_pts))
        else:
            ordered.extend(row_pts)
    return ordered


def generate_free_roam_points(
    coordinates: list[list[float]],
    num_points: int = 16,
) -> list[tuple[float, float]]:
    """Generate a free-roaming exploration path inside the plot polygon starting near the corner."""
    ring = [list(pt[:2]) for pt in coordinates]
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    poly = Polygon(ring)
    minx, miny, maxx, maxy = poly.bounds

    rng = random.Random()
    # Start near the first corner (slightly inset inside the polygon)
    c = poly.centroid
    start_lon = ring[0][0] + (float(c.x) - ring[0][0]) * 0.15
    start_lat = ring[0][1] + (float(c.y) - ring[0][1]) * 0.15
    points: list[tuple[float, float]] = [(round(start_lat, 6), round(start_lon, 6))]

    attempts = 0
    while len(points) < num_points and attempts < num_points * 20:
        attempts += 1
        lon = rng.uniform(minx, maxx)
        lat = rng.uniform(miny, maxy)
        if poly.contains(Point(lon, lat)):
            points.append((round(lat, 6), round(lon, 6)))

    return points


def compute_idw_soil_map(
    coordinates: list[list[float]],
    samples: list[tuple[float, float, float]],
    grid_size: int = 8,
) -> list[dict]:
    """Interpolate (lat, lon, value) samples via IDW on a grid clipped to the plot polygon (F21)."""
    if len(samples) < 3:
        return []

    ring = [list(pt[:2]) for pt in coordinates]
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    poly = Polygon(ring)
    minx, miny, maxx, maxy = poly.bounds

    raw_cells: list[dict] = []
    for r in range(grid_size):
        lat = miny + (maxy - miny) * (r + 0.5) / grid_size
        for c in range(grid_size):
            lon = minx + (maxx - minx) * (c + 0.5) / grid_size
            if not poly.contains(Point(lon, lat)):
                continue

            num = 0.0
            den = 0.0
            exact: float | None = None
            for s_lat, s_lon, s_val in samples:
                dist_sq = (lat - s_lat) ** 2 + (lon - s_lon) ** 2
                if dist_sq < 1e-12:
                    exact = s_val
                    break
                w = 1.0 / dist_sq
                num += w * s_val
                den += w

            val = exact if exact is not None else (num / den)
            raw_cells.append({"latitude": round(lat, 6), "longitude": round(lon, 6), "value": round(val, 2)})

    if not raw_cells:
        return []

    vals = [cell["value"] for cell in raw_cells]
    vmin, vmax = min(vals), max(vals)
    span = max(0.01, vmax - vmin)
    for cell in raw_cells:
        ratio = (cell["value"] - vmin) / span
        if ratio < 0.33:
            cell["zone"] = "low"
        elif ratio < 0.67:
            cell["zone"] = "medium"
        else:
            cell["zone"] = "high"
    return raw_cells
