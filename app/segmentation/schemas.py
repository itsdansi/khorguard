from pydantic import Field

from core.lib.schemas import BaseSchema
from ml.yolo_poultry.schemas import SegmentedObject


class StreamFrameResult(BaseSchema):
    """The JSON half of each `/segmentation/stream` reply.

    Every processed frame produces two WebSocket messages: this one as text,
    then the annotated JPEG as binary.
    """

    type: str = "frame"
    frame: int = 0
    detection_count: int = 0
    detections: list[SegmentedObject] = Field(default_factory=list)
    inference_ms: float = 0.0
    fps: float = 0.0


class StreamSummary(BaseSchema):
    """Sent once when a stream session ends."""

    type: str = "summary"
    session_id: str | None = None
    total_frames: int = 0
    total_detections: int = 0
    avg_objects_per_frame: float = 0.0
    peak_objects: int = 0
    avg_fps: float = 0.0


class SegmentationSessionOut(BaseSchema):
    id: str
    flock_id: str | None = None
    source: str
    total_frames: int
    total_detections: int
    avg_objects_per_frame: float
    peak_objects: int
    avg_fps: float
    artifact_path: str | None = None
