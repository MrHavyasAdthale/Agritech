"""Live GPS + OSM-synced 3D MuJoCo simulation for the Flutter Robot Tracking view."""

import json
import math
from pathlib import Path
import random
import struct
import sys
import threading
import time
import urllib.parse
import urllib.request

from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

router = APIRouter(prefix="/api/rover/sim3d", tags=["rover-3d-stream"])


class SimConfigureIn(BaseModel):
    plot_name: str = "My Field"
    coordinates: list[list[float]]  # [[lon, lat], ...]


def _rgb_to_bmp_bytes(rgb) -> bytes:
    """Encode an HxWx3 uint8 RGB numpy array to 24-bit BMP bytes in <1ms."""
    height, width, _ = rgb.shape
    bgr_flipped = rgb[::-1, :, ::-1]
    row_bytes = width * 3
    pad = (4 - (row_bytes % 4)) % 4
    if pad:
        import numpy as np

        bgr_flipped = np.pad(bgr_flipped, ((0, 0), (0, pad), (0, 0)), mode="constant")
    pixel_data = bgr_flipped.tobytes()
    file_size = 54 + len(pixel_data)
    header = struct.pack(
        "<2sIHHI IIIHHIIIIII",
        b"BM",
        file_size,
        0,
        0,
        54,
        40,
        width,
        height,
        1,
        24,
        0,
        len(pixel_data),
        2835,
        2835,
        0,
        0,
    )
    return header + pixel_data


def _gps_to_local_xy(coordinates: list[list[float]]) -> tuple[float, float, float, list[tuple[float, float]]]:
    """Convert [[lon, lat], ...] to local meters centered at (0, 0)."""
    if len(coordinates) < 3:
        return 16.5065, 80.6480, 1.0, [(-6.0, -5.0), (6.0, -5.0), (6.0, 5.0), (-6.0, 5.0)]

    c_lon = sum(c[0] for c in coordinates) / len(coordinates)
    c_lat = sum(c[1] for c in coordinates) / len(coordinates)
    m_per_lon = 111320.0 * max(0.2, math.cos(math.radians(c_lat)))
    m_per_lat = 111320.0

    raw_xy = [((c[0] - c_lon) * m_per_lon, (c[1] - c_lat) * m_per_lat) for c in coordinates]
    max_r = max(math.hypot(x, y) for x, y in raw_xy) or 1.0
    scale = 1.0 if max_r <= 18.0 else (15.0 / max_r)
    scaled_xy = [(x * scale, y * scale) for x, y in raw_xy]
    return c_lat, c_lon, scale, scaled_xy


