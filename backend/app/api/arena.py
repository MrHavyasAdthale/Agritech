from datetime import datetime, timezone
import math
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Device, Farm, Plot, RoverMission, RoverPosition, SensorReading, User
from app.schemas.phase1 import SensorPayload
from app.schemas.phase4 import MissionCreateIn, RoverTelemetryIn
from app.services.irrigation import compute_irrigation_advice
from app.services.rover import apply_mission_command, create_rover_mission, get_soil_variability_map, ingest_rover_telemetry
from app.services.validation import ingest_sensor_reading

router = APIRouter(tags=["judge_demo"])

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
ARENA_HTML = STATIC_DIR / "rover_arena.html"
STITCH_DIR = STATIC_DIR / "stitch"
STITCH_PAGES = {"index", "home", "demo_control", "admin_console", "agronomist"}

_LATEST_WOKWI: dict[str, Any] | None = None


@router.get("/", include_in_schema=False)
def root_redirect() -> RedirectResponse:
    """Redirect root URL directly to the Virtual Rover Arena."""
    return RedirectResponse(url="/demo/rover")


@router.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@router.get("/demo/rover", response_class=HTMLResponse)
def virtual_rover_arena() -> HTMLResponse:
    """Serve the interactive Virtual Rover Arena for hackathon judges."""
    return HTMLResponse(content=ARENA_HTML.read_text(encoding="utf-8"))


@router.post("/api/wokwi/ingest")
def ingest_wokwi_reading(payload: dict[str, Any], db: Session = Depends(get_db)) -> dict[str, Any]:
    """Receive live Wokwi ESP32 JSON telemetry, store in DB, and expose to the Arena."""
    global _LATEST_WOKWI
    now = datetime.now(timezone.utc)
    device_id = str(payload.get("device_id", "ROV-AGRI-001"))
    plot_id = str(payload.get("plot_id", "PLOT-001"))

    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is not None:
        if db.query(Device).filter(Device.id == device_id).first() is None:
            db.add(Device(id=device_id, plot_id=plot_id, mode="simulated", unit_type="rover", status="online", last_seen=now))
            db.commit()
        ingest_sensor_reading(
            db,
            SensorPayload(
                device_id=device_id,
                plot_id=plot_id,
                timestamp=now,
                soil_moisture=payload.get("soil_moisture"),
                soil_temp=payload.get("soil_temp"),
                ph=payload.get("ph"),
                ec=payload.get("ec"),
                air_temp=payload.get("air_temp"),
                humidity=payload.get("humidity"),
                battery=payload.get("battery"),
            ),
        )

    _LATEST_WOKWI = {**payload, "received_at": now.isoformat()}
    return {"status": "ok", "latest": _LATEST_WOKWI}


@router.get("/api/wokwi/latest")
def get_latest_wokwi() -> dict[str, Any]:
    """Return the latest Wokwi ESP32 telemetry packet for the Virtual Rover Arena."""
    return {"connected": _LATEST_WOKWI is not None, "data": _LATEST_WOKWI}


class RunSimulatedRobotIn(BaseModel):
    robot_id: str = Field(min_length=2, max_length=64)
    sampling_pattern: str = "free"
    point_spacing_m: float = 40.0


