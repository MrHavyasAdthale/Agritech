from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.entities import ExpenseEntry, LabSoilTest, Observation, Plot
from app.schemas.phase5 import (
    DiarySummaryOut,
    ExpenseCreateIn,
    ExpenseOut,
    FertilizerDoseOut,
    FertilizerPlanOut,
    OutbreakClusterOut,
)

CROP_NPK_TARGET = {
    "rice": {"N": 120.0, "P": 60.0, "K": 40.0},
    "tomato": {"N": 100.0, "P": 50.0, "K": 50.0},
    "groundnut": {"N": 25.0, "P": 50.0, "K": 45.0},
}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_fertilizer_plan(db: Session, plot: Plot) -> FertilizerPlanOut:
    """Compute stage-wise fertilizer schedule with G2, G3, and N10 guardrails (F12)."""
    target = CROP_NPK_TARGET.get(plot.current_crop.strip().lower(), {"N": 80.0, "P": 40.0, "K": 40.0})
    latest_lab = (
        db.query(LabSoilTest)
        .filter(LabSoilTest.plot_id == plot.id)
        .order_by(LabSoilTest.tested_at.desc())
        .first()
    )

    now = datetime.now(timezone.utc)
    stale_warning: str | None = None
    supply = {"N": 40.0, "P": 20.0, "K": 20.0}

    if latest_lab is None:
        stale_warning = "No lab soil test on file; using conservative baseline supply (Guardrail G3)."
    else:
        if (now - _ensure_utc(latest_lab.tested_at)) > timedelta(days=365):
            stale_warning = "Latest lab soil test is older than 1 year (Guardrail G3)."
        supply = {
            "N": min(target["N"] * 0.5, (latest_lab.nitrogen or 150.0) * 0.2),
            "P": min(target["P"] * 0.5, (latest_lab.phosphorus or 20.0) * 0.5),
            "K": min(target["K"] * 0.5, (latest_lab.potassium or 120.0) * 0.15),
        }

    gap_n = max(0.0, round(target["N"] - supply["N"], 1))
    gap_p = max(0.0, round(target["P"] - supply["P"], 1))
    gap_k = max(0.0, round(target["K"] - supply["K"], 1))

    schedule = [
        FertilizerDoseOut(
            stage="Basal (Sowing)",
            nutrients_kg_ha={"N": round(gap_n * 0.4, 1), "P": gap_p, "K": round(gap_k * 0.5, 1)},
            note="Apply at sowing/transplanting.",
        ),
        FertilizerDoseOut(
            stage="Vegetative (Day 25-30)",
            nutrients_kg_ha={"N": round(gap_n * 0.35, 1), "P": 0.0, "K": 0.0},
            note="Top-dress nitrogen when soil is moist.",
        ),
        FertilizerDoseOut(
            stage="Flowering / Panicle",
            nutrients_kg_ha={"N": round(gap_n * 0.25, 1), "P": 0.0, "K": round(gap_k * 0.5, 1)},
            note="Supports grain/fruit filling.",
        ),
    ]

    return FertilizerPlanOut(
        plot_id=plot.id,
        crop=plot.current_crop,
        schedule=schedule,
        stale_warning=stale_warning,
    )


def get_anonymized_outbreaks(db: Session) -> list[OutbreakClusterOut]:
    """Aggregate high-confidence pest detections to ~1 km grid clusters (F14, G7, N8)."""
    rows = (
        db.query(Observation, Plot)
        .join(Plot, Observation.plot_id == Plot.id)
        .filter(Observation.confidence >= 0.60)
        .all()
    )

    counts: dict[tuple[float, float, str], int] = defaultdict(int)
    for obs, plot in rows:
        if obs.predicted_label.endswith("healthy"):
            continue
        lat = obs.latitude if obs.latitude is not None else plot.centroid_lat
        lon = obs.longitude if obs.longitude is not None else plot.centroid_lon
        # Coarsen to 0.01 deg (~1.1 km) to protect farmer privacy (G7, N8)
        counts[(round(lat, 2), round(lon, 2), obs.predicted_label)] += 1

    return [
        OutbreakClusterOut(area_lat=lat, area_lon=lon, pest_label=label, report_count=cnt)
        for (lat, lon, label), cnt in sorted(counts.items(), key=lambda x: -x[1])
    ]


def add_expense_entry(db: Session, plot_id: str, body: ExpenseCreateIn) -> ExpenseOut:
    row = ExpenseEntry(
        plot_id=plot_id,
        season_id=body.season_id,
        category=body.category,
        amount=body.amount,
        entry_date=body.entry_date,
        note=body.note,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ExpenseOut(
        id=row.id,
        plot_id=row.plot_id,
        category=row.category,
        amount=row.amount,
        entry_date=row.entry_date,
        note=row.note,
    )


def get_diary_summary(db: Session, plot_id: str) -> DiarySummaryOut:
    rows = (
        db.query(ExpenseEntry)
        .filter(ExpenseEntry.plot_id == plot_id)
        .order_by(ExpenseEntry.entry_date.desc(), ExpenseEntry.id.desc())
        .all()
    )
    total_sales = sum(r.amount for r in rows if r.category.strip().lower() == "sale")
    total_expenses = sum(r.amount for r in rows if r.category.strip().lower() != "sale")
    entries = [
        ExpenseOut(
            id=r.id,
            plot_id=r.plot_id,
            category=r.category,
            amount=r.amount,
            entry_date=r.entry_date,
            note=r.note,
        )
        for r in rows
    ]
    return DiarySummaryOut(
        plot_id=plot_id,
        total_expenses=round(total_expenses, 2),
        total_sales=round(total_sales, 2),
        net_profit=round(total_sales - total_expenses, 2),
        entries=entries,
    )
