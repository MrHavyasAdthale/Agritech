"""Real-World Farm Area 3D MuJoCo Simulation (Vijayawada PLOT-001: 16.5060°N, 80.6470°E).

Uses mujoco_rover_common (4-wheel spring-damper shock absorbers, smooth velocity ramping,
and 15 cm obstacle stop-and-turn avoidance).
"""

import argparse
import math
from pathlib import Path
import sys
import time

import mujoco

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simulators.mujoco_rover_common import SmoothRoverController, attach_4wd_rover  # noqa: E402

ORIGIN_LAT = 16.5060
ORIGIN_LON = 80.6470
METERS_PER_DEG_LAT = 111_320.0
METERS_PER_DEG_LON = 111_320.0 * math.cos(math.radians(ORIGIN_LAT))

# Full-field 4-lane boustrophedon sweep covering every lane of the farm plot
ZIGZAG_WAYPOINTS = [
    (0.5, -1.8),
    (8.4, -1.8),
    (8.4, -3.9),
    (-0.2, -3.9),
    (-0.2, 1.8),
    (8.4, 1.8),
    (8.4, 3.9),
    (-0.2, 3.9),
]


def local_xy_to_latlon(x_m: float, y_m: float) -> tuple[float, float]:
    lat = ORIGIN_LAT + (y_m + 6.0) / METERS_PER_DEG_LAT
    lon = ORIGIN_LON + (x_m + 2.0) / METERS_PER_DEG_LON
    return round(lat, 6), round(lon, 6)


def build_real_farm_spec() -> mujoco.MjSpec:
    spec = mujoco.MjSpec()
    spec.modelname = "vijayawada_real_farm_rover"
    spec.option.timestep = 0.002
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST

    spec.worldbody.add_light(pos=[4, 0, 8], dir=[0, 0, -1], diffuse=[0.95, 0.95, 0.9])
    spec.worldbody.add_geom(
        name="farm_soil",
        type=mujoco.mjtGeom.mjGEOM_PLANE,
        size=[15, 15, 0.1],
        rgba=[0.38, 0.27, 0.16, 1.0],
        friction=[0.95, 0.005, 0.0001],
    )
    spec.worldbody.add_geom(
        name="wet_zone",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[5.5, 1.8, 0.002],
        size=[1.8, 1.4, 0.002],
        contype=0,
        conaffinity=0,
        rgba=[0.22, 0.16, 0.10, 0.85],
    )

    bunds = [
        ("bund_n", [4.0, 4.5, 0.12], [5.5, 0.15, 0.12]),
        ("bund_s", [4.0, -4.5, 0.12], [5.5, 0.15, 0.12]),
        ("bund_w", [-1.5, 0.0, 0.12], [0.15, 4.5, 0.12]),
        ("bund_e", [9.5, 0.0, 0.12], [0.15, 4.5, 0.12]),
    ]
    for b_name, b_pos, b_size in bunds:
        spec.worldbody.add_geom(
            name=b_name,
            type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=b_pos,
            size=b_size,
            rgba=[0.30, 0.21, 0.12, 1.0],
        )

    for row_idx, ry in enumerate((-3.2, 0.0, 3.2)):
        for col_idx in range(6):
            rx = 0.5 + col_idx * 1.4
            spec.worldbody.add_geom(
                name=f"crop_{row_idx}_{col_idx}",
                type=mujoco.mjtGeom.mjGEOM_CYLINDER,
                pos=[rx, ry, 0.22],
                size=[0.14, 0.22, 0.0],
                rgba=[0.14, 0.52, 0.18, 1.0],
            )

    attach_4wd_rover(spec, pos=[0.0, -2.0, 0.14])
    return spec


def sample_soil_at_xy(x_m: float, y_m: float) -> dict:
    dist_wet = math.hypot(x_m - 5.5, y_m - 1.8)
    moisture = round(min(68.0, max(24.0, 52.0 - 4.2 * dist_wet)), 1)
    ph = round(6.5 + 0.15 * math.sin(x_m * 0.5), 2)
    return {"moisture": moisture, "ph": ph, "soil_temp": 24.4}


def run_headless() -> None:
    spec = build_real_farm_spec()
    model = spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)

    ctrl = SmoothRoverController()
    print("Real-World Farm MuJoCo Simulation: Vijayawada PLOT-001 (16.5060°N, 80.6470°E)")
    wp_idx = 0
    for _ in range(90_000):
        if wp_idx >= len(ZIGZAG_WAYPOINTS):
            break
        reached, _ = ctrl.step_to_waypoint(data, ZIGZAG_WAYPOINTS[wp_idx])
        mujoco.mj_step(model, data)
        if reached:
            pos = data.sensor("gps_pos").data
            lat, lon = local_xy_to_latlon(float(pos[0]), float(pos[1]))
            soil = sample_soil_at_xy(float(pos[0]), float(pos[1]))
            print(
                f"  [SAMPLED WP {wp_idx + 1}/{len(ZIGZAG_WAYPOINTS)}] t={data.time:5.2f}s | "
                f"GPS=({lat:.6f}, {lon:.6f}) | z={pos[2]:4.2f}m | moisture={soil['moisture']}%, pH={soil['ph']}"
            )
            wp_idx += 1

    print(f"Real-world farm mission complete ({wp_idx}/{len(ZIGZAG_WAYPOINTS)} waypoints sampled).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Real-World Farm Area MuJoCo Rover Simulation")
    parser.add_argument("--viewer", action="store_true", help="Launch 3D MuJoCo viewer")
    args = parser.parse_args()

    if args.viewer:
        import mujoco.viewer

        spec = build_real_farm_spec()
        model = spec.compile()
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        ctrl = SmoothRoverController()
        wp_idx = 0
        with mujoco.viewer.launch_passive(model, data) as viewer:
            print("Real-World Farm 3D MuJoCo Viewer running. Close window to exit.")
            while viewer.is_running():
                if wp_idx < len(ZIGZAG_WAYPOINTS):
                    reached, _ = ctrl.step_to_waypoint(data, ZIGZAG_WAYPOINTS[wp_idx])
                    if reached:
                        wp_idx += 1
                else:
                    ctrl.step_to_waypoint(data, ZIGZAG_WAYPOINTS[-1])
                mujoco.mj_step(model, data)
                viewer.sync()
                time.sleep(model.opt.timestep)
    else:
        run_headless()


if __name__ == "__main__":
    main()
