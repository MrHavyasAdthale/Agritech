from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Plot
from app.services.agent import (
    answer_agent_question,
    build_agent_brief,
    capture_rover_leaf_and_diagnose,
)

router = APIRouter(tags=["agent"])


class RoverLeafScanIn(BaseModel):
    robot_id: str = Field(default="ROV-AGRI-001", min_length=1, max_length=64)
    observed_label: str | None = Field(default=None, max_length=128)


class AgentAskIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@router.get("/api/plots/{plot_id}/agent/brief")
def get_agent_brief(plot_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return plain-language rover summary, market & yield price prediction, and leaf disease/fertilizer plan."""
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return build_agent_brief(db, plot)


@router.post("/api/plots/{plot_id}/agent/rover-leaf-scan")
def post_rover_leaf_scan(
    plot_id: str,
    body: RoverLeafScanIn,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Capture a leaf photo from the rover, diagnose early disease, and return medication + fertilizer plan."""
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return capture_rover_leaf_and_diagnose(
        db,
        plot,
        robot_id=body.robot_id,
        observed_label=body.observed_label,
    )


@router.post("/api/plots/{plot_id}/agent/ask")
def post_agent_ask(
    plot_id: str,
    body: AgentAskIn,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Ask the AgriSense Agent a plain-language question about rover readings, market/yield prices, or leaf disease."""
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return answer_agent_question(db, plot, body.question)
