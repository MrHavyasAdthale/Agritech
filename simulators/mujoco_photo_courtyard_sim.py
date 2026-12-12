"""3D MuJoCo Virtual Twin Combining All 8 Courtyard Photos (PSCMR CET Quadrangle).

Combines:
- 3-story surrounding college building with light-blue structural pillars & balcony railings
- Outer shrub perimeter, sandy walkway path, and hexagonal red-brick-edged inner lawn
- Monument zone: black pedestal with golden bust, flanking hedges, Traveler's Palm, circular ring,
  and topiary shrub letters ("PSCMR" & "CET")
- Garden lawn zone: central circular hedge bed around a palm tree, lush grass, stepping stones
- 14 tall royal palm trees with whitewashed lower trunks
- 4WD Rover with spring-damper shock absorbers roaming freely across the courtyard with
  15 cm HC-SR04 obstacle stop-and-turn avoidance.
"""

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import random
import sys
import threading
import time
import urllib.request

import mujoco

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simulators.mujoco_rover_common import SmoothRoverController, attach_4wd_rover  # noqa: E402


def build_courtyard_spec() -> mujoco.MjSpec:
    spec = mujoco.MjSpec()
    spec.modelname = "combined_pscmr_courtyard_rover"
    spec.option.timestep = 0.002
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST

    # Balanced natural daylight (clean colors, no harsh white glare)
    spec.worldbody.add_light(
        pos=[4, -6, 18],
        dir=[-0.2, 0.3, -1.0],
        diffuse=[0.68, 0.68, 0.64],
        ambient=[0.30, 0.30, 0.28],
        specular=[0.05, 0.05, 0.05],
    )
    spec.worldbody.add_light(pos=[-6, 6, 12], dir=[0.3, -0.3, -0.9], diffuse=[0.30, 0.32, 0.34])

    # Skybox gradient texture for clean outdoor 3D depth
    spec.add_texture(
        name="sky_grad",
        type=mujoco.mjtTexture.mjTEXTURE_SKYBOX,
        builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT,
        rgb1=[0.42, 0.68, 0.90],
        rgb2=[0.80, 0.88, 0.95],
        width=256,
        height=256,
    )

    # Outer sandy/earthy courtyard walkway ground
    spec.worldbody.add_geom(
        name="courtyard_ground",
        type=mujoco.mjtGeom.mjGEOM_PLANE,
        size=[22, 26, 0.1],
        rgba=[0.52, 0.46, 0.36, 1.0],
        friction=[0.95, 0.005, 0.0001],
    )

    # Inner hexagonal/polygonal lawn patches (North monument lawn + South lush green lawn)
    spec.worldbody.add_geom(
        name="lawn_north",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[0.0, 2.2, 0.002],
        size=[4.3, 4.6, 0.002],
        contype=0,
        conaffinity=0,
        rgba=[0.40, 0.50, 0.28, 1.0],
    )
    spec.worldbody.add_geom(
        name="lawn_south",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[0.0, -3.2, 0.003],
        size=[4.3, 3.6, 0.002],
        contype=0,
        conaffinity=0,
        rgba=[0.32, 0.54, 0.22, 1.0],
    )

    # --- 3-story surrounding college building facade (blue pillars + white balconies) ---
    wall_specs = [
        ("bldg_north", [0.0, 13.0, 4.5], [11.5, 0.4, 4.5]),
        ("bldg_south", [0.0, -13.0, 4.5], [11.5, 0.4, 4.5]),
        ("bldg_east", [11.0, 0.0, 4.5], [0.4, 13.0, 4.5]),
        ("bldg_west", [-11.0, 0.0, 4.5], [0.4, 13.0, 4.5]),
    ]
    for w_name, w_pos, w_size in wall_specs:
        spec.worldbody.add_geom(
            name=w_name,
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=w_pos,
            size=w_size,
            rgba=[0.84, 0.86, 0.88, 1.0],
        )

    # Balcony horizontal ledges & dark corridor bands
    for floor_idx, fz in enumerate([2.8, 5.8, 8.6]):
        for side, pos, sz in [
            ("n", [0.0, 12.45, fz], [10.8, 0.22, 0.12]),
            ("s", [0.0, -12.45, fz], [10.8, 0.22, 0.12]),
            ("e", [10.45, 0.0, fz], [0.22, 12.4, 0.12]),
            ("w", [-10.45, 0.0, fz], [0.22, 12.4, 0.12]),
        ]:
            spec.worldbody.add_geom(
                name=f"balcony_{floor_idx}_{side}",
                type=mujoco.mjtGeom.mjGEOM_BOX,
                pos=pos,
                size=sz,
                contype=0,
                conaffinity=0,
                rgba=[0.92, 0.93, 0.95, 1.0],
            )

    # Light-blue structural pillars around all 4 sides
    pillar_idx = 0
    for px in [-9.0, -5.4, -1.8, 1.8, 5.4, 9.0]:
        for py in [12.3, -12.3]:
            spec.worldbody.add_geom(
                name=f"pillar_{pillar_idx}",
                type=mujoco.mjtGeom.mjGEOM_BOX,
                pos=[px, py, 4.5],
                size=[0.18, 0.18, 4.5],
                rgba=[0.36, 0.64, 0.88, 1.0],
            )
            pillar_idx += 1
    for py in [-9.0, -5.4, -1.8, 1.8, 5.4, 9.0]:
        for px in [10.3, -10.3]:
            spec.worldbody.add_geom(
                name=f"pillar_{pillar_idx}",
                type=mujoco.mjtGeom.mjGEOM_BOX,
                pos=[px, py, 4.5],
                size=[0.18, 0.18, 4.5],
                rgba=[0.36, 0.64, 0.88, 1.0],
            )
            pillar_idx += 1

    # --- Outer courtyard perimeter hedges ---
    outer_hedges = [
        ("outer_hedge_e", [8.4, 0.0, 0.22], [0.35, 10.6, 0.22]),
        ("outer_hedge_w", [-8.4, 0.0, 0.22], [0.35, 10.6, 0.22]),
        ("outer_hedge_n", [0.0, 10.6, 0.22], [8.4, 0.35, 0.22]),
        ("outer_hedge_s", [0.0, -10.6, 0.22], [8.4, 0.35, 0.22]),
    ]
    for h_name, h_pos, h_size in outer_hedges:
        spec.worldbody.add_geom(
            name=h_name,
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=h_pos,
            size=h_size,
            rgba=[0.16, 0.40, 0.15, 1.0],
        )

    # --- Inner hexagonal lawn low hedges with red-brick curb (with open entry gaps for rover) ---
    def add_hedge_segment(name: str, x1: float, y1: float, x2: float, y2: float) -> None:
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        length = math.hypot(x2 - x1, y2 - y1) / 2.0
        yaw = math.atan2(y2 - y1, x2 - x1)
        quat = [math.cos(yaw / 2.0), 0.0, 0.0, math.sin(yaw / 2.0)]
        spec.worldbody.add_geom(
            name=f"{name}_curb",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[mx, my, 0.04],
            quat=quat,
            size=[length, 0.14, 0.04],
            rgba=[0.58, 0.28, 0.20, 1.0],
        )
        spec.worldbody.add_geom(
            name=name,
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[mx, my, 0.18],
            quat=quat,
            size=[length, 0.18, 0.14],
            rgba=[0.18, 0.45, 0.16, 1.0],
        )

    # Hexagonal inner lawn perimeter with wide rover pass-through gaps
    add_hedge_segment("in_hedge_e1", 4.5, -4.5, 4.5, 0.5)
    add_hedge_segment("in_hedge_e2", 4.5, 2.5, 4.5, 5.5)
    add_hedge_segment("in_hedge_w1", -4.5, -4.5, -4.5, 0.5)
    add_hedge_segment("in_hedge_w2", -4.5, 2.5, -4.5, 5.5)
    add_hedge_segment("in_hedge_ne", 4.5, 5.5, 1.4, 7.6)
    add_hedge_segment("in_hedge_nw", -4.5, 5.5, -1.4, 7.6)
    add_hedge_segment("in_hedge_se", 4.5, -4.5, 1.4, -7.2)
    add_hedge_segment("in_hedge_sw", -4.5, -4.5, -1.4, -7.2)

    # --- North Monument Zone (Images 1-5) ---
    # Black granite pedestal + golden bust statue
    spec.worldbody.add_geom(
        name="monument_pedestal",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[0.0, 4.3, 0.45],
        size=[0.45, 0.45, 0.45],
        rgba=[0.12, 0.13, 0.14, 1.0],
    )
    spec.worldbody.add_geom(
        name="monument_plaque",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[0.0, 3.84, 0.45],
        size=[0.26, 0.02, 0.28],
        contype=0,
        conaffinity=0,
        rgba=[0.78, 0.62, 0.24, 1.0],
    )
    spec.worldbody.add_geom(
        name="monument_bust_shoulders",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[0.0, 4.3, 1.02],
        size=[0.24, 0.15, 0.12],
        rgba=[0.84, 0.68, 0.22, 1.0],
    )
    spec.worldbody.add_geom(
        name="monument_bust_head",
        type=mujoco.mjtGeom.mjGEOM_SPHERE,
        pos=[0.0, 4.3, 1.24],
        size=[0.13, 0.0, 0.0],
        rgba=[0.88, 0.72, 0.26, 1.0],
    )
    # Flanking monument hedges
    spec.worldbody.add_geom(
        name="monument_hedge_l",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[-0.95, 4.2, 0.20],
        size=[0.32, 0.70, 0.20],
        rgba=[0.20, 0.50, 0.18, 1.0],
    )
    spec.worldbody.add_geom(
        name="monument_hedge_r",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[0.95, 4.2, 0.20],
        size=[0.32, 0.70, 0.20],
        rgba=[0.20, 0.50, 0.18, 1.0],
    )

    # Traveler's Palm (fan plant behind pedestal)
    for idx, ang in enumerate([-0.55, -0.28, 0.0, 0.28, 0.55]):
        spec.worldbody.add_geom(
            name=f"fan_leaf_{idx}",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[math.sin(ang) * 0.45, 5.25, 1.15 + math.cos(ang) * 0.4],
            euler=[0.18, ang, 0.0],
            size=[0.14, 0.03, 0.85],
            contype=0,
            conaffinity=0,
            rgba=[0.28, 0.56, 0.22, 1.0],
        )

    # Circular hedge ring in front of monument + Topiary "PSCMR" & "CET" bushes
    for i in range(16):
        theta = (2.0 * math.pi * i) / 16.0
        rx = 0.95 * math.cos(theta)
        ry = 1.65 + 0.95 * math.sin(theta)
        spec.worldbody.add_geom(
            name=f"ring_shrub_{i}",
            type=mujoco.mjtGeom.mjGEOM_CYLINDER,
            pos=[rx, ry, 0.14],
            size=[0.22, 0.14, 0.0],
            rgba=[0.18, 0.44, 0.18, 1.0],
        )
    spec.worldbody.add_geom(
        name="ring_center_stone",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[0.0, 1.65, 0.03],
        size=[0.35, 0.28, 0.03],
        contype=0,
        conaffinity=0,
        rgba=[0.74, 0.72, 0.68, 1.0],
    )

    # Topiary sculpted shrub letters ("PSCMR" left, "CET" right)
    letter_grids = {
        "P": [
            "1110",
            "1001",
            "1110",
            "1000",
            "1000",
        ],
        "S": [
            "0111",
            "1000",
            "0110",
            "0001",
            "1110",
        ],
        "C": [
            "0111",
            "1000",
            "1000",
            "1000",
            "0111",
        ],
        "M": [
            "10001",
            "11011",
            "10101",
            "10001",
            "10001",
        ],
        "R": [
            "1110",
            "1001",
            "1110",
            "1010",
            "1001",
        ],
        "E": [
            "1111",
            "1000",
            "1110",
            "1000",
            "1111",
        ],
        "T": [
            "11111",
            "00100",
            "00100",
            "00100",
            "00100",
        ],
    }

    def add_topiary_word(prefix: str, word: str, start_x: float, center_y: float) -> None:
        cell = 0.095
        cursor_x = start_x
        for ch_idx, ch in enumerate(word):
            grid = letter_grids[ch]
            cols = len(grid[0])
            rows = len(grid)
            for r_idx, row in enumerate(grid):
                for c_idx, val in enumerate(row):
                    if val == "1":
                        gx = cursor_x + c_idx * cell
                        gy = center_y + ((rows - 1) / 2.0 - r_idx) * cell
                        spec.worldbody.add_geom(
                            name=f"{prefix}_{ch_idx}_{r_idx}_{c_idx}",
                            type=mujoco.mjtGeom.mjGEOM_BOX,
                            pos=[gx, gy, 0.11],
                            size=[cell * 0.54, cell * 0.54, 0.11],
                            rgba=[0.42, 0.68, 0.22, 1.0],
                        )
            cursor_x += cols * cell + 0.14

    add_topiary_word("pscmr", "PSCMR", start_x=-3.75, center_y=1.65)
    add_topiary_word("cet", "CET", start_x=1.35, center_y=1.65)

    # --- South Garden Lawn Zone (Images 6-8) ---
    # Central circular hedge bed around a single palm tree
    spec.worldbody.add_geom(
        name="south_planter_rim",
        type=mujoco.mjtGeom.mjGEOM_CYLINDER,
        pos=[0.0, -3.2, 0.05],
        size=[0.95, 0.05, 0.0],
        rgba=[0.54, 0.28, 0.20, 1.0],
    )
    spec.worldbody.add_geom(
        name="south_planter_shrub",
        type=mujoco.mjtGeom.mjGEOM_CYLINDER,
        pos=[0.0, -3.2, 0.15],
        size=[0.82, 0.11, 0.0],
        rgba=[0.26, 0.60, 0.20, 1.0],
    )

    # --- 14 Whitewashed-base Royal Palm Trees ---
    def add_palm_tree(prefix: str, tx: float, ty: float, height: float = 6.8) -> None:
        spec.worldbody.add_geom(
            name=f"{prefix}_white_base",
            type=mujoco.mjtGeom.mjGEOM_CYLINDER,
            pos=[tx, ty, 0.58],
            size=[0.19, 0.58, 0.0],
            rgba=[0.90, 0.91, 0.90, 1.0],
        )
        upper_h = max(1.0, (height - 1.16) / 2.0)
        spec.worldbody.add_geom(
            name=f"{prefix}_trunk",
            type=mujoco.mjtGeom.mjGEOM_CYLINDER,
            pos=[tx, ty, 1.16 + upper_h],
            size=[0.16, upper_h, 0.0],
            rgba=[0.46, 0.43, 0.40, 1.0],
        )
        # Neat layered green palm crown
        spec.worldbody.add_geom(
            name=f"{prefix}_crown_base",
            type=mujoco.mjtGeom.mjGEOM_SPHERE,
            pos=[tx, ty, height + 0.15],
            size=[1.15, 0.0, 0.0],
            contype=0,
            conaffinity=0,
            rgba=[0.16, 0.48, 0.18, 1.0],
        )
        spec.worldbody.add_geom(
            name=f"{prefix}_crown_top",
            type=mujoco.mjtGeom.mjGEOM_SPHERE,
            pos=[tx, ty, height + 0.55],
            size=[0.85, 0.0, 0.0],
            contype=0,
            conaffinity=0,
            rgba=[0.22, 0.56, 0.22, 1.0],
        )

    palm_coords = [
        ("palm_south_center", 0.0, -3.2),
        ("palm_sw_in", -3.2, -3.5),
        ("palm_se_in", 3.2, -3.5),
        ("palm_mw_in", -3.4, 0.2),
        ("palm_me_in", 3.4, 0.2),
        ("palm_nw_in", -3.2, 4.2),
        ("palm_ne_in", 3.2, 4.2),
        ("palm_sw_out", -6.2, -6.5),
        ("palm_se_out", 6.2, -6.5),
        ("palm_mw_out", -6.4, 0.0),
        ("palm_me_out", 6.4, 0.0),
        ("palm_nw_out", -6.2, 6.5),
        ("palm_ne_out", 6.2, 6.5),
        ("palm_n_top", 0.0, 8.2),
    ]
    for p_name, px, py in palm_coords:
        add_palm_tree(p_name, px, py)

    # Place 4WD Rover on open sandy/lawn corridor facing +Y
    attach_4wd_rover(spec, pos=[-5.6, -5.2, 0.14], quat=[0.7071, 0.0, 0.0, 0.7071])
    return spec


