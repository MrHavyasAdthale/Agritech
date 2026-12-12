from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import Plot, WeatherCache
from app.schemas.phase1 import DailyForecastOut, WeatherOut

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _fetch_open_meteo(lat: float, lon: float) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,weather_code",
        "forecast_days": 7,
        "timezone": "auto",
    }
    with httpx.Client(timeout=8.0) as client:
        resp = client.get(OPEN_METEO_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    current = data.get("current", {})
    daily = data.get("daily", {})
    dates = daily.get("time", [])
    tmax = daily.get("temperature_2m_max", [])
    tmin = daily.get("temperature_2m_min", [])
    precip = daily.get("precipitation_sum", [])
    codes = daily.get("weather_code", [])

    forecast = []
    for idx, day in enumerate(dates):
        forecast.append(
            {
                "date": day,
                "temp_max": tmax[idx] if idx < len(tmax) else None,
                "temp_min": tmin[idx] if idx < len(tmin) else None,
                "precipitation_mm": precip[idx] if idx < len(precip) else None,
                "weather_code": codes[idx] if idx < len(codes) else None,
            }
        )
    return current, forecast


def _to_weather_out(plot_id: str, cache: WeatherCache, is_fallback: bool) -> WeatherOut:
    current = cache.current_json or {}
    return WeatherOut(
        plot_id=plot_id,
        temperature_c=current.get("temperature_2m"),
        humidity_pct=current.get("relative_humidity_2m"),
        wind_speed_kmh=current.get("wind_speed_10m"),
        precipitation_mm=current.get("precipitation"),
        daily_forecast=[DailyForecastOut(**item) for item in (cache.forecast_json or [])],
        last_updated=_ensure_utc(cache.fetched_at),
        is_cached_fallback=is_fallback,
    )


def get_plot_weather(db: Session, plot: Plot) -> WeatherOut:
    """Return 7-day weather forecast from 1-hour cache or Open-Meteo with graceful fallback (M10)."""
    now = datetime.now(timezone.utc)
    ttl = timedelta(minutes=settings.weather_cache_ttl_minutes)
    cache = db.query(WeatherCache).filter(WeatherCache.plot_id == plot.id).first()

    if cache is not None and (now - _ensure_utc(cache.fetched_at)) <= ttl:
        return _to_weather_out(plot.id, cache, is_fallback=False)

    try:
        current, forecast = _fetch_open_meteo(plot.centroid_lat, plot.centroid_lon)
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
            cache.latitude = plot.centroid_lat
            cache.longitude = plot.centroid_lon
            cache.current_json = current
            cache.forecast_json = forecast
            cache.fetched_at = now
        db.commit()
        db.refresh(cache)
        return _to_weather_out(plot.id, cache, is_fallback=False)
    except Exception:
        if cache is not None:
            return _to_weather_out(plot.id, cache, is_fallback=True)
        return WeatherOut(
            plot_id=plot.id,
            temperature_c=None,
            humidity_pct=None,
            wind_speed_kmh=None,
            precipitation_mm=None,
            daily_forecast=[],
            last_updated=now,
            is_cached_fallback=True,
        )
