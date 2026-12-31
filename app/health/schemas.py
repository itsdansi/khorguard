from pydantic import Field

from core.lib.schemas import BaseSchema
from ml.poultry_health.schemas import BirdHealth


class HealthAnalysisResponse(BaseSchema):
    """What `POST /health-analysis/image` returns."""

    id: str | None = None
    status: str = "unknown"
    score: float = Field(default=0.0, ge=0.0, le=100.0)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    birds_assessed: int = 0
    healthy_count: int = 0
    at_risk_count: int = 0
    sick_count: int = 0

    birds: list[BirdHealth] = Field(default_factory=list)
    indicators: dict[str, float] = Field(default_factory=dict)

    model_version: str = "placeholder"
    is_placeholder: bool = True
    inference_ms: float = 0.0
    note: str | None = None


class HealthRecordOut(BaseSchema):
    id: str
    flock_id: str | None = None
    status: str
    score: float
    confidence: float
    birds_assessed: int
    healthy_count: int
    at_risk_count: int
    sick_count: int
    model_version: str
    source: str
    note: str | None = None


class HealthModelStatus(BaseSchema):
    """So the app can show a banner while the real model is not in place."""

    is_placeholder: bool
    model_version: str
    model_path: str
    expected_classes: list[str] = Field(default_factory=list)
