"""Shared 3D MuJoCo 4WD Agricultural Rover builder and smooth controller.

Includes:
- 4-wheel independent spring-damper shock absorbers (slide Z-joint: stiffness=450, damping=35)
- Critically damped wheel contact (solref=[0.02, 1.0]) and wide wheelbase for anti-tipping
- Smooth velocity slew-rate ramping (prevents sudden torque spikes/crashes in free space)
- 15 cm (0.15 m) HC-SR04 obstacle stop & directional left/right avoidance
"""

import math
import mujoco

OBSTACLE_STOP_M = 0.15


def attach_4wd_rover(
    spec: mujoco.MjSpec,
    pos: list[float],
    quat: list[float] | None = None,
) -> None:
    """Attach the 4WD rover with independent shock absorbers and sensors to spec.worldbody."""
    kwargs = {"name": "rover_chassis", "pos": pos}
    if quat is not None:
        kwargs["quat"] = quat
    chassis = spec.worldbody.add_body(**kwargs)
    chassis.add_freejoint(name="rover_root")

    # Green weatherproof enclosure (low CoG)
    chassis.add_geom(
        name="enclosure",
        type=mujoco.mjtGeom.mjGEOM_BOX,
        size=[0.22, 0.15, 0.055],
        mass=3.8,
        rgba=[0.10, 0.58, 0.22, 1.0],
    )
    # NEO-6M GPS dome
    chassis.add_geom(
        name="gps_dome",
        type=mujoco.mjtGeom.mjGEOM_CYLINDER,
        pos=[0.04, 0.0, 0.07],
        size=[0.04, 0.015, 0.0],
        mass=0.05,
        rgba=[0.22, 0.74, 0.97, 1.0],
    )
    # Rear soil probe (elevated safely above ground during transit)
    chassis.add_geom(
        name="soil_probe",
        type=mujoco.mjtGeom.mjGEOM_CYLINDER,
        pos=[-0.24, 0.0, 0.01],
        size=[0.015, 0.035, 0.0],
        mass=0.08,
        contype=0,
        conaffinity=0,
        rgba=[0.96, 0.62, 0.04, 1.0],
    )
    # Front Crop LED
    chassis.add_geom(
        name="crop_led",
        type=mujoco.mjtGeom.mjGEOM_SPHERE,
        pos=[0.225, 0.0, 0.02],
        size=[0.018, 0.0, 0.0],
        mass=0.01,
        contype=0,
        conaffinity=0,
        rgba=[0.98, 0.85, 0.15, 1.0],
    )

    chassis.add_site(name="imu_site", pos=[0.0, 0.0, 0.03], size=[0.015, 0.015, 0.015])
    chassis.add_site(name="us_left_site", pos=[0.245, 0.12, 0.01], zaxis=[1, 0, 0], size=[0.012, 0.012, 0.012])
    chassis.add_site(name="us_center_site", pos=[0.245, 0.0, 0.01], zaxis=[1, 0, 0], size=[0.012, 0.012, 0.012])
    chassis.add_site(name="us_right_site", pos=[0.245, -0.12, 0.01], zaxis=[1, 0, 0], size=[0.012, 0.012, 0.012])
    chassis.add_site(name="us_left_diag_site", pos=[0.245, 0.14, 0.01], zaxis=[0.819, 0.574, 0], size=[0.012, 0.012, 0.012])
    chassis.add_site(name="us_right_diag_site", pos=[0.245, -0.14, 0.01], zaxis=[0.819, -0.574, 0], size=[0.012, 0.012, 0.012])

    wheels = [
        ("wheel_fl", [0.15, 0.19, -0.05], "drive_fl"),
        ("wheel_rl", [-0.15, 0.19, -0.05], "drive_rl"),
        ("wheel_fr", [0.15, -0.19, -0.05], "drive_fr"),
        ("wheel_rr", [-0.15, -0.19, -0.05], "drive_rr"),
    ]
    for w_name, w_pos, act_name in wheels:
        # Suspension hub (spring-damper shock absorber along Z)
        hub = chassis.add_body(name=f"{w_name}_hub", pos=w_pos)
        hub.add_joint(
            name=f"{w_name}_shock",
            type=mujoco.mjtJoint.mjJNT_SLIDE,
            axis=[0, 0, 1],
            limited=True,
            range=[-0.03, 0.03],
            stiffness=450.0,
            damping=35.0,
            springref=0.0,
            armature=0.02,
        )
        hub.add_geom(
            name=f"{w_name}_strut",
            type=mujoco.mjtGeom.mjGEOM_CYLINDER,
            size=[0.012, 0.025, 0.0],
            mass=0.1,
            contype=0,
            conaffinity=0,
            rgba=[0.75, 0.78, 0.82, 1.0],
        )

        # Rolling wheel on horizontal Y-axis
        wheel = hub.add_body(name=w_name, pos=[0.0, 0.0, 0.0])
        jname = f"{w_name}_joint"
        wheel.add_joint(name=jname, type=mujoco.mjtJoint.mjJNT_HINGE, axis=[0, 1, 0], damping=0.25, armature=0.05)
        wheel.add_geom(
            name=f"{w_name}_geom",
            type=mujoco.mjtGeom.mjGEOM_CYLINDER,
            size=[0.08, 0.028, 0.0],
            quat=[0.7071068, 0.7071068, 0.0, 0.0],
            mass=0.4,
            rgba=[0.12, 0.14, 0.18, 1.0],
            friction=[1.1, 0.01, 0.001],
            solref=[0.02, 1.0],
        )

        act = spec.add_actuator(
            name=act_name,
            target=jname,
            trntype=mujoco.mjtTrn.mjTRN_JOINT,
            dyntype=mujoco.mjtDyn.mjDYN_NONE,
            gaintype=mujoco.mjtGain.mjGAIN_FIXED,
            biastype=mujoco.mjtBias.mjBIAS_AFFINE,
            ctrllimited=True,
            ctrlrange=[-12.0, 12.0],
        )
        act.gainprm[0] = 6.0
        act.biasprm[2] = -6.0

    # Sensors
    for s_name, site_name in (
        ("us_left", "us_left_site"),
        ("us_center", "us_center_site"),
        ("us_right", "us_right_site"),
        ("us_left_diag", "us_left_diag_site"),
        ("us_right_diag", "us_right_diag_site"),
    ):
        us = spec.add_sensor(
            name=s_name,
            type=mujoco.mjtSensor.mjSENS_RANGEFINDER,
            objtype=mujoco.mjtObj.mjOBJ_SITE,
            objname=site_name,
        )
        us.intprm[0] = 1
    spec.add_sensor(name="mpu_accel", type=mujoco.mjtSensor.mjSENS_ACCELEROMETER, objtype=mujoco.mjtObj.mjOBJ_SITE, objname="imu_site")
    spec.add_sensor(name="mpu_gyro", type=mujoco.mjtSensor.mjSENS_GYRO, objtype=mujoco.mjtObj.mjOBJ_SITE, objname="imu_site")
    spec.add_sensor(name="gps_pos", type=mujoco.mjtSensor.mjSENS_FRAMEPOS, objtype=mujoco.mjtObj.mjOBJ_XBODY, objname="rover_chassis")
    spec.add_sensor(name="gps_quat", type=mujoco.mjtSensor.mjSENS_FRAMEQUAT, objtype=mujoco.mjtObj.mjOBJ_XBODY, objname="rover_chassis")


