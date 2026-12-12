from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import load_sensor_ranges, settings
from app.models.entities import Device, SensorReading
from app.schemas.phase1 import SensorPayload


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def validate_sensor_values(payload: SensorPayload) -> tuple[str, list[str]]:
    """Validate sensor values against config/sensor_ranges.yaml (Section 3.5)."""
    ranges = load_sensor_ranges()
    invalid_fields: list[str] = []

    for field_name, bounds in ranges.items():
        value = getattr(payload, field_name, None)
        if value is None:
            continue
        if value < bounds["min"] or value > bounds["max"]:
            invalid_fields.append(field_name)

    quality_flag = "invalid" if invalid_fields else "valid"
    return quality_flag, invalid_fields


def is_device_online(last_seen: datetime | None, now: datetime | None = None) -> bool:
    """Device is online if a reading arrived within DEVICE_ONLINE_MINUTES (30 min)."""
    if last_seen is None:
        return False
    ref = now or datetime.now(timezone.utc)
    return (_ensure_utc(ref) - _ensure_utc(last_seen)) <= timedelta(minutes=settings.device_online_minutes)


def ingest_sensor_reading(db: Session, payload: SensorPayload) -> SensorReading:
    """Validate and append a sensor reading; update device health status."""
    ts = _ensure_utc(payload.timestamp)
    existing = (
        db.query(SensorReading)
        .filter(SensorReading.device_id == payload.device_id, SensorReading.timestamp == ts)
        .first()
    )
    if existing is not None:
        return existing

    device = db.query(Device).filter(Device.id == payload.device_id).first()
    mode = device.mode if device else "simulated"
    quality_flag, invalid_fields = validate_sensor_values(payload)

    reading = SensorReading(
        device_id=payload.device_id,
        plot_id=payload.plot_id,
        timestamp=ts,
        soil_moisture=payload.soil_moisture,
        soil_temp=payload.soil_temp,
        ph=payload.ph,
        ec=payload.ec,
        air_temp=payload.air_temp,
        humidity=payload.humidity,
        battery=payload.battery,
        signal=payload.signal,
        mode=mode,
        quality_flag=quality_flag,
        invalid_fields=invalid_fields,
    )
    db.add(reading)

    if device is not None:
        if payload.battery is not None:
            device.battery = payload.battery
        if payload.signal is not None:
            device.signal = payload.signal
        if device.last_seen is None or ts >= _ensure_utc(device.last_seen):
            device.last_seen = ts
        device.status = "check_sensor" if quality_flag == "invalid" else "online"

    db.commit()
    db.refresh(reading)
    return reading
