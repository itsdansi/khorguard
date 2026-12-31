from pydantic import Field

from core.lib.schemas import BaseSchema, BoundingBox


class ChickenDetectionItem(BaseSchema):
    """One detected object in one frame."""

    label: str
    class_id: int = 0
    confidence: float = Field(ge=0.0, le=1.0)
    box: BoundingBox
    is_chicken: bool = True
    is_dead: bool = False
    box_area_ratio: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Box area divided by image area"
    )


class ChickenCount(BaseSchema):
    total: int = 0
    alive: int = 0
    dead: int = 0
    by_label: dict[str, int] = Field(default_factory=dict)
    image_width: int
    image_height: int


class SegmentedObject(BaseSchema):
    """One segmented object, with its mask outline."""

    class_id: int
    class_name: str
    confidence: float = Field(ge=0.0, le=1.0)
    box: BoundingBox
    polygon: list[list[float]] = Field(
        default_factory=list, description="Mask outline as [[x, y], ...] in pixels"
    )
