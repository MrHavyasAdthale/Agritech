from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Alert, Device, Observation, Plot
from app.schemas.phase3 import ObservationCreate, ObservationOut
from app.services.knowledge import CONFIDENCE_THRESHOLD, UNCERTAIN_MESSAGE, get_disease_details, classify_uploaded_filename

router = APIRouter(tags=["observations"])


def _to_observation_out(obs: Observation) -> ObservationOut:
    is_uncertain = obs.confidence < CONFIDENCE_THRESHOLD
    details = None if is_uncertain else get_disease_details(obs.predicted_label)
    return ObservationOut(
        id=obs.id,
        plot_id=obs.plot_id,
        predicted_label=obs.predicted_label,
        confidence=obs.confidence,
        is_uncertain=is_uncertain,
        uncertainty_message=UNCERTAIN_MESSAGE if is_uncertain else None,
        source=obs.source,
        mode=obs.mode,
        verified=obs.verified,
        created_at=obs.created_at,
        more_details=details,
    )


@router.post("/api/observations", response_model=ObservationOut, status_code=status.HTTP_201_CREATED)
def create_observation(body: ObservationCreate, db: Session = Depends(get_db)) -> ObservationOut:
    plot = db.query(Plot).filter(Plot.id == body.plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail=f"Plot '{body.plot_id}' not found.")

    obs_id = body.id or f"OBS-{uuid.uuid4().hex[:8].upper()}"
    existing = db.query(Observation).filter(Observation.id == obs_id).first()
    if existing is not None:
        return _to_observation_out(existing)

    obs = Observation(
        id=obs_id,
        plot_id=body.plot_id,
        predicted_label=body.predicted_label,
        confidence=body.confidence,
        latitude=body.latitude,
        longitude=body.longitude,
        source=body.source,
        mode=body.mode,
        verified=False,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return _to_observation_out(obs)


@router.get("/api/observations", response_model=list[ObservationOut])
def list_observations(plot_id: str | None = None, db: Session = Depends(get_db)) -> list[ObservationOut]:
    query = db.query(Observation)
    if plot_id is not None:
        query = query.filter(Observation.plot_id == plot_id)
    rows = query.order_by(Observation.created_at.desc()).all()
    return [_to_observation_out(r) for r in rows]


@router.post("/api/devices/{device_id}/images", response_model=ObservationOut, status_code=status.HTTP_201_CREATED)
async def upload_device_image(
    device_id: str,
    plot_id: str = Form(...),
    timestamp: str | None = Form(default=None),
    mode: str | None = Form(default=None),
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ObservationOut:
    """Shared image ingestion endpoint for camera simulator and ESP32-CAM (Section 3.7)."""
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail=f"Plot '{plot_id}' not found.")

    device = db.query(Device).filter(Device.id == device_id).first()
    resolved_mode = mode or (device.mode if device else "simulated")
    source_label = "Robot camera (simulated)" if resolved_mode == "simulated" else "Robot camera (live)"

    await image.read()
    label, confidence = classify_uploaded_filename(image.filename or "leaf.jpg")

    obs = Observation(
        id=f"OBS-{uuid.uuid4().hex[:8].upper()}",
        plot_id=plot_id,
        image_path=image.filename or "upload.jpg",
        predicted_label=label,
        confidence=confidence,
        source=source_label,
        mode=resolved_mode,
        verified=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(obs)

    if confidence >= CONFIDENCE_THRESHOLD and not label.endswith("healthy"):
        db.add(
            Alert(
                plot_id=plot_id,
                alert_type="pest_detected",
                severity="high",
                message=f"Pest/disease detected on {plot.name}: {label.replace('___', ' ')}",
                reason=f"{source_label} detected {label} with {int(confidence * 100)}% confidence.",
                acknowledged=False,
            )
        )

    db.commit()
    db.refresh(obs)
    return _to_observation_out(obs)
