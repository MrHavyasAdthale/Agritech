"""3D MuJoCo physics simulation of the AgriSense 4WD Autonomous Agricultural Rover.

Uses mujoco_rover_common (4-wheel spring-damper shock absorbers, smooth velocity ramping,
and 15 cm obstacle stop-and-turn avoidance).
"""

import argparse
from pathlib import Path
import sys
import time

import mujoco

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simulators.mujoco_rover_common import SmoothRoverController, attach_4wd_rover  # noqa: E402


def build_rover_spec() -> mujoco.MjSpec:
    spec = mujoco.MjSpec()
    spec.modelname = "agrisense_4wd_rover"
    spec.option.timestep = 0.002
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST

    spec.worldbody.add_light(pos=[0, 0, 4], dir=[0, 0, -1], diffuse=[0.9, 0.9, 0.9])
    spec.worldbody.add_geom(
        name="soil_ground",
        type=mujoco.mjtGeom.mjGEOM_PLANE,
        size=[10, 10, 0.1],
        rgba=[0.36, 0.25, 0.14, 1.0],
        friction=[0.9, 0.005, 0.0001],
    )
    spec.worldbody.add_geom(
        name="field_rock",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=[2.4, 0.0, 0.18],
        size=[0.20, 0.35, 0.18],
        rgba=[0.55, 0.55, 0.52, 1.0],
    )
    attach_4wd_rover(spec, pos=[0.0, 0.0, 0.14])
    return spec


def run_headless(duration_s: float = 7.0) -> None:
    spec = build_rover_spec()
    model = spec.compile()
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)

    ctrl = SmoothRoverController()
    steps = int(duration_s / model.opt.timestep)
    print(f"MuJoCo {mujoco.__version__} | Suspended 4WD Rover (shock absorbers + slew-limited drive)")

    last_status = ""
    for step in range(steps):
        dist_l, dist_r, status = ctrl.step_avoidance_only(data)
        mujoco.mj_step(model, data)

        if step % 250 == 0 or (status != "DRIVING" and status != last_status):
            pos = data.sensor("gps_pos").data
            accel = data.sensor("mpu_accel").data
            dl_str = f"{dist_l:.2f}m" if dist_l >= 0 else "clear"
            dr_str = f"{dist_r:.2f}m" if dist_r >= 0 else "clear"
            print(
                f"  t={data.time:4.2f}s | pos=({pos[0]:5.2f}, {pos[1]:5.2f}, {pos[2]:4.2f}) | "
                f"HC-SR04 L={dl_str}, R={dr_str} | IMU_az={accel[2]:5.2f} | {status}"
            )
        last_status = status


def main() -> None:
    parser = argparse.ArgumentParser(description="MuJoCo 3D 4WD Agricultural Rover Simulation")
    parser.add_argument("--studio", action="store_true", help="Launch interactive 3D MuJoCo viewer")
    parser.add_argument("--viewer", action="store_true", help="Launch interactive 3D MuJoCo viewer")
    args = parser.parse_args()

    if args.studio or args.viewer:
        import mujoco.viewer

        spec = build_rover_spec()
        model = spec.compile()
        data = mujoco.MjData(model)
        ctrl = SmoothRoverController()
        with mujoco.viewer.launch_passive(model, data) as viewer:
            print("3D MuJoCo Rover Viewer running. Close window to exit.")
            while viewer.is_running():
                ctrl.step_avoidance_only(data)
                mujoco.mj_step(model, data)
                viewer.sync()
                time.sleep(model.opt.timestep)
    else:
        run_headless()


if __name__ == "__main__":
    main()
