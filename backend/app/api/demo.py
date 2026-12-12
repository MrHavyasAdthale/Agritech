from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Plot
from app.schemas.phase2 import DemoScenarioIn, DemoScenarioOut
from app.services.demo import trigger_demo_scenario

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.post("/scenario", response_model=DemoScenarioOut)
def run_demo_scenario(body: DemoScenarioIn, db: Session = Depends(get_db)) -> DemoScenarioOut:
    plot = db.query(Plot).filter(Plot.id == body.plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail=f"Plot '{body.plot_id}' not found.")
    return trigger_demo_scenario(db, plot, body.scenario)
