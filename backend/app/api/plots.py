import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Device, Farm, Plot, SensorReading, User
from app.schemas.phase1 import (
    DeviceStatusOut,
    LivePlotSoilOut,
    PlotCreate,
    PlotHistoryOut,
    PlotOut,
    PlotUpdate,
    SensorReadingOut,
    WeatherOut,
)
from app.services.history import get_plot_history
from app.services.spatial import validate_and_measure_polygon
from app.services.validation import is_device_online
from app.services.weather import get_plot_weather

router = APIRouter(prefix="/api/plots", tags=["plots"])


def _compute_health_status(db: Session, plot_id: str) -> str:
    latest = (
        db.query(SensorReading)
        .filter(SensorReading.plot_id == plot_id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    if latest is None:
        return "unknown"
    if latest.quality_flag == "invalid":
        return "act_now"
    if latest.soil_moisture is not None and latest.soil_moisture < 25.0:
        return "attention"
    return "good"


def _to_plot_out(db: Session, plot: Plot) -> PlotOut:
    ring = plot.boundary_coordinates[0] if plot.boundary_coordinates else []
    return PlotOut(
        id=plot.id,
        farm_id=plot.farm_id,
        name=plot.name,
        coordinates=ring,
        centroid_lat=plot.centroid_lat,
        centroid_lon=plot.centroid_lon,
        area_hectares=plot.area_hectares,
        area_acres=plot.area_acres,
        soil_type=plot.soil_type,
        irrigation_source=plot.irrigation_source,
        current_crop=plot.current_crop,
        color_hex=plot.color_hex,
        health_status=_compute_health_status(db, plot.id),
    )


@router.get("", response_model=list[PlotOut])
def list_plots(db: Session = Depends(get_db)) -> list[PlotOut]:
    plots = db.query(Plot).order_by(Plot.created_at.asc()).all()
    return [_to_plot_out(db, plot) for plot in plots]


@router.post("", response_model=PlotOut, status_code=status.HTTP_201_CREATED)
def create_plot(body: PlotCreate, db: Session = Depends(get_db)) -> PlotOut:
    farm = db.query(Farm).filter(Farm.id == body.farm_id).first()
    if farm is None:
        raise HTTPException(status_code=404, detail=f"Farm '{body.farm_id}' not found.")

    try:
        metrics = validate_and_measure_polygon(body.coordinates)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    plot = Plot(
        id=f"PLOT-{uuid.uuid4().hex[:8].upper()}",
        farm_id=body.farm_id,
        name=body.name,
        boundary_coordinates=[metrics.coordinates],
        centroid_lat=metrics.centroid_lat,
        centroid_lon=metrics.centroid_lon,
        area_hectares=metrics.area_hectares,
        area_acres=metrics.area_acres,
        soil_type=body.soil_type,
        irrigation_source=body.irrigation_source,
        current_crop=body.current_crop,
        color_hex=body.color_hex,
    )
    db.add(plot)
    db.flush()
    _sync_user_plot_count(db, farm)
    db.commit()
    db.refresh(plot)
    return _to_plot_out(db, plot)


def _sync_user_plot_count(db: Session, farm: Farm | None) -> None:
    if farm is None:
        return
    user = db.query(User).filter(User.id == farm.user_id).first()
    if user is None:
        return
    farm_ids = [f.id for f in db.query(Farm).filter(Farm.user_id == user.id).all()]
    user.plot_count = db.query(Plot).filter(Plot.farm_id.in_(farm_ids)).count() if farm_ids else 0


@router.get("/{plot_id}", response_model=PlotOut)
def get_plot(plot_id: str, db: Session = Depends(get_db)) -> PlotOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return _to_plot_out(db, plot)


@router.patch("/{plot_id}", response_model=PlotOut)
def update_plot(plot_id: str, body: PlotUpdate, db: Session = Depends(get_db)) -> PlotOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")

    if body.coordinates is not None:
        try:
            metrics = validate_and_measure_polygon(body.coordinates)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        plot.boundary_coordinates = [metrics.coordinates]
        plot.centroid_lat = metrics.centroid_lat
        plot.centroid_lon = metrics.centroid_lon
        plot.area_hectares = metrics.area_hectares
        plot.area_acres = metrics.area_acres

    for field in ("name", "soil_type", "irrigation_source", "current_crop", "color_hex"):
        value = getattr(body, field)
        if value is not None:
            setattr(plot, field, value)

    db.commit()
    db.refresh(plot)
    return _to_plot_out(db, plot)


@router.delete("/{plot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plot(plot_id: str, db: Session = Depends(get_db)) -> None:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    farm = db.query(Farm).filter(Farm.id == plot.farm_id).first()
    db.delete(plot)
    db.flush()
    _sync_user_plot_count(db, farm)
    db.commit()


@router.get("/{plot_id}/live", response_model=LivePlotSoilOut)
def get_plot_live_soil(plot_id: str, db: Session = Depends(get_db)) -> LivePlotSoilOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")

    devices = db.query(Device).filter(Device.plot_id == plot_id).all()
    device_out = [
        DeviceStatusOut(
            id=d.id,
            plot_id=d.plot_id,
            mode=d.mode,
            unit_type=d.unit_type,
            status=d.status,
            is_online=is_device_online(d.last_seen),
            battery=d.battery,
            signal=d.signal,
            last_seen=d.last_seen,
        )
        for d in devices
    ]

    latest = (
        db.query(SensorReading)
        .filter(SensorReading.plot_id == plot_id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    reading_out = (
        SensorReadingOut(
            id=latest.id,
            device_id=latest.device_id,
            plot_id=latest.plot_id,
            timestamp=latest.timestamp,
            soil_moisture=latest.soil_moisture,
            soil_temp=latest.soil_temp,
            ph=latest.ph,
            ec=latest.ec,
            air_temp=latest.air_temp,
            humidity=latest.humidity,
            battery=latest.battery,
            signal=latest.signal,
            mode=latest.mode,
            quality_flag=latest.quality_flag,
            invalid_fields=latest.invalid_fields or [],
        )
        if latest
        else None
    )

    is_simulated = any(d.mode == "simulated" for d in devices) or (
        reading_out is not None and reading_out.mode == "simulated"
    )
    return LivePlotSoilOut(
        plot_id=plot_id,
        devices=device_out,
        latest_reading=reading_out,
        is_simulated=is_simulated,
    )


@router.get("/{plot_id}/history", response_model=PlotHistoryOut)
def get_plot_soil_history(
    plot_id: str,
    range: str = Query(default="week", pattern="^(day|week|month|season)$"),
    db: Session = Depends(get_db),
) -> PlotHistoryOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return get_plot_history(db, plot_id, range)


@router.get("/{plot_id}/weather", response_model=WeatherOut)
def get_plot_weather_forecast(plot_id: str, db: Session = Depends(get_db)) -> WeatherOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return get_plot_weather(db, plot)
