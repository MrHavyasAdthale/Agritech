from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# --- F1: Plot Mapping & Management ---
class PlotCreate(BaseModel):
    farm_id: str = "FARM-001"
    name: str = Field(min_length=1, max_length=120)
    # List of [lon, lat] points forming the outer polygon ring
    coordinates: list[list[float]] = Field(min_length=3)
    soil_type: str = "Loam"
    irrigation_source: str = "Borewell"
    current_crop: str = "Rice"
    color_hex: str = "#2E7D32"


class PlotUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    coordinates: list[list[float]] | None = Field(default=None, min_length=3)
    soil_type: str | None = None
    irrigation_source: str | None = None
    current_crop: str | None = None
    color_hex: str | None = None


class PlotOut(BaseModel):
    id: str
    farm_id: str
    name: str
    coordinates: list[list[float]]
    centroid_lat: float
    centroid_lon: float
    area_hectares: float
    area_acres: float
    soil_type: str
    irrigation_source: str
    current_crop: str
    color_hex: str
    health_status: Literal["good", "attention", "act_now", "unknown"] = "unknown"


# --- F2: Live Soil Monitoring ---
class SensorPayload(BaseModel):
    device_id: str
    plot_id: str
    timestamp: datetime
    soil_moisture: float | None = None
    soil_temp: float | None = None
    ph: float | None = None
    ec: float | None = None
    air_temp: float | None = None
    humidity: float | None = None
    battery: int | None = None
    signal: int | None = None


class DeviceStatusOut(BaseModel):
    id: str
    plot_id: str
    mode: str
    unit_type: str
    status: str
    is_online: bool
    battery: int
    signal: int
    last_seen: datetime | None


class SensorReadingOut(BaseModel):
    id: int
    device_id: str
    plot_id: str
    timestamp: datetime
    soil_moisture: float | None
    soil_temp: float | None
    ph: float | None
    ec: float | None
    air_temp: float | None
    humidity: float | None
    battery: int | None
    signal: int | None
    mode: str
    quality_flag: str
    invalid_fields: list[str]


class LivePlotSoilOut(BaseModel):
    plot_id: str
    devices: list[DeviceStatusOut]
    latest_reading: SensorReadingOut | None
    is_simulated: bool


# --- F3: Soil History & Trends ---
class HistoryPointOut(BaseModel):
    bucket: str
    soil_moisture: float | None
    soil_temp: float | None
    ph: float | None
    ec: float | None
    air_temp: float | None
    humidity: float | None


class LabSoilTestOut(BaseModel):
    id: int
    plot_id: str
    tested_at: datetime
    nitrogen: float | None
    phosphorus: float | None
    potassium: float | None
    organic_carbon: float | None
    ph: float | None
    ec: float | None
    source: str


class PlotHistoryOut(BaseModel):
    plot_id: str
    range: str
    series: list[HistoryPointOut]
    lab_tests: list[LabSoilTestOut]


# --- F4: Weather Forecast ---
class DailyForecastOut(BaseModel):
    date: str
    temp_max: float | None
    temp_min: float | None
    precipitation_mm: float | None
    weather_code: int | None


class WeatherOut(BaseModel):
    plot_id: str
    temperature_c: float | None
    humidity_pct: float | None
    wind_speed_kmh: float | None
    precipitation_mm: float | None
    daily_forecast: list[DailyForecastOut]
    last_updated: datetime
    is_cached_fallback: bool = False