class FreeRoamController:
    """Allows the 4WD rover to roam freely across the entire combined courtyard:
    - Cruises briskly (~0.75 m/s) with gentle exploratory steering across paths and lawns
    - Uses 5-ray ultrasonic fan (left, center, right, left_diag, right_diag)
    - Stops before any obstacle (~15-30 cm) and turns toward whichever side has more free space
      until the forward path is clear
    - Smoothly steers inward near the courtyard perimeter
    """

    def __init__(self, seed: int = 42) -> None:
        self._rng = random.Random(seed)
        self._stop_steps = 0
        self._turning = False
        self._turn_steps = 0
        self._turn_dir = 1.0  # -1 = turn left, +1 = turn right
        self._wander_bias = 0.0
        self._wander_timer = 0
        self._initialized = False

    @staticmethod
    def _clear_dist(val: float) -> float:
        return 20.0 if val < 0 else val

    def step(self, data: mujoco.MjData) -> tuple[str, float, float]:
        from simulators.mujoco_rover_common import apply_smooth_ctrl, quat_to_yaw

        dl = float(data.sensor("us_left").data[0])
        dc = float(data.sensor("us_center").data[0])
        dr = float(data.sensor("us_right").data[0])
        dld = float(data.sensor("us_left_diag").data[0])
        drd = float(data.sensor("us_right_diag").data[0])

        # Skip step 0 before first mj_step populates rangefinders
        if not self._initialized:
            self._initialized = True
            if dl == 0.0 and dc == 0.0 and dr == 0.0:
                apply_smooth_ctrl(data, 4.0, 4.0, max_delta=0.2)
                return "STARTING", 99.0, 99.0

        front_min = min(self._clear_dist(dl), self._clear_dist(dc), self._clear_dist(dr))
        diag_min = min(self._clear_dist(dld), self._clear_dist(drd))

        # 1. Detect obstacle -> stop, compare left vs right free space, turn into open space
        if (front_min < 0.32 or diag_min < 0.22) and self._stop_steps == 0 and not self._turning:
            left_space = min(self._clear_dist(dl), self._clear_dist(dld))
            right_space = min(self._clear_dist(dr), self._clear_dist(drd))
            self._turn_dir = -1.0 if left_space >= right_space else 1.0
            self._stop_steps = 45
            self._turning = True
            self._turn_steps = 0

        if self._stop_steps > 0:
            self._stop_steps -= 1
            apply_smooth_ctrl(data, 0.0, 0.0, max_delta=0.35)
            return "STOPPED (OBSTACLE)", front_min, diag_min

        if self._turning:
            self._turn_steps += 1
            # Keep turning until front is genuinely clear (>0.75m) & minimum turn elapsed
            if (self._turn_steps >= 220 and front_min > 0.75 and diag_min > 0.45) or self._turn_steps > 1200:
                self._turning = False
                self._wander_bias = 0.0
                self._wander_timer = 0
            else:
                apply_smooth_ctrl(data, 5.5 * self._turn_dir, -5.5 * self._turn_dir, max_delta=0.22)
                direction = "LEFT" if self._turn_dir < 0 else "RIGHT"
                return f"TURNING {direction} (FREE SPACE)", front_min, diag_min

        # 2. Boundary containment: steer smoothly back if approaching outer hedges
        pos = data.sensor("gps_pos").data
        yaw = quat_to_yaw(data.sensor("gps_quat").data)
        px, py = float(pos[0]), float(pos[1])

        if abs(px) > 6.8 or abs(py) > 8.8:
            desired_yaw = math.atan2(-py, -px)
            err = (desired_yaw - yaw + math.pi) % (2 * math.pi) - math.pi
            turn = max(-3.5, min(3.5, 2.5 * err))
            apply_smooth_ctrl(data, 6.5 - turn, 6.5 + turn, max_delta=0.14)
            return "RETURNING INWARD", front_min, diag_min

        # 3. Free-roam exploratory cruising (lively steady scouting speed)
        self._wander_timer += 1
        if self._wander_timer > 800:
            self._wander_bias = self._rng.uniform(-0.9, 0.9)
            self._wander_timer = 0

        base_vel = 6.8
        apply_smooth_ctrl(data, base_vel - self._wander_bias, base_vel + self._wander_bias, max_delta=0.14)
        return "FREE ROAM", front_min, diag_min


