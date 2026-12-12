from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(32), unique=True)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en")
    role: Mapped[str] = mapped_column(String(32), default="farmer")
    rover_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    configured_plot_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    plot_count: Mapped[int] = mapped_column(Integer, default=0)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    farms: Mapped[list["Farm"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Farm(Base):
    __tablename__ = "farms"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    location_name: Mapped[str] = mapped_column(String(120), default="")

    user: Mapped["User"] = relationship(back_populates="farms")
    plots: Mapped[list["Plot"]] = relationship(back_populates="farm", cascade="all, delete-orphan")


class Plot(Base):
    __tablename__ = "plots"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    # GeoJSON-style list of [lon, lat] ring coordinates: [[[lon, lat], ...]]
    boundary_coordinates: Mapped[list[Any]] = mapped_column(JSON)
    centroid_lat: Mapped[float] = mapped_column(Float)
    centroid_lon: Mapped[float] = mapped_column(Float)
    area_hectares: Mapped[float] = mapped_column(Float)
    area_acres: Mapped[float] = mapped_column(Float)
    soil_type: Mapped[str] = mapped_column(String(64), default="Loam")
    irrigation_source: Mapped[str] = mapped_column(String(64), default="Borewell")
    current_crop: Mapped[str] = mapped_column(String(64), default="Rice")
    color_hex: Mapped[str] = mapped_column(String(16), default="#2E7D32")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    farm: Mapped["Farm"] = relationship(back_populates="plots")
    devices: Mapped[list["Device"]] = relationship(back_populates="plot", cascade="all, delete-orphan")
    readings: Mapped[list["SensorReading"]] = relationship(back_populates="plot", cascade="all, delete-orphan")
    lab_tests: Mapped[list["LabSoilTest"]] = relationship(back_populates="plot", cascade="all, delete-orphan")
    seasons: Mapped[list["Season"]] = relationship(back_populates="plot", cascade="all, delete-orphan")


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"))
    mode: Mapped[str] = mapped_column(String(16), default="simulated")  # simulated | real
    unit_type: Mapped[str] = mapped_column(String(32), default="soil_sensor")
    status: Mapped[str] = mapped_column(String(32), default="offline")  # online | offline | check_sensor
    battery: Mapped[int] = mapped_column(Integer, default=100)
    signal: Mapped[int] = mapped_column(Integer, default=-70)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    owner_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latest_moisture: Mapped[float | None] = mapped_column(Float, nullable=True)
    latest_soil_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    latest_ph: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_samples_collected: Mapped[int] = mapped_column(Integer, default=0)

    plot: Mapped["Plot"] = relationship(back_populates="devices")
    readings: Mapped[list["SensorReading"]] = relationship(back_populates="device", cascade="all, delete-orphan")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (UniqueConstraint("device_id", "timestamp", name="uq_device_timestamp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    soil_moisture: Mapped[float | None] = mapped_column(Float, nullable=True)
    soil_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    ph: Mapped[float | None] = mapped_column(Float, nullable=True)
    ec: Mapped[float | None] = mapped_column(Float, nullable=True)
    air_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity: Mapped[float | None] = mapped_column(Float, nullable=True)
    battery: Mapped[int | None] = mapped_column(Integer, nullable=True)
    signal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    depth_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    mission_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sample_point_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mode: Mapped[str] = mapped_column(String(16), default="simulated")
    quality_flag: Mapped[str] = mapped_column(String(16), default="valid")  # valid | invalid
    invalid_fields: Mapped[list[str]] = mapped_column(JSON, default=list)

    device: Mapped["Device"] = relationship(back_populates="readings")
    plot: Mapped["Plot"] = relationship(back_populates="readings")


class LabSoilTest(Base):
    __tablename__ = "lab_soil_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    tested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    nitrogen: Mapped[float | None] = mapped_column(Float, nullable=True)
    phosphorus: Mapped[float | None] = mapped_column(Float, nullable=True)
    potassium: Mapped[float | None] = mapped_column(Float, nullable=True)
    organic_carbon: Mapped[float | None] = mapped_column(Float, nullable=True)
    ph: Mapped[float | None] = mapped_column(Float, nullable=True)
    ec: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="manual")

    plot: Mapped["Plot"] = relationship(back_populates="lab_tests")


class Season(Base):
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    crop: Mapped[str] = mapped_column(String(64))
    variety: Mapped[str] = mapped_column(String(64), default="")
    sowing_date: Mapped[str] = mapped_column(String(32))
    harvest_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    yield_kg: Mapped[float | None] = mapped_column(Float, nullable=True)

    plot: Mapped["Plot"] = relationship(back_populates="seasons")


class WeatherCache(Base):
    __tablename__ = "weather_cache"

    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), primary_key=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    current_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    forecast_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RoverMission(Base):
    __tablename__ = "rover_missions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(32), default="planned")
    sampling_pattern: Mapped[str] = mapped_column(String(32), default="grid")
    point_spacing_m: Mapped[float] = mapped_column(Float, default=15.0)
    planned_route: Mapped[list[Any]] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    distance_m: Mapped[float] = mapped_column(Float, default=0.0)
    battery_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    battery_end: Mapped[int | None] = mapped_column(Integer, nullable=True)


class SamplePoint(Base):
    __tablename__ = "sample_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mission_id: Mapped[str] = mapped_column(ForeignKey("rover_missions.id", ondelete="CASCADE"), index=True)
    point_number: Mapped[int] = mapped_column(Integer)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    skip_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)


class RoverPosition(Base):
    __tablename__ = "rover_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    mission_id: Mapped[str] = mapped_column(ForeignKey("rover_missions.id", ondelete="CASCADE"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    heading: Mapped[float] = mapped_column(Float, default=0.0)
    speed: Mapped[float] = mapped_column(Float, default=0.0)
    battery: Mapped[int] = mapped_column(Integer, default=100)


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    image_path: Mapped[str] = mapped_column(String(255), default="")
    predicted_label: Mapped[str] = mapped_column(String(120))
    confidence: Mapped[float] = mapped_column(Float)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(64), default="mobile_camera")
    mode: Mapped[str] = mapped_column(String(16), default="real")
    verified: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    alert_type: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(32))  # low | medium | high
    message: Mapped[str] = mapped_column(String(255))
    reason: Mapped[str] = mapped_column(String(500))
    acknowledged: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    rec_type: Mapped[str] = mapped_column(String(64))  # irrigation | fertilizer | crop
    output_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    inputs_used: Mapped[dict[str, Any]] = mapped_column(JSON)
    explanation_text: Mapped[str] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class MarketPrice(Base):
    __tablename__ = "market_prices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    commodity: Mapped[str] = mapped_column(String(64), index=True)
    market: Mapped[str] = mapped_column(String(120))
    price_date: Mapped[str] = mapped_column(String(32), index=True)
    min_price: Mapped[float] = mapped_column(Float)
    max_price: Mapped[float] = mapped_column(Float)
    modal_price: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(32), default="mock")


class ExpenseEntry(Base):
    __tablename__ = "expense_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plot_id: Mapped[str] = mapped_column(ForeignKey("plots.id", ondelete="CASCADE"), index=True)
    season_id: Mapped[int | None] = mapped_column(ForeignKey("seasons.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(64))
    amount: Mapped[float] = mapped_column(Float)
    entry_date: Mapped[str] = mapped_column(String(32))
    note: Mapped[str] = mapped_column(String(255), default="")
