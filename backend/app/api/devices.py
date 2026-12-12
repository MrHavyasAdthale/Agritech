from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Plot
from app.schemas.phase1 import SensorPayload, SensorReadingOut
from app.services.validation import ingest_sensor_reading

router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.post("/{device_id}/readings", response_model=SensorReadingOut, status_code=status.HTTP_201_CREATED)
def post_device_reading(
    device_id: str,
    payload: SensorPayload,
    db: Session = Depends(get_db),
) -> SensorReadingOut:
    if payload.device_id != device_id:
        raise HTTPException(status_code=422, detail="device_id in path and payload must match.")

    plot = db.query(Plot).filter(Plot.id == payload.plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail=f"Plot '{payload.plot_id}' not found.")

    reading = ingest_sensor_reading(db, payload)
    return SensorReadingOut(
        id=reading.id,
        device_id=reading.device_id,
        plot_id=reading.plot_id,
        timestamp=reading.timestamp,
        soil_moisture=reading.soil_moisture,
        soil_temp=reading.soil_temp,
        ph=reading.ph,
        ec=reading.ec,
        air_temp=reading.air_temp,
        humidity=reading.humidity,
        battery=reading.battery,
        signal=reading.signal,
        mode=reading.mode,
        quality_flag=reading.quality_flag,
        invalid_fields=reading.invalid_fields or [],
    )
