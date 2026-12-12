from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.entities import LabSoilTest, SensorReading
from app.schemas.phase1 import HistoryPointOut, LabSoilTestOut, PlotHistoryOut

RANGE_CONFIG = {
    "day": (timedelta(days=1), "%Y-%m-%dT%H:00Z"),
    "week": (timedelta(days=7), "%Y-%m-%d"),
    "month": (timedelta(days=30), "%Y-%m-%d"),
    "season": (timedelta(days=120), "%Y-%m-%d"),
}

NUMERIC_FIELDS = ("soil_moisture", "soil_temp", "ph", "ec", "air_temp", "humidity")


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def get_plot_history(db: Session, plot_id: str, range_name: str = "week") -> PlotHistoryOut:
    """Aggregate valid sensor readings into hourly/daily buckets alongside lab soil tests."""
    delta, fmt = RANGE_CONFIG.get(range_name, RANGE_CONFIG["week"])
    since = datetime.now(timezone.utc) - delta

    readings = (
        db.query(SensorReading)
        .filter(
            SensorReading.plot_id == plot_id,
            SensorReading.timestamp >= since,
            SensorReading.quality_flag == "valid",
        )
        .order_by(SensorReading.timestamp.asc())
        .all()
    )

    buckets: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for row in readings:
        ts = row.timestamp if row.timestamp.tzinfo else row.timestamp.replace(tzinfo=timezone.utc)
        key = ts.strftime(fmt)
        for field in NUMERIC_FIELDS:
            val = getattr(row, field)
            if val is not None:
                buckets[key][field].append(val)

    series = [
        HistoryPointOut(
            bucket=bucket,
            soil_moisture=_avg(vals["soil_moisture"]),
            soil_temp=_avg(vals["soil_temp"]),
            ph=_avg(vals["ph"]),
            ec=_avg(vals["ec"]),
            air_temp=_avg(vals["air_temp"]),
            humidity=_avg(vals["humidity"]),
        )
        for bucket, vals in sorted(buckets.items())
    ]

    lab_rows = (
        db.query(LabSoilTest)
        .filter(LabSoilTest.plot_id == plot_id, LabSoilTest.tested_at >= since)
        .order_by(LabSoilTest.tested_at.asc())
        .all()
    )
    lab_tests = [
        LabSoilTestOut(
            id=row.id,
            plot_id=row.plot_id,
            tested_at=row.tested_at,
            nitrogen=row.nitrogen,
            phosphorus=row.phosphorus,
            potassium=row.potassium,
            organic_carbon=row.organic_carbon,
            ph=row.ph,
            ec=row.ec,
            source=row.source,
        )
        for row in lab_rows
    ]

    return PlotHistoryOut(plot_id=plot_id, range=range_name, series=series, lab_tests=lab_tests)