def _push_rover_telemetry(
    api_url: str,
    device_id: str,
    plot_id: str,
    px: float,
    py: float,
) -> None:
    """Send live simulated rover sensor readings to the backend without blocking the 3D viewer."""

    def _send() -> None:
        # Derive realistic courtyard soil/microclimate readings from rover's 3D position
        soil_moisture = round(42.0 + 4.5 * math.sin(px * 0.4 + py * 0.3), 1)
        soil_temp = round(25.2 + 0.8 * math.cos(px * 0.3), 1)
        ph = round(6.55 + 0.18 * math.sin(py * 0.5), 2)
        ec = round(0.48 + 0.06 * math.cos(px * 0.25), 2)
        air_temp = round(28.8 + 0.6 * math.sin(px * 0.2), 1)
        humidity = round(68.0 + 3.5 * math.cos(py * 0.2), 1)
        payload = {
            "device_id": device_id,
            "plot_id": plot_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "soil_moisture": soil_moisture,
            "soil_temp": soil_temp,
            "ph": ph,
            "ec": ec,
            "air_temp": air_temp,
            "humidity": humidity,
            "battery": 92,
            "signal": -62,
            "mode": "simulated",
        }
        try:
            req = urllib.request.Request(
                f"{api_url.rstrip('/')}/api/sensors/ingest",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2.0):
                pass
        except Exception:
            pass

    threading.Thread(target=_send, daemon=True).start()