def _point_in_poly(px: float, py: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def _fetch_osm_context(c_lat: float, c_lon: float, scale: float) -> dict:
    """Fetch real surrounding buildings, roads, trees, water, and places from OpenStreetMap Map API v0.6."""
    m_per_lon = 111320.0 * max(0.2, math.cos(math.radians(c_lat)))
    half_deg = 0.0012
    w, s, e, n = c_lon - half_deg, c_lat - half_deg, c_lon + half_deg, c_lat + half_deg

    buildings = []
    roads = []
    trees = []
    water = []
    landuse = []
    places: list[str] = []
    try:
        url = f"https://api.openstreetmap.org/api/0.6/map.json?bbox={w:.6f},{s:.6f},{e:.6f},{n:.6f}"
        req = urllib.request.Request(url, headers={"User-Agent": "AgriSense-3DSim/1.0"})
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        node_coords: dict[int, tuple[float, float]] = {}
        elements = payload.get("elements", [])
        for el in elements:
            if el.get("type") == "node":
                nid = el.get("id")
                if nid is not None:
                    node_coords[int(nid)] = (float(el["lon"]), float(el["lat"]))
                tags = el.get("tags", {})
                name = tags.get("name")
                if name and name not in places and len(places) < 15:
                    places.append(str(name))
                if tags.get("natural") == "tree":
                    tx = (float(el["lon"]) - c_lon) * m_per_lon * scale
                    ty = (float(el["lat"]) - c_lat) * 111320.0 * scale
                    trees.append((tx, ty))

        for el in elements:
            if el.get("type") != "way":
                continue
            tags = el.get("tags", {})
            name = tags.get("name")
            if name and name not in places and len(places) < 15:
                places.append(str(name))
            nids = el.get("nodes", [])
            pts = []
            for nid in nids:
                ll = node_coords.get(int(nid))
                if ll is not None:
                    pts.append(((ll[0] - c_lon) * m_per_lon * scale, (ll[1] - c_lat) * 111320.0 * scale))
            if len(pts) < 2:
                continue
            if "building" in tags and len(pts) >= 3:
                levels = 2.0
                try:
                    levels = float(tags.get("building:levels", 2))
                except Exception:
                    levels = 2.0
                buildings.append((pts, max(3.5, min(14.0, levels * 3.0))))
            elif "highway" in tags:
                roads.append((pts, str(tags.get("highway", "residential"))))
            elif tags.get("natural") == "water" and len(pts) >= 3:
                water.append(pts)
            elif ("landuse" in tags or "leisure" in tags) and len(pts) >= 3:
                landuse.append(pts)
    except Exception:
        pass
    return {
        "buildings": buildings,
        "roads": roads,
        "trees": trees,
        "water": water,
        "landuse": landuse,
        "places": places,
    }


def _fetch_satellite_ground_rgb(c_lat: float, c_lon: float, scale: float, ground_half_m: float = 48.0) -> bytes | None:
    """Fetch and stitch real-world satellite tiles centered on (c_lat, c_lon) for 3D ground texturing."""
    try:
        from io import BytesIO
        import numpy as np
        from PIL import Image

        z = 18
        n = 1 << z
        lat_rad = math.radians(c_lat)
        x_tile_f = (c_lon + 180.0) / 360.0 * n
        y_tile_f = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n

        # Real meters per pixel at zoom 18
        m_per_px = 156543.03392 * max(0.2, math.cos(lat_rad)) / n
        half_px = int(round((ground_half_m / max(0.1, scale)) / m_per_px))
        half_px = max(64, min(384, half_px))

        cx_px = x_tile_f * 256.0
        cy_px = y_tile_f * 256.0
        tx0 = int(math.floor((cx_px - half_px) / 256.0))
        tx1 = int(math.floor((cx_px + half_px) / 256.0))
        ty0 = int(math.floor((cy_px - half_px) / 256.0))
        ty1 = int(math.floor((cy_px + half_px) / 256.0))

        canvas = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
        fetched_any = False
        for tx in range(tx0, tx1 + 1):
            for ty in range(ty0, ty1 + 1):
                for tmpl in (
                    f"https://mt1.google.com/vt/lyrs=s&x={tx}&y={ty}&z={z}",
                    f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{ty}/{tx}",
                ):
                    try:
                        req = urllib.request.Request(tmpl, headers={"User-Agent": "AgriSense-3DSim/1.0"})
                        with urllib.request.urlopen(req, timeout=4.0) as resp:
                            tile_img = Image.open(BytesIO(resp.read())).convert("RGB")
                        canvas.paste(tile_img, ((tx - tx0) * 256, (ty - ty0) * 256))
                        fetched_any = True
                        break
                    except Exception:
                        continue
        if not fetched_any:
            return None

        local_cx = cx_px - tx0 * 256.0
        local_cy = cy_px - ty0 * 256.0
        crop_box = (
            int(round(local_cx - half_px)),
            int(round(local_cy - half_px)),
            int(round(local_cx + half_px)),
            int(round(local_cy + half_px)),
        )
        cropped = canvas.crop(crop_box).resize((512, 512), Image.Resampling.BILINEAR)
        arr = np.flipud(np.asarray(cropped, dtype=np.uint8))
        return arr.tobytes()
    except Exception:
        return None


def _oriented_building_params(b_pts: list[tuple[float, float]]) -> tuple[float, float, float, float, float]:
    """Compute oriented bounding box (cx, cy, half_w, half_h, yaw) from building polygon."""
    best_len = -1.0
    yaw = 0.0
    for i in range(len(b_pts)):
        x1, y1 = b_pts[i]
        x2, y2 = b_pts[(i + 1) % len(b_pts)]
        d = math.hypot(x2 - x1, y2 - y1)
        if d > best_len:
            best_len = d
            yaw = math.atan2(y2 - y1, x2 - x1)
    c, s = math.cos(-yaw), math.sin(-yaw)
    rot = [(x * c - y * s, x * s + y * c) for x, y in b_pts]
    u_min, u_max = min(p[0] for p in rot), max(p[0] for p in rot)
    v_min, v_max = min(p[1] for p in rot), max(p[1] for p in rot)
    cu, cv = (u_min + u_max) / 2.0, (v_min + v_max) / 2.0
    c2, s2 = math.cos(yaw), math.sin(yaw)
    cx = cu * c2 - cv * s2
    cy = cu * s2 + cv * c2
    return cx, cy, max(0.8, (u_max - u_min) / 2.0), max(0.8, (v_max - v_min) / 2.0), yaw


def _build_gps_field_spec(poly_xy: list[tuple[float, float]], osm: dict, sat_rgb: bytes | None = None):
    import mujoco
    from simulators.mujoco_rover_common import attach_4wd_rover

    spec = mujoco.MjSpec()
    spec.modelname = "gps_osm_field_rover"
    spec.option.timestep = 0.002
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST

    spec.worldbody.add_light(
        pos=[6, -8, 22],
        dir=[-0.2, 0.25, -1.0],
        diffuse=[0.68, 0.68, 0.64],
        ambient=[0.30, 0.30, 0.28],
        specular=[0.05, 0.05, 0.05],
    )
    spec.add_texture(
        name="sky_grad",
        type=mujoco.mjtTexture.mjTEXTURE_SKYBOX,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
        rgb1=[0.42, 0.68, 0.90],
        rgb2=[0.80, 0.88, 0.95],
        width=256,
        height=256,
    )

    if sat_rgb is not None:
        sat_tex = spec.add_texture(
            name="sat_ground_tex",
            type=mujoco.mjtTexture.mjTEXTURE_2D,
            width=512,
            height=512,
            nchannel=3,
        )
        sat_tex.data = sat_rgb
        sat_mat = spec.add_material(name="sat_ground_mat")
        sat_mat.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "sat_ground_tex"
        spec.worldbody.add_geom(
            name="earth_ground",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[0.0, 0.0, -0.02],
            size=[48.0, 48.0, 0.02],
            material="sat_ground_mat",
            friction=[0.95, 0.005, 0.0001],
        )
    else:
        spec.worldbody.add_geom(
            name="earth_ground",
            type=mujoco.mjtGeom.mjGEOM_PLANE,
            size=[60, 60, 0.1],
            rgba=[0.34, 0.29, 0.23, 1.0],
            friction=[0.95, 0.005, 0.0001],
        )

    # Render real surrounding landuse / parks / water from OSM
    for l_idx, l_pts in enumerate(osm.get("landuse", [])[:15]):
        lx_min, lx_max = min(p[0] for p in l_pts), max(p[0] for p in l_pts)
        ly_min, ly_max = min(p[1] for p in l_pts), max(p[1] for p in l_pts)
        cx, cy = (lx_min + lx_max) / 2.0, (ly_min + ly_max) / 2.0
        if max(abs(cx), abs(cy)) > 48.0:
            continue
        spec.worldbody.add_geom(
            name=f"osm_landuse_{l_idx}",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[cx, cy, 0.001],
            size=[max(0.8, (lx_max - lx_min) / 2.0), max(0.8, (ly_max - ly_min) / 2.0), 0.001],
            contype=0,
            conaffinity=0,
            rgba=[0.26, 0.44, 0.22, 1.0],
        )

    for w_idx, w_pts in enumerate(osm.get("water", [])[:10]):
        wx_min, wx_max = min(p[0] for p in w_pts), max(p[0] for p in w_pts)
        wy_min, wy_max = min(p[1] for p in w_pts), max(p[1] for p in w_pts)
        cx, cy = (wx_min + wx_max) / 2.0, (wy_min + wy_max) / 2.0
        if max(abs(cx), abs(cy)) > 48.0:
            continue
        spec.worldbody.add_geom(
            name=f"osm_water_{w_idx}",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[cx, cy, 0.002],
            size=[max(0.8, (wx_max - wx_min) / 2.0), max(0.8, (wy_max - wy_min) / 2.0), 0.002],
            contype=0,
            conaffinity=0,
            rgba=[0.18, 0.48, 0.78, 1.0],
        )

    # Render real surrounding roads/streets from OSM with Apple Maps-style lane markings
    road_idx = 0
    road_segments: list[tuple[float, float, float, float, float]] = []
    for r_item in osm.get("roads", [])[:30]:
        r_pts, r_kind = r_item if isinstance(r_item, tuple) else (r_item, "residential")
        half_w = 2.1 if r_kind in ("primary", "secondary", "trunk") else (1.5 if r_kind in ("tertiary", "residential") else 0.9)
        for i in range(len(r_pts) - 1):
            x1, y1 = r_pts[i]
            x2, y2 = r_pts[i + 1]
            if max(abs(x1), abs(y1), abs(x2), abs(y2)) > 48.0:
                continue
            seg_len = math.hypot(x2 - x1, y2 - y1)
            mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            half_len = max(0.2, seg_len / 2.0)
            yaw = math.atan2(y2 - y1, x2 - x1)
            quat = [math.cos(yaw / 2.0), 0.0, 0.0, math.sin(yaw / 2.0)]
            spec.worldbody.add_geom(
                name=f"road_{road_idx}",
                type=mujoco.mjtGeom.mjGEOM_BOX,
                pos=[mx, my, 0.004],
                quat=quat,
                size=[half_len, half_w, 0.003],
                contype=0,
                conaffinity=0,
                rgba=[0.20, 0.22, 0.25, 1.0],
            )
            if half_w >= 1.4 and seg_len >= 2.5:
                spec.worldbody.add_geom(
                    name=f"road_line_{road_idx}",
                    type=mujoco.mjtGeom.mjGEOM_BOX,
                    pos=[mx, my, 0.008],
                    quat=quat,
                    size=[half_len * 0.85, 0.06, 0.002],
                    contype=0,
                    conaffinity=0,
                    rgba=[0.92, 0.92, 0.88, 0.85],
                )
                if not _point_in_poly(mx, my, poly_xy) and len(road_segments) < 10:
                    road_segments.append((x1, y1, x2, y2, yaw))
            road_idx += 1

    # Spawn Apple Maps 3D-style vehicles on real surrounding OSM roads
    veh_colors = (
        [0.88, 0.88, 0.90, 1.0],
        [0.18, 0.42, 0.78, 1.0],
        [0.78, 0.22, 0.20, 1.0],
        [0.24, 0.26, 0.30, 1.0],
        [0.85, 0.68, 0.22, 1.0],
    )
    vehicle_tracks: list[dict] = []
    for v_idx, (vx1, vy1, vx2, vy2, vyaw) in enumerate(road_segments):
        mx, my = (vx1 + vx2) / 2.0, (vy1 + vy2) / 2.0
        vquat = [math.cos(vyaw / 2.0), 0.0, 0.0, math.sin(vyaw / 2.0)]
        vbody = spec.worldbody.add_body(name=f"road_veh_{v_idx}", mocap=True, pos=[mx, my, 0.02], quat=vquat)
        vbody.add_geom(
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[0.0, 0.0, 0.22],
            size=[0.95, 0.46, 0.16],
            contype=0,
            conaffinity=0,
            rgba=veh_colors[v_idx % len(veh_colors)],
        )
        vbody.add_geom(
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[-0.06, 0.0, 0.46],
            size=[0.50, 0.40, 0.13],
            contype=0,
            conaffinity=0,
            rgba=[0.18, 0.22, 0.28, 1.0],
        )
        for wx, wy in ((0.55, 0.44), (0.55, -0.44), (-0.55, 0.44), (-0.55, -0.44)):
            vbody.add_geom(
                type=mujoco.mjtGeom.mjGEOM_CYLINDER,
                pos=[wx, wy, 0.12],
                quat=[0.7071, 0.7071, 0.0, 0.0],
                size=[0.14, 0.07, 0.0],
                contype=0,
                conaffinity=0,
                rgba=[0.10, 0.10, 0.11, 1.0],
            )
        vehicle_tracks.append(
            {
                "body_name": f"road_veh_{v_idx}",
                "x1": vx1,
                "y1": vy1,
                "x2": vx2,
                "y2": vy2,
                "yaw": vyaw,
                "phase": (v_idx * 0.23) % 1.0,
            }
        )

    # Render real surrounding & inside-plot oriented 3D buildings + roofs from OSM
    scene_objects: list[dict] = []
    facade_palette = (
        [0.86, 0.83, 0.78, 1.0],
        [0.78, 0.76, 0.74, 1.0],
        [0.82, 0.72, 0.64, 1.0],
        [0.74, 0.78, 0.82, 1.0],
    )
    for b_idx, (b_pts, b_height) in enumerate(osm.get("buildings", [])[:60]):
        cx, cy, sx, sy, byaw = _oriented_building_params(b_pts)
        if max(abs(cx), abs(cy)) > 45.0:
            continue
        # Keep rover spawn (0, 0) clear if a building covers it directly
        if abs(cx) < sx + 0.9 and abs(cy) < sy + 0.9:
            continue
        inside = _point_in_poly(cx, cy, poly_xy)
        bquat = [math.cos(byaw / 2.0), 0.0, 0.0, math.sin(byaw / 2.0)]
        spec.worldbody.add_geom(
            name=f"osm_bldg_{b_idx}",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[cx, cy, b_height / 2.0],
            quat=bquat,
            size=[sx, sy, b_height / 2.0],
            rgba=facade_palette[b_idx % len(facade_palette)],
        )
        spec.worldbody.add_geom(
            name=f"osm_roof_{b_idx}",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[cx, cy, b_height + 0.14],
            quat=bquat,
            size=[sx + 0.08, sy + 0.08, 0.14],
            contype=0,
            conaffinity=0,
            rgba=[0.46, 0.36, 0.32, 1.0],
        )
        scene_objects.append({"kind": "building", "label": "Building", "x": cx, "y": cy, "inside_plot": inside})

    # Render real trees from OSM + satellite-detected trees & structures inside the place
    for t_idx, (tx, ty) in enumerate(osm.get("trees", [])[:30]):
        if max(abs(tx), abs(ty)) > 45.0 or math.hypot(tx, ty) < 1.5:
            continue
        spec.worldbody.add_geom(
            name=f"osm_tree_trunk_{t_idx}",
            type=mujoco.mjtGeom.mjGEOM_CYLINDER,
            pos=[tx, ty, 1.1],
            size=[0.16, 1.1, 0.0],
            rgba=[0.42, 0.34, 0.26, 1.0],
        )
        spec.worldbody.add_geom(
            name=f"osm_tree_crown_{t_idx}",
            type=mujoco.mjtGeom.mjGEOM_SPHERE,
            pos=[tx, ty, 2.5],
            size=[0.95, 0.0, 0.0],
            contype=0,
            conaffinity=0,
            rgba=[0.18, 0.48, 0.18, 1.0],
        )
        scene_objects.append({"kind": "tree", "label": "OSM Tree", "x": tx, "y": ty, "inside_plot": _point_in_poly(tx, ty, poly_xy)})

    # High-resolution green field tiles matching the exact GPS polygon shape
    xs = [p[0] for p in poly_xy]
    ys = [p[1] for p in poly_xy]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    nx, ny = 18, 18
    dx = (max_x - min_x) / nx
    dy = (max_y - min_y) / ny
    tile_idx = 0
    for ix in range(nx):
        for iy in range(ny):
            tx = min_x + (ix + 0.5) * dx
            ty = min_y + (iy + 0.5) * dy
            if _point_in_poly(tx, ty, poly_xy):
                shade = 0.50 if (iy % 2 == 0) else 0.44
                spec.worldbody.add_geom(
                    name=f"field_tile_{tile_idx}",
                    type=mujoco.mjtGeom.mjGEOM_BOX,
                    pos=[tx, ty, 0.004],
                    size=[dx * 0.52, dy * 0.52, 0.004],
                    contype=0,
                    conaffinity=0,
                    rgba=[0.24, shade, 0.18, 0.32 if sat_rgb is not None else 1.0],
                )
                tile_idx += 1

    # Crisp perimeter boundary along the exact user-marked polygon edges
    for i in range(len(poly_xy)):
        x1, y1 = poly_xy[i]
        x2, y2 = poly_xy[(i + 1) % len(poly_xy)]
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        half_len = math.hypot(x2 - x1, y2 - y1) / 2.0
        yaw = math.atan2(y2 - y1, x2 - x1)
        quat = [math.cos(yaw / 2.0), 0.0, 0.0, math.sin(yaw / 2.0)]
        spec.worldbody.add_geom(
            name=f"border_{i}",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[mx, my, 0.09],
            quat=quat,
            size=[max(0.1, half_len), 0.10, 0.09],
            rgba=[0.55, 0.82, 0.30, 1.0],
        )

    attach_4wd_rover(spec, pos=[0.0, 0.0, 0.14], quat=[0.9239, 0.0, 0.0, 0.3827])
    return spec, scene_objects, vehicle_tracks


class _PolygonFreeRoam:
    """Accurate polygon-contained free-roam rover controller."""

    def __init__(self, poly_xy: list[tuple[float, float]]) -> None:
        self._poly = poly_xy
        self._rng = random.Random(7)
        self._stop_steps = 0
        self._turning = False
        self._turn_steps = 0
        self._turn_dir = 1.0
        self._wander_bias = 0.0
        self._wander_timer = 0
        self._initialized = False

    @staticmethod
    def _clear(v: float) -> float:
        return 20.0 if v < 0 else v

    def step(self, data) -> tuple[str, float, float]:
        from simulators.mujoco_rover_common import apply_smooth_ctrl, quat_to_yaw

        dl = float(data.sensor("us_left").data[0])
        dc = float(data.sensor("us_center").data[0])
        dr = float(data.sensor("us_right").data[0])
        dld = float(data.sensor("us_left_diag").data[0])
        drd = float(data.sensor("us_right_diag").data[0])

        if not self._initialized:
            self._initialized = True
            if dl == 0.0 and dc == 0.0 and dr == 0.0:
                apply_smooth_ctrl(data, 4.0, 4.0, max_delta=0.2)
                return "STARTING", 99.0, 99.0

        front_min = min(self._clear(dl), self._clear(dc), self._clear(dr))
        diag_min = min(self._clear(dld), self._clear(drd))

        if (front_min < 0.38 or diag_min < 0.26) and self._stop_steps == 0 and not self._turning:
            left_space = min(self._clear(dl), self._clear(dld))
            right_space = min(self._clear(dr), self._clear(drd))
            self._turn_dir = -1.0 if left_space >= right_space else 1.0
            self._stop_steps = 30
            self._turning = True
            self._turn_steps = 0

        if self._stop_steps > 0:
            self._stop_steps -= 1
            apply_smooth_ctrl(data, 0.0, 0.0, max_delta=0.35)
            return "STOPPED (BORDER)", front_min, diag_min

        if self._turning:
            self._turn_steps += 1
            if (self._turn_steps >= 160 and front_min > 0.85 and diag_min > 0.50) or self._turn_steps > 850:
                self._turning = False
                self._wander_bias = 0.0
            else:
                apply_smooth_ctrl(data, 5.5 * self._turn_dir, -5.5 * self._turn_dir, max_delta=0.22)
                return f"TURNING {'LEFT' if self._turn_dir < 0 else 'RIGHT'}", front_min, diag_min

        # Exact polygon containment check
        pos = data.sensor("gps_pos").data
        yaw = quat_to_yaw(data.sensor("gps_quat").data)
        px, py = float(pos[0]), float(pos[1])
        if not _point_in_poly(px, py, self._poly):
            desired_yaw = math.atan2(-py, -px)
            err = (desired_yaw - yaw + math.pi) % (2 * math.pi) - math.pi
            turn = max(-3.5, min(3.5, 2.5 * err))
            apply_smooth_ctrl(data, 6.2 - turn, 6.2 + turn, max_delta=0.14)
            return "RETURNING TO PLOT", front_min, diag_min

        self._wander_timer += 1
        if self._wander_timer > 650:
            self._wander_bias = self._rng.uniform(-0.85, 0.85)
            self._wander_timer = 0

        apply_smooth_ctrl(data, 6.8 - self._wander_bias, 6.8 + self._wander_bias, max_delta=0.14)
        return "SCOUTING FIELD", front_min, diag_min


class _MuJoCoStreamRunner:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started = False
        self._latest_bmp: bytes | None = None
        self._coords: list[list[float]] = [
            [80.6474, 16.5059],
            [80.6486, 16.5059],
            [80.6486, 16.5071],
            [80.6474, 16.5071],
        ]
        self._plot_name: str = "Configured Field"
        self._needs_rebuild: bool = False
        self._state: dict = {
            "x": 0.0,
            "y": 0.0,
            "lat": 16.5065,
            "lon": 80.6480,
            "state": "STARTING",
            "us_left": 99.0,
            "us_right": 99.0,
        }
        self.azimuth: float = -90.0
        self.elevation: float = -42.0
        self.distance: float = 22.0
        self.follow_rover: bool = False

    def configure(self, coordinates: list[list[float]], plot_name: str) -> None:
        self.ensure_started()
        with self._lock:
            self._coords = coordinates
            self._plot_name = plot_name
            self._needs_rebuild = True

    def ensure_started(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
        t = threading.Thread(target=self._run_loop, daemon=True)
        t.start()

    @staticmethod
    def _load_saved_plot_coords() -> tuple[list[list[float]], str] | None:
        try:
            from app.core.database import SessionLocal
            from app.models.entities import Plot, User

            with SessionLocal() as db:
                user = db.query(User).filter(User.configured_plot_id.is_not(None)).first()
                plot = None
                if user and user.configured_plot_id:
                    plot = db.query(Plot).filter(Plot.id == user.configured_plot_id).first()
                if plot is None:
                    plot = db.query(Plot).order_by(Plot.created_at.asc()).first()
                if plot is not None and plot.boundary_coordinates:
                    return list(plot.boundary_coordinates[0]), str(plot.name)
        except Exception:
            pass
        return None

    def _run_loop(self) -> None:
        import mujoco
        from simulators.mujoco_photo_courtyard_sim import FreeRoamController, build_courtyard_spec

        saved = self._load_saved_plot_coords()
        with self._lock:
            if saved is not None and not self._needs_rebuild:
                self._coords, self._plot_name = saved
            coords = list(self._coords)
        c_lat, c_lon, scale, _ = _gps_to_local_xy(coords)

        spec = build_courtyard_spec()
        model = spec.compile()
        data = mujoco.MjData(model)
        ctrl = FreeRoamController()
        renderer = mujoco.Renderer(model, height=270, width=420)
        cam = mujoco.MjvCamera()
        cam.type = mujoco.mjtCamera.mjCAMERA_FREE

        substeps = 8
        while True:
            t0 = time.time()
            with self._lock:
                rebuild = self._needs_rebuild
                coords = list(self._coords)
                self._needs_rebuild = False

            if rebuild:
                c_lat, c_lon, scale, _ = _gps_to_local_xy(coords)

            state_label = "FREE ROAM"
            dl = 99.0
            dr = 99.0
            for _ in range(substeps):
                state_label, dl, dr = ctrl.step(data)
                mujoco.mj_step(model, data)

            pos = data.sensor("gps_pos").data
            px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])

            m_per_lon = 111320.0 * max(0.2, math.cos(math.radians(c_lat)))
            cur_lat = c_lat + (py / scale) / 111320.0
            cur_lon = c_lon + (px / scale) / m_per_lon

            with self._lock:
                if self.follow_rover:
                    cam.lookat[:] = [px, py, max(0.22, pz + 0.12)]
                    cam.distance = max(3.5, min(14.0, self.distance * 0.45))
                else:
                    cam.lookat[:] = [0.0, 0.5, 0.4]
                    cam.distance = max(8.0, min(28.0, self.distance))
                cam.azimuth = self.azimuth
                cam.elevation = self.elevation

            renderer.update_scene(data, camera=cam)
            rgb = renderer.render()
            frame_bytes = _rgb_to_bmp_bytes(rgb)

            with self._lock:
                self._latest_bmp = frame_bytes
                self._state = {
                    "x": round(px, 2),
                    "y": round(py, 2),
                    "lat": round(cur_lat, 6),
                    "lon": round(cur_lon, 6),
                    "state": state_label,
                    "us_left": round(dl, 2),
                    "us_right": round(dr, 2),
                }

            elapsed = time.time() - t0
            sleep_s = max(0.015, 0.08 - elapsed)
            time.sleep(sleep_s)

    def get_frame(self) -> bytes | None:
        self.ensure_started()
        for _ in range(30):
            with self._lock:
                if self._latest_bmp is not None:
                    return self._latest_bmp
            time.sleep(0.05)
        return None

    def get_state(self) -> dict:
        self.ensure_started()
        with self._lock:
            return {
                **self._state,
                "azimuth": self.azimuth,
                "elevation": self.elevation,
                "distance": self.distance,
                "follow_rover": self.follow_rover,
            }


