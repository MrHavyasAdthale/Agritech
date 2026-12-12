from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import load_crops_config
from app.models.entities import Plot, SensorReading
from app.schemas.phase2 import IrrigationAdviceOut
from app.services.weather import get_plot_weather


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _estimate_et0_mm(temp_c: float, humidity_pct: float) -> float:
    """Simple FAO-56-inspired daily reference evapotranspiration estimate (mm/day)."""
    temp_factor = max(1.0, (temp_c - 10.0) * 0.22)
    dryness_factor = max(0.6, (100.0 - humidity_pct) / 40.0)
    return round(min(9.5, temp_factor * dryness_factor), 2)


def compute_irrigation_advice(
    db: Session,
    plot: Plot,
    growth_stage: str = "mid",
) -> IrrigationAdviceOut:
    """Calculate smart irrigation advice using FAO-56 ET0 * Kc, forecast rain, and moisture (F5)."""
    crops = load_crops_config()
    crop_key = plot.current_crop.strip().lower()
    crop_cfg = crops.get(crop_key, {"kc": {"initial": 0.7, "mid": 1.1, "late": 0.8}, "moisture_min": 30.0})
    kc = float(crop_cfg.get("kc", {}).get(growth_stage, 1.0))
    moisture_min = float(crop_cfg.get("moisture_min", 30.0))

    latest_valid = (
        db.query(SensorReading)
        .filter(SensorReading.plot_id == plot.id, SensorReading.quality_flag == "valid")
        .order_by(SensorReading.timestamp.desc())
        .first()
    )

    now = datetime.now(timezone.utc)
    stale_warning: str | None = None
    if latest_valid is None:
        stale_warning = "No valid sensor reading available; using baseline weather estimate."
        soil_moisture = moisture_min
        air_temp = 29.0
        humidity = 60.0
    else:
        age = now - _ensure_utc(latest_valid.timestamp)
        if age > timedelta(hours=6):
            stale_warning = "Latest valid sensor reading is older than 6 hours (Guardrail G3)."
        soil_moisture = latest_valid.soil_moisture if latest_valid.soil_moisture is not None else moisture_min
        air_temp = latest_valid.air_temp if latest_valid.air_temp is not None else 29.0
        humidity = latest_valid.humidity if latest_valid.humidity is not None else 60.0

    weather = get_plot_weather(db, plot)
    forecast_rain_48h = sum((d.precipitation_mm or 0.0) for d in weather.daily_forecast[:2])
    ref_temp = weather.temperature_c if weather.temperature_c is not None else air_temp
    ref_hum = weather.humidity_pct if weather.humidity_pct is not None else humidity

    et0 = _estimate_et0_mm(ref_temp, ref_hum)
    crop_et_mm = round(et0 * kc, 2)
    net_need_mm = round(max(0.0, crop_et_mm * 2.0 - forecast_rain_48h), 1)

    if forecast_rain_48h >= 15.0:
        action = "Skip"
        amount_mm = 0.0
        explanation = (
            f"Significant rain ({forecast_rain_48h:.1f} mm) is forecast in the next 48 hours, "
            f"covering the {crop_et_mm:.1f} mm/day crop water need."
        )
    elif soil_moisture < moisture_min:
        action = "Irrigate today"
        deficit_mm = max(10.0, round((moisture_min - soil_moisture) * 0.8 + net_need_mm, 1))
        amount_mm = deficit_mm
        explanation = (
            f"Soil moisture ({soil_moisture:.1f}%) is below the {plot.current_crop} threshold "
            f"({moisture_min:.1f}%) with only {forecast_rain_48h:.1f} mm rain forecast."
        )
    elif soil_moisture < moisture_min + 8.0 and net_need_mm > 4.0:
        action = "Irrigate in 2 days"
        amount_mm = round(max(8.0, net_need_mm), 1)
        explanation = (
            f"Soil moisture ({soil_moisture:.1f}%) is currently adequate, but crop water demand "
            f"({crop_et_mm:.1f} mm/day, Kc={kc}) will require irrigation in 2 days."
        )
    else:
        action = "Skip"
        amount_mm = 0.0
        explanation = (
            f"Soil moisture ({soil_moisture:.1f}%) is well above the {moisture_min:.1f}% threshold."
        )

    # 1 mm over 1 hectare = 10,000 litres
    amount_litres = round(amount_mm * plot.area_hectares * 10_000.0, 0)

    return IrrigationAdviceOut(
        plot_id=plot.id,
        crop=plot.current_crop,
        growth_stage=growth_stage,
        action=action,
        amount_mm=amount_mm,
        amount_litres=amount_litres,
        why={
            "soil_moisture_pct": soil_moisture,
            "moisture_threshold_pct": moisture_min,
            "et0_mm_day": et0,
            "kc": kc,
            "crop_et_mm_day": crop_et_mm,
            "forecast_rain_48h_mm": round(forecast_rain_48h, 1),
            "plot_area_ha": plot.area_hectares,
        },
        explanation=explanation,
        stale_warning=stale_warning,
    )
