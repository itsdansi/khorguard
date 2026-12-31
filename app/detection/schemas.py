from pydantic import Field

from core.lib.schemas import BaseSchema
from ml.yolo_poultry.schemas import ChickenCount, ChickenDetectionItem


class DetectionResponse(BaseSchema):
    """What `POST /detection/analyze` returns.

    `is_chicken` is the yes/no the mobile app shows; everything else is the
    evidence behind it.
    """

    id: str | None = None
    is_chicken: bool = False
    chicken_count: int = 0
    top_confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    detections: list[ChickenDetectionItem] = Field(default_factory=list)
    count: ChickenCount

    inference_ms: float = 0.0
    model: str = ""
    annotated_url: str | None = None


class DetectionRecordOut(BaseSchema):
    id: str
    flock_id: str | None = None
    is_chicken: bool
    chicken_count: int
    top_confidence: float
    source: str
    image_width: int
    image_height: int
    inference_ms: float
    note: str | None = None
