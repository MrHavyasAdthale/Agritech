from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import load_alert_rules, load_crops_config
from app.models.entities import Alert, Device, Plot, SensorReading
from app.services.weather import get_plot_weather

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _create_alert_if_not_suppressed(
    db: Session,
    *,
    plot_id: str,
    alert_type: str,
    severity: str,
    message: str,
    reason: str,
    dedup_hours: int,
    now: datetime,
) -> Alert | None:
    """Enforce Guardrail G8: suppress duplicate alert within 12h unless severity increases."""
    cutoff = now - timedelta(hours=dedup_hours)
    recent = (
        db.query(Alert)
        .filter(
            Alert.plot_id == plot_id,
            Alert.alert_type == alert_type,
            Alert.created_at >= cutoff,
        )
        .order_by(Alert.created_at.desc())
        .first()
    )
    if recent is not None and SEVERITY_RANK.get(severity, 1) <= SEVERITY_RANK.get(recent.severity, 1):
        return None

    alert = Alert(
        plot_id=plot_id,
        alert_type=alert_type,
        severity=severity,
        message=message,
        reason=reason,
        acknowledged=False,
        created_at=now,
    )
    db.add(alert)
    return alert


def evaluate_plot_alerts(db: Session, plot: Plot) -> list[Alert]:
    """Evaluate sensor, weather, and device-health rules for a plot (F7)."""
    rules = load_alert_rules()
    crops = load_crops_config()
    crop_cfg = crops.get(plot.current_crop.strip().lower(), {"moisture_min": 30.0, "temp_max": 36.0})
    moisture_min = float(crop_cfg.get("moisture_min", 30.0))
    temp_max = float(crop_cfg.get("temp_max", 36.0))

    dedup_hours = int(rules.get("dedup_window_hours", 12))
    offline_hours = int(rules.get("offline_threshold_hours", 6))
    heavy_rain_mm = float(rules.get("heavy_rain_mm_threshold", 35.0))
    disease_cfg = rules.get("disease_risk", {})
    hum_min = float(disease_cfg.get("humidity_min_pct", 85.0))
    hum_duration_h = int(disease_cfg.get("duration_hours", 48))
    d_temp_min = float(disease_cfg.get("temp_min_c", 18.0))
    d_temp_max = float(disease_cfg.get("temp_max_c", 30.0))

    now = datetime.now(timezone.utc)
    created: list[Alert] = []

    latest_valid = (
        db.query(SensorReading)
        .filter(SensorReading.plot_id == plot.id, SensorReading.quality_flag == "valid")
        .order_by(SensorReading.timestamp.desc())
        .first()
    )

    if latest_valid is not None:
        # 1. Low moisture -> irrigation alert
        if latest_valid.soil_moisture is not None and latest_valid.soil_moisture < moisture_min:
            sev = "high" if latest_valid.soil_moisture < (moisture_min - 10.0) else "medium"
            a = _create_alert_if_not_suppressed(
                db,
                plot_id=plot.id,
                alert_type="irrigation_needed",
                severity=sev,
                message=f"Irrigate {plot.name}: low soil moisture ({latest_valid.soil_moisture:.1f}%)",
                reason=f"Soil moisture {latest_valid.soil_moisture:.1f}% is below {plot.current_crop} threshold {moisture_min:.1f}%.",
                dedup_hours=dedup_hours,
                now=now,
            )
            if a:
                created.append(a)

        # 2. Heat stress
        if latest_valid.air_temp is not None and latest_valid.air_temp > temp_max:
            a = _create_alert_if_not_suppressed(
                db,
                plot_id=plot.id,
                alert_type="heat_stress",
                severity="medium",
                message=f"Heat stress risk on {plot.name} ({latest_valid.air_temp:.1f}°C)",
                reason=f"Air temperature {latest_valid.air_temp:.1f}°C exceeds {plot.current_crop} limit {temp_max:.1f}°C.",
                dedup_hours=dedup_hours,
                now=now,
            )
            if a:
                created.append(a)

    # 3. Prolonged high humidity -> disease risk (latest 3 consecutive valid readings in 48h window)
    window_start = now - timedelta(hours=hum_duration_h)
    hum_readings = (
        db.query(SensorReading)
        .filter(
            SensorReading.plot_id == plot.id,
            SensorReading.quality_flag == "valid",
            SensorReading.timestamp >= window_start,
        )
        .order_by(SensorReading.timestamp.desc())
        .limit(3)
        .all()
    )
    if len(hum_readings) == 3 and all(
        r.humidity is not None
        and r.humidity >= hum_min
        and r.air_temp is not None
        and d_temp_min <= r.air_temp <= d_temp_max
        for r in hum_readings
    ):
        a = _create_alert_if_not_suppressed(
            db,
            plot_id=plot.id,
            alert_type="disease_risk",
            severity="high",
            message=f"High fungal disease risk on {plot.name}",
            reason=f"Humidity stayed >= {hum_min:.0f}% with mild temperatures for {hum_duration_h}h.",
            dedup_hours=dedup_hours,
            now=now,
        )
        if a:
            created.append(a)

    # 4. Heavy rain forecast
    weather = get_plot_weather(db, plot)
    rain_24h = weather.daily_forecast[0].precipitation_mm if weather.daily_forecast else 0.0
    if rain_24h is not None and rain_24h >= heavy_rain_mm:
        a = _create_alert_if_not_suppressed(
            db,
            plot_id=plot.id,
            alert_type="heavy_rain",
            severity="medium",
            message=f"Heavy rain expected on {plot.name} ({rain_24h:.1f} mm)",
            reason="Pause irrigation and chemical spraying ahead of heavy rainfall.",
            dedup_hours=dedup_hours,
            now=now,
        )
        if a:
            created.append(a)

    # 5. Sensor offline > 6 hours
    devices = db.query(Device).filter(Device.plot_id == plot.id).all()
    for dev in devices:
        if dev.last_seen is None or (now - _ensure_utc(dev.last_seen)) > timedelta(hours=offline_hours):
            a = _create_alert_if_not_suppressed(
                db,
                plot_id=plot.id,
                alert_type="sensor_offline",
                severity="medium",
                message=f"Device {dev.id} offline on {plot.name}",
                reason=f"No telemetry received from {dev.id} for over {offline_hours} hours.",
                dedup_hours=dedup_hours,
                now=now,
            )
            if a:
                created.append(a)

    if created:
        db.commit()
        for item in created:
            db.refresh(item)
    return created
