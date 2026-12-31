from pydantic import Field

from core.lib.schemas import BaseSchema, BoundingBox


class BirdHealth(BaseSchema):
    """Health call on one bird in the frame."""

    status: str = Field(description="healthy | at_risk | sick")
    confidence: float = Field(ge=0.0, le=1.0)
    box: BoundingBox | None = None
    indicators: dict[str, float] = Field(
        default_factory=dict,
        description="Per-signal scores, e.g. posture, plumage, activity",
    )


class HealthAssessment(BaseSchema):
    """Aggregate health call on one frame or image."""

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
