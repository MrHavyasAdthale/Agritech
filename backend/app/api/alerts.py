from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import Alert, Device, Plot
from app.schemas.phase2 import AlertOut, HomeActionCardOut, IrrigationAdviceOut
from app.services.alerts import SEVERITY_RANK, evaluate_plot_alerts
from app.services.irrigation import compute_irrigation_advice

router = APIRouter(tags=["decision_support"])


def _to_alert_out(a: Alert) -> AlertOut:
    return AlertOut(
        id=a.id,
        plot_id=a.plot_id,
        alert_type=a.alert_type,
        severity=a.severity,  # type: ignore[arg-type]
        message=a.message,
        reason=a.reason,
        acknowledged=a.acknowledged,
        created_at=a.created_at,
    )


@router.get("/api/plots/{plot_id}/advice/irrigation", response_model=IrrigationAdviceOut)
def get_irrigation_advice(
    plot_id: str,
    growth_stage: str = "mid",
    db: Session = Depends(get_db),
) -> IrrigationAdviceOut:
    plot = db.query(Plot).filter(Plot.id == plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail="Plot not found.")
    return compute_irrigation_advice(db, plot, growth_stage=growth_stage)


@router.get("/api/alerts", response_model=list[AlertOut])
def list_alerts(plot_id: str | None = None, db: Session = Depends(get_db)) -> list[AlertOut]:
    query = db.query(Alert)
    if plot_id is not None:
        query = query.filter(Alert.plot_id == plot_id)
    rows = query.order_by(Alert.created_at.desc()).all()
    rows.sort(key=lambda r: (r.acknowledged, -SEVERITY_RANK.get(r.severity, 1)))
    return [_to_alert_out(r) for r in rows]


@router.post("/api/alerts/evaluate", response_model=list[AlertOut])
def evaluate_all_alerts(db: Session = Depends(get_db)) -> list[AlertOut]:
    created: list[Alert] = []
    for plot in db.query(Plot).all():
        created.extend(evaluate_plot_alerts(db, plot))
    return [_to_alert_out(a) for a in created]


@router.post("/api/alerts/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)) -> AlertOut:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.acknowledged = True
    db.commit()
    db.refresh(alert)
    return _to_alert_out(alert)


@router.get("/api/home/actions", response_model=list[HomeActionCardOut])
def get_home_actions(db: Session = Depends(get_db)) -> list[HomeActionCardOut]:
    """Today's actions summary card per plot for Home screen (S2)."""
    cards: list[HomeActionCardOut] = []
    for plot in db.query(Plot).order_by(Plot.created_at.asc()).all():
        advice = compute_irrigation_advice(db, plot)
        top_alert_row = (
            db.query(Alert)
            .filter(Alert.plot_id == plot.id, Alert.acknowledged.is_(False))
            .order_by(Alert.created_at.desc())
            .first()
        )
        devices = db.query(Device).filter(Device.plot_id == plot.id).all()
        cards.append(
            HomeActionCardOut(
                plot_id=plot.id,
                plot_name=plot.name,
                crop=plot.current_crop,
                irrigation_action=advice.action,
                amount_mm=advice.amount_mm,
                top_alert=_to_alert_out(top_alert_row) if top_alert_row else None,
                is_simulated=any(d.mode == "simulated" for d in devices),
            )
        )
    return cards
