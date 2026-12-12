from datetime import datetime

from pydantic import BaseModel, Field


class PredictionCandidate(BaseModel):
    label: str
    confidence: float = Field(ge=0.0, le=1.0)


class ObservationCreate(BaseModel):
    id: str | None = None
    plot_id: str
    predicted_label: str
    confidence: float = Field(ge=0.0, le=1.0)
    top_3: list[PredictionCandidate] = Field(default_factory=list)
    latitude: float | None = None
    longitude: float | None = None
    source: str = "mobile_camera"
    mode: str = "real"


class KnowledgeDetailOut(BaseModel):
    label: str
    crop: str
    disease_name: str
    symptoms: str
    organic_management: list[str]
    chemical_management: list[str]
    safety_notes: str
    source_name: str
    source_url: str
    retrieved_chunks: list[str] = Field(default_factory=list)


class ObservationOut(BaseModel):
    id: str
    plot_id: str
    predicted_label: str
    confidence: float
    is_uncertain: bool
    uncertainty_message: str | None = None
    source: str
    mode: str
    verified: bool
    created_at: datetime
    more_details: KnowledgeDetailOut | None = None