def quat_to_yaw(q) -> float:
    w, x, y, z = float(q[0]), float(q[1]), float(q[2]), float(q[3])
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def apply_smooth_ctrl(data: mujoco.MjData, target_left: float, target_right: float, max_delta: float = 0.08) -> None:
    """Slew-rate limit wheel velocity commands so the rover never jerks or flips."""
    for idx, target in ((0, target_left), (1, target_left), (2, target_right), (3, target_right)):
        cur = float(data.ctrl[idx])
        diff = target - cur
        if diff > max_delta:
            data.ctrl[idx] = cur + max_delta
        elif diff < -max_delta:
            data.ctrl[idx] = cur - max_delta
        else:
            data.ctrl[idx] = target


class SmoothRoverController:
    """Closed-loop waypoint & 15 cm obstacle-avoidance controller with smooth shock-safe ramping."""

    def __init__(self) -> None:
        self.avoid_steps = 0
        self.avoid_dir = 1.0  # -1 = turn left, +1 = turn right

    def step_avoidance_only(self, data: mujoco.MjData, target_vel: float = 6.5) -> tuple[float, float, str]:
        dist_l = float(data.sensor("us_left").data[0])
        dist_r = float(data.sensor("us_right").data[0])
        l_blocked = 0.0 <= dist_l < OBSTACLE_STOP_M
        r_blocked = 0.0 <= dist_r < OBSTACLE_STOP_M

        if (l_blocked or r_blocked) and self.avoid_steps == 0:
            l_space = 99.0 if dist_l < 0 else dist_l
            r_space = 99.0 if dist_r < 0 else dist_r
            self.avoid_dir = -1.0 if l_space >= r_space else 1.0
            self.avoid_steps = 650  # Smoothly turn for 1.3s without flickering

        if self.avoid_steps > 0:
            self.avoid_steps -= 1
            apply_smooth_ctrl(data, 3.0 * self.avoid_dir, -3.0 * self.avoid_dir)
            label = "AVOIDING -> TURN LEFT" if self.avoid_dir < 0 else "AVOIDING -> TURN RIGHT"
            return dist_l, dist_r, label

        apply_smooth_ctrl(data, target_vel, target_vel)
        return dist_l, dist_r, "DRIVING"

    def step_to_waypoint(self, data: mujoco.MjData, target_xy: tuple[float, float]) -> tuple[bool, float]:
        dist_l = float(data.sensor("us_left").data[0])
        dist_r = float(data.sensor("us_right").data[0])
        if ((0.0 <= dist_l < OBSTACLE_STOP_M) or (0.0 <= dist_r < OBSTACLE_STOP_M)) and self.avoid_steps == 0:
            l_space = 99.0 if dist_l < 0 else dist_l
            r_space = 99.0 if dist_r < 0 else dist_r
            self.avoid_dir = -1.0 if l_space >= r_space else 1.0
            self.avoid_steps = 500

        if self.avoid_steps > 0:
            self.avoid_steps -= 1
            apply_smooth_ctrl(data, 3.0 * self.avoid_dir, -3.0 * self.avoid_dir)
            return False, 99.0

        pos = data.sensor("gps_pos").data
        yaw = quat_to_yaw(data.sensor("gps_quat").data)
        dx = target_xy[0] - float(pos[0])
        dy = target_xy[1] - float(pos[1])
        dist = math.hypot(dx, dy)
        if dist < 0.45:
            apply_smooth_ctrl(data, 0.0, 0.0)
            return True, dist

        desired_yaw = math.atan2(dy, dx)
        err = (desired_yaw - yaw + math.pi) % (2 * math.pi) - math.pi

        base = 6.5 if abs(err) < 0.5 else 2.5
        turn = max(-2.2, min(2.2, 1.8 * err))
        apply_smooth_ctrl(data, base - turn, base + turn)
        return False, dist
