from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    x1: float = Field(description="Left edge in pixels")
    y1: float = Field(description="Top edge in pixels")
    x2: float = Field(description="Right edge in pixels")
    y2: float = Field(description="Bottom edge in pixels")


class Detection(BaseModel):
    label: str
    confidence: float = Field(ge=0.0, le=1.0)
    box: BoundingBox


class DetectionResponse(BaseModel):
    count: int
    image_width: int
    image_height: int
    detections: list[Detection]
