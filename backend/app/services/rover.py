from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy.orm import Session

from app.models.entities import Alert, Device, Farm, Plot, RoverMission, RoverPosition, SamplePoint, SensorReading, User
from app.schemas.phase4 import (
    MissionCreateIn,
    MissionOut,
    RoverPositionOut,
    RoverTelemetryIn,
    SamplePointOut,
    SoilGridCellOut,
    SoilMapOut,
)
from app.services.spatial import compute_idw_soil_map, generate_free_roam_points, generate_sampling_points, is_point_inside_plot


def _get_or_create_rover_device(db: Session, plot_id: str, device_id: str | None = None) -> Device:
    target_id = device_id or f"ROV-{plot_id}"
    dev = db.query(Device).filter(Device.id == target_id).first()
    if dev is None:
        dev = Device(
            id=target_id,
            plot_id=plot_id,
            mode="simulated",
            unit_type="rover",
            status="online",
            battery=95,
            signal=-68,
            last_seen=datetime.now(timezone.utc),
        )
        db.add(dev)
        db.commit()
        db.refresh(dev)
    return dev


def _to_mission_out(db: Session, mission: RoverMission) -> MissionOut:
    points = (
        db.query(SamplePoint)
        .filter(SamplePoint.mission_id == mission.id)
        .order_by(SamplePoint.point_number.asc())
        .all()
    )
    positions = (
        db.query(RoverPosition)
        .filter(RoverPosition.mission_id == mission.id)
        .order_by(RoverPosition.timestamp.asc())
        .all()
    )
    return MissionOut(
        id=mission.id,
        plot_id=mission.plot_id,
        device_id=mission.device_id,
        status=mission.status,
        sampling_pattern=mission.sampling_pattern,
        point_spacing_m=mission.point_spacing_m,
        sample_points=[
            SamplePointOut(
                id=p.id,
                point_number=p.point_number,
                latitude=p.latitude,
                longitude=p.longitude,
                status=p.status,
                skip_reason=p.skip_reason,
            )
            for p in points
        ],
        positions=[
            RoverPositionOut(
                timestamp=pos.timestamp,
                latitude=pos.latitude,
                longitude=pos.longitude,
                heading=pos.heading,
                speed=pos.speed,
                battery=pos.battery,
            )
            for pos in positions
        ],
        is_simulated=True,
    )


def create_rover_mission(db: Session, plot: Plot, body: MissionCreateIn) -> MissionOut:
    device = _get_or_create_rover_device(db, plot.id, device_id=body.device_id)
    coords = plot.boundary_coordinates[0]
    if body.sampling_pattern == "free":
        pts = generate_free_roam_points(coords, num_points=16)
    else:
        pts = generate_sampling_points(coords, pattern=body.sampling_pattern, spacing_m=body.point_spacing_m)

    mission = RoverMission(
        id=f"MIS-{uuid.uuid4().hex[:8].upper()}",
        plot_id=plot.id,
        device_id=device.id,
        status="planned",
        sampling_pattern=body.sampling_pattern,
        point_spacing_m=body.point_spacing_m,
        planned_route=[[lat, lon] for lat, lon in pts],
        battery_start=device.battery,
    )
    db.add(mission)
    db.flush()

    for idx, (lat, lon) in enumerate(pts, start=1):
        db.add(SamplePoint(mission_id=mission.id, point_number=idx, latitude=lat, longitude=lon, status="pending"))

    db.commit()
    db.refresh(mission)
    return _to_mission_out(db, mission)


def apply_mission_command(db: Session, mission: RoverMission, command: str) -> MissionOut:
    now = datetime.now(timezone.utc)
    if command == "start":
        mission.status = "running"
        mission.started_at = mission.started_at or now
    elif command == "pause":
        mission.status = "paused"
    elif command == "resume":
        mission.status = "running"
    elif command == "return_to_dock":
        mission.status = "returning"
    elif command == "emergency_stop":
        mission.status = "aborted"
        mission.ended_at = now
    db.commit()
    db.refresh(mission)
    return _to_mission_out(db, mission)


