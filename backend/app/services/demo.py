from datetime import datetime, timedelta, timezone

import uuid

from sqlalchemy.orm import Session

from app.models.entities import Alert, Device, Observation, Plot, WeatherCache
from app.schemas.phase1 import SensorPayload
from app.schemas.phase2 import DemoScenarioOut
from app.services.alerts import evaluate_plot_alerts
from app.services.validation import ingest_sensor_reading


def _get_or_create_sim_device(db: Session, plot_id: str) -> Device:
    device = db.query(Device).filter(Device.plot_id == plot_id).first()
    if device is None:
        device = Device(
            id=f"DEV-{plot_id}",
            plot_id=plot_id,
            mode="simulated",
            unit_type="soil_sensor",
            status="online",
            battery=88,
            signal=-70,
            last_seen=datetime.now(timezone.utc),
        )
        db.add(device)
        db.commit()
        db.refresh(device)
    return device


def _set_weather_override(db: Session, plot: Plot, rain_mm: float, temp_c: float, humidity_pct: float) -> None:
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    current = {
        "temperature_2m": temp_c,
        "relative_humidity_2m": humidity_pct,
        "precipitation": rain_mm,
        "wind_speed_10m": 10.0,
    }
    forecast = [
        {"date": today, "temp_max": temp_c + 2.0, "temp_min": temp_c - 6.0, "precipitation_mm": rain_mm, "weather_code": 63 if rain_mm > 10 else 1},
        {"date": tomorrow, "temp_max": temp_c + 1.0, "temp_min": temp_c - 6.0, "precipitation_mm": rain_mm * 0.5, "weather_code": 1},
    ]
    cache = db.query(WeatherCache).filter(WeatherCache.plot_id == plot.id).first()
    if cache is None:
        cache = WeatherCache(
            plot_id=plot.id,
            latitude=plot.centroid_lat,
            longitude=plot.centroid_lon,
            current_json=current,
            forecast_json=forecast,
            fetched_at=now,
        )
        db.add(cache)
    else:
        cache.current_json = current
        cache.forecast_json = forecast
        cache.fetched_at = now
    db.commit()


def trigger_demo_scenario(db: Session, plot: Plot, scenario: str) -> DemoScenarioOut:
    """Apply a live demo scenario for judges (F8) without deleting historical readings (M2)."""
    device = _get_or_create_sim_device(db, plot.id)
    now = datetime.now(timezone.utc)
    detail = ""

    if scenario == "dry_spell":
        _set_weather_override(db, plot, rain_mm=0.0, temp_c=33.0, humidity_pct=38.0)
        ingest_sensor_reading(
            db,
            SensorPayload(
                device_id=device.id,
                plot_id=plot.id,
                timestamp=now,
                soil_moisture=16.5,
                soil_temp=27.5,
                ph=6.8,
                ec=0.5,
                air_temp=33.0,
                humidity=38.0,
                battery=85,
                signal=-70,
            ),
        )
        detail = "Injected dry spell (16.5% soil moisture, 0 mm rain)."

    elif scenario == "high_humidity":
        _set_weather_override(db, plot, rain_mm=2.0, temp_c=24.0, humidity_pct=91.0)
        for offset in (2, 1, 0):
            ingest_sensor_reading(
                db,
                SensorPayload(
                    device_id=device.id,
                    plot_id=plot.id,
                    timestamp=now - timedelta(minutes=offset),
                    soil_moisture=44.0,
                    soil_temp=23.0,
                    ph=6.7,
                    ec=0.45,
                    air_temp=24.0,
                    humidity=91.0,
                    battery=85,
                    signal=-70,
                ),
            )
        detail = "Injected sustained 91% humidity at 24°C."

    elif scenario == "heavy_rain":
        _set_weather_override(db, plot, rain_mm=45.0, temp_c=25.0, humidity_pct=88.0)
        detail = "Injected 45 mm heavy rain forecast."

    elif scenario == "heat_wave":
        _set_weather_override(db, plot, rain_mm=0.0, temp_c=41.5, humidity_pct=28.0)
        ingest_sensor_reading(
            db,
            SensorPayload(
                device_id=device.id,
                plot_id=plot.id,
                timestamp=now,
                soil_moisture=28.0,
                soil_temp=33.0,
                ph=6.8,
                ec=0.48,
                air_temp=41.5,
                humidity=28.0,
                battery=84,
                signal=-72,
            ),
        )
        detail = "Injected 41.5°C heat wave reading."

    elif scenario == "sensor_fault":
        ingest_sensor_reading(
            db,
            SensorPayload(
                device_id=device.id,
                plot_id=plot.id,
                timestamp=now,
                soil_moisture=145.0,
                soil_temp=25.0,
                ph=12.5,
                ec=0.45,
                air_temp=29.0,
                humidity=60.0,
                battery=84,
                signal=-72,
            ),
        )
        detail = "Injected out-of-range reading; device marked 'check_sensor' (G4)."

    elif scenario == "robot_offline":
        device.last_seen = now - timedelta(hours=7)
        device.status = "offline"
        db.commit()
        detail = "Simulated robot offline (last seen 7 hours ago)."

    elif scenario == "pest_spotted":
        crop_key = plot.current_crop.strip().lower()
        if crop_key in ("rice", "paddy"):
            img_name = "simulated_rice_leaf_blast.jpg"
            label = "Rice___Leaf_Blast"
            pretty = "Rice Leaf Blast"
        elif crop_key == "groundnut":
            img_name = "simulated_groundnut_leaf_spot.jpg"
            label = "Groundnut___Leaf_spot"
            pretty = "Groundnut Leaf spot"
        else:
            img_name = "simulated_tomato_early_blight.jpg"
            label = "Tomato___Early_blight"
            pretty = "Tomato Early blight"

        obs = Observation(
            id=f"OBS-{uuid.uuid4().hex[:8].upper()}",
            plot_id=plot.id,
            image_path=img_name,
            predicted_label=label,
            confidence=0.88,
            source="Robot camera (simulated)",
            mode="simulated",
            verified=False,
            created_at=now,
        )
        db.add(obs)
        db.add(
            Alert(
                plot_id=plot.id,
                alert_type="pest_detected",
                severity="high",
                message=f"Pest/disease detected on {plot.name}: {pretty}",
                reason=f"Robot camera (simulated) detected {label} with 88% confidence.",
                acknowledged=False,
                created_at=now,
            )
        )
        db.commit()
        detail = f"Simulated camera unit spotted {label} (88% confidence)."

    elif scenario == "reset":
        _set_weather_override(db, plot, rain_mm=0.0, temp_c=28.5, humidity_pct=62.0)
        ingest_sensor_reading(
            db,
            SensorPayload(
                device_id=device.id,
                plot_id=plot.id,
                timestamp=now,
                soil_moisture=46.0,
                soil_temp=24.0,
                ph=6.7,
                ec=0.45,
                air_temp=28.5,
                humidity=62.0,
                battery=90,
                signal=-68,
            ),
        )
        detail = "Reset plot to normal baseline conditions."

    alerts = evaluate_plot_alerts(db, plot)
    return DemoScenarioOut(
        scenario=scenario,
        plot_id=plot.id,
        detail=detail,
        alerts_triggered=len(alerts),
    )