_runner = _MuJoCoStreamRunner()


def prewarm_sim_stream() -> None:
    """Start the 3D MuJoCo renderer in the background on server startup."""
    _runner.ensure_started()


@router.post("/configure")
def configure_sim_field(body: SimConfigureIn) -> dict:
    _runner.configure(body.coordinates, body.plot_name)
    return {"status": "ok", "plot_name": body.plot_name, "vertices": len(body.coordinates)}


@router.get("/frame.jpg")
def get_sim_frame() -> Response:
    frame = _runner.get_frame()
    if frame is None:
        return Response(status_code=503)
    st = _runner.get_state()
    return Response(
        content=frame,
        media_type="image/bmp",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Access-Control-Expose-Headers": "X-Sim-State, X-Sim-Lat, X-Sim-Lon",
            "X-Sim-State": f"{st['state']} | X:{st['x']}m Y:{st['y']}m | US L:{st['us_left']}m R:{st['us_right']}m",
            "X-Sim-Lat": str(st["lat"]),
            "X-Sim-Lon": str(st["lon"]),
        },
    )


@router.get("/stream")
def get_sim_mjpeg() -> StreamingResponse:
    def _gen():
        while True:
            frame = _runner.get_frame()
            if frame is not None:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/bmp\r\n\r\n" + frame + b"\r\n"
                )
            time.sleep(0.08)

    return StreamingResponse(
        _gen(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.get("/state")
def get_sim_state() -> dict:
    return _runner.get_state()


@router.post("/camera")
def update_sim_camera(
    azimuth: float | None = None,
    elevation: float | None = None,
    distance: float | None = None,
    follow_rover: bool | None = None,
) -> dict:
    _runner.ensure_started()
    with _runner._lock:
        if azimuth is not None:
            _runner.azimuth = azimuth
        if elevation is not None:
            _runner.elevation = max(-85.0, min(-8.0, elevation))
        if distance is not None:
            _runner.distance = max(4.0, min(28.0, distance))
        if follow_rover is not None:
            _runner.follow_rover = follow_rover
    return _runner.get_state()
