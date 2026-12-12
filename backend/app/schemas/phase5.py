from pydantic import BaseModel, Field


# --- F12: Fertilizer & Fertigation Planning ---
class FertilizerDoseOut(BaseModel):
    stage: str
    nutrients_kg_ha: dict[str, float]
    note: str


class FertilizerPlanOut(BaseModel):
    plot_id: str
    crop: str
    schedule: list[FertilizerDoseOut]
    stale_warning: str | None = None
    npk_accuracy_warning: str = "Do not rely on low-cost NPK sensors alone; verify with a lab soil test."
    disclaimer: str = "Advisory. Confirm with your local agriculture officer."


# --- F14: Community Pest Outbreak Alerts (Anonymized) ---
class OutbreakClusterOut(BaseModel):
    area_lat: float
    area_lon: float
    pest_label: str
    report_count: int
    privacy_note: str = "Area-level cluster (~1 km); exact farm locations hidden."


# --- F19: Farm Diary & Expense Tracking ---
class ExpenseCreateIn(BaseModel):
    category: str = Field(min_length=1, max_length=64)
    amount: float = Field(gt=0)
    entry_date: str
    note: str = ""
    season_id: int | None = None


class ExpenseOut(BaseModel):
    id: int
    plot_id: str
    category: str
    amount: float
    entry_date: str
    note: str


class DiarySummaryOut(BaseModel):
    plot_id: str
    total_expenses: float
    total_sales: float
    net_profit: float
    entries: list[ExpenseOut]
