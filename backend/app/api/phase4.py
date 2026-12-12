from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Plot, RoverMission
from app.schemas.phase4 import (
    MarketOverviewOut,
    MissionCommandIn,
    MissionCreateIn,
    MissionOut,
    PlotCropsOut,
    RoverTelemetryIn,
    SoilMapOut,
)
from app.services.market import get_market_prices
from app.services.rotation import get_plot_crops_and_advice
from app.services.rover import (
    _to_mission_out,
    apply_mission_command,
    create_rover_mission,
    get_soil_variability_map,
    ingest_rover_telemetry,
)

router = APIRouter(tags=["phase4"])


@router.get("/api/plots/{plot_id}/crops", response_model=PlotCropsOut)
def get_plot_crops(plot_id: str, db: Session = Depends(get_db)) -> PlotCropsOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return get_plot_crops_and_advice(db, plot)


@router.get("/api/market/prices", response_model=MarketOverviewOut)
def list_market_prices(
    commodity: str = Query(default="Tomato"),
    db: Session = Depends(get_db),
) -> MarketOverviewOut:
    return get_market_prices(db, commodity=commodity)


@router.post("/api/plots/{plot_id}/missions", response_model=MissionOut, status_code=status.HTTP_201_CREATED)
def plan_rover_mission(
    plot_id: str,
    body: MissionCreateIn,
    db: Session = Depends(get_db),
) -> MissionOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return create_rover_mission(db, plot, body)


@router.get("/api/missions/{mission_id}", response_model=MissionOut)
def get_mission(mission_id: str, db: Session = Depends(get_db)) -> MissionOut:
    mission = db.query(RoverMission).filter(RoverMission.id == mission_id).first()
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    return _to_mission_out(db, mission)


@router.post("/api/missions/{mission_id}/command", response_model=MissionOut)
def send_mission_command(
    mission_id: str,
    body: MissionCommandIn,
    db: Session = Depends(get_db),
) -> MissionOut:
    mission = db.query(RoverMission).filter(RoverMission.id == mission_id).first()
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    return apply_mission_command(db, mission, body.command)


@router.post("/api/missions/{mission_id}/telemetry", response_model=MissionOut)
def post_mission_telemetry(
    mission_id: str,
    body: RoverTelemetryIn,
    db: Session = Depends(get_db),
) -> MissionOut:
    mission = db.query(RoverMission).filter(RoverMission.id == mission_id).first()
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    plot = db.query(Plot).filter(Plot.id == mission.plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return ingest_rover_telemetry(db, mission, plot, body)


@router.get("/api/plots/{plot_id}/soil-map", response_model=SoilMapOut)
def get_plot_soil_map(
    plot_id: str,
    parameter: str = Query(default="soil_moisture", pattern="^(soil_moisture|soil_temp|ph|ec)$"),
    db: Session = Depends(get_db),
) -> SoilMapOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return get_soil_variability_map(db, plot, parameter=parameter)