def main() -> None:
    parser = argparse.ArgumentParser(description="Combined 8-photo PSCMR CET Courtyard 3D MuJoCo Rover Simulation")
    parser.add_argument("--viewer", action="store_true", help="Launch interactive 3D MuJoCo viewer")
    parser.add_argument("--steps", type=int, default=4000, help="Headless simulation steps")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000", help="AgriSense backend URL")
    parser.add_argument("--device-id", default="DEV-001", help="Rover/sensor device ID")
    parser.add_argument("--plot-id", default="PLOT-001", help="Target plot ID")
    args = parser.parse_args()

    spec = build_courtyard_spec()
    model = spec.compile()
    data = mujoco.MjData(model)
    ctrl = FreeRoamController()

    if args.viewer:
        from mujoco import viewer as mj_viewer

        print(f"Combined Courtyard 3D MuJoCo Viewer running -> streaming to {args.api_url} ({args.device_id}/{args.plot_id}).")
        last_push = 0.0
        with mj_viewer.launch_passive(model, data) as viewer:
            viewer.cam.lookat[:] = [0.0, 1.5, 0.5]
            viewer.cam.distance = 15.5
            viewer.cam.elevation = -34.0
            viewer.cam.azimuth = -90.0
            substeps = 5
            while viewer.is_running():
                frame_start = time.time()
                for _ in range(substeps):
                    ctrl.step(data)
                    mujoco.mj_step(model, data)
                viewer.sync()
                now_t = time.time()
                if now_t - last_push >= 4.0:
                    pos = data.sensor("gps_pos").data
                    _push_rover_telemetry(args.api_url, args.device_id, args.plot_id, float(pos[0]), float(pos[1]))
                    last_push = now_t
                dt = (model.opt.timestep * substeps) - (time.time() - frame_start)
                if dt > 0:
                    time.sleep(dt)
    else:
        for i in range(args.steps):
            state, dl, dr = ctrl.step(data)
            mujoco.mj_step(model, data)
            if i % 800 == 0:
                pos = data.sensor("gps_pos").data
                print(
                    f"[step {i:4d}] {state:24s} pos=({pos[0]:+.2f}, {pos[1]:+.2f}) "
                    f"HC-SR04 L={dl:.2f}m R={dr:.2f}m"
                )


if __name__ == "__main__":
    main()
