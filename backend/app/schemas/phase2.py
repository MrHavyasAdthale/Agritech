from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


class IrrigationAdviceOut(BaseModel):
    plot_id: str
    crop: str
    growth_stage: str
    action: Literal["Irrigate today", "Irrigate in 2 days", "Skip"]
    amount_mm: float
    amount_litres: float
    why: dict[str, Any]
    explanation: str
    stale_warning: str | None = None
    disclaimer: str = "Advisory. Confirm with your local agriculture officer."


class AlertOut(BaseModel):
    id: int
    plot_id: str
    alert_type: str
    severity: Literal["low", "medium", "high"]
    message: str
    reason: str
    acknowledged: bool
    created_at: datetime


class HomeActionCardOut(BaseModel):
    plot_id: str
    plot_name: str
    crop: str
    irrigation_action: str
    amount_mm: float
    top_alert: AlertOut | None = None
    is_simulated: bool = True


class DemoScenarioIn(BaseModel):
    scenario: Literal[
        "dry_spell",
        "high_humidity",
        "heavy_rain",
        "heat_wave",
        "sensor_fault",
        "robot_offline",
        "pest_spotted",
        "reset",
    ]
    plot_id: str = "PLOT-001"


class DemoScenarioOut(BaseModel):
    scenario: str
    plot_id: str
    detail: str
    alerts_triggered: int