@router.post("/api/plots/{plot_id}/missions/run-simulated")
def run_simulated_robot_across_field(
    plot_id: str,
    body: RunSimulatedRobotIn,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Bind the given Robot ID, run across the plot using live Wokwi baseline, and return full output."""
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")

    pattern = body.sampling_pattern if body.sampling_pattern in ("grid", "zigzag", "free") else "free"
    mission = create_rover_mission(
        db,
        plot,
        MissionCreateIn(sampling_pattern=pattern, point_spacing_m=body.point_spacing_m, device_id=body.robot_id),
    )

    from app.models.entities import RoverMission

    mission_row = db.query(RoverMission).filter(RoverMission.id == mission.id).first()
    assert mission_row is not None
    apply_mission_command(db, mission_row, "start")

    # Use live Wokwi reading as baseline if available
    w = _LATEST_WOKWI or {}
    base_moisture = float(w.get("soil_moisture") or 38.0)
    base_temp = float(w.get("soil_temp") or 24.5)
    base_ph = float(w.get("ph") or 6.7)
    base_bat = int(w.get("battery") or 95)

    pts = mission.sample_points
    base_lat = pts[0].latitude
    base_lon = pts[0].longitude
    point_outputs: list[dict[str, Any]] = []

    for idx, pt in enumerate(pts):
        dx = (pt.longitude - base_lon) * 10_000.0
        dy = (pt.latitude - base_lat) * 10_000.0
        m_val = round(max(5.0, min(95.0, base_moisture + 4.0 * math.sin(dx) + 2.5 * math.cos(dy))), 1)
        ph_val = round(max(3.5, min(9.5, base_ph + 0.15 * math.cos(dx))), 2)
        bat_val = max(22, base_bat - idx)

        mission = ingest_rover_telemetry(
            db,
            mission_row,
            plot,
            RoverTelemetryIn(
                device_id=body.robot_id,
                latitude=pt.latitude,
                longitude=pt.longitude,
                battery=bat_val,
                sample_point_id=pt.id,
                soil_moisture=m_val,
                soil_temp=base_temp,
                ph=ph_val,
                ec=0.45,
            ),
        )
        point_outputs.append(
            {
                "point_number": pt.point_number,
                "latitude": pt.latitude,
                "longitude": pt.longitude,
                "soil_moisture": m_val,
                "soil_temp": base_temp,
                "ph": ph_val,
            }
        )

    soil_map = get_soil_variability_map(db, plot, parameter="soil_moisture")
    avg_m = round(sum(p["soil_moisture"] for p in point_outputs) / len(point_outputs), 1) if point_outputs else None
    avg_t = round(sum(p["soil_temp"] for p in point_outputs) / len(point_outputs), 1) if point_outputs else None
    avg_ph = round(sum(p["ph"] for p in point_outputs) / len(point_outputs), 2) if point_outputs else None
    recommendations = _build_rover_recommendations(db, plot, avg_m, avg_t, avg_ph)
    return {
        "mission": mission.model_dump(mode="json"),
        "wokwi_connected": _LATEST_WOKWI is not None,
        "point_outputs": point_outputs,
        "soil_map_cells": len(soil_map.cells),
        "soil_map_label": soil_map.label,
        "recommendations": recommendations,
    }


def _build_rover_recommendations(
    db: Session,
    plot: Plot,
    moisture: float | None,
    temp: float | None,
    ph: float | None,
) -> list[dict[str, str]]:
    """Generate actionable recommendations from stored rover readings when required."""
    recs: list[dict[str, str]] = []
    advice = compute_irrigation_advice(db, plot)
    if advice.action == "Irrigate today":
        recs.append(
            {
                "title": f"Irrigation Required ({advice.amount_mm:.0f} mm)",
                "severity": "warn",
                "detail": advice.explanation,
                "action": "Irrigate today",
            }
        )
    elif moisture is not None and moisture > 75.0:
        recs.append(
            {
                "title": "Excess Soil Moisture",
                "severity": "warn",
                "detail": f"Rover measured {moisture:.1f}% moisture in {plot.name}. Pause irrigation and check drainage.",
                "action": "Pause irrigation",
            }
        )

    if ph is not None:
        if ph < 5.5:
            recs.append(
                {
                    "title": f"Acidic Soil Detected (pH {ph:.2f})",
                    "severity": "warn",
                    "detail": f"Apply agricultural lime in {plot.name} to bring pH toward 6.0–7.0 for {plot.current_crop}.",
                    "action": "Apply lime",
                }
            )
        elif ph > 7.8:
            recs.append(
                {
                    "title": f"Alkaline Soil Detected (pH {ph:.2f})",
                    "severity": "warn",
                    "detail": f"Incorporate gypsum or organic compost in {plot.name} to lower pH for {plot.current_crop}.",
                    "action": "Apply gypsum / compost",
                }
            )

    if temp is not None and temp > 34.0:
        recs.append(
            {
                "title": f"High Soil Temperature ({temp:.1f} °C)",
                "severity": "warn",
                "detail": f"Use light mulching or schedule irrigation in the evening to protect {plot.current_crop} roots.",
                "action": "Mulch & evening watering",
            }
        )

    if not recs:
        recs.append(
            {
                "title": "Field Conditions Optimal",
                "severity": "ok",
                "detail": f"Stored rover readings for {plot.name} ({plot.current_crop}) are within healthy ranges. No immediate action required.",
                "action": "Continue 15-min patrol",
            }
        )
    return recs


@router.get("/api/plots/{plot_id}/rover-summary")
def get_plot_rover_summary(plot_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return the latest stored rover readings, path, and recommendations for a plot."""
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")

    latest_mission = (
        db.query(RoverMission)
        .filter(RoverMission.plot_id == plot.id)
        .order_by(RoverMission.started_at.desc())
        .first()
    )
    readings = (
        db.query(SensorReading)
        .filter(SensorReading.plot_id == plot.id)
        .order_by(SensorReading.timestamp.desc())
        .limit(20)
        .all()
    )
    if not readings and latest_mission is None:
        return {
            "has_data": False,
            "plot_id": plot.id,
            "plot_name": plot.name,
            "current_crop": plot.current_crop,
            "total_points_collected": 0,
            "recommendations": [],
            "recent_path": [],
        }

    latest = readings[0] if readings else None
    moistures = [r.soil_moisture for r in readings if r.soil_moisture is not None]
    temps = [r.soil_temp for r in readings if r.soil_temp is not None]
    phs = [r.ph for r in readings if r.ph is not None]

    avg_m = round(sum(moistures) / len(moistures), 1) if moistures else None
    avg_t = round(sum(temps) / len(temps), 1) if temps else None
    avg_ph = round(sum(phs) / len(phs), 2) if phs else None

    recent_path: list[list[float]] = []
    if latest_mission is not None:
        pos_rows = (
            db.query(RoverPosition)
            .filter(RoverPosition.mission_id == latest_mission.id)
            .order_by(RoverPosition.timestamp.asc())
            .all()
        )
        recent_path = [[p.latitude, p.longitude] for p in pos_rows]

    recommendations = _build_rover_recommendations(
        db,
        plot,
        latest.soil_moisture if latest else avg_m,
        latest.soil_temp if latest else avg_t,
        latest.ph if latest else avg_ph,
    )

    return {
        "has_data": True,
        "plot_id": plot.id,
        "plot_name": plot.name,
        "current_crop": plot.current_crop,
        "robot_id": latest_mission.device_id if latest_mission else (latest.device_id if latest else "ROV-AGRI-001"),
        "mission_id": latest_mission.id if latest_mission else None,
        "last_updated": latest.timestamp.isoformat() if latest and latest.timestamp else None,
        "total_points_collected": len(readings),
        "latest_moisture": latest.soil_moisture if latest else avg_m,
        "latest_temp": latest.soil_temp if latest else avg_t,
        "latest_ph": latest.ph if latest else avg_ph,
        "avg_moisture": avg_m,
        "avg_temp": avg_t,
        "avg_ph": avg_ph,
        "rover_lat": recent_path[-1][0] if recent_path else plot.centroid_lat,
        "rover_lon": recent_path[-1][1] if recent_path else plot.centroid_lon,
        "recent_path": recent_path,
        "recommendations": recommendations,
    }


@router.get("/api/database/overview")
def get_database_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return stored users, rovers (devices), and plot counts directly from the database."""
    users = db.query(User).all()
    farms = db.query(Farm).all()
    plots = db.query(Plot).all()
    devices = db.query(Device).all()

    user_rows = []
    for u in users:
        user_farm_ids = [f.id for f in farms if f.user_id == u.id]
        actual_plots = sum(1 for p in plots if p.farm_id in user_farm_ids)
        user_rows.append(
            {
                "id": u.id,
                "name": u.name,
                "phone": u.phone,
                "role": u.role,
                "preferred_language": u.preferred_language,
                "rover_id": u.rover_id,
                "plot_count": u.plot_count if u.plot_count else actual_plots,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
        )

    rover_rows = [
        {
            "id": d.id,
            "plot_id": d.plot_id,
            "owner_user_id": d.owner_user_id,
            "unit_type": d.unit_type,
            "mode": d.mode,
            "status": d.status,
            "battery": d.battery,
            "latest_moisture": d.latest_moisture,
            "latest_soil_temp": d.latest_soil_temp,
            "latest_ph": d.latest_ph,
            "total_samples_collected": d.total_samples_collected,
            "last_seen": d.last_seen.isoformat() if d.last_seen else None,
        }
        for d in devices
    ]

    plot_rows = [
        {
            "id": p.id,
            "name": p.name,
            "farm_id": p.farm_id,
            "current_crop": p.current_crop,
            "area_acres": p.area_acres,
        }
        for p in plots
    ]

    return {
        "users": user_rows,
        "rovers": rover_rows,
        "plots": plot_rows,
    }


@router.get("/ui", response_class=HTMLResponse)
def stitch_portal() -> HTMLResponse:
    """Serve the unified Google Stitch UI/UX portal."""
    return HTMLResponse(content=(STITCH_DIR / "index.html").read_text(encoding="utf-8"))


@router.get("/ui/{screen}", response_class=HTMLResponse)
def stitch_screen(screen: str) -> HTMLResponse:
    """Serve an individual exported Google Stitch UI/UX screen."""
    if screen not in STITCH_PAGES:
        raise HTTPException(status_code=404, detail="Screen not found.")
    return HTMLResponse(content=(STITCH_DIR / f"{screen}.html").read_text(encoding="utf-8"))