def ingest_rover_telemetry(db: Session, mission: RoverMission, plot: Plot, body: RoverTelemetryIn) -> MissionOut:
    now = datetime.now(timezone.utc)
    coords = plot.boundary_coordinates[0]

    # Mark rover and plot sensor devices online whenever rover telemetry arrives
    for dev in db.query(Device).filter(Device.plot_id == plot.id).all():
        dev.last_seen = now
        dev.status = "online"
    rover_dev = _get_or_create_rover_device(db, plot.id, device_id=body.device_id)
    rover_dev.last_seen = now
    rover_dev.status = "online"
    rover_dev.battery = body.battery
    if body.soil_moisture is not None:
        rover_dev.latest_moisture = body.soil_moisture
    if body.soil_temp is not None:
        rover_dev.latest_soil_temp = body.soil_temp
    if body.ph is not None:
        rover_dev.latest_ph = body.ph

    farm = db.query(Farm).filter(Farm.id == plot.farm_id).first()
    if farm is not None:
        rover_dev.owner_user_id = farm.user_id
        owner = db.query(User).filter(User.id == farm.user_id).first()
        if owner is not None:
            owner.rover_id = rover_dev.id
            farm_ids = [f.id for f in db.query(Farm).filter(Farm.user_id == owner.id).all()]
            owner.plot_count = db.query(Plot).filter(Plot.farm_id.in_(farm_ids)).count() if farm_ids else 0

    # Clear stale sensor_offline alerts since the rover is actively reporting
    (
        db.query(Alert)
        .filter(
            Alert.plot_id == plot.id,
            Alert.alert_type == "sensor_offline",
            Alert.acknowledged.is_(False),
        )
        .update({"acknowledged": True}, synchronize_session=False)
    )

    db.add(
        RoverPosition(
            device_id=body.device_id,
            mission_id=mission.id,
            timestamp=now,
            latitude=body.latitude,
            longitude=body.longitude,
            heading=body.heading,
            speed=body.speed,
            battery=body.battery,
        )
    )

    # Guardrail G10: Geofence enforcement
    if not is_point_inside_plot(coords, body.latitude, body.longitude):
        mission.status = "paused"
        db.commit()
        db.refresh(mission)
        return _to_mission_out(db, mission)

    # Guardrail G10: Low battery (< 20%) triggers return to dock & skips remaining points
    if body.battery < 20:
        mission.status = "returning"
        pending = (
            db.query(SamplePoint)
            .filter(SamplePoint.mission_id == mission.id, SamplePoint.status == "pending")
            .all()
        )
        for pt in pending:
            pt.status = "skipped"
            pt.skip_reason = "low_battery"
        mission.battery_end = body.battery
        db.commit()
        db.refresh(mission)
        return _to_mission_out(db, mission)

    if body.sample_point_id is not None and body.soil_moisture is not None:
        reading_ts = now
        while (
            db.query(SensorReading)
            .filter(SensorReading.device_id == body.device_id, SensorReading.timestamp == reading_ts)
            .first()
            is not None
        ):
            reading_ts = reading_ts + timedelta(milliseconds=1)

        db.add(
            SensorReading(
                device_id=body.device_id,
                plot_id=plot.id,
                timestamp=reading_ts,
                soil_moisture=body.soil_moisture,
                soil_temp=body.soil_temp,
                ph=body.ph,
                ec=body.ec,
                battery=body.battery,
                latitude=body.latitude,
                longitude=body.longitude,
                depth_cm=body.depth_cm,
                mission_id=mission.id,
                sample_point_id=body.sample_point_id,
                mode="simulated",
                quality_flag="valid",
                invalid_fields=[],
            )
        )
        pt = db.query(SamplePoint).filter(SamplePoint.id == body.sample_point_id).first()
        if pt is not None:
            pt.status = "sampled"
        rover_dev.total_samples_collected = (rover_dev.total_samples_collected or 0) + 1
        db.flush()

    remaining = (
        db.query(SamplePoint)
        .filter(SamplePoint.mission_id == mission.id, SamplePoint.status == "pending")
        .count()
    )
    if remaining == 0 and mission.status == "running":
        mission.status = "completed"
        mission.ended_at = now
        mission.battery_end = body.battery

    db.commit()
    db.refresh(mission)
    return _to_mission_out(db, mission)


def get_soil_variability_map(db: Session, plot: Plot, parameter: str = "soil_moisture") -> SoilMapOut:
    latest_mission = (
        db.query(RoverMission)
        .filter(RoverMission.plot_id == plot.id, RoverMission.status.in_(["completed", "returning", "running"]))
        .order_by(RoverMission.started_at.desc())
        .first()
    )
    if latest_mission is None:
        return SoilMapOut(
            plot_id=plot.id,
            parameter=parameter,
            sample_count=0,
            cells=[],
            zone_notes={"info": "Run a rover mission to generate a soil variability map."},
        )

    readings = (
        db.query(SensorReading)
        .filter(
            SensorReading.mission_id == latest_mission.id,
            SensorReading.latitude.is_not(None),
            SensorReading.longitude.is_not(None),
        )
        .all()
    )
    samples: list[tuple[float, float, float]] = []
    for r in readings:
        val = getattr(r, parameter, None)
        if val is not None and r.latitude is not None and r.longitude is not None:
            samples.append((r.latitude, r.longitude, float(val)))

    if len(samples) < 3:
        return SoilMapOut(
            plot_id=plot.id,
            parameter=parameter,
            sample_count=len(samples),
            cells=[],
            zone_notes={"info": "Insufficient sample points (minimum 3 required)."},
        )

    coords = plot.boundary_coordinates[0]
    raw_cells = compute_idw_soil_map(coords, samples)
    cells = [SoilGridCellOut(**c) for c in raw_cells]

    return SoilMapOut(
        plot_id=plot.id,
        parameter=parameter,
        sample_count=len(samples),
        cells=cells,
        zone_notes={
            "low": f"Low {parameter} zone: prioritize targeted irrigation/amendment.",
            "medium": f"Moderate {parameter} zone: standard schedule.",
            "high": f"High {parameter} zone: reduce application to avoid excess.",
        },
    )
