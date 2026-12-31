"""Abstract schemas shared by all features."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class BaseSchema(BaseModel):
    """Base class for all API schemas."""

    model_config = ConfigDict(from_attributes=True)


class BoundingBox(BaseSchema):
    """Axis-aligned box in absolute pixel coordinates of the source frame."""

    x1: float = Field(ge=0.0, description="Left edge in pixels")
    y1: float = Field(ge=0.0, description="Top edge in pixels")
    x2: float = Field(ge=0.0, description="Right edge in pixels")
    y2: float = Field(ge=0.0, description="Bottom edge in pixels")

    @property
    def width(self) -> float:
        return max(0.0, self.x2 - self.x1)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)

    @property
    def area(self) -> float:
        return self.width * self.height


class TimestampedSchema(BaseSchema):
    """Mirrors `TimestampMixin` on the ORM side."""

    created_at: datetime
    updated_at: datetime


class Message(BaseSchema):
    """Simple acknowledgement payload."""

    detail: str
