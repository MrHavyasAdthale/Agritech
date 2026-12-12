from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# --- F9 & F10: Crop History, Rotation & Recommendation ---
class SeasonOut(BaseModel):
    id: int
    crop: str
    variety: str
    sowing_date: str
    harvest_date: str | None


class RotationSuggestionOut(BaseModel):
    crop: str
    family: str
    reason: str


class CropScoreOut(BaseModel):
    crop: str
    total_score: float
    breakdown: dict[str, float]
    reasons: list[str]


class PlotCropsOut(BaseModel):
    plot_id: str
    seasons: list[SeasonOut]
    rotation_suggestions: list[RotationSuggestionOut]
    recommendations: list[CropScoreOut]
    disclaimer: str = "Advisory. Confirm with your local agriculture officer."


# --- F11: Market Prices ---
class MarketPriceEntryOut(BaseModel):
    commodity: str
    market: str
    price_date: str
    min_price: float
    max_price: float
    modal_price: float
    source: str


class MarketOverviewOut(BaseModel):
    commodity: str
    prices: list[MarketPriceEntryOut]
    estimate_low: float
    estimate_likely: float
    estimate_high: float
    estimate_label: str = "Estimate"
    trend: Literal["rising", "stable", "falling"]


# --- F20: Field Rover Missions ---
class MissionCreateIn(BaseModel):
    sampling_pattern: Literal["grid", "zigzag", "free"] = "grid"
    point_spacing_m: float = Field(default=20.0, ge=5.0, le=100.0)
    device_id: str | None = None


class SamplePointOut(BaseModel):
    id: int
    point_number: int
    latitude: float
    longitude: float
    status: str
    skip_reason: str | None = None


class RoverPositionOut(BaseModel):
    timestamp: datetime
    latitude: float
    longitude: float
    heading: float
    speed: float
    battery: int


class MissionOut(BaseModel):
    id: str
    plot_id: str
    device_id: str
    status: str
    sampling_pattern: str
    point_spacing_m: float
    sample_points: list[SamplePointOut]
    positions: list[RoverPositionOut]
    is_simulated: bool = True


class MissionCommandIn(BaseModel):
    command: Literal["start", "pause", "resume", "return_to_dock", "emergency_stop"]


class RoverTelemetryIn(BaseModel):
    device_id: str
    latitude: float
    longitude: float
    heading: float = 0.0
    speed: float = 1.2
    battery: int = 90
    sample_point_id: int | None = None
    soil_moisture: float | None = None
    soil_temp: float | None = None
    ph: float | None = None
    ec: float | None = None
    depth_cm: float = 15.0


# --- F21: Soil Variability Map ---
class SoilGridCellOut(BaseModel):
    latitude: float
    longitude: float
    value: float
    zone: Literal["low", "medium", "high"]


class SoilMapOut(BaseModel):
    plot_id: str
    parameter: str
    sample_count: int
    cells: list[SoilGridCellOut]
    zone_notes: dict[str, str]
    label: str = "Estimated between sample points"
